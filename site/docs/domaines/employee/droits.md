---
title: "Permissions et routes : employee"
sidebar_position: 3
---

> Trace exhaustive des accès du module Employee. Toute évolution des autorisations de ce module
> met à jour ce fichier dans le même changement (conventions/security.md).

## Modèle : une permission par action, une sécurité par groupe de champs

Décision du 2026-12-04 (KAN-338). La déclaration unique est `api/src/staport/domains/employee/droits.py` ; le serveur
(routes, service, exports, PDF), l'assistant IA (outils MCP, d'après les scopes du jeton) et l'écran Angular
(`portail/employee/models/employee-droits.ts`) la suivent tous.

### Actions

| Action | Permission |
|---|---|
| Consulter (liste, fiche, cartes, analytique) | `EMPLOYEE_READ` |
| Créer une fiche | `EMPLOYEE_CREATE` |
| Modifier une fiche | `EMPLOYEE_UPDATE` |
| Sortie, et son annulation (KAN-328) | `EMPLOYEE_SORTIE` |
| Réembaucher un employé sorti (KAN-329) | `EMPLOYEE_REEMBAUCHE` et l'écriture de l'Emploi |
| Supprimer | `EMPLOYEE_DELETE` |
| Importer les fiches | `EMPLOYEE_IMPORT` |
| Importer les déclarations CNSS | `EMPLOYEE_CNSS_IMPORT` |
| Importer les domiciliations (banque et RIB) | `EMPLOYEE_BANQUE_IMPORT` |
| Exporter la liste filtrée en Excel (KAN-356) et le PDF « Mouvements du mois » de l'écran Employés | `EMPLOYEE_EXPORT` |
| Écran Entrants : consulter, exporter en PDF | `ENTRANT_READ`, `ENTRANT_EXPORT` |
| Écran STC / Sortie : consulter, exporter en PDF | `SORTIE_READ`, `SORTIE_EXPORT` |
| Écran Cycles d'emploi : consulter, exporter en Excel (KAN-339) | `CYCLE_READ`, `CYCLE_EXPORT` |

### Groupes de champs

