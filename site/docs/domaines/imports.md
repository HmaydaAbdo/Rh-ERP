---
title: "Imports Excel"
sidebar_position: 14
---

> Cinq imports existent : **Équipes**, **Fonctions**, **Employés**, **Paie** et **Heures supplémentaires**. Ce document donne les règles qu'ils
> partagent ; le format exact des colonnes de chacun est dans le README de son domaine.

| Import | Endpoint | Permission | Format et détail |
|---|---|---|---|
| Équipes | `POST /equipes/import` | `EQUIPE_IMPORT` | [equipe/README.md](equipe/index.md) |
| Fonctions | `POST /functions/import` | `FUNCTION_IMPORT` | [function/README.md](function/index.md) |
| Employés | `POST /employees/import` | `EMPLOYEE_IMPORT` | [employee/README.md](employee/index.md) |
| Paie | assistant : `POST /paie/import/analyse`, `/paie/import/corrections`, `/paie/import` (`?periode=aaaa-MM`) | `PAIE_IMPORT` (+ `PAIE_READ` ; corrections : + droits d'Employés) | [paie/README.md](paie/index.md), « Import Excel (assistant) » |
| Heures supplémentaires | assistant par mois et chantier : `/heures-supp/import/*` | `HEURES_SUP_IMPORT` + `PAIE_READ` ; corrections : + droits d'Employés | Classeur `Nom`, `Prenom`, `CIN`, `Funct`, `HS`; lignes HS=0 conservées et comptées; valeur HS vide bloquante; jamais de remplacement. [README](heures-supp/index.md) |

Il n'existe pas d'import pour les chantiers (alimentés par la [synchronisation ERP](chantier/index.md)).

---

## Règles communes

### 1. Un import ajoute, il ne modifie jamais

**Décision du 2026-10-03** : les fichiers Excel servent uniquement à **apporter des données qui n'existent pas
encore**. Toute modification d'une donnée existante se fait depuis l'interface.

| Import | Clé d'identification | Si elle existe déjà |
|---|---|---|
| Équipes | Code et libellé | Ligne rejetée si le code ou le libellé existe (équipe modifiable depuis l'écran Équipes) |
| Fonctions | Abréviation | **Exception (décision du 2026-12-14)** : le libellé de la colonne B complète ou remplace celui de la fonction ; un libellé vide ne change rien ; une abréviation répétée dans le fichier rejette tout le fichier ([détail](function/index.md#import-excel)) |
| Employés | CIN | **Exception (KAN-331)** : en poste, fiche mise à jour ; sorti, réembauché, après vérification dans l'assistant ([détail](employee/index.md)) |
| Paie | Employé (CIN) + période | Mois bloqué en entier (`MOIS_DEJA_IMPORTE`, à modifier depuis l'écran Paie) |

Pour **ré-importer un mois de paie**, supprimer d'abord les bulletins concernés depuis l'écran Paie.

**Exception — la Paie et les fiches employés** (décision du 2026-10-18, ADR 0010) : l'import de la paie ne crée ni ne
modifie un bulletin existant, mais son assistant **met à jour les fiches employés** que l'utilisateur choisit d'aligner
sur le fichier (et crée les CIN inconnus). Ces écritures sont des choix explicites de l'utilisateur, faites avant l'import, avec les règles
d'embauche et les droits d'Employés (KAN-335). Un CIN inconnu à un caractère près d'un CIN connu est signalé comme doublon
probable et n'est créé qu'après confirmation, dans les trois imports qui créent des fiches (KAN-372).

**Évolution validée pour la migration Python** : nom, fonction, chantier et équipe renseignée sont alignés
automatiquement lors de la création des bulletins. Une équipe vide sur le bulletin ne supprime pas
l'équipe de la fiche. Un salaire différent de celui de la fiche reste soumis au wizard ; le type de
salaire y est proposé selon le seuil de 500. Un salaire nul exige l'action distincte « Ignorer et
conserver 0 ». Un bulletin déjà présent reste refusé. Les départs et STC ne sont pas déduits
automatiquement. Voir [Paie](./paie/index.md).

**Heures supplémentaires** (décision du 2026-11-21) : un doublon employé + mois + chantier bloque l'import, sans aucune
action de remplacement. Un employé déjà présent ce mois-là sur un **autre** chantier se confirme ou s'écarte, un par un. Une ligne existante se modifie ou se supprime depuis l'écran Heures supplémentaires.

**Paie — mois déjà importé** (décision du 2026-11-21) : si un employé du fichier a déjà un bulletin sur la période, l'analyse
bloque le mois (`MOIS_DEJA_IMPORTE`) et rien n'est écrit : ni bulletin, ni fiche, ni heures supplémentaires liées. Pour
réimporter, supprimer d'abord les bulletins concernés ; pour corriger, modifier le bulletin depuis l'écran Paie. Un mois
plus ancien que la dernière paie importée reste bloqué (`MOIS_ANTERIEUR_AU_DERNIER`).

### 2. Tout ou rien (atomique)

**L'import Employés fait exception (KAN-331)** : les lignes valides sont enregistrées en une transaction, les autres
ignorées avec leur raison.

Toutes les lignes sont **validées avant la moindre écriture**. Une seule ligne invalide rejette **tout** le
fichier : rien n'est créé, ni les lignes valides, ni les référentiels qui auraient dû l'être. Il suffit alors de
corriger le fichier et de le réimporter.

Cette règle impose une discipline de code : pendant la validation, on ne garde que des valeurs brutes (aucune
entité suivie par la session). Charger ou modifier une entité plus tôt l'exposerait au suivi de modifications de la session
SQLAlchemy, qui persisterait le changement même si l'import est finalement rejeté.

### 3. Une seule raison par ligne

Si une ligne cumule plusieurs problèmes, **seul le premier détecté** est rapporté, dans un ordre fixe
(champ manquant, valeur trop longue, doublon dans le fichier, référence introuvable…). Corriger une ligne et
réimporter peut donc révéler une seconde erreur qui n'était pas visible au premier rejet.

### 4. Même forme de réponse en succès et en rejet

Succès (`200`) comme rejet (`400`), le corps est un objet de résultat : `totalLignes`, `crees`, `ignores`,
`lignesIgnorees[]` (numéro de ligne, identifiant(s) de la ligne — code, CIN ou libellé —, raison). Seul le code HTTP change ;
l'interface affiche le même détail dans les deux cas. Un fichier **illisible ou au mauvais format** est un rejet global
(`400`, message explicite). **La Paie fait autrement** : son assistant rend d'abord une **analyse** (erreurs, CIN inconnus,
écarts avec les fiches), et l'import n'accepte qu'un fichier sans problème (sinon `400`, rien n'est enregistré).

### 5. Modèle téléchargeable

Chaque import fournit un modèle `.xlsx` vierge (`GET …/import/modele`, entrée « Télécharger le modèle Excel » du bouton fractionné « Importer »), dont la feuille de saisie ne contient
**que les en-têtes**, jamais de ligne d'exemple : une valeur d'exemple pourrait être importée par erreur.
Partir du modèle évite de se baser sur un ancien fichier dont la structure a changé.

### 6. Fichier

Format `.xlsx`, 20 Mo maximum (limite de l'API et du proxy Nginx). Les lignes entièrement vides sont ignorées. Les
références (fonction, chantier, équipe) sont trouvées **sans tenir compte de la casse ni des espaces**
superflus.

### 7. Performance

Les référentiels nécessaires (fonctions, chantiers actifs, employés par CIN, équipes, CIN déjà présents, couples
employé/période existants) sont chargés **une seule fois** avant la lecture des lignes : aucune requête par ligne
dans la boucle (`conventions/performance.md`).

---

## Ce que chaque import exige

| | Équipes | Fonctions | Employés | Paie |
|---|---|---|---|---|
| Lignes d'en-tête | 1 | 1 | 1 | **3** |
| Colonnes | 2 | 2 (Abréviation, Libellé) ; 1 accepté | 6, ou 8 avec le salaire | 13 |
| En-têtes | `Code`, `Libellé` | `Abréviation`, `Libellé` | Voir [Employés](employee/index.md) | Voir [Paie](paie/index.md) |
| Fonction | — | — (c'est la donnée importée) | Retrouvée par abréviation ; créée si absente (droit requis) | Retrouvée par abréviation ; créée si absente avec `FUNCTION_WRITE`, sinon absence signalée dans l'analyse |
| Chantier | — | — | Créé si absent, réactivé si clôturé | Doit exister **et être actif** |
| Employé | — | — | Créé, mis à jour ou réembauché (`ACTIF`) | Doit **exister** (par CIN) |
| Équipe | Créée (code et libellé uniques) | — | — | Doit exister si renseignée ; jamais créée |
| Période | — | — | — | Paramètre de la requête (`?periode=aaaa-MM`), valable pour tout le fichier |
| Total de paie | — | — | — | Repris **tel quel** de la colonne « Total » ; jamais recalculé |

Pour la migration Python validée par le propriétaire, l'import Paie ne crée aucune Fonction, aucun
Chantier et aucune Équipe. Une référence absente est signalée dans l'analyse et bloque l'import ;
une référence présente est appliquée automatiquement à la fiche Employé et au nouveau bulletin.

---

## Interface

Sur chaque écran concerné, le bouton fractionné « Importer » (dont le menu propose le modèle Excel) apparaît avec la permission
`*_IMPORT`. « Importer » ouvre le sélecteur de fichier (Paie : choix de la période d'abord), envoie le fichier,
affiche un résumé en notification, puis le détail des lignes rejetées dans une fenêtre défilante. Voir
frontend/README.md ([frontend/index](../frontend/index.md)).

---

## Ajouter un nouvel import

1. Un sous-package `imports/` dans le domaine (service, routeur, schéma de résultat, exception de fichier
   illisible).
2. Suivre les règles ci-dessus : ajout seul, atomique, une raison par ligne, même forme de réponse, modèle sans
   exemple, chargements préalables.
3. Permission `<DOMAINE>_IMPORT` par migration (catalogue fixe) et ligne dans `test_auth_acces.py`.
4. Documenter le format des colonnes dans le README du domaine et ajouter la ligne aux tableaux ci-dessus.
