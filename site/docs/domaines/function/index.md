---
title: "Module Function"
sidebar_position: 1
---

> Référentiel des fonctions occupées. Une fonction a une **abréviation** (clé métier courte, celle des bulletins de paie,
> par exemple `CHEF CHANTIER`) et un **libellé** complet facultatif. Les fonctions sont créées dans ce domaine ou à
> l’import Paie et Employé ; leur abréviation alimente les fiches Employé, les bulletins et toutes les listes. Le domaine
> Pointage pourra aussi les consommer.

---

## Vue d'ensemble

| | |
|---|---|
| Backend | `api/src/staport/domains/function/` |
| Frontend | `frontend/src/app/portail/function/` |
| Table | `fonction` |
| Endpoints | `/functions`, `/functions/search`, `/functions/import`, `/functions/export` |

Le module suit l'architecture de référence du projet (`conventions/architecture.md`) :
`models → repository → schemas → service → router`, avec un module `import_fichier.py` dédié à l'import Excel.

```text
function/
├── router.py          ← routes /functions, /functions/search, /functions/import, /functions/export
├── schemas.py         ← requêtes et réponses Pydantic
├── models.py          ← modèle SQLAlchemy `fonction`
├── exceptions.py      ← introuvable, déjà existante, gestionnaires d'erreurs
├── repository.py      ← requêtes `select()` explicites, filtre et tri
├── service.py         ← règles métier et façade publique du domaine
├── import_fichier.py  ← lecture du fichier, import atomique, modèle et export Excel
└── audit.py           ← déclaration de l'historique `fonction_aud`
```

---

## Les couches du domaine