| Groupe | Champs | Lecture | Écriture |
|---|---|---|---|
| Identité | nom et prénom, CIN, civilité | comprise dans `EMPLOYEE_READ` | `EMPLOYEE_IDENTITE_WRITE` |
| Emploi | date d'embauche, fonction, chantier, équipe, statut | comprise dans `EMPLOYEE_READ` | `EMPLOYEE_EMPLOI_WRITE` |
| Données personnelles | date de naissance (et l'âge qui en découle) | `EMPLOYEE_PERSONNEL_READ` | `EMPLOYEE_PERSONNEL_WRITE` |
| Rémunération | salaire, type de salaire | `EMPLOYEE_REMUNERATION_READ` | `EMPLOYEE_REMUNERATION_WRITE` |
| CNSS | matricule, début de déclaration, fin de déclaration de chaque période terminée | `EMPLOYEE_CNSS_READ` | `EMPLOYEE_CNSS_WRITE` |
| Banque et RIB | banque, RIB | `EMPLOYEE_BANQUE_READ` | `EMPLOYEE_BANQUE_WRITE` |

Règles :

- lire un groupe demande `EMPLOYEE_READ` et sa lecture ; **écrire un groupe demande de pouvoir le lire** ;
- un groupe non lisible n'est envoyé nulle part (réponses REST, PDF, outils MCP, indicateurs) : ses champs valent
  `null`, le tri et les filtres sur ses champs sont retirés (l'âge moyen et les tranches d'âge restent vides sans les
  données personnelles) ;
- un salaire saisi se remplace mais ne s'efface pas, quel que soit le rôle (`400`) ; une fiche sans salaire peut le
  rester ;
- remplacer le CIN d'une fiche demande une confirmation (`409` sans elle), car les imports reconnaissent l'employé
  par son CIN ; un CIN déjà porté ne se confirme jamais (`409`), et l'écran nomme son titulaire avec un lien vers sa
  fiche ;
- changer ou effacer un matricule CNSS enregistré demande une confirmation (`409` sans elle), car l'attestation de
  travail en dépend ; en saisir un premier ne demande rien. Un matricule déjà porté ne se confirme jamais : l'écran
  nomme son titulaire (recherche exacte `matriculeCnss`, ignorée sans `EMPLOYEE_CNSS_READ`) ;
- une nouvelle date d'embauche n'est ni future, ni au-delà du premier mois d'activité de la période en cours, ni
  dans ou avant le mois de la sortie qui la précède (`400`). La période est calculée depuis les départs et les
  bulletins (`employee/periodes.py`) ;
- affecter à un chantier clôturé (création ou modification) le réactive : demande explicite (`409` sans elle) et
  `CHANTIER_WRITE` (`403` sans lui) ;
- en modification, changer la date de naissance ou d'embauche applique la règle d'âge de la création : moins de 15 ans
  à l'embauche refusé (`400`), de 15 à 17 ans confirmation (`409` sans elle). Une fiche dont les dates ne changent pas
  n'est pas bloquée ;
- en modification, seuls les champs envoyés changent ; un changement dans un groupe non modifiable est refusé
  (`403`, « Modifier … demande le droit correspondant. »), une valeur renvoyée à l'identique est acceptée. L'écran grise
  le groupe et ne l'envoie pas ;
- créer ou importer des fiches demande l'écriture de l'Identité, de l'Emploi et des Données personnelles. La
  Rémunération est facultative : le salaire n'est obligatoire pour personne (le type n'est pas demandé : il se déduit du montant, et reste modifiable) ; qui ne l'écrit pas ne peut pas l'envoyer. Sans salaire, la
  fiche naît **« Salaire à compléter »** (badge dans la liste, filtre `salaire=a-completer`), que le gestionnaire de paie
  complète ;
- Entrants et STC / Sortie : jours travaillés et observation sont rendus à tous ; salaire, montant et masses seulement à
  qui lit la Rémunération (« montants seulement ») ;
- le statut ne change plus dans « Modifier » (`400`) : il suit les actions Sortie, Rétablir en poste et Réembaucher.
  Un employé en poste doit avoir un chantier (`400`) ;
- Sortie : au mois (ni futur, ni avant le mois d'embauche, ni avant le dernier mois payé), motif obligatoire :
  **STC** ou **Abandon** (les deux seuls motifs, décision du 2026-12-09). La fiche passe « Sorti »
  sans chantier ni équipe ; la sortie garde la date d'embauche, le chantier et l'équipe de la période ; les comptes de
  connexion liés sont désactivés et leurs sessions coupées (jamais le dernier administrateur actif) ;
- la paie pose les mêmes deux motifs : « STC » (observation `stc`) ou « Abandon » (observation `sortie`, ou employé
  payé le mois précédent et absent du fichier), confirmés par le responsable paie un par un ou en lot) ; elle n'est jamais bloquée : une sortie déjà
  enregistrée au mois importé reste acquise, la ligne du mois est son dernier salaire (ni retour, ni second départ) ;
- Rétablir en poste (ex-« Annuler la sortie », décision du 2026-12-14) : sans réembauche, la dernière sortie disparaît
  (STC ou Abandon, posée à la main, par l'import des statuts ou par l'import de paie), la fiche redevient « En poste »
  avec la date d'embauche, le chantier et l'équipe de la **sortie**, et les comptes liés désactivés sont réactivés. Une
  paie d'un mois postérieur n'est pas un obstacle (l'employé est resté, par exemple après négociation d'un STC). Le
  marqueur « STC » ou « Abandon » du bulletin du mois est retiré, et la ligne d'heures sup du mois repasse en règle
  normale. Même permission que la sortie (`EMPLOYEE_SORTIE`), route `POST /employees/{id}/sortie/annulation`, journal
  `EMPLOYE_SORTIE_ANNULATION`. Seule la dernière sortie peut être rétablie.
