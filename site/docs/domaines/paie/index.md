---
title: "Module Paie"
sidebar_position: 1
---

> Bulletins de paie mensuels des employés. Un employé a au plus **un** bulletin par mois
> (contrainte unique `employé × période`). La paie **n'est pas calculée** : le total est saisi ou importé tel
> quel. Les bulletins se créent par saisie ou par import Excel, et se **modifient uniquement depuis l'écran**.

---

## Vue d'ensemble

| | |
|---|---|
| Backend | `api/src/staport/domains/paie/` |
| Frontend | `frontend/src/app/portail/paie/` |
| Table | `paie` |
| Endpoints | `/paie`, `/paie/search`, `/paie/periodes`, `/paie/chantiers`, `/paie/materiel`, `/paie/import`, `/paie/export`, `/paie/report/pdf` |

Le contrat HTTP emploie `AAAA-MM` pour les mois et restitue les résumés des références dans les réponses de bulletin.

La façade `service.py` du domaine (recherche d'un bulletin par employé et mois) fournit aux domaines consommateurs le bulletin exact d'un employé pour un
mois. Heures supplémentaires l'utilise pour vérifier l'existence de la paie et lire l'observation STC ou Abandon ; le marqueur et
les montants sont ensuite conservés dans son propre instantané.

```text
paie/
├── router.py            ← routes /paie, /paie/search, /paie/import/*, /paie/export, /paie/report/pdf
├── schemas.py           ← requêtes et réponses Pydantic
├── models.py            ← modèle SQLAlchemy `paie`
├── exceptions.py        ← introuvable, doublon, référence ou période invalide
├── repository.py        ← requêtes `select()` explicites, filtre et tri
├── service.py           ← règles métier et façade publique du domaine
├── import_service.py    ← assistant d'import : analyse, corrections des fiches, import (voir « Import Excel »)
├── export.py            ← export Excel : regroupement, totaux, période précédente, feuilles, styles
├── materiel.py          ← tableaux « parc matériel » du chantier C168
├── report.py, rapport_*.py, report/ ← rapport PDF BI (polices, CSS et logo embarqués, rendu WeasyPrint)
├── analytique.py, cartes.py, historique.py, fiche_employe.py, periode.py, observation.py ← lectures dérivées
└── audit.py             ← déclaration de l'historique `paie_aud`
```

---

## Les couches du domaine

Paie est la **source de vérité des chiffres** : tout effectif payé, toute masse salariale et tout solde de tout compte
(STC) viennent de ses bulletins. Chaque couche est décrite ici pour pouvoir être relue et commentée séparément ; les
règles détaillées suivent dans les sections suivantes.

| Couche | Rôle pour Paie | Où lire |
|---|---|---|
| **Application** | Saisir, importer (assistant), corriger, supprimer, restaurer, exporter les bulletins ; produire l'export Excel et le rapport PDF | [Couche application](#couche-application) |
| **Analytique** | Fournir à toutes les vues Cartes et Analytique les indicateurs du mois, l'évolution, les mouvements d'effectif et la qualité | [Couche analytique](#couche-analytique) |
| **IA** | Laisser l'assistant lire les indicateurs, la répartition, l'évolution, les mouvements, la qualité et les bulletins, en lecture seule | [Couche IA](#couche-ia) |

### Couche application

| Fonction | Routes | Permission | Audit |
|---|---|---|---|
| Saisie d'un bulletin | `POST /paie`, `PUT /paie/{id}` | `PAIE_WRITE` **et** `EMPLOYEE_UPDATE` (le choix d'équipe met aussi à jour la fiche) | `PAIE_CREATION`, `PAIE_MODIFICATION` |
| Lecture, recherche, options | `GET /paie/{id}`, `POST /paie/search`, `/paie/options/chantiers`, `/paie/options/equipes`, `/paie/periodes`, `/paie/periodes/search`, `/paie/chantiers`, `/paie/chantiers/search`, `/paie/materiel` | `PAIE_READ` | — |
| Suppression | `DELETE /paie/{id}` ; groupée `POST /paie/suppression` | `PAIE_DELETE` ; `PAIE_PURGE` | `PAIE_SUPPRESSION`, `PAIE_SUPPRESSION_GROUPE` |
| Restauration | `POST /paie/restauration/{idEntreeAudit}` | `PAIE_RESTORE` | `PAIE_RESTAURATION_GROUPE` |
| Assistant d'import | `POST /paie/import/analyse`, `/paie/import/corrections`, `/paie/import` ; `GET /paie/import/modele` | `PAIE_IMPORT` (+ `PAIE_READ` pour l'analyse, + les droits d'Employés pour créer ou mettre à jour des fiches) | `PAIE_IMPORT`, `PAIE_IMPORT_CORRECTION` |
| Export Excel | `POST /paie/export` | `PAIE_EXPORT` | `PAIE_EXPORT_EXCEL` |
| Rapport PDF | `POST /paie/report/pdf` | `PAIE_EXPORT` | `PAIE_RAPPORT_PDF` |
| Parcours d'un employé | `GET /paie/employes/{id}/parcours` | `PAIE_READ` | — |

- **Un bulletin par employé et par mois** (`uk_paie_employee_periode`) ; il garde l'affectation de **son** mois (chantier,
  équipe, fonction) : une mutation ultérieure ne réécrit pas l'historique.
- **Import.** L'assistant analyse le fichier, signale les problèmes (chantiers clôturés avec « Rouvrir le chantier »,
  références Fonction/Chantier/Équipe inconnues, fiches à corriger, départs à confirmer), applique les corrections des fiches puis importe.
  **Le mois se choisit librement** (le frontend propose le mois civil précédent : la RH importe en novembre la paie d'octobre).
  Une période égale ou postérieure au mois civil en cours, un rattrapage d'un mois plus ancien que l'attendu, des mois sautés
  depuis la dernière paie, ou un fichier dont au moins 90 % des bulletins sont identiques à ceux d'un des trois derniers autres
  mois (même fichier importé deux fois), demande une **confirmation explicite** (`controlesPeriode` dans l'analyse, champ
  `periode_confirmee` à l'import, vérifié aussi par le serveur). Un mois qui a déjà des bulletins, ou plus ancien que la dernière
  paie importée, est **bloqué** par un seul message (`blocagesPeriode`).
  Le contrôle est un **parcours d'étapes dynamiques**, une par type de problème réellement trouvé, dans l'ordre des dépendances :
  À savoir (ce que l'import fera seul : fonctions créées, chantiers rouverts, nom, fonction, chantier et équipe de la fiche alignés sur le fichier), Mois impossible, Mois à confirmer, Erreurs du
  fichier, Chantiers clôturés, Nouvelles embauches (CIN sans fiche), Mises à jour de fiches, Points à confirmer. La suivante s'ouvre
  quand la précédente est réglée. Les embauches et les mises à jour de fiches se règlent **un cas à la fois** : une fois le cas réglé,
  l'écran passe au suivant (« Passer » et « Précédent » pour garder un cas pour plus tard, liste complète à la demande, barre de
  progression). Aucune révision ne demande de choisir un type de salaire (il se déduit du montant) ; le nom, la fonction, le chantier et l'équipe
  du fichier s'appliquent sans confirmation. Pour les embauches, la
  date d'embauche se recopie sur les autres cas, puis les fiches complètes se créent d'un seul envoi. Les
  erreurs nombreuses du fichier se regroupent par type, avec un exemple et le détail à la demande.
  C'est lui qui aligne l'état des fiches Employé sur la dernière paie (voir [Employé](../employee/index.md)).
- **Frontend** (`frontend/src/app/portail/paie/`) : Tabulaire, Cartes et Analytique de la paie, assistant d'import et
  d'export, formulaire de bulletin, parcours d'un employé.

### Couche analytique

Les vues Cartes et Analytique de **tous** les domaines (Chantier, Équipe, Fonction, Employé) lisent leurs chiffres ici.

| Service | Route | Ce qu'il rend |
|---|---|---|
| Analytique du mois | `POST /paie/analytique` | `PaieAnalytiqueDto` : `kpis` (masse, effectif, coût moyen, nombre de chantiers, STC, montant STC), `moisPrecedent`, `parChantier`, `parEquipe`, `parFonction` (toutes les catégories, sans plafond), `tranches` de salaire total, `evolution` (tout l'historique du périmètre), `qualite` (`sansEquipe`, `sansObservation`) |
| Tendances d'effectifs | `POST /paie/effectifs` | Par mois : effectif, effectif précédent, écart net, entrées, plus payés, sorties et mutations (`EffectifMoisDto`, ADR 0010) |
| Mois disponibles | `GET /paie/periodes`, `POST /paie/periodes/search` | Mois avec bulletins, nombre de bulletins et de chantiers, masse, STC |

**Définitions** (identiques dans l'interface, le rapport PDF et l'assistant ; ne jamais les recalculer ailleurs)

| Indicateur | Définition |
|---|---|
| Bulletins de paie | Nombre de bulletins du mois (un par employé) |
| Masse salariale | Somme des salaires totaux du mois, en DH |
| Coût moyen | Masse ÷ effectif ; indisponible sans bulletin |
| STC (personnes / DH) | Bulletins en solde de tout compte ou Abandon ce mois-là (`est_sortie`, règle du rapport) et leur montant |
| Entrées | Payés ce mois-ci et absents de la paie du mois précédent |
| Plus payés | Payés le mois précédent et absents ce mois-ci |
| Variation nette | Effectif − effectif du mois précédent ; entrées − plus payés = variation |
| Sorties | Départs enregistrés sur la fiche Employé dans le mois, pris dans le périmètre (payé ce mois-ci ou le mois d'avant) ; **différent** des « plus payés » |
| Mutations | Changements de chantier d'un mois à l'autre |

- **Mois de référence.** Les vues et l'assistant prennent par défaut le **dernier mois de paie importé**.
- **Comparaison.** Elle porte sur le mois calendaire précédent ; sans bulletin ce mois-là elle est « indisponible », jamais zéro.
- **Comparaison de deux mois (`paie_comparer`).** La façade analytique de la Paie renvoie les montants et effectifs des deux périodes, leurs écarts, les coûts moyens, les hausses et baisses parmi les groupes rendus et sur tout le périmètre. « Lequel a le plus augmenté parmi les trois premiers » utilise l'extrême des groupes rendus ; un groupe nouveau ou disparu n'a pas de variation. Une fonction dominante est celle qui a le plus d'employés payés ; à égalité, l'abréviation alphabétique vient en premier.
- **Orphelins.** Les bulletins sans équipe sont comptés (`qualite.sansEquipe`) et filtrables par `equipeIds = 0`.

### Couche IA

L'assistant RH lit la paie par **neuf outils MCP de lecture**, tous soumis à `PAIE_READ` (et `IA_UTILISER`) ;
il n'écrit, n'importe, ne supprime et ne restaure rien, et n'exécute aucun SQL.

| Outil | Ce qu'il fait | Permission | Audit |
|---|---|---|---|
| `paie_indicateurs` | Chiffres clés d'un mois (masse, effectif payé, coût moyen, chantiers, STC), le mois précédent et tous les chantiers du périmètre | `PAIE_READ` | `MCP_PAIE_INDICATEURS` |
| `paie_periodes` | Tous les mois de paie importés avec bulletins, chantiers, masse, STC ; sert à connaître le dernier mois | `PAIE_READ` | `MCP_PAIE_PERIODES` |
| `paie_repartition` | Masse, effectif et STC par tous les groupes `CHANTIER`, `EQUIPE` ou `FONCTION`, du plus gros au plus petit | `PAIE_READ` | `MCP_PAIE_REPARTITION` |
| `paie_evolution` | Série historique complète : masse, effectif, STC, montant STC | `PAIE_READ` | `MCP_PAIE_EVOLUTION` |
| `paie_comparer` | Compare deux mois par chantier, équipe ou fonction ; masses, effectifs, variations, coûts moyens, hausses et baisses rendues par la façade analytique de la Paie pour tous les groupes | `PAIE_READ` | `MCP_PAIE_COMPARER` |
| `paie_mouvements` | Tous les mois : effectif, variation, entrées, plus payés, sorties, mutations, avec le champ `definitions` à citer | `PAIE_READ` | `MCP_PAIE_MOUVEMENTS` |
| `paie_qualite` | Bulletins sans équipe, sans observation, tranches de salaire total | `PAIE_READ` | `MCP_PAIE_QUALITE` |
| `paie_bulletins_rechercher` | Bulletins d'un mois par nom, CIN ou périmètre (pages de 20 avec total et pages suivantes accessibles) : jours, primes, salaire total, observation | `PAIE_READ` | `MCP_PAIE_BULLETINS_RECHERCHER` |
| `paie_afficher_vue` | Affiche dans la conversation la vraie page de la paie (sélecteur de vue Tabulaire, Cartes, Analytique, barre de filtres et vue), réglée sur un mois, un périmètre et une vue de départ (`vue`) : l'utilisateur filtre et change de vue ensuite lui-même, sans rappeler l'agent. Lecture seule pour l'agent (aucune suppression en groupe) ; les boutons **Importer** (assistant en fenêtre, règle « un import ajoute, il ne modifie jamais ») et **Exporter** de l'en-tête sont ceux de la page, avec les mêmes droits (`PAIE_IMPORT` + `PAIE_READ`, `PAIE_EXPORT`) et le même audit, et ce sont des clics de l'utilisateur : un import réussi recharge toutes les vues de la paie de la conversation. **Agrandir** ouvre la vraie page (`/paie`, `/paie/cartes` ou `/paie/analytique` selon la vue affichée) avec les mêmes filtres en paramètres d'URL ; la page montre alors « Retour à la conversation », et le retour du navigateur ramène aussi à la conversation, dont le fil est repris. **Nouveau bulletin** et **Modifier** (sur une ligne du tableau) ouvrent le formulaire de la page en fenêtre de dialogue, sans quitter la conversation (même composant, mêmes droits `PAIE_WRITE` + `EMPLOYEE_UPDATE`, même audit) : focus piégé et rendu au bouton, Échap, confirmation avant de fermer une saisie non enregistrée, brouillon d'un nouveau bulletin gardé dans le navigateur (onglet seulement) ; un enregistrement recharge toutes les vues. Voir et supprimer un bulletin quittent la conversation et n'y sont pas. La surface A2UI (`VuePage`) ne porte que les filtres et la vue de départ ; les données et les droits sont ceux de la page | `PAIE_READ` | `MCP_PAIE_AFFICHER_VUE` |
| `paie_export_preparer` | Prépare le classeur Excel de paie et rend une référence de téléchargement (JWT RS256, 5 minutes, liée à l'utilisateur, aux mois et aux chantiers) ; le fichier est généré au téléchargement par `GET /paie/export/agent/{reference}`, qui exige la connexion de cet utilisateur et `PAIE_EXPORT` (404 sinon) | `PAIE_EXPORT` **et** `PAIE_READ` | aucune (préparation en lecture) |
| `rapport_preparer` | Prépare le rapport PDF : vérifie chantiers, effectif et masse puis propose d'ouvrir l'assistant d'export réglé ; **ne génère aucun fichier** | `PAIE_EXPORT` **et** `PAIE_READ` | `MCP_RAPPORT_PREPARER` |

- **Filtres communs.** Mois (`aaaa-MM`, défaut : dernier mois importé), `chantierIds`, `equipeIds` (`0` = sans équipe),
  `fonctionIds` ; 50 identifiants au plus par liste. L'agent résout d'abord un nom en identifiant avec
  `chantier_rechercher`, `equipe_rechercher` ou `fonction_rechercher`.
- **Choix de l'outil.** Un chiffre global : `paie_indicateurs` ; « quel chantier coûte le plus » :
  `paie_repartition` ; une tendance : `paie_evolution` ; arrivées et départs : `paie_mouvements` (citer ses
  `definitions` et donner `variation` à côté des entrées) ; la paie d'une personne : `paie_bulletins_rechercher`.
- **Interface composée.** Pour un tableau ou une liste, l'agent peut composer une surface A2UI à partir de ces
  résultats (voir [ia.md](../../ia/vue-d-ensemble.md)).
- **Exactitude.** Les indicateurs et comparaisons sont calculés par l'API publique de Paie ; MCP transmet les valeurs et
  le modèle les reprend sans calcul (ni somme, ni écart, ni pourcentage). L'agent relit l'ERP si une valeur peut avoir
  changé et demande une précision si l'ambiguïté affecte le résultat.
- **Périodes.** La façade Paie choisit le mois civil précédent si la comparaison n'en précise pas un, borne l'évolution au
  mois demandé et sélectionne le mois demandé dans les mouvements. L'adaptateur MCP ne filtre pas les séries ni les périodes.
- **Sur l'écran.** Sur `/paie`, l'assistant propose « Masse salariale », « Arrivées et départs » et « Chantier le plus
  coûteux ».
- **Limites actuelles.** Les montants et salaires sont visibles de tout détenteur de `PAIE_READ`, sans périmètre par fiche
  de poste (jalon J2). Le rapport PDF et l'export Excel restent des actions de l'utilisateur.


---

## Modèle de données

Table `paie` :

| Colonne | Type | Contrainte | Description |
|---|---|---|---|
| `id` | `BIGINT` | PK, auto-incrément | Identifiant interne |
| `version` | `BIGINT` | `NOT NULL`, verrou optimiste | Version attendue pour une modification; une version périmée est refusée en `409` |
| `employee_id` | `BIGINT` | `NOT NULL`, FK → `employe.id` | Employé concerné |
| `periode` | `INT` | `NOT NULL` | Année-mois, stocké `aaaaMM` (ex. 202609) (type de colonne dédié) |
| `fonction_id` | `BIGINT` | `NOT NULL`, FK → `fonction.id` | **Snapshot** — fonction occupée ce mois-là |
| `chantier_id` | `BIGINT` | `NOT NULL`, FK → `chantier.id` | **Snapshot** — chantier d'affectation ce mois-là |
| `equipe_id` | `BIGINT` | nullable, FK → `equipe.id` | **Snapshot** — équipe ce mois-là (voir `docs/equipe/README.md`) ; `NULL` = employé sans équipe |
| `nombre_jours_travailles` | `NUMERIC(5,0)` | `NOT NULL` | Jours travaillés entiers après arrondi `HALF_DOWN` |
| `jours_recuperation_ouvrable` | `NUMERIC(5,0)` | nullable | Jours de récupération ouvrables entiers |
| `jours_recuperation_dimanche` | `NUMERIC(5,0)` | nullable | Jours de récupération du dimanche entiers |
| `salaire_mensuel` | `DECIMAL(10,0)` | `NOT NULL` | Salaire de base |
| `prime_roulage_ordinaire` | `DECIMAL(10,0)` | nullable | Prime de roulage (ordinaire) |
| `prime_roulage_dimanche` | `DECIMAL(10,0)` | nullable | Prime de roulage (dimanche) |
| `salaire_total` | `DECIMAL(10,0)` | `NOT NULL` | **Saisi (ou importé) tel quel, jamais recalculé** par le serveur — voir « Règles métier » |
| `observation` | `VARCHAR(255)` | nullable | Note libre |

**Contrainte unique** : `uk_paie_employee_periode` (`employee_id`, `periode`) — un employé a au plus
un bulletin par mois.

Index : `idx_paie_employee`, `idx_paie_periode`, `idx_paie_chantier`, `idx_paie_equipe`.

### Pourquoi chaque bulletin garde l'affectation de son mois ?

La fiche Employé porte l'affectation courante, dont l'équipe; chaque bulletin conserve séparément
l'affectation de son mois. Le champ Équipe du formulaire Paie est la valeur utilisée pour le bulletin
et met également à jour l'équipe courante sur la fiche Employé, dans la même transaction. Ainsi, les
deux données restent cohérentes après une création ou une correction manuelle, tandis que les autres
bulletins mensuels gardent leur affectation enregistrée.

`Paie.equipe` référence toutefois le référentiel partagé `Equipe` par son identifiant; le code et le
libellé affichés dans un bulletin suivent les modifications faites à cette équipe. Cette règle est
distincte d'un changement d'affectation de l'employé et correspond au comportement confirmé pour les
bulletins historiques.

**Conséquence concrète** : les affectations mensuelles du bulletin ne sont pas remplacées
automatiquement lorsqu'un autre bulletin met à jour la fiche Employé. À la création ou à la correction
manuelle d'un bulletin, l'équipe choisie est enregistrée sur le bulletin et recopiée sur la fiche
Employé dans la même transaction. L'import mensuel aligne d'abord la fiche sur les données du mois;
le bulletin reprend alors l'équipe présente sur cette fiche. Les changements ultérieurs de la fiche
n'altèrent pas les affectations déjà conservées dans les bulletins.

---

## Règles métier

- `(employee_id, periode)` est unique — appliqué en base (contrainte) et en service
  (`existsByEmployee_IdAndPeriode` avant `create`, 409 sinon, y compris lorsqu'une création concurrente
  gagne la course et déclenche la contrainte PostgreSQL).
- `employeeId` et `periode` sont **immuables après création** : `PaieUpdateRequestDto` ne les
  expose pas. Un bulletin est un document historique — le corriger reviendrait à en créer un autre
  pour un employé/mois différent, jamais à réassigner un bulletin existant.
- **Une reprise après une absence est signalée, jamais bloquée** (KAN-373, `reprise.py`) : un employé en poste sans bulletin
  sur un ou plusieurs mois de paie, sans sortie enregistrée, était absent. À sa paie suivante, l'import liste ces personnes à
  l'étape « À savoir » (`reprises[]` : employé, ligne, `moisSansPaie[]`) et la création d'un bulletin rend `moisSansPaie`, que
  l'écran affiche en avertissement. Un mois où l'entreprise n'a aucune paie ne compte pas. Rien n'est écrit sur la fiche.
- **Un bulletin n'est jamais antérieur à l'embauche** (KAN-354, `embauche_attendue`) : le mois doit tomber dans une période
  d'emploi, celle en cours ou une période close par une sortie. Sinon la saisie est refusée (`400`), et l'analyse de
  l'import signale la ligne (`dateEmbauche`), ce qui bloque l'import jusqu'à la correction de la date d'embauche ou du
  fichier. Une période close dont la date d'embauche est inconnue n'est pas contrôlée. À l'import, une fiche créée sur
  place a une date d'embauche au plus tard dans le mois importé. Modifier un bulletin existant ou restaurer un groupe
  supprimé n'est pas concerné. Vérifié sur la copie de production du 18/12/2026 : 3 967 bulletins, aucun refusé.
- Plus de 31 jours travaillés et un total sans rapport avec le salaire sont acceptés (décision du 2026-12-18).
- `fonction`/`chantier` restent modifiables après création (correction d'une erreur de saisie),
  `equipe` aussi (`equipeId`, facultatif : `null` = sans équipe ; un id inconnu est rejeté). Le sélecteur propose
  « Orphelins (sans équipe) » et traduit ce choix en `null`, sans envoyer l'identifiant de filtre `0`.
- `salaireTotal` est **saisi (formulaire/API) ou repris du fichier (import Excel, colonne « Total »)
  tel quel**, jamais recalculé par le serveur : pour la main-d'œuvre journalière, `salaireMensuel`
  porte le tarif journalier et le total vaut tarif × jours (ex. 120 × 31 = 3 720), ce qu'une somme
  `salaireMensuel + primes` fausserait. Le formulaire propose un aperçu de saisie, mais le champ
  reste modifiable. La paie est prise telle que saisie (formulaire) ou importée (Excel).
- Les champs numériques ne peuvent pas être négatifs (`salaireMensuel`, `salaireTotal`, primes, jours). Les valeurs
  métier sont arrondies automatiquement à l'entier selon `HALF_DOWN` (0,5 inclus vers zéro ; au-delà vers l'entier
  supérieur pour les valeurs positives), à la saisie, à l'import et dans les calculs, puis contrôlées. Les jours
  travaillés et de récupération sont stockés en `NUMERIC(5,0)` (de 0 à 1 000) ; les montants en dirhams sont des entiers. `observation`
  fait 255 caractères au plus.
- La suppression (`DELETE /paie/{id}`) n'a pas de contrainte de blocage : aucune autre entité ne référence un
  bulletin. Supprimer un bulletin permet de le **réimporter** (voir « Import Excel »). La suppression **en groupe**
  (`POST /paie/suppression`) suit la même règle, avec les garde-fous décrits dans « Suppression en groupe ».

---

## API

| Méthode | Route | Description | Codes |
|---|---|---|---|
| `POST` | `/paie` | Créer un bulletin | 201, 400, 409 |
| `PUT` | `/paie/{id}` | Modifier un bulletin (employé/période non modifiables) | 200, 400, 404 |
| `GET` | `/paie/{id}` | Consulter un bulletin | 200, 404 |
| `POST` | `/paie/search` | Rechercher (paginé, triable) — body `PaieRecherche` (`cin`, `nomPrenom`, `periode`, `fonctionIds`, `chantierIds`, `equipeIds`) — `fonctionIds`/`chantierIds`/`equipeIds` : filtres multi-valeurs, `null`/vide = pas de filtre sur cette dimension ; `equipeIds=0` sélectionne les bulletins sans équipe (« Orphelins » dans le filtre) | 200 |
| `POST` | `/paie/options/chantiers?page=0&size=30` (corps `PaieOptionsChantierRequest`: `periode`, `recherche`) | Page triée par code des chantiers avec paie sur le mois ; option `id`, `code`, `nom`, `designation`, `actif`; recherche serveur sur code, nom et désignation | 200, 400 |
| `POST` | `/paie/options/equipes?page=0&size=30` (corps `PaieOptionsEquipeRequest`: `periode`, `chantierIds`, `recherche`) | Page triée par libellé des équipes présentes sur le mois et les chantiers choisis ; recherche serveur sur code et libellé | 200, 400 |
| `DELETE` | `/paie/{id}` | Supprimer | 204, 404 |
| `POST` | `/paie/suppression` (corps `PaieSuppressionGroupeRequestDto` : `criteres` avec `periode` obligatoire, `nombreAttendu`) | Supprimer d'un coup un groupe de bulletins (carte de la vue Cartes) — voir « Suppression en groupe » | 200, 400, 409 |
| `POST` | `/paie/effectifs` (corps `PaieRecherche` : `nomPrenom`, `cin`, `chantierIds`, `fonctionIds`, `equipeIds`, 0 = sans équipe) | Indicateurs mensuels sur le périmètre — chantier, fonction et équipe **du bulletin du mois** : effectif payé, effectif du mois calendaire précédent, écart net (`variation`), entrées, plus payés, sorties enregistrées et mutations de chantier. `effectifMoisPrecedent`, `variation` et `plusPayes` sont `null` si le mois calendaire précédent n'a pas de paie dans le périmètre. Les filtres sont appliqués en base avant le calcul | 200, 400 |
| `GET` | `/paie/employes/{id}/parcours` | Parcours d'un employé (voir « Parcours d'un employé ») | 200, 404 |
| `POST` | `/paie/import/analyse?periode=aaaa-MM` | Analyser un fichier sans rien enregistrer (assistant, étape Contrôle) | 200, 400 |
| `POST` | `/paie/import/corrections?periode=aaaa-MM` | Corriger les fiches à partir du fichier, renvoie la nouvelle analyse | 200, 400 |
| `POST` | `/paie/import?periode=aaaa-MM` | Importer un fichier prêt, avec les départs confirmés | 200, 400 |
| `GET` | `/paie/import/modele` | Télécharger le modèle Excel vierge attendu par l'import | 200 |
| `GET` | `/paie/periodes` | Mois qui contiennent de la paie, avec leur contenu résumé (sélecteur de mois de l'export) | 200 |
| `GET` | `/paie/chantiers?periode=2026-08` | Chantiers du mois avec leurs équipes, effectifs et masses (étape « équipes » de l'export) | 200 |
| `POST` | `/paie/analytique` (corps `PaieRecherche`, `periode` obligatoire) | Indicateurs d'un mois sur le périmètre filtré : synthèse, évolution, répartitions par chantier, équipe et fonction (STC compris), tranches (vues Analytique et Cartes de tous les modules) | 200, 400 |
| `POST` | `/paie/periodes/search` (corps `PaieRecherche`, `periode` ignorée) | Les mois qui contiennent de la paie sur le périmètre filtré, avec masse et STC (Cartes) | 200 |
| `POST` | `/paie/chantiers/search` (corps `PaieRecherche`, `periode` obligatoire) | Chantiers et équipes du mois, avec masse, effectif et STC du mois ainsi que leurs valeurs du mois civil précédent (assistant d'export) | 200, 400 |
| `GET` | `/paie/materiel` | Tableaux du parc matériel prévus et leurs lignes (étape « matériel » de l'export) | 200 |
| `GET` | `/paie/materiel/valeurs?periode=` | Derniers nombres saisis par ligne du parc, au plus tard pour le mois (mémoire `paie_materiel`, KAN-229) | 200 |
| `POST` | `/paie/export` (corps `PaieExportRequestDto`) | Exporter en Excel (GLB + par chantier + par équipe selon la configuration) | 200 |
| `POST` | `/paie/report/pdf` (corps `PaieReportPdfRequestDto`) | Rapport PDF de synthèse — mois, nom, CIN, fonction simple et marchés sélectionnés; `sansVueEnsemble` retire le chapitre global, voir [Rapport](../rapport/index.md) | 200, 400, 404 |

Les types, contraintes et descriptions des requêtes et réponses sont centralisés dans
[les contrats du domaine](contrats.md).

`PaieResponseDto` : `id`, `version`, `employee` (`id`, `nomPrenom`, `cin`), `periode` (`"aaaa-MM"`),
`fonction` (`id`, `abreviation`), `chantier` (`id`, `code`, `designation`), `equipe` (`id`, `code`, `libelle`, ou `null`),
`nombreJoursTravailles`, `joursRecuperationOuvrable`, `joursRecuperationDimanche`,
`salaireMensuel`, `primeRoulageOrdinaire`, `primeRoulageDimanche`, `salaireTotal`, `observation`.

Authentification JWT + permissions requises sur chaque endpoint (`PAIE_READ`/`PAIE_WRITE`/
`PAIE_DELETE`/`PAIE_PURGE`/`PAIE_IMPORT`/`PAIE_EXPORT`) — voir `docs/rbac/paie.md` pour le détail endpoint ↔
permission et `conventions/security.md` pour la conception du RBAC.

---

## Import Excel (assistant)

Les étapes ci-dessous décrivent l'assistant d'import. La décision métier automatise le nom, la fonction, le chantier et l'équipe renseignée
de la fiche lors de l'import ; un salaire différent passe toujours par le wizard, un salaire nul
demande une confirmation distincte et ne remplace jamais le salaire de la fiche, et aucun départ ou STC n'est déduit automatiquement.

L'import se fait dans un **assistant** qui ne laisse passer qu'un fichier **en accord avec les fiches des employés** :
la fiche porte l'état du dernier mois de paie, et un import la tient à jour (voir
[ADR 0010](../../decisions/0010-employe-etat-du-dernier-mois-de-paie.md)). Le serveur ne garde rien entre les étapes : chacune
reçoit le fichier et refait l'analyse (`import_service.py`, lecture du classeur).

| Étape | Route | Ce qui se passe |
|---|---|---|
| 1. Fichier | — | Le mois est **imposé** : celui qui suit exactement le dernier mois importé (au tout premier import, l'utilisateur le choisit). |
| 2. Contrôle | `POST /paie/import/analyse` | Analyse **sans rien enregistrer**. Quatre sortes de problèmes, chacune avec sa solution (ci-dessous). On corrige, on réimporte le fichier corrigé, et on recommence jusqu'à **zéro problème**. |
| — | `POST /paie/import/corrections` | Depuis le contrôle : met à jour des fiches avec les valeurs du fichier, ou crée les employés des CIN inconnus. Renvoie la nouvelle analyse. (Rouvrir un chantier clôturé passe par `PUT /chantiers/{id}`, puis le fichier est réanalysé.) |
| 3. Départs | — | Les employés qui quittent Staport, **tous cochés** : ceux marqués « STC » ou « Abandon » dans le fichier (« sortie » reste accepté comme Abandon ; motif prérempli) et les actifs **absents** du fichier (motif à saisir). Décoché = l'employé reste en poste. |
| 4. Retours | — | Les employés sortis présents dans le fichier pour un mois postérieur à leur sortie (KAN-329) : chacun est **réembauché** à l'import avec l'affectation et le salaire de sa ligne. La nouvelle date d'embauche est demandée, proposée au 1er du mois importé (après la sortie, au plus tard dans le mois importé, jamais future). Décoché = ligne refusée : l'import attend qu'elle soit retirée du fichier. Un employé sorti après le mois importé n'est pas un retour : son bulletin s'enregistre seul. |
| 5. Import | `POST /paie/import` | Refait l'analyse : refus (`400`) si le fichier n'est pas prêt, si un départ envoyé n'a pas été proposé ou si un retour n'a pas de date valide. Sinon, en une transaction : les bulletins, les retours (ACTIF, nouvelle date d'embauche), les départs confirmés (INACTIF + départ du mois dans `employe_sortie`, avec la date d'embauche, le chantier et l'équipe de la période, et **désactivation des comptes de connexion** de l'employé, comme une sortie à la main). Si un employé du fichier a déjà un bulletin ce mois-là, l'analyse bloque le mois (`MOIS_DEJA_IMPORTE`) : un import n'écrase jamais un bulletin. |

### La fiche suit le dernier bulletin

Toute écriture sur un bulletin (création, modification, suppression, suppression ou restauration d'un groupe) réaligne la
fiche de l'employé sur son **dernier bulletin** (`fiche_employe.aligner_fiche`) : fonction, chantier et équipe sont repris de
ce bulletin. Une observation « STC » ou « sortie » enregistre le départ du mois (`employe_sortie`, motif « STC » ou
« Sortie ») ; si ce départ est au dernier mois, la fiche passe à « sortie » (sans chantier ni équipe). Supprimer ou corriger
le bulletin retire le départ qu'il avait créé (un départ saisi à la main avec un autre motif n'est jamais touché) et
recalcule la fiche. Un employé sorti n'est jamais remis en poste ici avec son ancienne date d'embauche (KAN-329) : créer un
bulletin d'un mois postérieur à sa sortie est refusé (`428`) et l'écran propose « Réembaucher » sur place, puis enregistre le
bulletin ; le bulletin du mois de la sortie reste accepté (dernier salaire). Seul un employé dont plus aucun départ ne reste
(bulletin STC corrigé ou supprimé) redevient « en poste ». Pour un employé réembauché, les bulletins et départs d'avant sa
date d'embauche (période close) ne changent plus la fiche. Le salaire de la fiche n'est pas modifié par les bulletins.

### Les problèmes du contrôle

| Sorte | Exemples | Se règle |
|---|---|---|
| **Erreur du fichier** | Champ obligatoire manquant ; valeur négative ; **mois antérieur à la date d'embauche** (corriger la date sur la fiche, ou retirer la ligne) ; jours dépassant la capacité entière après arrondi ; observation de plus de 255 caractères ; nom de plus de 150 ; CIN en double ; chantier introuvable ; équipe introuvable ; fonction introuvable pour qui n'a pas `FUNCTION_WRITE` | Dans le fichier, puis réimport. Les groupes d'erreurs disent le problème exact (« Chantier introuvable », « Chantier clôturé », « Fonction introuvable ») |
| **Salaire à 0** | La personne est payée hors paie ce mois-ci | Avertissement `SALAIRE_ZERO`, à confirmer (« Ignorer et conserver 0 ») : le bulletin porte 0, la fiche garde son salaire |
| **Chantier clôturé** | Une ou plusieurs lignes citent un chantier clôturé (le message liste les lignes). **Avec `CHANTIER_WRITE`, ce n'est plus un problème** : l'analyse l'annonce (`chantiersARouvrir`) et l'import le rouvre dans sa transaction | Sans `CHANTIER_WRITE` : « Rouvrir le chantier » ici (droits `CHANTIER_READ` et `CHANTIER_WRITE`), le fichier est réanalysé tel quel — ou corriger le chantier dans le fichier |
| **CIN inconnu** | Le CIN n'a pas de fiche. S'il est à un caractère près d'un CIN connu, la fiche ressemblante est montrée (doublon probable) et la création attend une confirmation | Ici : créer l'employé avec les valeurs du fichier et ce qu'il n'a pas (date de naissance, date d'embauche, type de salaire) — ou corriger le CIN dans le fichier |
| **Écart avec la fiche** | Nom (comparé sans casse et avec un seul espace entre les mots), fonction, chantier, équipe ou salaire différents | Ici : « Mettre à jour la fiche » (une à une ou toutes), la ligne disparaît — ou corriger le fichier |

Le **type de salaire** (mensuel ou journalier) n'est ni dans le fichier ni choisi : il se déduit du salaire (≤ 500 DH journalier, sinon mensuel). Seule la fiche Employé permet de le modifier à la main ; un type saisi à tort contredisait le montant (5 500 DH « journalier » donnait un S/H de 550 DH au lieu de 21).
Un **chantier** ou une **équipe** absents du référentiel sont signalés et bloquent l'import (les chantiers viennent de
l'ERP, les équipes ont leur propre domaine). Une **fonction** inconnue est **créée par l'import** pour qui a `FUNCTION_WRITE`
(`fonctionsACreer` dans l'analyse, qui n'écrit rien ; abréviation telle que dans le fichier, 100 caractères au plus, sans libellé) ; de même, un
chantier clôturé est **rouvert par l'import** pour qui a `CHANTIER_WRITE` (`chantiersARouvrir`). Les deux opérations ont lieu
dans la transaction de l'import, sont tracées dans le journal d'audit (`fonctions_creees`, `chantiers_rouverts`) et comptées
dans le bilan. Sans le droit, le comportement est le blocage décrit ci-dessus.
Les corrections demandent `PAIE_IMPORT` et `PAIE_READ`, puis les droits d'Employés ci-dessous ; sans eux, l'assistant
invite à corriger le fichier.

**Écriture d'une fiche par un assistant (KAN-335, décision du 2026-12-07).** La création d'un CIN inconnu reste sur place,
avec les règles d'Employés : naissance passée, date d'embauche non future, 15 ans au moins (confirmation de 15 à 17 ans),
salaire supérieur à 0 ; elle demande `EMPLOYEE_CREATE` et l'écriture de l'Identité, de l'Emploi, des Données personnelles
et de la Rémunération. Mettre à jour une fiche demande `EMPLOYEE_UPDATE` et l'écriture des seuls groupes dont une valeur change.
Confirmer un départ demande `EMPLOYEE_SORTIE` ; sans lui, la paie s'importe sans les départs. Un retour demande
`EMPLOYEE_REEMBAUCHE` et l'écriture de l'Emploi (et de la Rémunération si le salaire change) ; sans eux, le fichier qui
contient un retour est refusé.
Hors import, toute écriture de bulletin qui crée ou efface un départ (saisie ou correction d'un « STC », suppression,
suppression ou restauration d'un mois) demande aussi `EMPLOYEE_SORTIE` ; sinon rien n'est écrit.

Le bulletin reprend les valeurs du fichier après alignement avec la fiche Employé; son équipe est l'équipe enregistrée
sur la fiche au moment de l'import. `salaireTotal` est repris de la colonne J **tel quel**, jamais recalculé. L'import ne
modifie jamais un bulletin existant : pour réimporter un mois, supprimer
d'abord ses bulletins (le dernier mois redevient alors celui d'avant, et c'est lui qui est attendu).

### Modèle téléchargeable

`GET /paie/import/modele` (entrée « Télécharger le modèle Excel » du menu du bouton fractionné « Importer ») renvoie un
fichier `.xlsx` vierge avec les trois lignes d'en-tête et les 13 colonnes dans l'ordre attendu
(modèle de classeur généré par le service).

### Format attendu

Fichier `.xlsx`, **trois lignes d'en-tête** (ignorées quel que soit leur contenu), colonnes dans cet ordre exact :

Les lignes sont repérées par leur numéro réel dans Excel, même si certaines lignes vides ne sont pas
stockées dans le fichier. Une cellule numérique non vide mais illisible est refusée avec son adresse,
y compris dans une colonne facultative. Les cellules numériques suivent les mêmes bornes de stockage
que la saisie API; une récupération ou une prime facultative ne peut pas dépasser sa précision.

| Colonne | Contenu | Statut dans l'import |
|---|---|---|
| A | Nom & prénom (comparé à la fiche) | Facultatif pour un employé connu ; requis pour créer un CIN inconnu |
| B | Fonction (abréviation) | Requis |
| C | CIN (clé de l'employé) | Requis |
| D | Nombre de jours travaillés | Requis |
| E | Jours récupération ouvrable | Facultatif |
| F | Jours récupération dimanche | Facultatif |
| G | Salaire (montant mensuel, ou tarif d'une journée) — jamais 0 | Requis |
| H | Prime roulage ordinaire | Facultatif |
| I | Prime roulage dimanche | Facultatif |
| J | Total — repris **tel quel** dans `salaireTotal` (jamais recalculé) | Requis |
| K | Observation (« STC » ou « sortie » : départ proposé) | Facultatif |
| L | Chantier (code, doit exister et être actif) | Requis |
| M | Équipe (code d'une équipe **existante**, jamais créée par l'import) | Facultatif |

Le formulaire Paie propose les données du bulletin et les mêmes règles de saisie : employé, période, fonction,
chantier, jours travaillés, salaire et total sont requis ; récupération, primes, observation et équipe sont
facultatifs et leur libellé l'indique. Le formulaire sélectionne les références Employé/Fonction/Chantier/Équipe,
tandis que le fichier utilise les valeurs métier permettant de les retrouver (CIN et codes/libellés). Lorsqu'un
bulletin manuel change l'équipe, cette même valeur est enregistrée sur la fiche Employé dans la transaction.

Le **mois s'applique à tout le fichier** — c'est un paramètre de la requête (`?periode=aaaa-MM`), pas une colonne.

### Réponses

- `PaieImportAnalyseDto` (analyse et corrections) : `periode`, `totalLignes`, `erreurs[]` (`numeroLigne`, `cin`,
  `nomPrenom`, `raison`), `cinInconnus[]` (ligne, CIN, nom, fonction, chantier, équipe, salaire), `ecarts[]` (`employeId`,
  ligne, CIN, nom de la fiche, `champs[]` = `champ`/`base`/`fichier`, `departs[]` (`employeId`,
  CIN, nom, `motif` « STC »/« Sortie » ou `null`), `retours[]` (employé, CIN, nom, `periodeSortie`, `dateEmbaucheProposee`), `pret`.
  À l'import, le champ `departs` porte `{ departs: [...], retours: [{ employeId, dateEmbauche }] }`.
- `PaieImportCorrectionsDto` (partie JSON `corrections`) : `aligner[]` (`employeId`),
  `creer[]` (`numeroLigne`, `dateNaissance`, `dateEmbauche`).
- `PaieImportDepartsDto` (partie JSON `departs`, facultative) : `departs[]` (`employeId`, `motif`).
- `PaieImportResultDto` : `periode`, `crees`, `departs`, `retours`.

Un mois refusé, un fichier illisible ou pas prêt, une correction impossible : `400` avec `ErrorResponseDto`, rien n'est
enregistré.

### Performance

Employés, chantiers actifs, équipes, fonctions et employés déjà payés ce mois-là sont chargés **une seule fois** par
analyse, avant la lecture des lignes (aucune requête par ligne), conformément à `conventions/performance.md`. Les
corrections rechargent ces référentiels une fois, après avoir écrit, pour rendre la nouvelle analyse.

---

## Parcours d'un employé

`GET /paie/employes/{id}/parcours` (`PAIE_READ`, `parcours/PaieParcoursService`) raconte le parcours d'un employé à partir de
ses bulletins — instantanés du mois — et de ses départs (`IEmployeeService.listerSorties`) : rien n'est recopié dans une table
d'historique ([ADR 0010](../../decisions/0010-employe-etat-du-dernier-mois-de-paie.md)).

| Partie | Contenu |
|---|---|
| `indicateurs` | Mois payés, total perçu (somme des `salaireTotal`), jours travaillés, premier et dernier mois de paie |
| `mois` | Un élément par bulletin, du plus récent au plus ancien : fonction, chantier et équipe du mois, jours, salaire, total, observation |
| `evenements` | Du plus récent au plus ancien : `ENTREE` (première paie), `CHANGEMENT_CHANTIER`, `CHANGEMENT_FONCTION`, `CHANGEMENT_EQUIPE`, `CHANGEMENT_SALAIRE` (différence entre deux bulletins qui se suivent, avec `avant` et `apres`), `DEPART` (avec son motif), `RETOUR` (une paie après un départ) |

Un employé inconnu : `404`. Un employé sans paie : indicateurs à zéro, listes vides. Le frontend l'affiche sur la fiche de
l'employé (`parcours/paie-parcours.component.*`) : quatre chiffres, la chronologie groupée par mois, le total perçu par mois
(courbe monotone : elle ne passe jamais par un montant non perçu) et le tableau des bulletins, chacun ouvrant sa fiche.

## Export Excel et Rapport PDF

La génération de documents à partir des bulletins de paie est documentée dans
**[le dossier Rapport](../rapport/index.md)** : export Excel multi-feuilles et rapport PDF de synthèse
pour la direction, tous deux proposés par l'assistant d'export guidé — modèle
analytique et catalogue de KPI du rapport PDF, structure des feuilles/sections, paramétrage
chantier/équipe, règle Include/Exclude, et points d'extension. Ne pas dupliquer cette documentation
ici — seules les règles ci-dessous, propres au champ `Paie.equipe` en tant que donnée métier
(indépendantes du format de sortie), restent dans ce document.

Trois routes de lecture alimentent l'assistant d'export (toutes `PAIE_READ`, chacune en **une seule requête
groupée**) :

- `GET /paie/periodes` : un résumé par mois qui contient de la paie, du plus récent au plus ancien
  (`periode` `aaaa-MM`, `nombreBulletins`, `nombreChantiers`, `masse`, `stc`). L'assistant l'utilise pour
  proposer uniquement ces mois et afficher aussitôt leur contenu. Le décompte STC applique
  `est_stc_ou_sortie` (`api/src/staport/domains/paie/observation.py`) en SQL.
- `GET /paie/chantiers?periode=aaaa-MM` : les chantiers du mois du plus gros (masse) au plus petit, chacun avec
  `id`, `code`, `libelle` (nom, à défaut désignation), `effectif`, `masse` et ses équipes (`id`, `code`, `libelle`,
  `effectif`, `masse`). Les bulletins sans équipe comptent dans l'effectif du chantier mais n'ont pas d'équipe listée.
  La sélection utilisateur et les contrats PDF/Excel utilisent le **libellé** de l'équipe. Le code
  reste disponible pour les imports et les traitements techniques.
- `GET /paie/materiel` : les tableaux du parc matériel prévus (`chantierCode`, `equipeCode`, `titre`, `libelles`),
  lus dans `ServiceMaterielPaie` pour que l'assistant sache quels nombres demander sans dupliquer la règle
  (voir `docs/report/README.md`, « Parc matériel »).

### Sélection métier par libellé d'équipe

`Paie.equipe` référence le domaine **Équipe** ([dossier du domaine](../equipe/index.md)). Les
choix affichés, les regroupements métier et les sélections envoyées dans les contrats PDF/Excel
utilisent son libellé. Le code identifie l'équipe pour les imports et les échanges techniques.

Un bulletin garde l'identifiant de l'équipe associée à son mois, même si la fiche Employé change
d'équipe ensuite. Le code et le libellé ne sont pas copiés dans le bulletin : renommer l'équipe
référencée change donc aussi son affichage sur les bulletins historiques.

À l'import Excel (colonne M), le code est résolu **insensiblement à la casse et aux espaces**
contre le référentiel ; un code inconnu est une erreur du fichier (`« Équipe introuvable : X »`) : le fichier ne
s'importe pas tant qu'elle n'est pas corrigée. Une cellule vide laisse le bulletin sans équipe.

Le détail des règles de mise en page (total du mois précédent, colonne STC, squelette matériel
C168, cas des feuilles sans ligne) et du rapport PDF est dans `docs/report/README.md`.

---

## Frontend

Routes sous `/paie` (lazy loading, `paie.routes.ts`) :

| Route | Composant | Description |
|---|---|---|
| `/paie` | `PaieListComponent` | **Vue tabulaire** : tableau standard (tri, colonnes, pagination) filtré par la barre commune ; le nom ouvre le bulletin, un menu « … » par ligne réunit Voir, Modifier et Supprimer selon les droits. « Importer » ouvre `PaieImportWizardComponent`, l'**assistant d'import** (fichier, contrôle, départs, import — voir « Import Excel »), et son menu le modèle Excel. Un seul bouton « Exporter » ouvre `PaieExportWizardComponent`, l'**assistant d'export en étapes** (mois, format, équipes, matériel, génération) décrit dans `docs/report/README.md`, « Assistant d'export » |
| `/paie/cartes` | `PaieCartesComponent` | Vue **Cartes** hiérarchique (mois → chantier → équipe → fonction → employés), voir « Vue Cartes » ci-dessous |
| `/paie/analytique` | `PaieAnalytiqueComponent` | Vue **Analytique** : tableau de bord graphique, voir « Vue Analytique » ci-dessous |
| `/paie/new` | `PaieFormComponent` | Création — sélection de l'employé, de la fonction, du chantier et de l'équipe (facultative) via le sélecteur générique (`shared/ui/lazy-select`, voir `conventions/frontend.md` — recherche serveur + chargement différé) |
| `/paie/:id` | `PaieDetailComponent` | Consultation : en-tête (employé, mois, fonction, chantier, CIN), rémunération, jours et affectation du mois ; menu « … » vers la fiche de l'employé et la suppression ; onglet **Historique** avec `AUDIT_READ` (`?onglet=historique`) |
| `/paie/:id/edit` | `PaieFormComponent` | Modification — employé et période affichés en lecture seule avec un message explicite |

Les trois vues (tabulaire, cartes, analytique) sont les routes filles de `PaieVuesComponent`
(`vues/`), qui configure la coque partagée `app-collection-shell`; la liste utilise aussi `app-collection-table`. Le domaine fournit le titre, le sélecteur de vue (qui **conserve les filtres** en changeant de vue), les
**actions** (`PaieActionsComponent`, `actions/`) et la **barre de filtres commune**, une seule fois pour les trois. Les écrans de saisie et de consultation d'un bulletin
(`/paie/new`, `/paie/:id`…) n'en font pas partie.

### Barre de filtres commune

**Mise en page de l'écran (identique dans les trois vues).** L'en-tête porte le titre **Paie** et, sur la même ligne, les trois
**onglets de vue** soulignés (Tabulaire, Cartes, Analytique) posés sur un filet, puis, **à droite, au même niveau**, les trois
**actions** du moins au plus important : **Exporter**, **Importer** (bouton fractionné dont le menu propose le **modèle Excel**,
le fichier que l'import attend) et **Nouveau bulletin** (bouton plein) — les mêmes dans les trois vues, chacun avec sa permission
(`PAIE_EXPORT`, `PAIE_IMPORT`, `PAIE_WRITE` et `EMPLOYEE_UPDATE` pour la création/modification). Dessous, la **barre de filtres** ; dessous, le contenu de la vue. Dans le tabulaire,
une **barre du tableau** porte le total (« 972 bulletins ») à gauche, puis la densité et l'outil **Colonnes** à droite. Un import réussi
**recrée la vue affichée** (`PaieVuesComponent.rafraichirVue`) : elle recharge ses données et les mois de la barre. Sur tablette et
téléphone, Exporter, Importer et le modèle Excel sont dans un seul menu « … » ; sur téléphone, **Nouveau bulletin** reste en bas de l'écran.

**Ordre des colonnes (KAN-361)** : qui, quand, combien (nom, période, total), puis ce qui compose le montant, puis l'affectation. L'essentiel se
lit sans défiler à 1280 px ; les 16 colonnes restent disponibles et réordonnables. Sur téléphone, une liste remplace le tableau : nom et
total, puis mois, chantier et jours. La page, la taille et le tri sont dans l'URL (`shared/table/affichage-liste.ts`) : le retour d'un
bulletin rouvre la liste telle qu'elle a été quittée.

`PaieFiltresComponent` (`filtres/`) est **la même barre dans les trois vues** : le mois (groupe `‹ Août 2026 › ✕` : flèches vers le mois
précédent ou suivant qui contient de la paie, grille de mois dans un panneau, croix pour revenir à « tous les mois »), un seul champ
**Nom ou CIN** (« contient », sans casse ; un mot qui contient un chiffre est lu comme un CIN, `shared/utils/recherche-personne.ts`), les
**chantiers** et les **équipes** (sélecteur multiple, recherche serveur). La **fonction** et la présence sur la **carte**, moins utilisées, sont
derrière « Plus de filtres », dont la pastille compte les filtres actifs. « Réinitialiser » n'apparaît que s'il y a un filtre à retirer. À partir de
1280 px tout tient sur une ligne ; en dessous, les listes passent ensemble sur la seconde ; **sur téléphone**, le mois et la recherche restent
visibles et les autres filtres se déplient sous « Filtres ».
En Analytique le mois est indispensable : il n'a pas de croix, et « Réinitialiser » le conserve. **Dans les Cartes**, le **fil de
navigation** (`Toute la paie › Mois août 2026 › Chantier C168`, chaque étape se retire seule) est celui des vues partagées, posé
sous la barre par la vue elle-même (voir « Vue Cartes »). La barre écrit ses valeurs en fusion avec l'URL : les étapes de la
hiérarchie ne sont pas perdues quand on change un filtre.

**Permissions** : sans mois, les sélecteurs chantiers, équipes et fonctions interrogent leurs référentiels ; ils ne sont
proposés qu'avec `CHANTIER_READ`, `EQUIPE_READ` ou `FUNCTION_READ`. Avec un mois, les menus chantiers et équipes interrogent
les options Paie paginées, protégées par `PAIE_READ`, tout en restant masqués sans la permission du référentiel correspondant.
Cela évite un appel qui serait refusé et journalisé comme un faux refus (voir [../rbac/paie.md](droits.md)).

**Cascade** (indiquée au survol des sélecteurs) : avec un mois, les chantiers proposés sont ceux qui ont de la paie ce mois-là ; avec
des chantiers choisis, les équipes proposées sont celles de ces chantiers ce mois-là. Ces menus utilisent `POST
/paie/options/chantiers` et `POST /paie/options/equipes` : recherche et pages de 30 éléments côté serveur, déclenchées à la frappe
et au défilement par `LazySelectComponent`. **Sans mois**, ou sans chantier choisi pour les équipes, ce sont les listes
complètes du référentiel — le référentiel Équipe n'est pas rattaché aux chantiers, seule la paie d'un mois les relie. Un choix
qui sort de la cascade (un chantier absent du nouveau mois) n'est pas retiré d'office : il reste visible dans son sélecteur.

**Les filtres vivent dans l'URL** (`?periode=2026-08&nom=ali&cin=AB1&chantierIds=3,4&carte=oui&fonctionIds=7&equipeIds=2`, voir
`filtres/paie-filtres.ts`) : la barre les écrit — en remplaçant l'entrée d'historique, pour ne pas en empiler une par saisie —
et chaque vue les lit ; il n'y a aucun état partagé de plus. `equipeIds=0` représente les bulletins **sans équipe**. Lien direct,
retour navigateur et bascule entre vues les conservent donc. Une valeur invalide est ignorée. Les mois grisés viennent de
`GET /paie/periodes`, rechargé à chaque changement de vue.

**Changer de vue conserve les filtres.** Le sélecteur reporte les paramètres d'URL : le tabulaire et l'Analytique gardent le
mois, le chantier, l'équipe, la fonction et les filtres employés actifs dans les Cartes. Le retour aux Cartes restitue le
fil et l'étape courante de la hiérarchie.

| Vue | Effet du mois vide | Effet du mois choisi |
|---|---|---|
| Tabulaire | tous les mois | seulement ce mois |
| Cartes | niveau « mois » (une carte par mois) | chantier → équipe → fonction → employés (voir ci-dessous) |
| Analytique | le mois le plus récent est ouvert uniquement si aucun mois n'est déjà sélectionné | ce mois |

Le même périmètre est appliqué **de la même façon partout** : la liste le filtre par les filtres du dépôt de paie, les agrégats des
Cartes et de l'Analytique par les filtres du dépôt de paie (mêmes règles : nom et CIN « contient » sans casse (les jokers `%` et `_` tapés sont des caractères ordinaires), identifiants multiples, un
filtre vide est ignoré).

### Vue Cartes

`PaieCartesComponent` (`cartes/`) est l'hôte du composant **partagé par tous les modules** (Vues Cartes et Analytique partagées ([frontend/vues-perimetre](../../frontend/vues-perimetre.md)), ADR 0014) ;
`paie-module.ts` décrit le module Paie (pas de référentiel propre ; périmètre = barre commune : mois, nom, CIN, chantiers, équipes,
fonctions ; la liste des mois en premier niveau). Lecture seule, sauf la suppression en groupe ci-dessous.

**Hiérarchie guidée.** Tant qu'aucun mois n'est choisi, la vue montre **une carte par mois** qui a de la paie. Ouvrir un mois
le choisit, puis la vue avance dans l'ordre **chantier → équipe → fonction → employés**. Ouvrir une carte en fait une **étape
du fil** (mois, chantier, équipe…), que l'on retire seule. Tout est dans l'URL (`periode`, `chantierIds`, `equipeIds`,
`fonctionIds`); le mois et les étapes sont conservés quand un filtre change. Les anciens liens contenant `par` suivent cette
même hiérarchie. Le fil de navigation est celui des Cartes.

**Comparaison.** Chaque carte montre ses quatre indicateurs — **masse (DH)**, **bulletins** (personnes), **montant des STC** (DH) et
**STC** (personnes) — avec l'écart par rapport au **mois civil immédiatement précédent**, pour le même groupe : en pourcentage pour
les montants, en écart pour les personnes. Sans bulletin dans ce mois précédent, aucune comparaison n'est affichée ; jamais avec un
mois plus ancien. Les bulletins sans équipe forment la carte « Sans équipe » (`equipeIds=0`). Avec `EMPLOYEE_READ`, chaque carte
montre aussi les fiches Employé (dernier état importé) ; sans ce droit, ce bloc est masqué et le service n'est pas appelé.

Depuis chaque niveau, **« Voir la liste »** ouvre la vue Tabulaire avec les filtres de la barre et **« Voir les employés »** ouvre
les employés du même périmètre.

#### Suppression en groupe

Chaque carte (mois, chantier, équipe ou fonction) propose un bouton de suppression (permission **`PAIE_PURGE`**, distincte de
`PAIE_DELETE` qui ne couvre qu'un bulletin) : plus besoin de supprimer un à un, depuis la vue tabulaire, les bulletins d'un mois
importé par erreur. Le bouton est fourni par `PaieCartesComponent` (gabarit `#actionsCarte` du composant partagé).

- **Portée : ce que la carte compte.** Les bulletins qu'elle affiche, **filtres de la barre compris** : une carte qui dit
  « 74 bulletins » sous un filtre fonction supprime ces 74-là. Le dialogue rappelle la cible et les filtres en cours.
- **Confirmation** : un dialogue décrit ce qui sera supprimé et demande de **retaper le nombre de bulletins** pour activer le
  bouton « Supprimer ». L'action est annoncée irréversible (pas de corbeille : seul le mois entier peut être réimporté
  depuis son fichier) — mais elle est **tracée** : chaque bulletin supprimé est conservé, avec tout son contenu, dans
  l'historique d'audit (voir [../audit/README.md](../audit/index.md)).
- **Garde-fous serveur** (`ServicePaie`, suppression de groupe) : le mois est obligatoire (jamais « toute la paie » par erreur) ; le
  serveur revérifie le nombre de bulletins du groupe et **ne supprime rien (`409`) s'il diffère du nombre confirmé** (import
  ou suppression entre-temps) ; le tout dans une transaction. Le groupe est calculé avec le même filtre que la liste
  (filtres du dépôt de paie).
- Les bulletins **sans équipe** ne se suppriment pas par leur carte : le bouton n'y est pas proposé.
  Après une suppression, le niveau affiché est rechargé.

### Vue Analytique

`PaieAnalytiqueComponent` (`analytique/`) est l'hôte du composant **partagé par tous les modules** (Vues Cartes et Analytique partagées ([frontend/vues-perimetre](../../frontend/vues-perimetre.md)), ADR 0014).
**Lecture seule**, sur le périmètre de la barre commune. Sans mois, le plus récent est ouvert et inscrit dans la barre ; chaque
changement de filtre relance l'analyse (une demande encore en cours est abandonnée).

| Bloc | Contenu |
|---|---|
| Synthèse | Le mois, puis masse salariale, effectif payé, coût moyen par personne, STC (nombre et montant) et chantiers — avec la variation par rapport au mois précédent (pourcentage pour la masse et le coût moyen, écart pour les autres). Sans bulletin le mois précédent sur ce périmètre : aucune variation, jamais un zéro ni une division par zéro |
| Évolution | **Une seule mesure à la fois, sur un seul axe** : Masse (DH), Bulletins de paie, STC (bulletins) ou STC (DH). Les montants et les effectifs n'ont pas la même échelle, ils ne partagent jamais un graphique. Les données couvrent **tous** les mois qui ont de la paie dans le périmètre ; le mois analysé est agrandi |
| Répartition | Barres par chantier, équipe ou fonction (« Répartir par », dimension pas encore choisie), mesure Masse (DH) ou Bulletins de paie ; les catégories à zéro sont exclues, aucune n'est regroupée sous « Autres ». **Un clic sur une barre ajoute ce groupe au périmètre** et approfondit l'analyse. Le tableau de données donne tous les groupes avec leurs STC |
| Qualité des données | Bulletins sans équipe et sans observation, pour suivre la tâche Jira « Qualité des données » (KAN-177) |
| Répartition des totaux | Histogramme du `salaireTotal` de tous les bulletins du mois, en 6 tranches de même largeur, la dernière ouverte |
| Mouvements | Employés payés, entrées, sorties et mutations mois par mois (`POST /paie/effectifs`) |
| Fiches Employé | Avec `EMPLOYEE_READ` : chiffres clés, pyramide des âges, ancienneté, répartition en poste / sortis |

Les mouvements appliquent les filtres nom, CIN, chantier, fonction et équipe du périmètre. Le calcul
utilise les rattachements du bulletin mensuel. Les entrées et mutations ne sont pas renseignées pour
le premier mois disponible; les départs sont ceux enregistrés pour un employé payé sur le périmètre
ce mois-ci ou le mois civil précédent.

**Backend** : `ServicePaie` (`api/src/staport/domains/paie/service.py`), appelé par `POST /paie/analytique` (`PAIE_READ`).
Tout est agrégé en base par des requêtes SQLAlchemy du dépôt de paie qui partagent les mêmes filtres ; le
STC reprend la définition de `est_stc_ou_sortie` (comme `/paie/periodes`) et la masse est `SUM(salaireTotal)` comme partout. Les
répartitions `parEquipe` et `parFonction` portent chacune le nombre et le montant des STC de leur groupe (`stc`, `stcMontant`). Le
mois précédent est celui du calendrier (`periode - 1`), même s'il n'y a pas de paie. Si le mois choisi n'a aucun bulletin sur le périmètre, la réponse porte des indicateurs à zéro et des listes vides, **sauf l'historique mensuel (`evolution`)**, qui reste celui du périmètre (ex. une équipe qui a payé un autre mois). **Les tranches** n'ont pas de seuil
métier : la largeur est celle qui couvre le plus gros total du périmètre en 6 tranches, arrondie à 500 DH au-dessus, donc des
bornes lisibles qui suivent les données.

**Graphiques** : Chart.js via `stp-chart` du kit Staport (dépendance `chart.js`, chargée à la demande à la création du premier graphique). Chart.js dessine
dans un canvas et ne lit pas le CSS : les couleurs, la police et les infobulles viennent des jetons, lus à l'exécution
(`shared/ui/chart/chart-theme.ts`, mesures de la paie dans `paie-chart-theme.ts`), et **chaque graphique dépend du thème courant** : à la bascule clair / sombre il est redessiné aux
couleurs du nouveau thème, sans recharger la page. **La couleur suit la mesure, pas le rang** : la masse est toujours bleue
**Les valeurs de l'évolution sont inscrites au-dessus de chaque point** ; l'infobulle et le tableau de données restent
disponibles pour une lecture détaillée. Les montants sont des entiers de dirham et les effectifs sont affichés comme des entiers.
(`--chart-1`), les bulletins toujours orange (`--chart-2`) ; la paie reste dans une palette limitée aux cinq premiers jetons `--chart-1` à `--chart-5`, dans tous les graphiques. Marques fines (barres de 18 px au bout
arrondi), grille discrète, infobulle au survol de toute la ligne, aucune légende pour une série unique. **Alternative
accessible** : chaque graphique a un bouton « Afficher les données » qui déplie son tableau (mois et niveau de répartition,
tranches) et un libellé `aria-label` ; le tracé est supprimé quand l'utilisateur a demandé moins de mouvement. Premier
chargement : des silhouettes (squelettes) à la place du texte « Chargement… ». Règles : `conventions/design-system.md`,
section « Graphiques ».

Les filtres fonction/chantier de la liste (`fonctionIds`/`chantierIds`) et les champs employé/
fonction/chantier du formulaire utilisent tous le même sélecteur générique — seule la cardinalité
change (sélection multiple pour les filtres de liste, simple pour les relations uniques du
formulaire, voir `conventions/frontend.md`, section Sélecteurs). `EmployeeReferenceService`,
`FunctionReferenceService` et `ChantierReferenceService` (`shared/reference-data/`) fournissent
chacun une implémentation du contrat de pagination/recherche attendu par ce composant;
les trois interrogent leur endpoint `/search` page par page.

Le tableau de la liste (comme tous les tableaux de l'application, voir `conventions/frontend.md`,
section Tableaux) propose : tri sur chaque colonne, redimensionnement, réordonnancement par
glisser-déposer, sélecteur de colonnes visibles et pagination avec total de lignes. L'en-tête est sur
**une seule ligne** (Nom & prénom, Fonction, CIN, Jours trav., J.R.O, J.R.D, Salaire, Prime RO,
Prime RD, Total, Obs, Chantier, Équipe, Période). Chaque colonne peut être réordonnée et masquée séparément.

Accès via la barre latérale (`core/navigation/nav-items.ts`, entrée « Paie », permission `PAIE_READ`). Les boutons
de création et modification demandent `PAIE_WRITE` et `EMPLOYEE_UPDATE` car le choix d'équipe met aussi à jour la fiche Employé. Suppression, import et export sont conditionnés par `PAIE_DELETE` (un bulletin), `PAIE_PURGE` (suppression en groupe),
`PAIE_IMPORT` et `PAIE_EXPORT` (voir [../rbac/paie.md](droits.md)). Les sélecteurs du formulaire et des
filtres (employé, fonction, chantier, équipe) interrogent les autres domaines : un rôle qui saisit des bulletins
doit aussi pouvoir les lire.

---

## Limites connues

Le suivi des évolutions est dans Jira (projet `KAN`) :

- **« Payé hors paie »** (décision du 2026-12-18, KAN-354) : un bulletin dont le salaire mensuel vaut 0 avec un salaire total supérieur à 0.
  Le libellé remplace le 0 dans la liste, le bulletin et le parcours de l'employé ; les cartes des mois, chantiers, équipes et fonctions et
  l'analytique en donnent le nombre (`payesHorsPaie`). Un bulletin entièrement à 0 n'a rien versé et ne porte pas ce libellé.
- **Aucun calcul** : `salaireMensuel`, les primes et `salaireTotal` sont saisis ou importés. Rien ne vérifie
  leur cohérence entre eux (pas de contrôle « total = tarif × jours »).
- **Qualité des données** : l'équipe, l'observation, les jours de récupération et les primes sont facultatifs.
  Les éventuelles évolutions d'obligation restent dans la tâche dédiée KAN-177.
- **Pas de statut** provisoire / validé : un bulletin reste toujours modifiable et supprimable.
- Audité (voir [../audit/README.md](../audit/index.md)) : création, modification, suppression (unitaire ou en groupe, **bulletin par
  bulletin**), restauration, import et exports Excel / PDF. Dans le détail d'une suppression de groupe réussie, un compte
  avec `PAIE_RESTORE` peut restaurer le groupe. Les départs que l’import de ce mois avait enregistrés, retirés avec lui, reviennent aussi, sauf pour une personne réembauchée ou ressortie depuis. Les bulletins sont recréés avec de nouveaux identifiants ; si un employé a déjà
  un bulletin pour le même mois, toute la restauration est refusée en `409` et rien n'est écrit. L'historique d'un bulletin
  s'ouvre depuis son détail (onglet **Historique**, permission `AUDIT_READ`).

## Scénarios et vérifications

La liste, la consultation et la modification distinguent chargement, absence de résultat et erreur.
Une reprise est proposée après un échec de lecture; aucun formulaire de modification vide n'est
présenté tant que le bulletin n'a pas été chargé. Une ancienne réponse de recherche ne remplace pas
les résultats des filtres courants. Les quantités et montants sont affichés au format français.

| Scénario | Tests |
|---|---|
| Unicité, références, conservation du total et synchronisation de l'équipe | `test_paie_contrat.py` |
| Version attendue et conflit de modification | `test_function.py` |
| Bornes et arrondi entier des valeurs métier | `test_paie_contrat.py`, `test_paie_import_departs.py`, specs du formulaire |
| Trois lignes d'en-tête, trous de lignes, cellules invalides | `test_paie_import_montants.py` |
| Mois autorisé, corrections, départs, retours et import atomique | `test_paie_import_departs.py`, `test_audit.py`, specs de l'assistant d'import |
| Filtres cohérents, jokers littéraux, options paginées | `test_paie_options.py`, specs de filtre et service |
| Analytique, mois vide, historique et STC | `test_paie_analytique.py` |
| Mouvements et parcours historique | `test_paie_periode.py`, `test_paie_parcours_contrat.py` |
| Chargement, erreurs, reprise et recherche courante | Specs Liste, Formulaire et Détail Paie |
| Parcours complet : retour à la liste, clavier, lecture seule, refus, quatre largeurs, jour et nuit | `frontend/e2e/registre-paie.spec.ts` |
| Autorisations et refus | `test_auth_acces.py`, specs des actions et routes |
| Documents et périmètres d'export | [Scénarios Rapport](../rapport/index.md#mise-en-œuvre-et-scénarios) |

Les décisions et accords à recueillir sont dans le PV global ([decisions/pv-n1-cadrage](../../decisions/pv-n1-cadrage.md)).

## Guide agent

### Lire avant d'agir

- [README métier](index.md)
- [DTO, types et contraintes](contrats.md)
- [Permissions et routes](droits.md)
- [README Report/BI](../rapport/index.md) pour les rapports et projections
- [README Audit](../audit/index.md) pour les écritures ou exports audités
- [Règles d'import](../imports.md), si l'import est concerné

### Périmètre

Bulletins mensuels, import, recherche et export. Le calcul automatique de paie n'est pas une règle
implicite : appliquer uniquement ce qui est spécifié dans le README métier.

### Couches et points de contrôle

Le détail de chaque couche est dans le [README Paie](index.md#les-couches-du-domaine). Avant de modifier le domaine,
repérer la couche touchée et vérifier ses points de contrôle.

| Couche | Ce qu'elle contient | À vérifier quand on la modifie |
|---|---|---|
| **Application** | `router.py` et ses services (saisie, suppression, restauration), assistant d'import (`/paie/import/*`), export Excel, rapport PDF, parcours d'un employé ; audit `PAIE_*` ; côté Angular `portail/paie/` | Un bulletin par employé et par mois ; l'affectation du mois reste dans le bulletin ; `PAIE_WRITE` **et** `EMPLOYEE_UPDATE` pour la saisie ; import atomique et corrections des fiches ; suppression et restauration auditées |
| **Analytique** | `POST /paie/analytique` (`PaieAnalytiqueDto`), `POST /paie/effectifs`, `/paie/periodes` : source unique des vues Cartes et Analytique de tous les domaines | Ne jamais recalculer une définition ailleurs (effectif, masse, STC, entrées, plus payés, sorties) ; comparaison indisponible plutôt que zéro ; dernier mois importé par défaut ; mêmes définitions que le rapport PDF et l'assistant |
| **IA** | `paie_indicateurs`, `paie_periodes`, `paie_repartition`, `paie_evolution`, `paie_mouvements`, `paie_qualite`, `paie_bulletins_rechercher`, `paie_afficher_vue` (`PAIE_READ`), `rapport_preparer` (`PAIE_EXPORT` + `PAIE_READ`, ne génère aucun fichier) | Lecture seule ; `definitions` de `paie_mouvements` citées ; filtres `chantierIds` / `equipeIds` (`0` = sans équipe) / `fonctionIds` ; descriptions d'outils à jour ; chaque nombre vérifié contre les outils ; le modèle ne calcule rien |

### Garde-fous

- Respecter l'unicité employé × période, l'immutabilité des identifiants historiques et les
  snapshots documentés de Fonction, Chantier et Équipe.
- Ne jamais recalculer `salaireTotal` ou déduire une formule métier non documentée.
- Séparer `PAIE_DELETE` et `PAIE_PURGE`. Les sélecteurs inter-domaines nécessitent aussi les
  permissions de lecture indiquées dans le RBAC.
- Tout export ou suppression respecte l'audit ; ne pas inclure de données personnelles réelles dans
  les tests ou prompts IA.
- Garder la cohérence API/formulaire/import : tous les nombres métier sont arrondis en entier avec `HALF_DOWN`.
  Refuser une cellule numérique invalide plutôt que la remplacer par une
  absence; les numéros de ligne d'erreur sont ceux d'Excel.
- Les mouvements et les agrégats utilisent les mêmes filtres de nom, CIN et rattachements. Ne pas
  mélanger l'affectation historique du bulletin et l'état courant de la fiche.
- Une lecture en échec ne présente pas de formulaire de modification vide. Annuler les recherches
  obsolètes et vérifier la reprise après erreur sans perdre le périmètre.

### Vérification

Tester règles de période, montants et bornes, unicité, imports, filtres, permissions et cohérence des
exports. Valider les KPI avec les fixtures de référence documentées, sans dupliquer leur formule.
Exécuter les scénarios du README, notamment `test_paie_contrat.py`, `test_paie_import_montants.py`,
`test_paie_options.py` sur PostgreSQL et les specs des vues et assistants concernés.