Fonction est un référentiel à deux champs (l'abréviation, clé métier, et le libellé complet facultatif) qui traverse
trois couches. Chaque couche est
décrite ici de bout en bout pour pouvoir être relue et commentée séparément.

| Couche | Rôle pour Fonction | Où lire |
|---|---|---|
| **Application** | Créer, renommer, rechercher, importer, exporter et supprimer les fonctions ; fournir le référentiel aux fiches Employé et aux bulletins | [Couche application](#couche-application) |
| **Analytique** | Lire la paie du dernier mois **par fonction** (Cartes, Analytique) | [Couche analytique](#couche-analytique) |
| **IA** | Laisser l'assistant retrouver un métier et interroger la paie ou les effectifs par fonction, en lecture seule | [Couche IA](#couche-ia) |

### Couche application

**Backend** (`api/src/staport/domains/function/`)

- **Routes.** Les routes CRUD et la recherche sont servies par FastAPI, avec permissions
  `FUNCTION_READ`, `FUNCTION_WRITE` et `FUNCTION_DELETE`, version optimiste et audit.
- **Contrat.** `POST /functions`, `PUT /functions/{id}`, `GET /functions/{id}`, `POST /functions/search` et
  `DELETE /functions/{id}` conservent les DTO camelCase, la pagination `Page` et les erreurs françaises.
- **Routeur.** `router.py` (`/functions`, `/functions/import` et `/functions/export`). Chaque route déclare sa permission
  (`FUNCTION_READ`, `FUNCTION_WRITE`, `FUNCTION_DELETE`, `FUNCTION_IMPORT`).
- **Service.** `service.py`, exposé aux autres domaines comme façade publique (Employé et Paie y
  passent pour valider ou créer une fonction ; aucun ne lit son repository). L'abréviation est nettoyée de ses espaces
  (extérieurs, et suites d'espaces réduites à un), son unicité est contrôlée sans casse (en excluant la fonction courante
  à la modification) et la version optimiste est vérifiée à la modification. Le libellé suit le même nettoyage ; vide, il
  est enregistré comme absent (`NULL`).
- **Recherche.** `repository.py` : le filtre `recherche` est un « contient » sans casse, sur l'abréviation **ou** le
  libellé, avec échappement des caractères spéciaux ; tri et pagination viennent de la pagination serveur commune.
- **Suppression.** Elle est refusée (`409`) tant qu'un employé (`employe.fonction_id`) ou un bulletin
  (`paie.fonction_id`) référence la fonction ; la clé étrangère est la protection finale. Il n'existe ni fusion, ni
  archivage, ni statut : une fonction existe ou n'existe pas.
- **Audit.** L'entité est historisée (`fonction_aud`) ; les écritures sont des actions auditées (`FONCTION_CREATION`,
  `FONCTION_MODIFICATION`, `FONCTION_SUPPRESSION`) et l'import est audité (périmètre d'import). Les lectures
  de l'assistant ont leurs propres entrées (`MCP_FONCTION_*`).
- **Import.** `import_fichier.py` : un `.xlsx` à **deux colonnes** (Abréviation, Libellé ; en-tête en ligne 1
  ignorée), validé en entier avant écriture. Une abréviation inconnue crée la fonction, une abréviation connue complète
  ou remplace son libellé ; un libellé vide ne change rien. Voir [Import Excel](#import-excel).
- **Export.** `GET /functions/export` (`FUNCTION_READ`) renvoie toutes les fonctions dans le même format que l'import
  (`Fonctions.xlsx`), pour compléter les libellés puis réimporter le fichier.
- **Création implicite.** L'import Excel de la paie et l'import Employé créent une fonction dont l'abréviation est
  encore inconnue, avec les mêmes règles d'abréviation et sans libellé, quand l'importateur a `FUNCTION_WRITE` (sinon
  l'absence est signalée dans l'analyse) ; voir [Paie](../paie/index.md).
- **Base de données.** La révision Alembic `0026_fonction_abreviation` renomme l'ancienne colonne `libelle` en
  `abreviation` (valeurs, contraintes et index unique conservés sous leurs nouveaux noms) et ajoute la colonne `libelle`
  facultative ; aucune donnée n'est réécrite. Historique : `V2` crée la table `fonction` ; `V23` puis `V27` imposent l'unicité du libellé après retrait des
  espaces extérieurs et sans casse ; `V31` a supprimé une seule fois les fonctions portées par aucun bulletin (décision
  du 2026-10-19) ; `V30` a fait reprendre à chaque fiche Employé la fonction de son dernier bulletin.

**Frontend** (`frontend/src/app/portail/function/`)

- **Routes** (chargement à la demande, `permissionGuard`) : `/functions`, `/functions/cartes`,
  `/functions/analytique` et `/functions/:id` (`FUNCTION_READ`) ; `/functions/new` et `/functions/:id/edit`
  (`FUNCTION_WRITE`).
- **Composants.** `function-vues` (coque partagée), `function-list`, `function-form`, `function-detail`,
  `function-actions` (Nouvelle fonction, Exporter, Importer, modèle Excel), `function-filtres` (filtre « Abréviation ou
  libellé » conservé dans l'URL sous `recherche`), `function-cartes` et `function-analytique` (hôtes minces des vues partagées).
- **Service.** `function.service.ts` appelle l'API ; `shared/reference-data/function-reference.service.ts` alimente les
  sélecteurs génériques (affectation simple, filtre multiple) sans charger tout le référentiel.
- **Export.** Le PDF du Tabulaire contient toutes les fonctions filtrées, pas seulement la page courante.

### Couche analytique

Les vues Cartes et Analytique ne sont pas propres à Fonction : ce sont des composants partagés (`portail/perimetre/`,
référence technique ([frontend/vues-perimetre](../../frontend/vues-perimetre.md))) que le module configure dans `function-module.ts`.

| Réglage du module | Valeur pour Fonction | Effet |
|---|---|---|
| Dimension | `FONCTION` | L'unité de regroupement est le métier |
| Parcours des Cartes | Fonction → Chantier → Équipe | Descente fixe |
| Sources | `PAIE` seule | Aucun chiffre ne vient des fiches Employé |
| Période | Dernier mois de paie enregistré, non modifiable | Pas de sélecteur de période |
| Tri des cartes | Masse salariale décroissante, puis effectif ; ex æquo départagés par l'abréviation | Les métiers les plus coûteux d'abord |
| Orphelins / qualité | Section qualité de l'Analytique | Anneau des bulletins **sans équipe**, filtres Chantier et Fonction |

**Source unique des chiffres.** `POST /paie/analytique` (`PAIE_READ`) renvoie `PaieAnalytiqueDto`, dont `parFonction`
(`id`, `libelle`, `masse`, `effectif`, `stc`, `stcMontant`, où `libelle` porte l'abréviation de la fonction) liste
**toutes** les fonctions du mois, sans plafond ; `evolution`
couvre tout l'historique du périmètre ; `moisPrecedent` sert à la comparaison.
Ces indicateurs décrivent les bulletins, donc l'API Paie en est propriétaire. Les effectifs non financiers relèvent des
regroupements publics de l'API Employés. L'API Fonction reste propriétaire du référentiel et de ses fiches ; aucun calcul
MCP ne duplique ces agrégats.

**Définitions des indicateurs**

| Indicateur | Définition |
|---|---|
| Effectif | Personnes payées dans le mois (un bulletin par employé et par mois) |
| Masse salariale | Somme des salaires totaux des bulletins du mois, en DH |
| STC (personnes / DH) | Bulletins en solde de tout compte ou sortie ce mois-là (règle du rapport de paie) et leur montant |
| Variation | Écart en personnes et en pourcentage par rapport au mois calendaire précédent ; indisponible sans paie ce mois-là |

**Règles de lecture à connaître**

- La fonction analysée est celle **du bulletin du mois**, pas celle de la fiche Employé : changer la fonction d'un
  employé ne réécrit pas les mois passés ; renommer une abréviation la change partout.
- Un mois sans bulletin pour la fonction choisie affiche des indicateurs à zéro avec un message explicite et garde
  l'historique des autres mois.
- Le graphique de répartition masque les fonctions à valeur nulle ; le tableau « Voir les données » les garde toutes.
- Les fiches Employé ne sont jamais interrogées pour composer les cartes ni l'Analytique. Sans `PAIE_READ`, rien n'est
  demandé ni affiché ; avec `EMPLOYEE_READ`, une icône ouvre la liste Employé au même périmètre.

### Couche IA

L'assistant RH n'accède à Fonction que par des **outils MCP de lecture** exposés par l'API ; il
n'écrit rien, n'exécute aucun SQL et ne voit que ce que l'utilisateur connecté peut voir.

| Outil | Ce qu'il fait | Permission | Audit |
|---|---|---|---|
| `fonction_rechercher` | Trouve des fonctions (métiers) par texte partiel de l'abréviation ou du libellé (paramètre `recherche`, 1 à 20 résultats, 10 par défaut, total rendu) ; rend `id`, `abreviation`, `libelle` | `FUNCTION_READ` | `MCP_FONCTION_RECHERCHER` |
| `fonction_fiche` | Lit l'abréviation et le libellé d'une fonction par identifiant | `FUNCTION_READ` | `MCP_FONCTION_FICHE` |
| `paie_repartition` (`dimension = FONCTION`) | Masse, effectif et STC par toutes les fonctions pour un mois | `PAIE_READ` | `MCP_PAIE_REPARTITION` |
| `employes_rechercher`, `employes_compter`, `employes_regrouper`, `paie_indicateurs`, `paie_periodes`, `paie_evolution`, `paie_mouvements`, `paie_qualite`, `paie_bulletins_rechercher` | Filtre `fonctionIds` | permission de l'outil (`EMPLOYEE_READ` ou `PAIE_READ`) | `MCP_*` |

- **Résolution par nom.** Quand la question cite un métier, l'agent appelle d'abord `fonction_rechercher`, puis
  réutilise l'identifiant ; il ne devine jamais un identifiant.
- **Exactitude.** Chaque nombre de la réponse (et de la surface A2UI éventuelle) doit venir d'un résultat d'outil du même
  tour ; sinon la réponse est réécrite une fois, puis remplacée par une abstention.
- **Sur l'écran.** Sur `/functions`, l'assistant reçoit le domaine et les filtres de l'écran et propose « Effectif par
  métier ».
- **Limites actuelles.** Les données exposées sont celles que la permission autorise, sans périmètre par fiche de
  poste (prévu au jalon J2 de [ia.md](../../ia/vue-d-ensemble.md)) ; l'ouverture automatique de l'écran correspondant est retirée. Le
  salaire reste réservé à `PAIE_READ`. Aucun outil d'écriture n'existe.


---

## Effets entre modules

### Ce que les autres modules changent ici (effets entrants)

| Module | Effet sur Fonction | Par où |
|---|---|---|
| Paie (import Excel des bulletins) | Crée la fonction dont l'abréviation du bulletin est inconnue (comparaison sans casse), sans libellé, si l'importateur a `FUNCTION_WRITE` ; sinon l'analyse bloque l'import | `paie/import_service.py`, dans la transaction de l'import (audit `fonctions_creees`) |
| Employé (import et formulaires) | Crée une fonction inconnue lors de l'import Employé, avec la même condition ; sinon ne fait que référencer `fonction.id` | `employee/service.py`, dans la transaction de l'import |
| Heures supplémentaires, Chantier, Équipe, Documents, IA | Aucun : lecture seule | — |

Aucun module ne modifie l'abréviation ni le libellé d'une fonction existante : seuls l'écran Fonction et l'import du
module (`FUNCTION_WRITE`, `FUNCTION_IMPORT`) le font.

### Ce que Fonction change ailleurs (effets sortants)

| Module touché | Effet | Synchronisation |
|---|---|---|
| Employé, Paie, Heures supplémentaires, CNSS, Cartes et Analytique | Affichent, trient et filtrent par l'**abréviation** ; renommer une abréviation la change partout, y compris dans les bulletins passés | lecture directe par `fonction_id` : rien à recopier |
| Documents (attestation de travail) | Imprime le **libellé** complet de la fonction, à défaut son abréviation (décision du 2026-12-15) ; l'aperçu de l'écran montre la même valeur | lecture directe à la génération |
| Imports Paie et Employé | Rapprochent la fonction lue dans le fichier par l'**abréviation** | lecture directe |
| IA (outils MCP) | `fonction_rechercher` et `fonction_fiche` rendent `abreviation` et `libelle` ; les autres outils rendent l'abréviation | lecture directe |
| Suppression | Refusée tant qu'un employé ou un bulletin référence la fonction | clés étrangères |

Le libellé complet est lu par Fonction (fiche, liste, recherche, export), par l'IA et par l'attestation de travail ;
la réponse Employé (`fonction`) le porte aussi (`id`, `abreviation`, `libelle`).

### Processus

| Processus | Page |
|---|---|
| Compléter les libellés des fonctions (exporter, remplir, réimporter) | [Compléter les libellés des fonctions](../../processus/completer-libelles-fonctions.mdx) |

---

## Modèle de données

Table `fonction` :

| Colonne | Type | Contrainte | Description |
|---|---|---|---|
| `id` | `BIGINT` | PK, auto-incrément | Identifiant interne de la fonction |
| `version` | `BIGINT` | `NOT NULL`, version optimiste | Protège les modifications concurrentes |
| `abreviation` | `VARCHAR(100)` | `NOT NULL`, forme canonique (`ck_fonction_abreviation_canonique`), unique sans distinguer la casse (`uk_fonction_abreviation_normalise`) | Clé métier courte, celle des bulletins de paie, par exemple `CHEF CHANTIER`. C'est elle qui s'affiche partout |
| `libelle` | `VARCHAR(255)` | facultatif ; s'il est renseigné, forme canonique et non vide (`ck_fonction_libelle_canonique`) | Libellé complet du métier, par exemple `Chef de chantier gros œuvre` |

L'historique `fonction_aud` garde sa colonne `libelle` pour l'abréviation (une table d'audit ne se renomme jamais) et
ajoute `libelle_complet` pour le libellé.

Une fonction n’a pas de statut « En cours / Clôturé ». Elle existe dans le référentiel ou elle en est supprimée lorsque rien ne la référence.

### DTO exposés

| DTO | Champs | Type et règles | Usage |
|---|---|---|---|
| `FonctionCreationRequete` | `abreviation`, `libelle` | `abreviation` : chaîne obligatoire, non vide, 100 caractères maximum, espaces nettoyés ; `libelle` : chaîne facultative, 255 caractères maximum, vide = absent | Créer une fonction |
| `FonctionModificationRequete` | `version`, `abreviation`, `libelle` | `version` : entier long obligatoire ; autres champs : mêmes règles que la création | Modifier une fonction sans écraser une modification concurrente |
| `FonctionRecherche` | `recherche` | chaîne facultative, 255 caractères maximum ; recherche partielle sans casse sur l'abréviation ou le libellé | Filtrer le référentiel |
| `FonctionReponse` | `id`, `version`, `abreviation`, `libelle` | `id` et `version` : entiers longs ; `abreviation` : chaîne ; `libelle` : chaîne ou `null` | Réponse des consultations et écritures |
| `FonctionImportReponse` | `totalLignes`, `crees`, `modifies`, `ignores`, `lignesIgnorees` | compteurs entiers ; chaque détail expose `numeroLigne` (entier), `abreviation` et `raison` (chaînes) | Résultat complet d’un import accepté ou rejeté |

---

## Règles métier

- `abreviation` est la clé métier. Elle est obligatoire, limitée à 100 caractères, nettoyée de ses espaces et unique sans distinguer majuscules et minuscules. C'est elle que les bulletins de paie portent et que tout l'ERP affiche.
- `libelle` est le libellé complet, facultatif (255 caractères au plus). Il ne sert pas de clé ; il aide la recherche, la lecture de la fiche, et c'est lui qu'imprime l'attestation de travail (à défaut, l'abréviation).
- La suppression (`DELETE /functions/{id}`) est bloquée (409) si la fonction est référencée par au
  moins un employé ou un bulletin de paie (clés étrangères `employe.fonction_id` et `paie.fonction_id`).
- L'import ne **crée** jamais de doublon : une abréviation déjà en base complète le libellé de la fonction existante ;
  une abréviation répétée dans le même fichier est **rejetée**, et comme l'import est atomique, tout le fichier avec
  elle (voir [../imports.md](../imports.md)).
- Les fonctions peuvent aussi être créées **automatiquement** par l'import Excel de la paie, quand un bulletin
  porte une abréviation encore inconnue (voir [Paie](../paie/index.md)) : mêmes règles d'abréviation, libellé vide,
  à condition que l'importateur ait `FUNCTION_WRITE`.
- La fonction d'un bulletin ou d'un employé est référencée par son identifiant. Renommer une abréviation change l'abréviation affichée partout, y compris dans les bulletins historiques; les affectations historiques restent inchangées.
- La suppression d'une fonction référencée par un employé ou un bulletin est refusée. Il n'existe pas de fusion ni d'archivage de fonction.

---

## API

| Méthode | Route | Description | Codes |
|---|---|---|---|
| `POST` | `/functions` | Créer une fonction | 201, 400, 409 |
| `PUT` | `/functions/{id}` | Modifier une fonction | 200, 400, 404, 409 |
| `GET` | `/functions/{id}` | Consulter une fonction | 200, 404 |
| `POST` | `/functions/search` | Rechercher (paginé, triable par `id`, `abreviation`, `libelle`, `version`) — body `FonctionRecherche` (`recherche`) | 200 |
| `DELETE` | `/functions/{id}` | Supprimer (refusé si référencée par un employé ou un bulletin de paie) | 204, 404, 409 |
| `POST` | `/functions/import` | Importer depuis un fichier Excel (`multipart/form-data`, champ `file`) | 200, 400 |
| `GET` | `/functions/import/modele` | Télécharger le modèle Excel vierge attendu par l'import | 200 |
| `GET` | `/functions/export` | Exporter toutes les fonctions au format de l'import (`Fonctions.xlsx`, colonnes Abréviation et Libellé) | 200 |

Les DTO exposés et leurs champs sont décrits dans la section [DTO exposés](#dto-exposés).

Authentification JWT + permissions requises sur chaque endpoint (`FUNCTION_READ`/
`FUNCTION_WRITE`/`FUNCTION_DELETE`/`FUNCTION_IMPORT`) — voir `docs/rbac/function.md` pour le
détail endpoint ↔ permission et `conventions/security.md` pour la conception du RBAC.

---

## Import Excel

### Modèle téléchargeable

`GET /functions/import/modele` (entrée « Télécharger le modèle Excel » du menu du bouton fractionné « Importer » dans l'UI)
renvoie un fichier `.xlsx` vierge contenant uniquement l'en-tête attendu (« Abréviation » en A1, « Libellé » en B1),
généré par `import_fichier.py`. Objectif : que l'utilisateur parte toujours d'un
fichier au bon format plutôt que de deviner ou de réutiliser un ancien export dont la structure a pu
changer. Volontairement **sans ligne d'exemple** : une valeur d'exemple ressemblant à une vraie
fonction (ex. `OPERATEUR`) risquerait d'être importée par erreur si l'utilisateur oublie de la
retirer avant de remplir son fichier.

### Format attendu

- Fichier `.xlsx`.
- **Colonne A** : l'abréviation (obligatoire). **Colonne B** : le libellé (facultatif). Un ancien fichier à une seule
  colonne reste accepté : il ne fait que créer les abréviations inconnues.
- **Une ligne d'en-tête** (ligne 1, ignorée quel que soit son contenu).
- Une fonction par ligne à partir de la ligne 2.

### Export pour compléter les libellés

`GET /functions/export` (bouton « Exporter » de l'en-tête, `FUNCTION_READ`) produit `Fonctions.xlsx` au format exact de
l'import : toutes les fonctions triées par abréviation, colonne Abréviation remplie, colonne Libellé avec la valeur
actuelle (vide tant qu'elle n'est pas renseignée). On remplit la colonne Libellé, puis on réimporte le fichier : les
abréviations connues reçoivent leur libellé, rien n'est créé. Le processus est décrit dans
[Compléter les libellés des fonctions](../../processus/completer-libelles-fonctions.mdx).

### Comportement

Import **atomique** (tout ou rien) — une seule ligne invalide rejette tout le fichier, rien n'est
créé ni modifié :

| Cas | Comportement |
|---|---|
| Ligne vide | Ignorée silencieusement, ne compte pas dans `totalLignes` |
| Abréviation inconnue | Fonction créée avec l'abréviation et le libellé de la ligne (compte dans `crees`) |
| Abréviation connue (sans casse), libellé renseigné et différent | Libellé de la fonction remplacé (compte dans `modifies`) |
| Abréviation connue, libellé vide ou identique | Aucun changement |
| Abréviation vide avec un libellé | `raison = "Abréviation manquante"` |
| Abréviation > 100 caractères | `raison = "Abréviation trop longue (max 100 caractères)"` |
| Libellé > 255 caractères | `raison = "Libellé trop long (max 255 caractères)"` |
| Abréviation répétée dans le fichier | `raison = "Abréviation en double dans le fichier"` |
| Fichier illisible (mauvais format, corrompu) | Rejet complet, `400 Bad Request` (`ErreurImportFonction`) |
| Au moins une ligne invalide parmi les autres | `400 Bad Request`, **aucune** fonction créée, `crees = 0`, détail complet dans `lignesIgnorees` |
| Toutes les lignes valides | `200 OK`, créations et mises à jour appliquées dans la même transaction |

`FonctionImportReponse` : `totalLignes`, `crees`, `modifies`, `ignores`, `lignesIgnorees[]` (`numeroLigne`,
`abreviation`, `raison`). Le corps de réponse a la même forme en succès (`200`) qu'en rejet (`400`) —
seul le code HTTP change, ce qui permet au frontend d'afficher le même détail des lignes en cause
dans les deux cas.

Toutes les lignes sont validées avant toute écriture en base ; les écritures n'ont lieu qu'une fois la totalité du
fichier confirmée valide. L'import est audité (`nombre_elements` = créations + mises à jour) et chaque fonction modifiée
reçoit sa ligne d'historique dans `fonction_aud`.

---

## Frontend

Routes sous `/functions` (lazy loading, `function.routes.ts`) :

| Route | Composant | Description |
|---|---|---|
| `/functions` | `FunctionVuesComponent` + `FunctionListComponent` | Coque et tableau partagés; colonnes Abréviation et Libellé (`-` si absent); recherche par abréviation ou libellé dans l’URL, tri, pagination, consultation, modification, suppression et export PDF du résultat complet filtré |
| `/functions/cartes` | `FunctionCartesComponent` | **Cartes hiérarchiques** : fonction → chantier → équipe ; données du dernier mois de Paie, classées par masse salariale puis effectif payé. Le mois, le résumé des indicateurs et l'export PDF du périmètre sont regroupés dans l'en-tête du niveau |
| `/functions/analytique` | `FunctionAnalytiqueComponent` | **Analytique Paie** : données du dernier mois enregistré, répartition et évolution mensuelle, STC compris; une section qualité distincte présente les bulletins sans équipe avec filtres Chantier/Fonction uniquement si leur nombre est supérieur à zéro |
| `/functions/new` | `FunctionFormComponent` | Création (Abréviation obligatoire, Libellé facultatif) |
| `/functions/:id` | `FunctionDetailComponent` | Consultation (titre = abréviation, libellé ou « Non renseigné ») |
| `/functions/:id/edit` | `FunctionFormComponent` | Modification |

Les trois vues (Tabulaire, Cartes, Analytique) utilisent `app-collection-shell`, `app-collection-table`, `CartesPerimetreComponent` et `AnalytiquePerimetreComponent` pour leur structure commune, puis suivent le pattern frontend des trois vues (`conventions/frontend.md`), comme
[Équipe](../equipe/index.md). Le filtre « Abréviation ou libellé » reste dans l'URL (`recherche`) et **agit de la même
façon dans les trois vues** : même recherche serveur (abréviation ou libellé contenant le texte, sans tenir compte de la
casse). Le PDF du Tabulaire contient toutes les fonctions filtrées, pas seulement la page courante, et suit les colonnes visibles. Les composants Cartes et Analytique proposent chacun leur export PDF avec le périmètre et les filtres affichés. L'import Excel, l'export Excel et la création vivent dans
l'en-tête commun (`FunctionActionsComponent`) : un import réussi recrée la vue affichée pour qu'elle recharge ses données. Cartes et Analytique suivent le même comportement qu'Équipe : elles restent sur la Paie la plus récente et n'affichent pas de filtre de période ni de raccourci « Voir la liste ». Dans Cartes, l'accès à la liste Employé est une icône avec infobulle à droite du titre du niveau; elle conserve le périmètre courant et nécessite `EMPLOYEE_READ`. Les onglets de la coque assurent le changement de vue.

**Tabulaire, Cartes, Analytique et leur coque sont des composants partagés configurés par module** (Vues Cartes et Analytique partagées ([frontend/vues-perimetre](../../frontend/vues-perimetre.md)), ADR 0011, 0012 et 0014) : `FunctionCartesComponent` et
`FunctionAnalytiqueComponent` sont des hôtes minces ; `function-module.ts` configure le référentiel (tri par abréviation, l'abréviation comme nom de carte et le libellé en détail), le filtre, la hiérarchie Fonction → Chantier → Équipe, la source Paie seule et l'ordre des cartes. La logique commune et la présentation des cartes restent dans `CartesPerimetreComponent`. Les données passent par les services existants, sans endpoint propre :

- l'effectif payé, la masse salariale, les STC et les comparaisons mensuelles viennent de l'analyse Paie (`POST /paie/analytique`, dont `parFonction` porte `stc` et `stcMontant`) avec `PAIE_READ` ;
- le graphique de répartition masque les fonctions dont la valeur de l'indicateur sélectionné est nulle; le tableau de données voisin conserve toutes les fonctions du périmètre ;
- les cartes utilisent le dernier mois enregistré comme période de référence. Elles gardent l'effectif et la masse comme critères de tri décroissant, puis départagent les ex æquo par le libellé ;
- l'historique et l'évolution restent issus des bulletins de Paie. Les vues Fonction n'interrogent pas les fiches Employé pour composer les cartes ou l'Analytique ;
- un mois sans bulletin pour la fonction choisie affiche des indicateurs à zéro avec un message explicite et conserve
  l'historique des autres mois ;
- sans `PAIE_READ`, les données Paie sont masquées et le service n'est pas appelé.

La qualité des rattachements dispose d'une section et d'un graphique en anneau dédiés dans Analytique, distincts des graphiques de répartition, avec ses propres filtres Chantier et Fonction. Cette visualisation n'apparaît que si des bulletins sans équipe existent au dernier mois; elle n'est pas affichée dans le Tabulaire ni dans Cartes.

La fonction portée par une fiche Employé reste une donnée du domaine Employé; les vues Cartes et Analytique Fonction ne la chargent pas. Lorsque l'utilisateur possède `EMPLOYEE_READ`, l'icône Employés de Cartes ouvre la liste Employé avec le périmètre courant.

L'entrée « Télécharger le modèle Excel » du bouton « Importer » télécharge le fichier vierge (`GET /functions/import/modele`) via un lien
`<a download>` généré dynamiquement à partir du `Blob` reçu. Le bouton "Importer" déclenche un
sélecteur de fichier natif (`<input type="file" accept=".xlsx">` masqué), envoie le fichier à
`POST /functions/import`, puis affiche un résumé (toast « X fonction(s) créée(s), Y libellé(s) complété(s) sur N
ligne(s) ») et le détail des lignes ignorées dans une boîte de dialogue. Le bouton « Exporter » (visible avec
`FUNCTION_READ`) télécharge `Fonctions.xlsx` depuis `GET /functions/export`.

### Permissions

| Permission | Accès accordé |
|---|---|
| `FUNCTION_READ` | Ouvrir le domaine, consulter les fiches, rechercher, exporter le référentiel en Excel et utiliser les trois vues |
| `FUNCTION_WRITE` | Créer et modifier une fonction |
| `FUNCTION_DELETE` | Supprimer une fonction non référencée |
| `FUNCTION_IMPORT` | Importer un fichier et télécharger le modèle Excel |
| `EMPLOYEE_READ` | Afficher l'icône d'accès à la liste Employé dans Cartes; aucune fiche Employé n'est chargée pour les synthèses |
| `PAIE_READ` | Afficher l'effectif payé, les montants, les STC et l'évolution Paie dans Cartes et Analytique |

Accès à la navigation via `FUNCTION_READ`; les contrôles d’autorisation complets figurent dans [../rbac/function.md](droits.md).

Le référentiel fonction est également consommé par les formulaires/filtres Employee et Paie
(`shared/reference-data/function-reference.service.ts`, implémentation du contrat de pagination
attendu par le sélecteur générique `shared/ui/lazy-select` — voir `conventions/frontend.md`,
section Sélecteurs) pour la sélection d'affectation (simple) et le filtrage de liste (multiple).
Une option Fonction affiche son abréviation seule; les filtres multiples proposent la sélection globale et
la remise à zéro sans charger tout le référentiel dans le navigateur.

---

## Points à valider avec le propriétaire

Constats issus de la relecture du code pour clôturer le domaine. Chacun est un comportement **actuel**, pas une anomalie
à corriger d'office : à confirmer, à ajuster ou à classer.

| # | Constat | Question |
|---|---|---|
| 1 | L'abréviation est la clé (import Paie, unicité, sélecteurs) ; le libellé complet est facultatif et se complète par export puis réimport (décision du 2026-12-14) | Faut-il afficher le libellé complet ailleurs que sur la fiche Fonction ? |
| 2 | Pas de fusion ni d'archivage ; les quasi-doublons de libellés sont seulement suivis dans « Qualité des données » (KAN-160) | Faut-il une fusion guidée de fonctions ? |
| 3 | L'import Excel de la paie **crée** une fonction inconnue quand l'importateur a `FUNCTION_WRITE` | Faut-il une validation supplémentaire ? |
| 4 | Renommer une abréviation la change dans tous les bulletins historiques | Faut-il conserver le libellé d'époque dans le bulletin ? |
| 5 | Les vues analysent la fonction du **bulletin** ; la fonction de la fiche Employé peut différer | Quelle fonction fait foi pour les rapports ? |
| 6 | L'assistant lit les fonctions et la paie par fonction, sans périmètre par fiche de poste | Qui doit voir quels métiers (jalon J2) ? |

## Scénarios couverts

Les tests du domaine vérifient les règles et parcours suivants :

- création et modification avec validation de l'abréviation et du libellé (vide = absent), doublon et version concurrente;
- liste paginée, recherche sur abréviation ou libellé, tri, permissions de ligne et suppression avec confirmation;
- import Excel à deux colonnes valide, ancien fichier à une colonne, doublon dans le fichier, ligne trop longue, fichier illisible, rejet atomique et modèle vierge;
- export Excel complet, puis réimport du même fichier complété (libellés mis à jour, aucune création);
- filtre conservé entre les trois vues, hiérarchie Fonction → Chantier → Équipe et données Paie selon les permissions;
- période récente dans Cartes et Analytique, cartes triées par masse salariale puis effectif payé, répartition Paie avec STC, suivi mensuel, mois sans bulletin et exports PDF.

Les quasi-doublons de libellés restent suivis dans « Qualité des données » (KAN-160) ; aucune fusion automatique n’est faite dans ce domaine.

## Guide agent

### Lire avant d'agir

- [README métier](index.md)
- [Permissions et routes](droits.md)
- [Règles communes d'import](../imports.md)
- `conventions/architecture.md` et `conventions/database.md` pour toute modification technique

### Périmètre

Référentiel des fonctions occupées. Le domaine expose sa façade (`service.py`) aux autres
domaines ; ceux-ci ne consultent pas son repository directement. L'import Excel a son sous-module
`imports/`.
La collection utilise la coque, le Tabulaire, les Cartes et l'Analytique partagés; la configuration Fonction garde sa hiérarchie
`Fonction → Chantier → Équipe`, utilise uniquement la Paie dans les deux vues de synthèse, fixe la période au dernier mois enregistré et trie les cartes par masse puis effectif.
Dans Cartes, le mois, le résumé du périmètre et son export PDF sont réunis dans l'en-tête du niveau.

### Couches et points de contrôle

Le détail de chaque couche est dans le [README Fonction](index.md#les-couches-du-domaine). Avant de modifier le domaine,
repérer la couche touchée et vérifier ses points de contrôle.

| Couche | Ce qu'elle contient | À vérifier quand on la modifie |
|---|---|---|
| **Application** | `router.py`, `service.py`, `repository.py`, `import_fichier.py`, import atomique à deux colonnes et export, audit (`FONCTION_*`), migrations `V23`, `V27`, `V31` ; côté Angular `portail/function/` | Unicité de l'abréviation sans casse (service **et** base) ; suppression refusée si un employé ou un bulletin la référence ; création implicite par l'import Paie avec les mêmes règles ; version optimiste ; une permission par route ; entrée d'audit pour chaque écriture |
| **Analytique** | `function-module.ts` (dimension `FONCTION`, parcours Fonction → Chantier → Équipe, source `PAIE`, tri masse puis effectif), `POST /paie/analytique` (`parFonction`, `evolution`, `qualite`) | Fonction lue sur le **bulletin** du mois, pas sur la fiche Employé ; dernier mois de paie fixe ; mois sans bulletin = zéros et message ; comparaison indisponible plutôt que zéro ; sans `PAIE_READ` aucun appel |
| **IA** | Outils MCP `fonction_rechercher`, `fonction_fiche`, `paie_repartition` (`FONCTION`), filtres `fonctionIds` des outils Paie et Employé ; suggestions et contexte de l'écran `/functions` | Lecture seule ; permission `FUNCTION_READ` / `PAIE_READ` par outil ; description d'outil à jour ; chaque nombre vérifié contre les outils ; salaire réservé à `PAIE_READ` ; pas de périmètre par fiche de poste avant J2 |


### Garde-fous

- Le README métier et les migrations Alembic sont les sources des règles et du schéma : ne pas
  déduire de comportement depuis cette skill.
- Garder uniques les abréviations selon les règles documentées et respecter les blocages de suppression.
- L'import est régi par `docs/imports.md` et le RBAC détaillé ; il ne met à jour que le libellé d'une abréviation
  connue, jamais l'abréviation elle-même. L'export garde exactement le format de l'import.
- Garder les actions d'export dans les composants partagés : le Tabulaire exporte tout le résultat filtré et ses colonnes visibles;
  Cartes et Analytique exportent le contenu du composant concerné.
- Les cartes et l'Analytique Fonction reposent sur les bulletins Paie du mois récent; ne pas y introduire les fiches Employé ni des filtres de période.
- Le graphique de répartition masque les catégories à valeur nulle pour l'indicateur choisi; le tableau voisin conserve les catégories complètes.
- Le graphique d'anneau des bulletins sans équipe reste dans sa section Analytique dédiée, avec filtres Chantier/Fonction; ne pas le réintroduire dans Cartes ou la coque.
- Ce graphique qualité est distinct des graphiques de répartition et n'est pas présent dans le Tabulaire. Il apparaît seulement si le dernier mois contient des bulletins sans équipe.
- Réutiliser la présentation de `CartesPerimetreComponent` et ses réglages par `ModulePerimetre`; tout indicateur ajouté doit découler des règles Fonction documentées.
- Garder l'icône Employés à droite du titre de niveau dans Cartes pour les utilisateurs `EMPLOYEE_READ`; elle ouvre la liste avec le périmètre courant sans charger les fiches dans ces synthèses.
- Mettre à jour `docs/rbac/function.md` si une route, une permission ou un contrôle UI change ; mettre
  à jour `docs/data-model.md` si le schéma change.

### Vérification

Exécuter les tests unitaires et d'intégration concernés, y compris les cas de doublon, référence
existante, import atomique et accès refusé. Vérifier la migration Alembic sur base vide si le schéma change.
Vérifier aussi le parcours des trois vues et l'export PDF de la liste complète filtrée; synchroniser le README et le PV global
avec le code réellement livré.

### Sélecteurs et revue visuelle

Réutiliser exclusivement le contrôle partagé pour les listes simples et multiples, avec recherche et
options au défilement. Afficher Fonction par abréviation, Équipe par code et libellé, Chantier par code et
nom (désignation si le nom est absent). Vérifier les trois vues dans les deux thèmes et sur téléphone,
le changement de source des options, les exports et les filtres conservés dans l'URL.
