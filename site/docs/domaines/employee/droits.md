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
| Éditer l'attestation et le certificat de travail (KAN-368) | `DOCUMENT_TRAVAIL_EDITER`, avec `DOCUMENT_ADMIN_EDITER` et `EMPLOYEE_READ` |

### Groupes de champs

| Groupe | Champs | Lecture | Écriture |
|---|---|---|---|
| Identité | nom et prénom, CIN, civilité | comprise dans `EMPLOYEE_READ` | `EMPLOYEE_IDENTITE_WRITE` |
| Emploi | date d'embauche, fonction, chantier, équipe, statut | comprise dans `EMPLOYEE_READ` | `EMPLOYEE_EMPLOI_WRITE` |
| Données personnelles | date de naissance (et l'âge qui en découle) | `EMPLOYEE_PERSONNEL_READ` | `EMPLOYEE_PERSONNEL_WRITE` |
| Rémunération | salaire, type de salaire | `EMPLOYEE_REMUNERATION_READ` | `EMPLOYEE_REMUNERATION_WRITE` |
| CNSS | matricule, début de déclaration, fin de déclaration de chaque période terminée | `EMPLOYEE_CNSS_READ` | `EMPLOYEE_CNSS_WRITE` |
| Banque et RIB | banque, RIB | `EMPLOYEE_BANQUE_READ` | `EMPLOYEE_BANQUE_WRITE` |
| Sortie | mois et motif de la dernière sortie, et de chaque période terminée | `EMPLOYEE_SORTIE_READ` | l'action `EMPLOYEE_SORTIE` |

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
  payé le mois précédent et absent du fichier), confirmés par le gestionnaire de paie un par un ou en lot) ; elle n'est jamais bloquée : une sortie déjà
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
| `POST /employees/export` | `EMPLOYEE_EXPORT` et `EMPLOYEE_READ` (une colonne par champ lisible : naissance, rémunération, CNSS, banque et sortie demandent la lecture de leur groupe ; colonnes dans l'ordre des thèmes du tableau) |
| `POST /employees/regroupements` | `EMPLOYEE_READ` |
| `POST /employees/analytique` | `EMPLOYEE_READ` (âges : `EMPLOYEE_PERSONNEL_READ`) |
| `GET /employees/{id}/periodes` | `EMPLOYEE_READ` (dates CNSS : `EMPLOYEE_CNSS_READ` ; mois et motif de sortie : `EMPLOYEE_SORTIE_READ`) |
| `GET /employees/{id}/dossier-travail` | `DOCUMENT_ADMIN_EDITER`, `EMPLOYEE_READ` et `DOCUMENT_TRAVAIL_EDITER` : la fiche et les périodes, CNSS et sortie comprises, pour les pages Attestation et Certificat |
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
| `PUT /employees/{id}/periodes/declaration-cnss` | `EMPLOYEE_UPDATE` et `EMPLOYEE_CNSS_WRITE` (KAN-366) ; la période se désigne par son mois de sortie ou par son `numero` |
| `POST /employees/import/domiciliation` et `/analyse` | `EMPLOYEE_BANQUE_IMPORT` et `EMPLOYEE_BANQUE_WRITE` (détail dans [Banque](../banque/droits.md)) |
| `POST /employees/{id}/domiciliation-salaire` | `DOCUMENT_ADMIN_EDITER`, `EMPLOYEE_READ` et `EMPLOYEE_BANQUE_READ` ; la civilité choisie ne reste sur la fiche qu'avec `EMPLOYEE_UPDATE` et `EMPLOYEE_IDENTITE_WRITE`, le destinataire sur la banque qu'avec `BANQUE_WRITE` (KAN-358) |
| `GET /employees/import/statuts/modele`, `POST /employees/import/statuts/analyse`, `POST /employees/import/statuts` | `EMPLOYEE_SORTIE` |
| `POST /employees/{id}/attestation-travail`, `POST /employees/{id}/certificat-travail` | `DOCUMENT_ADMIN_EDITER`, `EMPLOYEE_READ` et `DOCUMENT_TRAVAIL_EDITER` ; même règle pour la civilité (KAN-356) |

**Chaque document a le droit qui convient à ce qu'il imprime** (décisions du 2026-12-22, KAN-358 puis KAN-368) :

- la lettre de domiciliation imprime la banque et le RIB et demande leur lecture ;
- l'attestation et le certificat de travail impriment le matricule et les dates CNSS, avec leur propre droit
  (`DOCUMENT_TRAVAIL_EDITER`) : on peut les délivrer sans voir la CNSS dans le tableau, la fiche ni l'export. C'est le cas du
  gestionnaire de paie. Leurs deux pages montrent donc, avant l'impression, ce que le document portera ; compléter une date
  qui manque demande toujours `EMPLOYEE_CNSS_WRITE`.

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
| Colonnes CNSS du tableau (matricule, début et fin de déclaration) | `EMPLOYEE_CNSS_READ` ; dossier « CNSS à déclarer » au-dessus des trois vues : idem |
| Colonnes Mois et Motif de sortie du tableau, ligne « Sortie en … » des périodes de la fiche | `EMPLOYEE_SORTIE_READ` |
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
| Lien sidebar « Documents » et route `/documents` (attestation, certificat de travail, domiciliation) | `DOCUMENT_ADMIN_EDITER` + `EMPLOYEE_READ` ; sans `DOCUMENT_TRAVAIL_EDITER` (attestation, certificat) ou `EMPLOYEE_BANQUE_READ` (lettre), la page dit quel droit demander et n'affiche pas le formulaire |

## Administrer les droits : par rôle, par personne

Aucune règle ne vise un rôle dans le code : ce que chacun voit et fait vient de ses permissions, que l'administrateur change
sans développement ni livraison.

| Besoin | Où | Effet |
|---|---|---|
| Ajouter ou retirer un droit à **un rôle** | Administration, Rôles (`/admin/roles`, `ROLE_MANAGE`) | Pour toutes les personnes qui ont ce rôle |
| Retirer un droit à **une personne** | Administration, Utilisateurs (`/admin/users`, `USER_MANAGE`) : refus individuel | Pour elle seule, même si un de ses rôles le donne |
| Ajouter un droit à **une personne** | Utilisateurs : lui donner un rôle qui le porte (au besoin un rôle créé pour cela) | Il n'existe pas d'ajout individuel sans rôle |

Qui a plusieurs rôles cumule leurs droits, moins ses refus. Un changement s'applique au renouvellement de la session (quinze
minutes au plus par défaut) et se lit dans le journal d'audit.