- Réembaucher (KAN-329) : ouvre une nouvelle période d'emploi pour un employé sorti. Fenêtre partagée (fiche, liste,
  formulaire « Créer », écran Paie) : nouvelle date d'embauche (après le mois de sortie et le dernier mois payé, jamais
  future ; une sortie et un retour dans le même mois se règlent par « Rétablir en poste »), fonction, chantier et équipe
  d'avant la sortie préremplis, dernier salaire prérempli (le changer demande `EMPLOYEE_REMUNERATION_WRITE`). Même
  règle d'âge qu'à l'embauche (15 ans, confirmation sous 18 ans), chantier clôturé réactivé sur demande
  (`CHANTIER_WRITE`). L'ancienne sortie reste enregistrée (cycles calculés). Les comptes de connexion liés ne sont
  **pas** réactivés d'office : une case décochée le propose, à qui détient `USER_MANAGE`. Journal : `EMPLOYE_REEMBAUCHE` ;
- créer une fiche avec le CIN d'un ancien employé : le formulaire montre le titulaire et propose « Réembaucher » sur
  place (règle « L'action se termine là où elle commence », `conventions/frontend.md`) ;
- la paie ne remet plus jamais un employé sorti en poste en silence avec son ancienne date d'embauche : un bulletin
  saisi à la main pour un mois postérieur à la sortie est refusé (`428`) et l'écran Paie propose « Réembaucher » sur
  place, puis enregistre le bulletin ; à l'import de paie, l'étape « Retours » demande la nouvelle date d'embauche de
  chaque employé sorti présent dans le fichier (proposée au 1er du mois importé) ; une ligne décochée refuse l'import
  (à retirer du fichier).

## Endpoints backend

| Endpoint | Permission requise |
|---|---|
| `POST /employees` | `EMPLOYEE_CREATE` et l'écriture (donc la lecture) de l'Identité, de l'Emploi et des Données personnelles ; salaire : `EMPLOYEE_REMUNERATION_WRITE` ; CNSS : `EMPLOYEE_CNSS_WRITE` ; réactiver un chantier clôturé : `CHANTIER_WRITE` |
| `PUT /employees/{id}` | `EMPLOYEE_UPDATE` ; chaque groupe changé : son écriture ; réactiver un chantier clôturé : `CHANTIER_WRITE` |
| `GET /employees/{id}/reembauche` | `EMPLOYEE_REEMBAUCHE` (préremplissage ; salaire : `EMPLOYEE_REMUNERATION_READ` ; comptes : `USER_MANAGE`) |
| `POST /employees/{id}/reembauche` | `EMPLOYEE_REEMBAUCHE` et l'écriture de l'Emploi ; salaire changé : `EMPLOYEE_REMUNERATION_WRITE` ; chantier clôturé : `CHANTIER_WRITE` ; comptes : `USER_MANAGE` |
| `GET /employees/{id}` | `EMPLOYEE_READ` (groupes filtrés par leur lecture) |
| `POST /employees/search` | `EMPLOYEE_READ` |
| `POST /employees/export` | `EMPLOYEE_EXPORT` et `EMPLOYEE_READ` (une colonne par champ lisible : naissance, rémunération, CNSS et banque demandent la lecture de leur groupe) |
| `POST /employees/regroupements` | `EMPLOYEE_READ` |
| `POST /employees/analytique` | `EMPLOYEE_READ` (âges : `EMPLOYEE_PERSONNEL_READ`) |
| `GET /employees/{id}/periodes` | `EMPLOYEE_READ` |
| `POST /employees/cycles` | `CYCLE_READ` |
| `POST /employees/cycles/export` | `CYCLE_EXPORT` |
| `GET /employees/mouvements-mois/dernier` | `SORTIE_READ`, `ENTRANT_READ` ou `EMPLOYEE_EXPORT` |
| `POST /employees/sorties-mois` | `SORTIE_READ` (montants : `EMPLOYEE_REMUNERATION_READ`) |
| `POST /employees/entrants-mois` | `ENTRANT_READ` (montants : `EMPLOYEE_REMUNERATION_READ`) |
| `POST /employees/sorties-mois/pdf` | `SORTIE_EXPORT` (colonne Montant et masses : `EMPLOYEE_REMUNERATION_READ`) |
| `POST /employees/entrants-mois/pdf` | `ENTRANT_EXPORT` (idem) |
| `POST /employees/mouvements-mois/pdf` | `EMPLOYEE_EXPORT` (idem) |
| `POST /employees/{id}/sortie` | `EMPLOYEE_SORTIE` ; avec une fin de déclaration CNSS : `EMPLOYEE_CNSS_WRITE` (`403` sans lui) |
| `POST /employees/{id}/sortie/annulation` | `EMPLOYEE_SORTIE` ; chantier d'avant clôturé : `CHANTIER_WRITE` |
| `GET /employees/{id}/suppression` | `EMPLOYEE_DELETE` (bilan : historique, comptes liés, supprimable) |
| `DELETE /employees/{id}` | `EMPLOYEE_DELETE` ; fiche sans historique seulement (`409` sinon) ; comptes liés à détacher : `USER_MANAGE` |
| `POST /employees/import` | `EMPLOYEE_IMPORT` et les écritures de la création ; colonne Salaire seulement avec `EMPLOYEE_REMUNERATION_WRITE` ; créer une fonction ou un chantier inconnu, après confirmation : `FUNCTION_WRITE`, `CHANTIER_WRITE` ; réactiver un chantier clôturé : `CHANTIER_WRITE` |
| `GET /employees/import/modele` | `EMPLOYEE_IMPORT` (6 colonnes sans `EMPLOYEE_REMUNERATION_WRITE`, 7 avec) |
| `POST /employees/import/cnss/analyse`, `POST /employees/import/cnss`, `GET /employees/import/cnss/modele/prerempli` | `EMPLOYEE_CNSS_IMPORT` et `EMPLOYEE_CNSS_WRITE` ; `GET /employees/import/cnss/modele` (modèle vide) : `EMPLOYEE_CNSS_IMPORT` |
| `PUT /employees/{id}/periodes/declaration-cnss` | `EMPLOYEE_UPDATE` et `EMPLOYEE_CNSS_WRITE` (KAN-366) |
| `POST /employees/import/domiciliation` et `/analyse` | `EMPLOYEE_BANQUE_IMPORT` et `EMPLOYEE_BANQUE_WRITE` (détail dans [Banque](../banque/droits.md)) |
| `POST /employees/{id}/domiciliation-salaire` | `DOCUMENT_ADMIN_EDITER`, `EMPLOYEE_READ` et `EMPLOYEE_BANQUE_READ` ; la civilité choisie ne reste sur la fiche qu'avec `EMPLOYEE_UPDATE` et `EMPLOYEE_IDENTITE_WRITE`, le destinataire sur la banque qu'avec `BANQUE_WRITE` (KAN-358) |
| `GET /employees/import/statuts/modele`, `POST /employees/import/statuts/analyse`, `POST /employees/import/statuts` | `EMPLOYEE_SORTIE` |
| `POST /employees/{id}/attestation-travail`, `POST /employees/{id}/certificat-travail` | `DOCUMENT_ADMIN_EDITER`, `EMPLOYEE_READ` et `EMPLOYEE_CNSS_READ` ; même règle pour la civilité (KAN-356) |

**Un document ne révèle rien que l'utilisateur ne puisse lire sur la fiche** (décision du 2026-12-22, KAN-358) :
l'attestation et le certificat impriment la CNSS et demandent sa lecture, la lettre imprime la banque et le RIB et demande la leur. Un rôle qui
délivre ces documents sans la lecture correspondante **perd l'accès au document** tant qu'on ne lui ajoute pas ce droit
dans `/admin/roles`. Avec les rôles livrés, `PAIE_MANAGER` garde l'attestation et le certificat, et perd la lettre.

Les assistants Paie et Heures supplémentaires, et la paie quand elle crée ou efface un départ, suivent ces mêmes droits
([domaine Paie](../paie/index.md), KAN-335).

## Frontend

| Élément | Condition |
|---|---|
| Lien sidebar « Employés », routes `/employees` et `/employees/:id` | `EMPLOYEE_READ` |
| Route `/employees/new`, bouton « Nouvel employé » | `EMPLOYEE_CREATE` et les écritures de la création |
| Route `/employees/:id/edit`, boutons « Modifier » | `EMPLOYEE_UPDATE` ; dans le formulaire, chaque groupe est grisé sans son écriture et masqué sans sa lecture |
| Boutons « Importer » et « Modèle Excel » | `EMPLOYEE_IMPORT` et les écritures de la création |
| Bouton « Importer les déclarations CNSS » | `EMPLOYEE_CNSS_IMPORT` et `EMPLOYEE_CNSS_WRITE` |
| Colonne Salaire, badge et filtre « À compléter », ligne Salaire de la fiche | `EMPLOYEE_REMUNERATION_READ` |
| Colonnes Banque et RIB du tableau | `EMPLOYEE_BANQUE_READ` |
| Colonne Date de naissance (et âge) du tableau | `EMPLOYEE_PERSONNEL_READ` |
| Colonnes CNSS du tableau (matricule, début et fin de déclaration) | `EMPLOYEE_CNSS_READ`, sauf pour le rôle `PAIE_MANAGER` (KAN-368, ci-dessous) |
| Colonnes Mois et Motif de sortie du tableau | `EMPLOYEE_READ`, sauf pour le rôle `CHARGE_RH` (KAN-368) |
| Âge de la fiche | `EMPLOYEE_PERSONNEL_READ` ; CNSS de la fiche : `EMPLOYEE_CNSS_READ` |
| Parcours de paie dans la fiche | `EMPLOYEE_REMUNERATION_READ` et `PAIE_READ` |
| Liens sidebar et routes « Entrants » (`/entrants`…) et « STC / Sortie » (`/sorties`…) | `ENTRANT_READ`, `SORTIE_READ` ; boutons « Exporter en PDF » : `ENTRANT_EXPORT`, `SORTIE_EXPORT` |
| Lien sidebar et route « Cycles d'emploi » (`/cycles`) | `CYCLE_READ` ; bouton « Exporter en Excel » : `CYCLE_EXPORT` ; lien vers la fiche : `EMPLOYEE_READ` |
| Section « Périodes d'emploi » de la fiche | `EMPLOYEE_READ` ; bouton « Compléter les dates CNSS » : `EMPLOYEE_UPDATE` et `EMPLOYEE_CNSS_WRITE` |
| Filtre « Dates CNSS à compléter » de l'écran Cycles d'emploi | `EMPLOYEE_CNSS_READ` (ignoré par le serveur sans lui) |
| Montants des cartes, de l'analytique et des listes Entrants et STC / Sortie | `EMPLOYEE_REMUNERATION_READ` |
| Analytique Employés : masses et tranches de salaire | `PAIE_READ` et `EMPLOYEE_REMUNERATION_READ` ; « Mouvements mois par mois » (décomptes sans montant) : `PAIE_READ` seul |
| Bouton « Exporter » de la page Employés (menu : liste des employés en Excel avec `EMPLOYEE_READ`, Mouvements du mois en PDF, CNSS à déclarer en Excel) et « Exporter en PDF » | `EMPLOYEE_EXPORT` (CNSS à déclarer : aussi la lecture CNSS) |
| Type « Statuts de sortie » de l'assistant « Importer » | `EMPLOYEE_SORTIE` |
| Bouton « Sortie » (liste, fiche d'un employé en poste) et « Rétablir en poste » (fiche d'un employé sorti) | `EMPLOYEE_SORTIE` |
| Bouton « Supprimer » (liste) | `EMPLOYEE_DELETE` |
| Lien sidebar « Documents » et route `/documents` (attestation, certificat de travail, domiciliation) | `DOCUMENT_ADMIN_EDITER` + `EMPLOYEE_READ` ; sans `EMPLOYEE_CNSS_READ` (attestation, certificat) ou `EMPLOYEE_BANQUE_READ` (lettre), la page dit quel droit demander et n'affiche pas le formulaire |

## Rôles (révision `0016_droits_employes`)

La révision crée les 17 nouvelles permissions, convertit les rôles et les refus individuels, puis retire
`EMPLOYEE_WRITE` (journal : `PERMISSION_CREATION`, `ROLE_MODIFICATION`, `PERMISSION_SUPPRESSION`) :

| Rôle | Droits Employés |
|---|---|
| `SYSTEM_ADMIN` | tout |
| `PAIE_MANAGER` | tout sauf `EMPLOYEE_DELETE` |
| `CHARGE_RH` | toute la gestion des fiches (actions et groupes, imports compris) sans `EMPLOYEE_DELETE` ni la Rémunération ; ni la Paie ni les Heures sup. depuis `0030_charge_rh_sans_paie` (KAN-358) : il ne connaît les salaires par aucun écran |
| les trois rôles | Entrants et STC / Sortie (lecture et export), la Carte (`CARTE_READ`) et les documents administratifs (`DOCUMENT_ADMIN_EDITER`) |
| autres rôles | équivalents de leurs anciens droits : lectures Personnel et CNSS avec `EMPLOYEE_READ`, lecture Rémunération avec `EMPLOYEE_READ` et `PAIE_READ`, gestion avec `EMPLOYEE_WRITE`, écriture Rémunération avec `EMPLOYEE_WRITE` et `PAIE_WRITE`, import CNSS avec `EMPLOYEE_IMPORT`, lecture d'Entrants et STC / Sortie avec `EMPLOYEE_READ`, leur export avec `EMPLOYEE_EXPORT` |

Les droits restent administrables ensuite via `/admin/roles`.

## Colonnes du tableau, par rôle

Choix du propriétaire du 2026-12-22 (KAN-368) :

| Champs | Administrateur | Gestionnaire de paie | Chargé RH |
|---|---|---|---|
| Nom et prénom, civilité, CIN, date de naissance et âge, date d'embauche, ancienneté, fonction, chantier, équipe, statut | oui | oui | oui |
| Mois et motif de sortie | oui | oui | non |
| Salaire et son type (par jour ou par mois) | oui | oui | non |
| Banque, RIB | oui | non | oui |
| Matricule CNSS, début et fin de déclaration CNSS | oui | non | oui |

Les mêmes règles valent dans les trois vues : les Cartes ne montrent d'une personne que son nom, son chantier, sa fonction, son
équipe et son statut, l'Analytique ne montre que des nombres, et le dossier « CNSS à déclarer », au-dessus des trois vues, n'est
pas proposé au gestionnaire de paie.

Ces colonnes suivent les droits de lecture des groupes, avec deux exceptions
(`COLONNES_MASQUEES`, `employee-droits.ts`) : `PAIE_MANAGER` détient `EMPLOYEE_CNSS_READ`, nécessaire à l'attestation et au
certificat de travail, mais le tableau ne lui montre pas la CNSS ; `CHARGE_RH` enregistre les sorties, mais le tableau ne lui
en montre ni le mois ni le motif. C'est un choix d'affichage des vues, pas un retrait de droit : la fiche montre toujours
ces données. Qui a plusieurs rôles voit les colonnes de chacun. La Direction n'ouvre pas l'écran Employés.

## Note — sélecteurs du formulaire

Le formulaire d'un employé interroge `/functions/search`, `/chantiers/search` et `/equipes/search` :
saisir un employé demande donc aussi `FUNCTION_READ`, `CHANTIER_READ` et `EQUIPE_READ`.
Les changements de salaire restent visibles dans l'historique d'audit (`AUDIT_READ`).
