---
title: "Domaine Employé"
sidebar_position: 1
---

La fiche conserve l’identité et la situation courante de l’employé. Les bulletins Paie conservent les
situations de chaque mois; ils constituent l’historique, sans être confondus avec l’effectif courant.
Les fiches sont créées par saisie ou import Excel d’ajout. Toute modification d’une fiche existante
passe par l’application.

Pour voir une embauche en vidéo, avec son schéma : [Embaucher un employé](../../processus/embaucher.mdx).

## Les couches du domaine

La façade inter-domaines du service Employé (`service.py`) résout un CIN exact pour les imports métier ; elle ne remplace pas une
recherche partielle paginée. Le salaire et son type sont fournis aux services consommateurs afin qu'ils figent leurs propres
calculs au moment de l'import.

Employé est le domaine le plus consulté : il porte la fiche courante de chaque personne et alimente les effectifs.
Chaque couche est décrite ici pour pouvoir être relue et commentée séparément ; les règles détaillées suivent dans les
sections suivantes.

| Couche | Rôle pour Employé | Où lire |
|---|---|---|
| **Application** | Créer, modifier, rechercher, importer, sortir et supprimer les fiches ; projeter le salaire selon les droits | [Couche application](#couche-application) |
| **Analytique** | Compter et répartir les effectifs (fiches courantes) ; croiser avec la paie des mois | [Couche analytique](#couche-analytique) |
| **IA** | Laisser l'assistant rechercher, compter, répartir et suivre le parcours des employés, en lecture seule | [Couche IA](#couche-ia) |

### Couche application

- **Backend** (`api/src/staport/domains/employee/`) : `router.py` (`/employees`), import Excel d'ajout
  (`/employees/import`), `service.py` (façade lue par Paie, Chantier, Équipe et l'assistant), règle de masquage par groupe de champs
  (salaire et type sans `EMPLOYEE_REMUNERATION_READ` ; voir [droits](droits.md)), **partagée** par l'API REST et les outils MCP.
- **Écritures auditées** : `EMPLOYE_CREATION`, `EMPLOYE_MODIFICATION`, `EMPLOYE_SUPPRESSION`,
  `EMPLOYE_SORTIE` ; les entités employé et sortie sont historisées, avec verrou optimiste.
- **Références.** Fonction, chantier et équipe sont résolus par les façades des domaines propriétaires
  (`service.py` de `function`, `chantier` et `equipe`) ; une référence inconnue est refusée. Une fiche sortie n'a ni
  chantier ni équipe courants (contrainte de base, `V33`).
- **Suppression (KAN-330).** Réservée à une fiche créée par erreur : une fiche avec un historique (bulletins, heures
  supplémentaires, sorties) est refusée (`409`, message qui nomme cet historique). La fenêtre partagée (liste et fiche)
  lit d'abord le bilan (`GET /employees/{id}/suppression`) : elle refuse avant toute confirmation et, pour un employé en
  poste, propose d'enregistrer sa sortie sur place. Les comptes de connexion d'une fiche supprimée sont détachés dans la
  même transaction (ils restent dans Comptes ; `USER_MANAGE`), et le journal les nomme (`comptesDetaches`).
- **Origine des mises à jour.** Hors saisie et import d'ajout, la fiche suit la dernière paie importée (`V29`, `V30`) :
  l'assistant d'import de la paie remet en poste un employé présent, enregistre un départ confirmé (période et motif).
- **Frontend** (`frontend/src/app/portail/employee/`) : coque et trois vues (`/employees`, `/employees/cartes`,
  `/employees/analytique`), fiche `/employees/:id`, formulaire `/employees/new` et `/:id/edit`, import avec résumé des
  erreurs par numéro de ligne Excel ; filtres nom, CIN, fonctions, chantiers, équipes et statut conservés dans l'URL.

### Couche analytique

Employé a **deux** sources de chiffres, à ne pas confondre :

| Source | Contenu | Où |
|---|---|---|
| **Fiches courantes** | Effectif, en poste, sortis, âge et ancienneté moyens, embauches des douze derniers mois, tranches d'âge et d'ancienneté ; groupes par chantier, équipe ou fonction ; **aucun salaire** | \`POST /employees/analytique\` et \`POST /employees/regroupements\` (\`EMPLOYEE_READ\`) |
| **Bulletins du mois** | Bulletins de paie, masse, STC, mouvements (entrées, plus payés, sorties) | \`POST /paie/analytique\` et le domaine Paie (\`PAIE_READ\`) |

- **Cartes** : chantier → équipe → fonction → employés ; l'effectif et la part en poste viennent des fiches, les
  indicateurs de paie sont identifiés par leur période.
- **Analytique** : chiffres et tranches Employé d'abord, puis données de paie autorisées ; les graphiques limitent les
  groupes aux douze plus grands, le tableau de données les garde tous.
- **Définitions.** Âge et ancienneté moyens : moyenne des durées en jours ÷ 365,2425, arrondie à l'entier `HALF_DOWN` (jamais
  négative). Embauches des douze mois : \`aujourd'hui − 1 an < embauche ≤ aujourd'hui\` ; les dates futures sont exclues.
  Tranches d'âge \`<25\`, \`25–34\`, \`35–44\`, \`45–54\`, \`55+\` ; d'ancienneté \`<1\`, \`[1,3[\`, \`[3,5[\`, \`[5,10[\`, \`10+\` ans.
- **Attention.** L'effectif des fiches est l'état **courant** (issu du dernier mois de paie importé), pas un historique :
  pour l'évolution d'un mois à l'autre, il faut les bulletins (mouvements de la paie).

### Couche IA

L'assistant RH n'accède aux employés que par des **outils MCP de lecture**, en plus de la permission
`IA_UTILISER` ; il n'écrit rien et n'exécute aucun SQL. Chaque groupe de champs (rémunération, CNSS, banque, données personnelles, sortie) est omis sans son droit de lecture
(même projection que l'API REST, [droits](droits.md)).

| Outil | Ce qu'il fait | Permission | Audit |
|---|---|---|---|
| `employes_rechercher` | Trouve des employés par nom ou CIN partiels et par chantier, équipe, fonction, statut (au moins un critère ; pages de 20 fiches, total et pages suivantes accessibles) | `EMPLOYEE_READ` | `MCP_EMPLOYES_RECHERCHER` |
| `employe_fiche` | Fiche complète : CIN, dates, fonction, chantier, équipe, statut, départs enregistrés, périodes d'emploi | `EMPLOYEE_READ` | `MCP_EMPLOYE_FICHE` |
| `employes_compter` | Effectif, en poste, sortis, âge et ancienneté moyens, embauches 12 mois, tranches (mêmes chiffres que l'Analytique, sans salaire) | `EMPLOYEE_READ` | `MCP_EMPLOYES_COMPTER` |
| `employes_regrouper` | Tous les groupes par chantier, équipe ou fonction, triés par le critère demandé | `EMPLOYEE_READ` | `MCP_EMPLOYES_REGROUPER` |
| `employes_sorties` | Tous les départs constatés par la paie d'un mois : total, par motif et employés concernés | `SORTIE_READ` | `MCP_EMPLOYES_SORTIES` |
| `employe_parcours` | Parcours complet depuis les bulletins : indicateurs, tous les mois et événements (entrée, mutation, salaire, départ, retour) | `PAIE_READ` | `MCP_EMPLOYE_PARCOURS` |

- **Vocabulaire.** L'API parle de `ACTIF` / `INACTIF` ; les outils et l'assistant disent « en poste » (`EN_POSTE`) et
  « sorti » (`SORTI`).
- **Choix de l'outil.** Compter ou répartir : `employes_compter` / `employes_regrouper` ; liste nominative :
  `employes_rechercher` ; évolution mois par mois : les outils de la [paie](../paie/index.md#couche-ia) ; un départ
  confirmé par la paie : `employes_sorties`, à ne pas confondre avec les « plus payés » de `paie_mouvements`.
- **Données personnelles.** Les outils rendent les mêmes champs que les écrans (CIN et dates de naissance compris) ; le
  salaire, la CNSS, la banque et la date de naissance suivent leur groupe de champs. Aucun périmètre par fiche de poste avant le jalon J2 de [ia.md](../../ia/vue-d-ensemble.md).
- **Exactitude.** Chaque nombre de la réponse doit venir d'un résultat d'outil du même tour ; sinon réécriture, puis abstention.
- **Sur l'écran.** Sur `/employees`, l'assistant propose « Effectif en poste », « Effectif par chantier » et « Départs du mois ».


---

## Règles

- Le CIN est obligatoire, limité à 30 caractères et unique. Il est enregistré sous sa forme
  canonique, à chaque entrée (formulaire, API, imports d'employés, de paie et d'heures
  supplémentaires) : tous les espaces retirés, en majuscules, lettres et chiffres seulement
  (`XY 100200` devient `XY100200`, `9.00000E+11` est refusé). La contrainte
  `ck_employe_cin_canonique` l'impose en base (KAN-319, révision `0011`). Le nom et prénom est obligatoire, limité à 150 caractères.
- Les deux dates et la fonction sont obligatoires. La naissance est strictement antérieure à
  aujourd’hui, dans l’API, le formulaire et l’import.
- **Embauche (création et import, KAN-326, KAN-338).** Salaire facultatif pour tous (décision du 2026-12-04) : saisi,
  il est strictement positif et son type se déduit du montant (modifiable) ; absent, la fiche naît « Salaire à compléter ». Seul qui modifie la
  rémunération peut le saisir ; date
  d’embauche non future ; 15 ans au moins à la date d’embauche ; de 15 à 17 ans, confirmation explicite exigée par
  le serveur. Un chantier clôturé peut être réactivé à l’embauche, sur confirmation, par qui a `CHANTIER_WRITE`.
  Créer demande `EMPLOYEE_CREATE` et l’écriture de l’Identité, de l’Emploi et des Données personnelles ([droits](droits.md)). La fiche porte la période d’emploi en cours.
- **On recrute d'abord, on déclare ensuite (décision du 2026-12-18, KAN-351).** Une date de déclaration CNSS n'est
  jamais antérieure à la date d'embauche : refus à la création, à la modification, à la réembauche (`400`) et dans
  l'import des déclarations (ligne ignorée, avec la date d'embauche). La déclaration appartient à sa **période
  d'emploi** : un retour a sa nouvelle date d'embauche et sa nouvelle déclaration. Quand la nouvelle remplace celle de
  la fiche, l'ancienne reste sur le départ qui a clos sa période (`employe_sortie.date_declaration_cnss`,
  `cnss.archiver_declaration`) ; rien n'est effacé au retour. Une fiche dont la déclaration précède l'embauche de la
  période en cours est « CNSS à déclarer » et n'a pas d'attestation de travail.
- Une fiche « En poste » (`ACTIF`) a un chantier et peut avoir une équipe. Une fiche « Sorti »
  (`INACTIF`) n’a ni chantier ni équipe courants. La fonction est conservée. Les bulletins gardent
  leurs affectations de période, même après une sortie ou une mutation. Le statut ne change que par les actions
  « Sortie » et « Rétablir en poste » (règles dans [droits](droits.md)), ou par la paie.
- Fonction, chantier et équipe sont résolus par les façades des domaines propriétaires. Une
  référence inconnue est refusée. `equipeId: null` signifie sans équipe; le formulaire convertit le
  choix synthétique « Orphelins (sans équipe) » en `null`, jamais en identifiant `0`.
- Une fiche sans salaire peut le rester, mais **un salaire saisi se remplace et ne s’efface pas** (`400`) ; le type est **déduit du montant** par une règle unique (`type_pour`, modèle `Employee`) : jusqu'à 500 DH, journalier ; au-delà, mensuel. Le formulaire Employé (création et modification) le propose automatiquement à chaque changement du salaire et l'utilisateur peut le modifier ; les imports (paie, heures supp) ne le demandent jamais et le recalculent par la règle. Sans type envoyé, l'API le déduit. Le salaire est
  positif ou nul, arrondi automatiquement à l'entier de dirham. La lecture et l'écriture suivent le groupe Rémunération (voir [droits](droits.md)) : sans la lecture, les réponses
  masquent les deux champs et le tri sur ces champs est retiré ; sans l'écriture, un changement est refusé.
  Cette règle appartient au service Employé, réutilisée par l’API REST et les outils MCP de
  l’assistant IA; les autres domaines lisent la fiche complète par `IEmployeeService`.
- Une modification exige la version lue. Une version périmée renvoie `409`, sans écraser la fiche.
- Un employé lié à un bulletin ou à un compte utilisateur ne peut pas être supprimé (`409`). Le
  sortie conserve son historique. Les écritures et leurs refus sont audités.
- L’import Paie aligne les fiches selon son assistant : un employé sorti présent dans le fichier
  redevient en poste, sauf s'il est sorti au mois importé (sa ligne est son dernier salaire); un départ confirmé est enregistré avec sa période et son motif. Un départ par
  employé et par mois au plus, motif obligatoire : « STC » ou « Abandon » (rien d'autre). Un employé actif payé le mois précédent et absent du
  fichier est proposé en « Abandon » ; l'assistant range les départs par motif (STC, Abandon) et le gestionnaire de paie les confirme un par un ou en lot (« Tout confirmer » / « Tout décocher »), sans saisir de motif ; l'ancien mot « sortie » d'un fichier est rangé sous « Abandon » (migrations
  `0022_motifs_sortie_stc_abandon` : tous les anciens motifs libres deviennent « Abandon » ; `0023_observation_stc_abandon` : les observations des bulletins ; `0024_correctifs_audit_sorties` : correctifs issus de l'audit de la prod du 10/12 — note « TER » effacée, sortie STC manquante posée, date de la fiche réalignée sur le dernier retour ; `0025_affectation_des_sorties` : les anciennes sorties sans chantier reprennent le chantier et l'équipe du dernier bulletin au mois de la sortie). Les règles de cet
  assistant appartiennent au [domaine Paie](../paie/index.md).

## Modèle de données

Table `employe`, entité `Employee`, auditée et modifiable avec verrou optimiste :

| Colonne | Type | Contraintes et description |
|---|---|---|
| `id` | `BIGINT` | Clé primaire générée |
| `version` | `BIGINT` | Obligatoire; version de modification concurrente |
| `nom_prenom` | `VARCHAR(150)` | Obligatoire; identité affichée |
| `cin` | `VARCHAR(30)` | Obligatoire; unique sur `UPPER(BTRIM(cin))`, sans espaces extérieurs |
| `date_naissance` | `DATE` | Obligatoire; naissance. Un 1er janvier signifie « date inconnue » (seule l'année est connue, décision du 2026-12-18) : la fiche et l'export Excel l'affichent ainsi (`models.py::naissance_inconnue`, KAN-356) |
| `date_embauche` | `DATE` | Obligatoire; embauche |
| `fonction_id` | `BIGINT` | FK obligatoire vers `fonction` |
| `chantier_id` | `BIGINT` | FK vers `chantier`; obligatoire en poste, vide après sortie |
| `equipe_id` | `BIGINT` | FK vers `equipe`; facultative en poste, vide après sortie |
| `salaire` | `NUMERIC(10,0)` | Facultatif; montant mensuel ou tarif d’une journée |
| `type_salaire` | `VARCHAR(20)` | Déduit du salaire (≤ 500 DH : `JOURNALIER`, sinon `MENSUEL`), modifiable à la main depuis le formulaire Employé ; `NULL` seulement sans salaire |
| `statut` | `VARCHAR(20)` | Obligatoire; `ACTIF` à la création, ou `INACTIF` |
| `matricule_cnss` | `VARCHAR(20)` | Facultatif; chiffres seulement (`ck_employe_matricule_cnss`), unique (`uk_employe_matricule_cnss`) ; révision `0012`, KAN-320 |
| `date_declaration_cnss` | `DATE` | Facultative; non future ; « depuis le » de l’attestation de travail. Jamais antérieure à `date_embauche` à l'écriture (KAN-351). Un employé en poste sans elle, revenu après une sortie sans déclaration postérieure, ou dont elle précède l'embauche en cours, est « CNSS à déclarer » (`cnss.a_declarer`, décisions du 2026-12-15 et du 2026-12-18) : filtre, export Excel et badge de la fiche (`cnssADeclarer`) ; l'attestation de travail garde `cnssARedeclarer` (le retour seul) |
| `civilite` | `VARCHAR(12)` | Facultative; `MONSIEUR` ou `MADAME` (`ck_employe_civilite`, « Mademoiselle » retirée par la révision 0013) ; choisie à l’impression d’un document ; conservée seulement si l’appelant peut modifier l’Identité (KAN-356) |

Les relations, statut et date d’embauche sont indexés. Les contraintes de base protègent les
références, le CIN et l’absence d’affectation des fiches sorties. Le modèle transverse est dans
le modèle de données ([architecture/modele-de-donnees](../../architecture/modele-de-donnees.md)).

**Cycles d’emploi calculés (décision du 2026-12-04, KAN-325).** Aucune table ne recopie les périodes d’emploi : la
fiche porte l’embauche en cours, chaque départ (`employe_sortie`) clôt une période, et les bulletins donnent le
salaire, la fonction, le chantier et l’équipe de chaque mois. Le salaire actuel n’existe qu’à un endroit, la fiche.

Table `employe_sortie`, entité `EmployeeSortie`, auditée :

| Colonne | Type | Contraintes et description |
|---|---|---|
| `id` | `BIGINT` | Clé primaire générée |
| `employee_id` | `BIGINT` | FK obligatoire vers l’employé |
| `periode` | `INT` | Mois `aaaaMM`, obligatoire |
| `motif` | `VARCHAR(255)` | Obligatoire en base ; « STC » ou « Abandon » (révision `0022`) |
| `date_embauche` | `DATE` | Date d'embauche de la période d'emploi que la sortie clôt |
| `chantier_id` | `BIGINT` | FK vers `chantier` : chantier de la période close, celui de la fiche au moment de la sortie (le dernier bulletin pour une sortie constatée par la paie ; révision `0025` pour les anciennes sorties) |
| `equipe_id` | `BIGINT` | FK vers `equipe` : équipe de la période close, même source |
| `import_paie` | `BOOLEAN` | Vrai pour un départ confirmé par l'import de paie (retiré si le mois importé est supprimé) |
| `date_declaration_cnss` | `DATE` | Déclaration CNSS de la période close ; posée quand une nouvelle déclaration la remplace sur la fiche, vide tant que la fiche la porte encore (révision `0029`, KAN-351) |
| `date_fin_declaration_cnss` | `DATE` | Fin de déclaration CNSS de la période close, facultative ; « jusqu'au » du certificat de travail (révision `0031`, KAN-366). Effacée avec la sortie : rétablissement en poste, ou suppression du mois de paie qui l'avait posée |

L’unicité `(employee_id, periode)` permet plusieurs départs à des mois différents pour une personne
qui revient puis repart. Les bulletins et départs sont les sources du parcours historique.

## Contrats exposés

Les dates HTTP sont des chaînes ISO `aaaa-MM-jj`. Les identifiants et versions sont des entiers
longs, représentés comme nombres JSON. Les montants sont des décimaux exacts (`Decimal`), en nombres JSON.

### Création et modification

`EmployeeCreateRequestDto` et `EmployeeUpdateRequestDto` partagent les champs ci-dessous :

| Champ | Type / JSON | Contraintes et description |
|---|---|---|
| `nomPrenom` | `texte` / chaîne | Obligatoire, non blanc, 150 caractères au plus |
| `cin` | `texte` / chaîne | Obligatoire, non blanc, 30 caractères au plus; clé métier normalisée |
| `dateNaissance` | `date` / date ISO | Obligatoire, strictement passée |
| `dateEmbauche` | `date` / date ISO | Obligatoire ; non future à la création |
| `fonctionId` | `entier` / entier | Obligatoire; référence existante |
| `chantierId` | `entier` / entier ou `null` | Obligatoire à la création et pour une fiche en poste; `null` si sorti |
| `equipeId` | `entier` / entier ou `null` | Facultatif; `null` si sorti |
| `salaire` | `décimal` / nombre ou `null` | Facultatif à la création (saisi : > 0) ; sinon ≥ 0, huit chiffres entiers; arrondi automatiquement à l'entier; le type s'en déduit |
| `typeSalaire` | `TypeSalaire` / chaîne ou `null` | Jamais demandé : à la création comme à la modification, absent, déduit du salaire (≤ 500 DH `JOURNALIER`, sinon `MENSUEL`) ; présent, choix explicite de l'utilisateur ; refusé sans salaire |

La modification ajoute `version` (`entier`, obligatoire) et `statut` (`EmployeeStatut`, obligatoire :
`ACTIF` ou `INACTIF`). La création n’accepte pas de statut : l’employé est en poste. Elle accepte `confirmerMineur` et `reactiverChantier`
(booléens) ; sans eux, un mineur ou un chantier clôturé répond `409`.

**Doublon probable (KAN-372).** Un CIN nouveau à **un caractère près** d'un CIN connu (un caractère remplacé, ajouté ou oublié,
ou deux voisins inversés) répond `428` avec les fiches ressemblantes (`details.fichesProches[]` : `employeId`, `numeroLigne`,
`nomPrenom`, `cin`), tant que `confirmerDoublon` n'est pas envoyé. La règle est écrite une fois (`common/cles.py`, `cins_proches` ;
`employee/doublons.py`) et vaut pour les quatre chemins qui créent une fiche : la création (et le remplacement d'un CIN),
l'import Employés, l'import de la Paie et celui des Heures supplémentaires. Les imports montrent la fiche dès l'analyse ;
deux lignes nouvelles du même fichier sont aussi comparées entre elles. Les codes de moins de 6 caractères ne sont pas comparés.

### Recherche

`EmployeeRecherche` est partagé par la recherche, les regroupements et l’analytique :

| Champ | Type | Contraintes et description |
|---|---|---|
| `nomPrenom` | `texte` ou `null` | 150 caractères au plus; contient, sans distinction de casse |
| `cin` | `texte` ou `null` | 30 caractères au plus; contient, sans distinction de casse |
| `fonctionIds` | `liste d'entiers` ou `null` | 500 éléments au plus; identifiants strictement positifs, jamais `null` |
| `chantierIds` | `liste d'entiers` ou `null` | 500 éléments au plus; identifiants positifs, `0` = sans chantier, jamais `null` dans la liste |
| `equipeIds` | `liste d'entiers` ou `null` | 500 éléments au plus; identifiants positifs, `0` = sans équipe, jamais `null` dans la liste |
| `surCarte` | `booléen` ou `null` | `true` = chantier affiché sur la carte ; `false` = chantier hors carte ou sans chantier ; absent = tous. Même filtre sur Employés, Sorties, Entrants, Cycles, Paie et Heures sup (URL `carte=oui|non`) |
| `statut` | `EmployeeStatut` ou `null` | `ACTIF`, `INACTIF`; absent = tous |

Une liste absente ou vide ne filtre pas cette dimension. Les dimensions se combinent par « et »;
les valeurs d’une même dimension par « ou ». Les caractères `%` et `_` sont recherchés littéralement.
La recherche renvoie une page (`content`, `page.number`, `page.size`, `page.totalElements`,
`page.totalPages`) et accepte pagination et tri.

### Réponses et projections

| DTO | Champs, types et signification |
|---|---|
| `EmployeeResponseDto` | `id`, `version` (`entier`); `nomPrenom`, `cin` (`texte`); `dateNaissance`, `dateEmbauche` (`date`); `fonction` (`FunctionSummaryDto`); `chantier` (`ChantierSummaryDto` ou `null`); `equipe` (`EquipeSummaryDto` ou `null`); `salaire` (`décimal` ou `null`); `typeSalaire` (`TypeSalaire` ou `null`); `statut` (`EmployeeStatut`). Salaire et type sont `null` sans `PAIE_READ` ou s’ils ne sont pas renseignés. |
| `FunctionSummaryDto` | `id` (`entier`), `abreviation` (`texte`), `libelle` (`texte` ou `null`) de la fonction |
| `ChantierSummaryDto` | `id` (`entier`), `code` (`texte`), `designation` (`texte` ou `null`) du chantier |
| `EquipeSummaryDto` | `id` (`entier`), `code`, `libelle` (`texte`) de l’équipe |
| `EmployeeRegroupementDto` | `id` (`entier`, `0` sans chantier/équipe), `code` et `libelle` (`texte`, code `null` pour le groupe sans rattachement), `effectif` et `actifs` (`entier`). Groupes triés par effectif décroissant, puis code. Aucun salaire. |
| `EmployeeAnalytiqueDto` | `effectif`, `actifs`, `inactifs`, `embauchesDouzeMois` (`entier`); `ageMoyen`, `ancienneteMoyenne` (`décimal` ou `null` sans employé); `parAge`, `parAnciennete` (`liste de TrancheDto`). Aucun salaire. |
| `TrancheDto` | `min` (`int` inclus), `max` (`entier` exclu, `null` pour « et plus »), `effectif` (`entier`); bornes en années pleines |
| `EmployeeImportAnalyse` | Vérification, sans écriture : `nouveaux`, `retours`, `misesAJour`, `conserves`, `mineurs` (lignes, avec `fonctionACreer` et `chantierACreer` quand elles dépendent d’une référence inconnue), `inchanges`, `fonctionsACreer`, `chantiersACreer`, `chantiersAReactiver`, `lignesIgnorees` |
| `EmployeeImportReponse` | `totalLignes`, `crees`, `reembauches`, `misAJour`, `inchanges`, `ignores` (`int`), `fonctionsCreees`, `chantiersCrees`, `chantiersReactives`, `lignesIgnorees` (`liste de EmployeeLigneIgnoree`) ; les lignes valides sont enregistrées même si d’autres sont ignorées |
| `EmployeeLigneIgnoree` | `numeroLigne` (`int`, numéro réel Excel à partir de 1), `cin`, `nomPrenom` (`texte` ou `null`), `raison` (`texte`), `code` (`MINEUR`, `REFERENCE` ou `null` : rejet levable par confirmation) |
| `EmployeeSortieDto` | Contrat de façade : `employeId` (`entier`), `periode` (`mois`, `aaaa-MM`), `motif` (`texte`); consommé par le parcours Paie |

Âge et ancienneté moyens sont la moyenne des durées en jours divisée par 365,2425, arrondie à l'entier avec `HALF_DOWN`.
L’ancienneté ne devient jamais négative. Les embauches des douze derniers mois satisfont
`aujourd’hui - 1 an < dateEmbauche <= aujourd’hui`; les dates futures sont exclues.
Les tranches sont : âge `<25`, `25–34`, `35–44`, `45–54`, `55+`; ancienneté `<1`, `[1,3[`, `[3,5[`,
`[5,10[`, `10+` ans.

## API et permissions

| Méthode et route | Permission | Résultat et erreurs utiles |
|---|---|---|
| `POST /employees` | `EMPLOYEE_CREATE` et les écritures de la création ([droits](droits.md)) | `201`; validation/référence `400` ; CIN, mineur ou chantier clôturé non confirmés `409` ; réactivation sans droit `403` |
| `PUT /employees/{id}` | `EMPLOYEE_UPDATE` ; chaque groupe changé : son écriture | `200`; groupe sans droit `403`, validation `400`, absent `404`, CIN/version `409` |
| `GET /employees/{id}` | `EMPLOYEE_READ` | `200`; absent `404` |
| `POST /employees/search` | `EMPLOYEE_READ` | Page de fiches; critères invalides `400` |
| `POST /employees/regroupements?dimension=CHANTIER\|EQUIPE\|FONCTION\|BANQUE` (BANQUE : `EMPLOYEE_BANQUE_READ`, groupe « Sans banque » inclus) | `EMPLOYEE_READ` | Groupes du périmètre; critères/dimension invalides `400` |
| `POST /employees/analytique` | `EMPLOYEE_READ` | Chiffres et tranches du périmètre; critères invalides `400` |
| `POST /employees/sorties-mois` | `SORTIE_READ` | Départs du mois, regroupés par motif, avec le détail de chaque départ : date d'embauche, ancienneté au départ, fonction, chantier, équipe, situation actuelle (sorti ou revenu en poste) et dernier bulletin à la date du départ. Salaire, type de salaire, jours, montant et observation du bulletin ne sont rendus qu'avec `EMPLOYEE_REMUNERATION_READ` ; la page **STC / Sortie** du portail les affiche |
| `POST /employees/entrants-mois` | `ENTRANT_READ` | Entrants du mois : payés ce mois-ci mais pas le mois civil précédent (même définition que le rapport de paie et `/paie/effectifs`). Type `NOUVELLE_EMBAUCHE` (aucun bulletin antérieur) ou `RETOUR` (déjà payé auparavant). `comparable=false` et liste vide si le mois ou le précédent n'a aucun bulletin. Mêmes filtres que les sorties, plus `types`. Montants rendus avec `EMPLOYEE_REMUNERATION_READ` seulement ; page **Entrants** du portail |
| `POST /employees/sorties-mois/pdf`, `POST /employees/entrants-mois/pdf` | `SORTIE_EXPORT`, `ENTRANT_EXPORT` | PDF A4 paysage du périmètre filtré : chiffres du mois en tête, liste triée par ordre alphabétique du nom (sans regroupement par chantier), pied « Page n/N ». Non audité (lecture) ; montants masqués sans `EMPLOYEE_REMUNERATION_READ` |
| `GET /employees/mouvements-mois/dernier` | `SORTIE_READ`, `ENTRANT_READ` ou `EMPLOYEE_EXPORT` | Le dernier mois qui a une paie (`{"periode": null}` sans aucune paie). Les pages **Entrants**, **STC / Sortie** et le PDF « Mouvements du mois » s'ouvrent dessus quand l'adresse ne nomme pas de mois |
| `POST /employees/export` | `EMPLOYEE_EXPORT` et `EMPLOYEE_READ` | La liste en Excel, avec les critères de `POST /employees/search` et toutes les pages. Les colonnes d'un groupe non lisible n'y sont pas ; les textes restent des textes (jamais des formules). Entrée « Liste des employés (Excel) » du menu « Exporter » (`employee/export_liste.py`) |
| `POST /employees/mouvements-mois/pdf` | `EMPLOYEE_EXPORT` | PDF combiné des entrées et sorties du mois : cartes de synthèse (entrants, sortants, solde net, effectif payé, chantiers concernés, masses), puis un tableau de sortants et un tableau d'entrants, triés par ordre alphabétique du nom. Entrée « Mouvements du mois (PDF) » du menu « Exporter » de la page Employés |
| `DELETE /employees/{id}` | `EMPLOYEE_DELETE` | `204`; absent `404`, fiche utilisée `409` |
| `POST /employees/import` | `EMPLOYEE_IMPORT` et les écritures de la création | Multipart `file`, `creerFonctions` et `creerChantiers` (répétables : références inconnues confirmées), `confirmerDoublons` (répétable : CIN confirmés), paramètre `confirmerMineurs` ; `200` avec les lignes ignorées, fichier non conforme `400`. `POST /employees/import/analyse` donne la vérification sans écrire. Audité `EMPLOYE_IMPORT` (nom, taille et empreinte du fichier, lignes lues, fiches créées) |
| `GET /employees/import/statuts/modele`, `POST /employees/import/statuts/analyse`, `POST /employees/import/statuts` | `EMPLOYEE_SORTIE` | Statuts de sortie en lot (voir [Import des statuts de sortie](#import-des-statuts-de-sortie)). Audité `EMPLOYE_SORTIE_IMPORT` à la confirmation |
| `POST /employees/import/cnss/analyse`, `POST /employees/import/cnss` | `EMPLOYEE_CNSS_IMPORT` et `EMPLOYEE_CNSS_WRITE` | Multipart `file` : déclarations CNSS par CIN, vérifiées puis enregistrées (voir [Import des déclarations CNSS](#import-des-déclarations-cnss)) ; `200` avec `ecrit`, `misAJour`, `inchanges`, `debuts`, `fins`, `sansDeclaration`, `doublons`, `remplacements`, `aVerifier`, `lignesIgnorees` ; fichier non conforme `400`. L’enregistrement est audité `EMPLOYE_IMPORT_CNSS` |
| `GET /employees/import/cnss/modele`, `GET /employees/import/cnss/modele/prerempli` | `EMPLOYEE_CNSS_IMPORT` ; le second aussi `EMPLOYEE_CNSS_WRITE` | Modèle vide, ou rempli selon `situation` : `SORTIS` (une ligne par période terminée à qui une date manque) ou `EN_POSTE` (employés à déclarer) |
| `PUT /employees/{id}/periodes/declaration-cnss` | `EMPLOYEE_UPDATE` et `EMPLOYEE_CNSS_WRITE` | Corps `{ sortie, dateDeclarationCnss, dateFinDeclarationCnss }` : dates d'une période terminée, désignée par son mois de sortie ; champ absent inchangé, `null` efface. Rend toutes les périodes ; `400` si une date est impossible |
| `POST /employees/{id}/certificat-travail` | `DOCUMENT_ADMIN_EDITER`, `EMPLOYEE_READ` et `DOCUMENT_TRAVAIL_EDITER` | Corps `{ sortie, civilite }` ; certificat de travail en Word d'un employé sorti, pour la période terminée ce mois-là. `400` si l'employé est en poste ou si le matricule, le début ou la fin de déclaration manque (`employee/certificat.py`, KAN-366). Même règle que l'attestation pour la civilité |
| `POST /employees/{id}/attestation-travail` | `DOCUMENT_ADMIN_EDITER`, `EMPLOYEE_READ` et `DOCUMENT_TRAVAIL_EDITER` | Corps `{ civilite }` ; attestation de travail en Word A4 (`.docx`), à retoucher puis imprimer (le PDF a été retiré le 2026-11-27). Bahnschrift Light, contenu en 14 pt, titre et signature en 16 pt ; raison sociale et données de l’employé en gras. En-tête : le logo seul ; pied de page : le bandeau des coordonnées légales, dont le capital social lu dans le paramètre `societe.capital-social`. `400` si l’employé est sorti ou si le matricule ou la date de déclaration CNSS manque ; la civilité choisie s’imprime toujours ; elle n’est enregistrée sur la fiche (`EMPLOYE_MODIFICATION`, périmètre `origine = ATTESTATION_TRAVAIL`) que pour qui a `EMPLOYEE_UPDATE` et `EMPLOYEE_IDENTITE_WRITE` |
| `GET /employees/import/modele` | `EMPLOYEE_IMPORT` | Modèle XLSX à remplir, avec les listes des fonctions et des chantiers ouverts |

Chaque route exige une authentification. Le [catalogue RBAC Employé](droits.md) décrit
les guards et boutons. Le formulaire utilise les sélecteurs Fonction, Chantier et Équipe : il faut
les droits de lecture correspondants (`FUNCTION_READ`, `CHANTIER_READ`, `EQUIPE_READ`). Lire une
fiche à modifier nécessite aussi `EMPLOYEE_READ`. L’import résout ces références côté serveur et
demande `EMPLOYEE_IMPORT` et les écritures de la création. L’historique exige `AUDIT_READ`; le salaire exige
`EMPLOYEE_REMUNERATION_READ`, le parcours en plus `PAIE_READ`.

### Lecture par l’assistant IA

Les outils de recherche, fiche, comptage, regroupement et départs réutilisent les façades Employé
avec `EMPLOYEE_READ`, en plus de `IA_UTILISER` exigée par l’accès IA. Le parcours nécessite
`PAIE_READ`. La projection par groupe de champs est commune : sans `EMPLOYEE_REMUNERATION_READ`, les réponses REST
renvoient les champs salariaux à `null` et les outils MCP les omettent (de même pour la CNSS, la banque et les données
personnelles). Le comptage et le regroupement
réutilisent les définitions du domaine, sans calcul parallèle. Les vues proposées ciblent les
routes Employé existantes avec leur périmètre. Le catalogue, ses limites et ses contrôles sont
décrits dans [le catalogue MCP](../../ia/etat-technique-et-catalogue-mcp.md#catalogue-mcp).

## Périodes d'emploi (écran « Cycles d'emploi »)

Une période va d'une embauche à une sortie. Rien n'est enregistré à part : elles sont calculées depuis la fiche, les
départs et les bulletins (`periodes.py`, KAN-339). La fiche les montre, de la plus récente à la plus ancienne ; l'écran
« Cycles d'emploi » (menu) les présente en trois vues, sans aucun montant. Les filtres (nom, CIN, fonctions, chantiers,
équipes, situation, « Réembauchés seulement », « Dates CNSS à compléter » pour qui lit la CNSS) sont dans l'URL, communs aux trois vues ; l'export Excel porte les mêmes lignes.

| Vue | Contenu |
|---|---|
| Tabulaire (`/cycles`) | une ligne par période : employé, rang, situation, embauche, début et fin de déclaration CNSS, sortie, motif, durée, chantier |
| Cartes (`/cycles/cartes`) | une carte par chantier, équipe, fonction ou situation : nombre de périodes, part du total, « Voir la liste » |
| Analytique (`/cycles/analytique`) | indicateurs, puis répartition par chantier, équipe et fonction, empilée par situation, chaque graphique avec son tableau de données |

**Déclaration CNSS de la période (KAN-351).** Une période close montre la déclaration gardée sur son départ, sinon
celle de la fiche si elle tombe dans ses mois ; la période en cours montre celle de la fiche si elle ne précède ni son
embauche ni le dernier départ. Vide : à déclarer. La date ne sort (écran, fiche, export Excel, MCP) que pour qui lit le
groupe CNSS ([droits](droits.md)). La **fin** de déclaration n'existe que sur une période terminée ; elle est facultative et
ne précède jamais le début (KAN-366). « Dates CNSS à compléter » montre les périodes terminées sans début ou sans fin.

Indicateurs (calculés sur les périodes filtrées) : périodes ; chantiers et équipes concernés ; employés concernés ;
réembauchés (employés ayant plus d'une période) ; durée moyenne des périodes terminées, en mois arrondis (les périodes
en cours ou à vérifier n'y entrent pas).

| Situation | Sens | Que faire |
|---|---|---|
| En cours | l'employé est en poste | rien |
| Terminée | un départ l'a close | rien |
| À vérifier | retour sans nouvelle date d'embauche, ou date et mois de sortie inconnus | corriger la date d'embauche par « Modifier » (elle doit suivre le dernier départ) |

Reprise du 2026-12-07 (migration `0020_retours_sans_date`) : un retour non daté après « STC » ou « Sortie » prend pour date
d'embauche le premier jour du premier mois repayé ; un départ « conakry » ou « sans motif » suivi d'un seul mois sans
paie était une absence et a été retiré. Les autres cas restent « à vérifier ».

Pour un départ ancien, la migration `0019_departs_dates_embauche` a écrit la date d'embauche déduite (décision du
2026-12-07) : celle de la fiche si elle tombe dans la période, sinon le premier jour de son premier mois payé. Une date
ainsi déduite peut donc être postérieure à l'embauche réelle. L'ancienneté d'un départ (écran STC / Sortie, PDF) est
celle de la période qu'il clôt. L'attestation de travail garde la date de déclaration CNSS (KAN-333).

## Import Excel

Le modèle téléchargeable comporte sept colonnes (six pour qui ne modifie pas la rémunération : sans la dernière), dans cet ordre : date d’embauche, nom et prénom,
CIN, fonction (abréviation), chantier (code), date de naissance, salaire (facultatif). Le type de salaire n’est pas
demandé : il se déduit toujours du montant (jusqu’à 500 DH, journalier ; KAN-352). Les en-têtes doivent être ceux du
modèle téléchargé. Les dates
sont des cellules de date Excel, pas du texte. La taille maximale du fichier est 20 Mo. Un salaire à décimales est
arrondi au dirham, comme dans le formulaire (0,5 descend, au-delà monte).

Le modèle porte trois feuilles : **Employés** (à remplir, la seule lue), **Mode d’emploi** (la règle de chaque colonne)
et **Listes** (fonctions et chantiers ouverts). La feuille de saisie fige la ligne d’en-tête, met les dates, le CIN (en
texte) et le salaire au bon format et propose la fonction et le chantier en listes déroulantes ; une
valeur hors liste n’y donne qu’un avertissement, puisqu’elle peut être confirmée à l’étape « Vérification ».

La première ligne doit porter **exactement les en-têtes du modèle, dans l’ordre** (casse, accents et espaces
indifférents) : une colonne manquante, déplacée, renommée ou en trop refuse le fichier, avec la liste des écarts. La
colonne Salaire peut être absente pour tous : les nouvelles fiches sont alors « Salaire à compléter ». Elle est refusée à
qui ne modifie pas la rémunération. La colonne « Type de salaire » des modèles d’avant KAN-352 est acceptée en dernier,
mais jamais lue. Les lignes vides sont sautées; les numéros d’erreur
restent ceux d’Excel, même après une ligne absente.

L’assistant analyse d’abord le fichier sans rien écrire (`POST /employees/import/analyse`), puis l’import
(`POST /employees/import`) enregistre en une transaction, d’après le CIN (KAN-331) :

- **CIN inconnu** : nouvelle fiche, en poste, sans équipe ;
- **ancien employé (sorti)** : réembauché sur sa fiche, avec une date d’embauche postérieure à sa sortie ou à son
  dernier mois payé (droit « Réembaucher ») ;
- **employé en poste** : nom, dates et chantier mis à jour s’ils diffèrent (droit « Modifier »), sinon ligne comptée
  inchangée. **La paie gagne** (KAN-352) : la fonction et le salaire de la fiche ne sont pas remplacés ; les valeurs
  différentes du fichier sont listées dans `conserves`. Seul un salaire vide est complété ;
- **fonction ou chantier inconnu** : créé seulement si l’utilisateur le confirme, un par un, à l’étape « Vérification »
  (champs de formulaire `creerFonctions` et `creerChantiers`, droits `FUNCTION_WRITE` et `CHANTIER_WRITE`). Sans
  confirmation, ses lignes sont ignorées (code `REFERENCE`) et rien n’est créé : une faute de frappe ne crée plus de
  référence. Un chantier clôturé est réactivé.

Une ligne invalide ou non permise est **ignorée avec sa raison**, sans bloquer les autres. Les moins de 18 ans à
l’embauche ne sont enregistrés qu’après confirmation (`confirmerMineurs`). Une nouvelle fiche au CIN presque identique à un
CIN connu est listée dans `doublons` ; sans confirmation, sa ligne est ignorée (code `DOUBLON`).

Les référentiels sont lus une fois par pages bornées, puis les références et CIN sont comparés en
mémoire. Les règles communes et l’atomicité sont précisées dans [Imports](../imports.md).

## Banque, RIB et domiciliation de salaire

La fiche porte `banque_id` et `rib` (ensemble ou aucun, RIB de 24 chiffres à clé juste, unique), dans un groupe de droits à part (`EMPLOYEE_BANQUE_READ` / `EMPLOYEE_BANQUE_WRITE`). Un assistant importe les domiciliations par CIN (`EMPLOYEE_BANQUE_IMPORT`) et la lettre Word de domiciliation irrévocable s'imprime pour un employé en poste. Tout est décrit dans [Banque](../banque/index.md).

## Import des déclarations CNSS

Le classeur `.xlsx` (première feuille) n'exige que la colonne **CIN**. Les autres sont lues si elles existent, dans
n’importe quel ordre : **Matricule CNSS**, **Début de déclaration** (l'ancien titre « Date de déclaration » reste
accepté), **Fin de déclaration**, **Mois de sortie** (KAN-366). Une **case vide ne change rien**. Chaque ligne retrouve sa
fiche par son CIN canonique ; une ligne sans aucune valeur est comptée (`sansDeclaration`) et ne change rien.

La période visée est celle du « Mois de sortie » ; sans lui, la période en cours d'un employé en poste, ou la seule période
terminée d'un sorti. Une personne partie plusieurs fois demande le mois. Une ligne qui en répète une autre est un doublon
(`doublons`). Une ligne refusée est ignorée avec sa raison, sans bloquer les autres : CIN inconnu ou invalide, matricule
invalide ou déjà porté, date future, début antérieur à l'embauche (KAN-351), fin antérieure au début, lignes
contradictoires. Une fin hors du mois de sortie est enregistrée et signalée (`aVerifier`). Une fiche déjà à jour n’est pas
réécrite.

L’assistant vérifie d’abord le fichier sans rien écrire (`POST /employees/import/cnss/analyse`, KAN-353) : il montre le
nombre de fiches à enregistrer, les déclarations déjà enregistrées que le fichier **remplace** (ancienne et nouvelle
valeur) et les lignes ignorées. L’enregistrement (`POST /employees/import/cnss`) ne vient qu’après confirmation. Menu « Importer les déclarations CNSS » du bouton « Importer »
(écran Employés).

## Liaisons avec les autres domaines

Le [guide métier](guide-metier.md) les décrit pour le client ; ce tableau en donne le code. Vérifié sur la copie de
production du 18/12/2026 : aucune incohérence entre fiche, sorties, bulletins et heures supplémentaires.

| Sens | Domaine | Liaison | Où |
|---|---|---|---|
| Employé → | Paie | la sortie (création, correction, annulation) pose ou retire le motif du bulletin du mois | `employee/propagation.py` |
| Employé → | Heures sup. | la sortie applique la règle STC à la ligne du mois ; le salaire de référence est figé à l'import | `heuresupp/ecouteur.py` |
| Heures sup. → | Employé | l'import crée une fiche ou aligne un nom sur confirmation, avec les droits d'Employés | `heuresupp/import_service.py` |
| Heures sup. → | Employé | un salaire vide ou inutilisable se complète depuis la saisie ou l'import des heures sup., avec les droits d'Employés ; un salaire utilisable n'est jamais remplacé (KAN-355) | `heuresupp/salaire.py` |
| Employé → | Chantier, Équipe, Fonction, Banque | effectifs lus en direct ; une référence utilisée ne se supprime pas ; un chantier clôturé se réactive à l'affectation, sur confirmation | services des domaines propriétaires |
| Employé → | STC / Sortie, Entrants, Cycles | départs et périodes lus en direct | `employee/periodes.py` |
| Employé → | Comptes | sortie : comptes désactivés ; retour : réactivation proposée ; suppression : comptes détachés | `employee/comptes.py` |
| Employé → | Documents | attestation et domiciliation (en poste), certificat de travail (sorti) | `employee/attestation.py`, `employee/domiciliation.py`, `employee/certificat.py` |
| Employé → | IA | outils MCP de lecture, mêmes masques que l'API | `mcp/outils_employe.py` |
| → Employé | Paie (import) | la fiche suit le dernier mois importé (fonction, chantier, équipe), création, retour en poste, départ proposé ou constaté | `paie/fiche_employe.py`, `paie/import_service.py` |
| → Employé | Paie (bulletin à la main) | le dernier bulletin aligne fonction, chantier et équipe ; STC ou Abandon constate le départ ; un bulletin saisi après une sortie en reprend le motif (KAN-369) | `paie/fiche_employe.py` |
| → Employé | Paie (tous ces cas) | les comptes de connexion suivent chaque changement de statut (KAN-369) | `paie/fiche_employe.py`, `employee/comptes.py` |
| → Employé | Paie (suppression d'un mois) | retire les départs du mois importé, les rétablit à la restauration | `paie/fiche_employe.py` |
| → Employé | Chantier, Équipe, Fonction, Banque | libellés lus en direct, aucune copie | façades |
| → Employé | Documents | civilité retenue sur la fiche (droit Identité) ; dates CNSS de la période quittée (droit CNSS) | `employee/router.py` |
| → Employé | Auth (rôles, refus) | les permissions décident des champs lus et des actions ; aucune donnée ne change | `employee/droits.py`, [Administrer les droits](../../processus/administrer-les-droits.mdx) |

## Propagation d'une sortie (cohérence des domaines)

La sortie d'un employé (`employe_sortie`, motif « STC » ou « Abandon ») est la **seule vérité** : aucun autre domaine ne
la recopie, sauf deux instantanés que `employee/propagation.py` (`sortie_modifiee`) aligne dans la même transaction à
chaque création, correction ou annulation, quel que soit l'écran d'origine (sortie à la main, annulation, import des
statuts) :

| Domaine | Ce qui suit | Comment |
|---|---|---|
| Paie | `observation` du bulletin du mois de sortie | prend exactement le motif (« STC » ou « Abandon »), en **écrasant** l'ancienne observation ; « Rétablir en poste » retire le marqueur |
| Heures supplémentaires | indicateur STC/Abandon, STC (DH) et Net à payer de la ligne du mois | recalculés par `heuresupp/ecouteur.py` ; le forfait est conservé |
| Comptes de connexion | accès de l'employé | désactivés à la sortie, qu'elle vienne de la fiche, d'un import ou d'un bulletin ; réactivés au rétablissement en poste et quand la paie retire le départ |

Les autres lectures (effectifs de chantier, CNSS à déclarer, Cycles d'emploi, Sorties du mois, IA et MCP) partent de
`employe_sortie` et du statut en direct : rien à synchroniser. Dans l'autre sens, un bulletin marqué « STC » ou
« Abandon » constate le départ à son mois (`paie/fiche_employe.py`) ; la propagation garantit que modifier ensuite ce
bulletin ne défait jamais une sortie posée côté Employé (`tests/test_coherence_sorties.py`).

### Rétablir en poste sans réembauche

Quand une sortie (STC ou Abandon) est annulée, par exemple après négociation, l'employé garde sa période d'emploi : pas
de nouvelle date d'embauche, pas de nouvelle période, même si une paie postérieure existe. Le processus complet, avec son
BPMN, est dans [Rétablir en poste](../../processus/retablir-en-poste.mdx). Effets sortants, dans la même transaction
(`employee/propagation.py`) : bulletin du mois de la sortie sans marqueur, heures sup du mois en règle normale, comptes de
connexion réactivés, chantier et équipe de la sortie. Aucun module n'impose ce rétablissement (pas d'effet entrant).

## Import des statuts de sortie

Type « Statuts de sortie » de l'assistant « Importer » (écran Employés, droit `EMPLOYEE_SORTIE`). Le classeur
`.xlsx` (première feuille) n'est lu que par deux colonnes, trouvées dans les dix premières lignes : le **CIN** (« CIN »
ou « N°C.I.N ») et le **Statut** ; le nom, la fonction et toute autre colonne sont ignorés. Le statut vaut « STC » ou « Abandon »
(« sortie », l'ancien mot, est accepté comme Abandon), sans tenir compte de la casse ni des espaces. Toutes les sorties se posent au **dernier
mois de paie importé**.

`POST /employees/import/statuts/analyse` (multipart `file`) n'écrit rien et renvoie `periode`, `sorties` (nouvelles
sorties), `corrections` (le mois a déjà une sortie avec l'autre motif : `motifActuel` → `motif`), `dejaAJour` et
`lignesIgnorees` (CIN manquant, invalide ou inconnu, statut inconnu, CIN en doublon, pas de paie au mois, déjà sorti un
mois antérieur, embauché après le mois). L'assistant présente les groupes STC, Abandons et Motifs à corriger, cochés
d'office, avec « Tout confirmer » / « Tout décocher » par groupe.

`POST /employees/import/statuts` (corps `{periode, lignes: [{employeId, motif}]}`, 5 000 lignes au plus) enregistre en
une transaction les lignes confirmées, avec les effets d'une sortie unitaire : période close au mois, fiche « Sorti »
sans affectation, comptes de connexion désactivés, règle STC des heures sup. Une correction ne change que le motif. Si
une paie plus récente a été importée depuis l'analyse, la requête est refusée (`400`) : relancer l'analyse. Une ligne
devenue impossible entre l'analyse et la confirmation est ignorée avec sa raison. Audité `EMPLOYE_SORTIE_IMPORT`
(mois, sorties, corrections). `GET /employees/import/statuts/modele` : modèle CIN, Nom & prénom (non lu), Statut.

Ces écritures ne sont pas exposées à l'assistant IA : il reste en lecture seule.

## Documents administratifs

Rubrique **Documents** du portail (`/documents`, permission `DOCUMENT_ADMIN_EDITER`, accordée au chargé RH,
au gestionnaire de paie et à l’administrateur, KAN-320). L’attestation et le certificat ont leur propre droit, `DOCUMENT_TRAVAIL_EDITER`, qui ne demande pas la lecture CNSS (KAN-368) ; la lettre demande la lecture de la banque et du RIB ([droits](droits.md), KAN-358). Les pages Attestation et Certificat lisent `GET /employees/{id}/dossier-travail`, la fiche et ses périodes avec les seules données que ces documents portent en plus : CNSS et sortie. L’employé se cherche par nom ou CIN, la liste propose les employés en poste ; un employé sorti se trouve par son nom ou son CIN, mais le document est refusé : « cet employé a quitté son poste » (KAN-365) ; ce qui manque à une fiche se lit à côté du nom,
avant de la choisir (KAN-356). La page montre ce qui sera imprimé
(nom, CIN, fonction, matricule CNSS, date de déclaration, statut) et la civilité proposée depuis la fiche.
L’**attestation de travail** reprend le modèle de la Direction (STE STAPORT S.A., Marrakech) : « depuis le »
est la date de déclaration CNSS, la fonction est le libellé complet actuel de la fonction, à défaut son abréviation (décision du 2026-12-15 ; décisions du propriétaire,
2026-11-25). Le document est un **Word** à retoucher puis imprimer (le PDF a été retiré, 2026-11-27) ; il
reproduit le modèle retouché par le propriétaire : Bahnschrift Light 14 pt, « MARRAKECH LE » en gras, titre en
gras 16 pt, corps en interligne 1,5 où la raison sociale, la civilité abrégée (Mr., Mme) avec le nom, la CIN, le
matricule, la fonction et la date sont en gras, « La Direction » centrée en 15 pt. Le texte s’accorde selon la
civilité (immatriculé·e, intéressé·e) et élide « en qualité d’ » devant une voyelle ; l’employé travaille
« jusqu’à nos jours ». En-tête au logo seul, pied de page au bandeau des coordonnées légales dont le capital social
est un paramètre. Elle n’est délivrée qu’à un employé en poste et déclaré ; sinon la page et l’API nomment ce qui
manque.

Le **certificat de travail** (`/documents/certificat`, KAN-366) est réservé aux employés sortis. Il a la même mise en page
que l'attestation. « Depuis le … jusqu'au … » reprend le début et la fin de la déclaration CNSS de la période quittée
(décision du 2026-12-22) ; il est bloqué tant qu'une des deux manque. La page propose la dernière période, laisse choisir une
autre, et permet de saisir les dates sur place avec le droit CNSS. Il n'est pas journalisé (sortie de données).

## Parcours frontend et exports

La coque commune porte les onglets, actions et filtres pour `/employees`, `/employees/cartes` et
`/employees/analytique`. Les filtres nom, CIN, fonctions, chantiers, équipes et statut vivent dans
l’URL et sont conservés entre vues et par le retour navigateur. Les sélecteurs de dimensions sont
partagés, multiples, avec recherche serveur, pagination au défilement et navigation clavier.

- **Tabulaire** : une colonne par champ que l'utilisateur a la permission de lire ([réglage livré par rôle](droits.md#ce-que-chaque-rôle-livré-voit-dun-employé)). Le mois
  et le motif de sortie, comme la fin de déclaration CNSS, viennent de la dernière sortie d'un employé sorti ; ils restent
  vides pour un employé revenu en poste. L'ancienneté s'arrête au mois de sortie. Les colonnes sont réunies par thème, sous un en-tête
  commun : Identité, Emploi, CNSS, Paiement, Sortie ; un thème sans colonne lisible disparaît. Le CIN et le nom restent en
  vue pendant le défilement. Le bouton « Colonnes », rangé par thème, masque ou remet une colonne, et l'en-tête se glisse pour
  changer l'ordre dans son thème : ce choix est retenu par utilisateur, sur son navigateur. Tri,
  pagination et actions de consultation/modification/suppression.
  Les recherches précédentes sont annulées lors d’un changement de périmètre. Un échec affiche une
  erreur et un réessai, sans présenter les anciennes lignes comme résultat du filtre courant.
- **Cartes** : chantier → équipe → fonction → employés; chaque sélection ajoute une étape au fil.
  « Voir la liste » conserve le périmètre. Les effectifs et la part en poste viennent des fiches;
  les indicateurs Paie autorisés sont identifiés par leur période.
- **Analytique** : chiffres et tranches Employé en premier, puis données Paie autorisées. Les groupes
  des graphiques sont limités aux douze plus grands pour la lisibilité; leur tableau de données
  conserve tous les groupes. Chaque graphique possède son tableau et son export individuel.
  Les exports de périmètre utilisent les composants partagés et conservent leurs critères.
- **Fiche** `/employees/:id` : identité, situation, âge et ancienneté; chaque groupe suit sa permission de lecture (salaire :
  `EMPLOYEE_REMUNERATION_READ`, CNSS, banque, sortie) ; parcours Paie réservé à `PAIE_READ`, historique réservé à `AUDIT_READ`.
- **Saisie** `/employees/new`, `/employees/:id/edit` : mêmes contraintes que l’API; salaire et type
  obligatoires à la création, conjoints à la modification. Une fiche sortie n’affiche pas chantier/équipe. La modification attend
  la lecture de la fiche avant d’ouvrir les champs. Fiche et modification annoncent chargement et
  erreur, avec retour liste et réessai. Quitter une saisie modifiée demande confirmation.
- **Import** : bouton et modèle dans l’en-tête, résumé et dialogue des erreurs par numéro Excel;
  un succès recharge la vue courante.

Nom, CIN et dimensions s’appliquent aux données Paie et aux mouvements. Le statut courant reste
propre aux fiches et ne filtre pas les mouvements historiques; un message le rappelle lorsqu’il
est sélectionné. Les sources mensuelles et l’effectif courant restent distincts. Les règles
partagées de présentation et d’export sont dans Vues de périmètre ([frontend/vues-perimetre](../../frontend/vues-perimetre.md)).

## Scénarios vérifiables

| Scénario | Tests |
|---|---|
| Création/modification, CIN normalisé, références, version | `test_employee.py` |
| Salaire masqué, tri de paie retiré, salaire conservé sans droit | `test_employee.py`, specs formulaire/liste/détail |
| Critères invalides refusés; `0` conserve le sens sans chantier/équipe | `test_employee.py` |
| Suppression d’une fiche utilisée refusée | `test_employee.py` sur PostgreSQL |
| Import valide, doublon, atomicité, naissance passée, numéros réels | `test_employee.py`, specs actions |
| Effectifs, groupes sans rattachement, tranches et bornes douze mois | `test_employee.py` sur PostgreSQL |
| Formulaire, fiche, chargement/erreur/réessai et permissions | Specs `employee-form`, `employee-detail`, `employee-list` |
| URL et recherches tardives, passage entre trois vues | Specs filtres/coque/liste/module et E2E Employé |

Les suites et commandes transverses sont décrites dans Tests ([exploitation/tests](../../exploitation/tests.md)). Le Pointage et les
évolutions de qualité de données non arbitrées sont suivis dans Jira (KAN-171, KAN-177).

## Guide agent

### Lire avant d'agir

- [README métier](index.md)
- [Permissions et routes](droits.md)
- [README Fonction](../function/index.md) et [README Chantier](../chantier/index.md) si les références changent
- [Règles d'import](../imports.md), si l'import est concerné

### Périmètre

Fiche d'identité et situation actuelle de l'employé. Ce domaine consomme Fonction, Chantier et
Équipe via leurs façades de service; il ne dépend pas de leurs repositories. Les bulletins et le
parcours restent détenus par Paie. Cartes et Analytique utilisent les composants partagés configurés
par `employee-module.ts`, sans dupliquer leurs règles.

### Couches et points de contrôle

Le détail de chaque couche est dans le [README Employé](index.md#les-couches-du-domaine). Avant de modifier le domaine,
repérer la couche touchée et vérifier ses points de contrôle.

| Couche | Ce qu'elle contient | À vérifier quand on la modifie |
|---|---|---|
| **Application** | `router.py`, import d'ajout, `service.py`, projection par groupe de champs (salaire masqué sans `EMPLOYEE_REMUNERATION_READ`, partagée REST et MCP), audit `EMPLOYE_*`, migrations `V22`, `V27`, `V29` à `V33` ; côté Angular `portail/employee/` | CIN normalisé et unique (service **et** base) ; une fiche sortie n'a ni chantier ni équipe ; références résolues par les façades ; version optimiste ; salaire conservé à l'écriture sans droit ; entrée d'audit pour chaque écriture |
| **Analytique** | `POST /employees/analytique` et `/employees/regroupements` (fiches courantes, sans salaire), croisés avec `POST /paie/analytique` (bulletins) | Ne pas confondre état courant des fiches et historique des bulletins ; mêmes définitions âge, ancienneté, tranches ; groupes `0` = sans rattachement ; douze plus grands groupes dans les graphiques seulement |
| **IA** | `employes_rechercher`, `employe_fiche`, `employes_compter`, `employes_regrouper`, (`EMPLOYEE_READ`), `employes_sorties` (`SORTIE_READ`), `employe_parcours` (`PAIE_READ`) | Lecture seule ; salaire omis sans `EMPLOYEE_REMUNERATION_READ` ; vocabulaire `EN_POSTE` / `SORTI` ; descriptions d'outils à jour ; chaque nombre vérifié contre les outils ; pas de périmètre par fiche de poste avant J2 |

### Garde-fous

- CIN, champs obligatoires, statut, import d'ajout et restrictions de suppression suivent le README.
- Ne jamais supprimer un employé qui a un historique (bulletins, heures supplémentaires, sorties) ; la sortie conserve
  l'historique, sans affectation courante de chantier ou d'équipe. Un compte lié se détache, il n'empêche plus rien.
- Naissance strictement passée dans API, formulaire et import; date d'embauche non future et 15 ans
  au moins à la création et à l'import (confirmation avant 18 ans). En modification, la règle d'âge s'applique quand
  une des deux dates change.
- Salaire et type vont ensemble et suivent le groupe Rémunération ; sans son écriture, le salaire existant est
  préservé. La modification renvoie la version lue.
- Les critères nom/CIN/dimensions se conservent entre les vues et s'appliquent à la Paie et aux
  mouvements; le statut courant ne filtre pas l'historique. Ne jamais mélanger effectif courant et
  salariés payés comme une même mesure.
- Le backend reste l'autorité des permissions ; le frontend masque les actions interdites sans
  remplacer les contrôles serveur.
- Toute modification de permission, schéma ou règle métier met à jour RBAC, modèle de données ou
  README dans le même changement.

### Vérification

Tester unicité CIN, validations, références, import atomique, numéros réels des lignes Excel,
blocage de suppression, audit et refus RBAC. Vérifier les critères invalides et groupes sans
chantier/équipe, les bornes des embauches, la réponse tardive d'une ancienne recherche, le chargement,
l'erreur et le réessai de la fiche/formulaire/liste. Vérifier les deux thèmes, le téléphone et le
clavier dans l'application; les tests automatisés ne remplacent pas la revue visuelle.
Utiliser des données synthétiques; ne jamais copier des données personnelles en fixtures.

### Mouvements du mois : sorties, entrants et PDF

Les sortants viennent de la table `employe_sortie` ; les entrants se déduisent des bulletins (payé ce mois-ci, pas le mois civil
précédent). Le rapport de paie garde son propre calcul des mouvements : un écart avec la liste des sortants est possible (par
exemple une sortie saisie sans bulletin) et il est voulu. Les PDF ne regroupent pas par chantier : ils trient par ordre alphabétique du nom (sans tenir compte de la casse ni des accents), puis par période en cas d'égalité ; le chantier est une colonne. l'écran reste un tableau à plat. Les filtres de l'écran (mois, nom, CIN, fonctions, chantiers, équipes,
motifs ou types) sont dans l'URL et sont exactement ceux envoyés au PDF. L'IA n'expose pas encore d'outil MCP pour les entrants :
il demande le protocole d'évaluation des agents (à planifier).

#### Les trois vues d'Entrants et de STC / Sortie (KAN-287)

Les routes `/entrants` et `/sorties` suivent le motif des autres domaines : une coque (`vues/<domaine>-vues.component.ts`)
porte le titre, les onglets Tabulaire, Cartes et Analytique, la barre du mois et des filtres, et l'export PDF ; trois vues
s'affichent dessous (`/entrants`, `/entrants/cartes`, `/entrants/analytique`, de même pour `/sorties`).

- **Un seul chargement par mois.** La coque fournit l'état du mois (`EntrantEtat`, `SortieEtat`, qui étendent `EtatMouvement`
  de `portail/mouvement/`) : le mois et les filtres viennent de l'URL, la liste est chargée une fois et lue par les trois
  vues. Changer d'onglet ne recharge rien ; changer de mois ou de filtre recharge une fois. Les onglets gardent le mois et
  les filtres dans l'URL.
- **Tabulaire.** Les chiffres du mois puis le tableau (colonnes au choix), comme avant ; « Entrants indisponibles » quand le
  mois ou le précédent n'a aucun bulletin.
- **Cartes.** Une carte par groupe, au choix par chantier, équipe, fonction ou catégorie (type d'entrée, motif) : nombre,
  part du mois, répartition par catégorie, montant des bulletins (avec `PAIE_READ`). « Voir la liste » ramène au tableau
  filtré sur le groupe. Pas de lien « sans fonction » (les fonctions n'ont pas de filtre « sans »).
- **Analytique.** Chiffres du mois, puis la répartition par chantier, équipe et fonction en barres empilées par catégorie
  (douze groupes au plus, tous dans le tableau de données qui accompagne chaque graphique).
- **Pas de nouvelle route d'API.** Les agrégats sont calculés dans le navigateur sur la liste du mois que renvoient déjà
  `/employees/entrants-mois` et `/employees/sorties-mois` (liste complète, non paginée, avec chantier, équipe et fonction de
  chaque ligne). **Limite connue** : l'évolution sur plusieurs mois n'est pas proposée ; elle demanderait une route d'agrégat
  (par exemple un nombre d'entrants et de sortants par mois, par chantier), à décider avec le propriétaire.
- **Assistant.** Chaque coque enregistre un outil côté navigateur, réservé à `IA_UTILISER`, qui règle le mois et les filtres de
  la page ouverte comme la barre : `entrants_regler_filtres` et `sorties_regler_filtres` (l'écran Cycles d'emploi a de même `cycles_regler_filtres`) (`filtres/<domaine>-outils-assistant.ts`).
  L'agent ne change pas de page et ne lit rien.