### Ce que chaque rôle livré voit d'un employé

Choix du propriétaire du 2026-12-22 (KAN-368), posé par la révision `0032_droits_sortie_documents`. Il vaut partout où la fiche
est lue : les trois vues (Tableau, Cartes, Analytique), la fiche, l'export Excel et l'assistant IA.

| Thème | Champs | Permission de lecture | Administrateur | Gestionnaire de paie | Chargé RH |
|---|---|---|---|---|---|
| Identité | CIN, nom et prénom, civilité | `EMPLOYEE_READ` | oui | oui | oui |
| Identité | date de naissance, âge | `EMPLOYEE_PERSONNEL_READ` | oui | oui | oui |
| Emploi | chantier, fonction, équipe, statut, date d'embauche, ancienneté | `EMPLOYEE_READ` | oui | oui | oui |
| CNSS | matricule, début et fin de déclaration | `EMPLOYEE_CNSS_READ` | oui | **non** | oui |
| Paiement | salaire et son type | `EMPLOYEE_REMUNERATION_READ` | oui | oui | **non** |
| Paiement | banque, RIB | `EMPLOYEE_BANQUE_READ` | oui | **non** | oui |
| Sortie | motif, mois | `EMPLOYEE_SORTIE_READ` | oui | oui | **non** |

- La Direction n'ouvre pas l'écran Employés.
- Les Cartes ne montrent d'une personne que son nom, son chantier, sa fonction, son équipe et son statut ; l'Analytique ne
  montre que des nombres.
- L'ancienneté d'un employé sorti s'arrête à son mois de sortie. Le serveur la calcule : elle reste juste pour qui ne voit
  pas ce mois.
- **Écrans qui ont leur propre permission** : STC / Sortie (`SORTIE_READ`), Cycles d'emploi (`CYCLE_READ`), le PDF
  « Mouvements du mois » (`EMPLOYEE_EXPORT`), « Réembaucher » (`EMPLOYEE_REEMBAUCHE`) et le certificat de travail montrent les
  départs, puisque c'est leur objet. Avec les rôles livrés, le Chargé RH les ouvre encore ; retirer la permission de l'écran
  suffit à le lui fermer.

### Ce que chaque rôle livré peut faire

| Rôle | Droits Employés |
|---|---|
| `SYSTEM_ADMIN` | tout |
| `PAIE_MANAGER` | tout sauf `EMPLOYEE_DELETE`, la CNSS (lire, écrire, importer) et la banque ; il délivre l'attestation et le certificat de travail, pas la lettre de domiciliation |
| `CHARGE_RH` | toute la gestion des fiches (actions, groupes, imports) sans `EMPLOYEE_DELETE`, la Rémunération ni la lecture de la sortie ; ni la Paie ni les Heures sup. (`0030_charge_rh_sans_paie`, KAN-358) ; il délivre les trois documents |
| les trois rôles | Entrants et STC / Sortie (lecture et export), la Carte (`CARTE_READ`) et la rubrique Documents (`DOCUMENT_ADMIN_EDITER`) |
| rôles créés dans l'administration | inchangés ; `0032` leur donne la lecture de la sortie s'ils consultent les employés, et l'édition de l'attestation et du certificat s'ils les délivraient déjà |

### Révisions qui ont posé ces droits

| Révision | Effet |
|---|---|
| `0016_droits_employes` | Crée les permissions par action et par groupe, convertit rôles et refus individuels, retire `EMPLOYEE_WRITE` |
| `0027_banques_et_rib` | Banque et RIB : administrateur et Chargé RH |
| `0030_charge_rh_sans_paie` | Retire la Paie et les Heures sup. au Chargé RH |
| `0032_droits_sortie_documents` | Crée `EMPLOYEE_SORTIE_READ` et `DOCUMENT_TRAVAIL_EDITER` ; retire la CNSS au gestionnaire de paie ; un compte à qui la CNSS ou les documents étaient refusés ne gagne pas le nouveau droit |

## Note — sélecteurs du formulaire

Le formulaire d'un employé interroge `/functions/search`, `/chantiers/search` et `/equipes/search` :
saisir un employé demande donc aussi `FUNCTION_READ`, `CHANTIER_READ` et `EQUIPE_READ`.
Les changements de salaire restent visibles dans l'historique d'audit (`AUDIT_READ`).
