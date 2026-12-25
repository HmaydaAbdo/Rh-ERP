---
title: "RBAC — Catalogue des permissions"
sidebar_position: 13
---

> Qui a le droit de faire quoi. Ce fichier donne la vue d'ensemble (les permissions, les rôles de départ,
> la matrice endpoint ↔ permission). Le détail par domaine, avec les guards et boutons du frontend, est dans
> le dossier documentaire du domaine. Le fonctionnement du modèle (rôles, refus individuels, jetons) est dans
> [../auth/README.md](../auth/index.md), sa conception dans `conventions/security.md`.

| Domaine | Fichier détaillé |
|---|---|
| Fonction | [function.md](../function/droits.md) |
| Chantier | [chantier.md](../chantier/droits.md) |
| Équipe | [Dossier Équipe — autorisations](../equipe/index.md#permissions) |
| Employé | [employee.md](../employee/droits.md) |
| Paie (et rapport) | [paie.md](../paie/droits.md) |
| Auth (comptes, rôles) | [auth.md](../auth/droits.md) |
| Accueil | [accueil.md](../accueil/droits.md) |
| Paramètres | [parametre.md](../parametre/droits.md) |
| Audit (journal, historique) | [audit.md](../audit/droits.md) |
| Carte des chantiers | [carte.md](../chantier/droits-carte.md) |

---

## Principes

- **Une permission = une action sur un domaine** : `DOMAINE_ACTION`. Le catalogue est **fixe** (créé par
  migration) ; seule l'attribution aux rôles est administrable.
- **Chaque endpoint** déclare sa permission (`Depends(exiger('X'))`) (sauf les endpoints publics d'`/auth`).
  Un endpoint sans permission explicite est un défaut : `test_auth_acces.py` le détecte.
- **La suppression est une permission** (`*_DELETE`), jamais un rôle codé en dur.
- **Refus individuel > rôles** : une permission refusée à un utilisateur l'est quels que soient ses rôles.
- **Aucune règle ne s'appuie sur un nom de rôle**, sauf la protection du
  rôle `SYSTEM_ADMIN` contre la suppression.
- **Chaque refus `403` est journalisé** (événement `ACCES_REFUSE`, voir [../audit/README.md](../audit/index.md)) : un écran ne
  doit jamais appeler une route que son utilisateur n'a pas le droit d'appeler.
- **Le frontend masque** ce que l'utilisateur ne peut pas faire (menu, routes, boutons), mais la sécurité réelle
  est celle du backend.
- Les permissions voyagent dans le jeton d'accès (15 minutes par défaut, durée réglable) : un changement de droits s'applique au prochain
  rafraîchissement de l'utilisateur concerné.

---

## Catalogue des permissions

| Domaine | Permission | Action autorisée | Migration |
|---|---|---|---|
| Chantier | `CHANTIER_READ` | Consulter la liste et le détail | V4 |
| | `CHANTIER_WRITE` | Créer, modifier | V4 |
| | `CHANTIER_DELETE` | Supprimer | V4 |
| | `CHANTIER_SYNC` | Déclencher la synchronisation avec l'ERP | V4 |
| Employé | `EMPLOYEE_READ` | Consulter | V4 |
| | `EMPLOYEE_CREATE` · `EMPLOYEE_UPDATE` · `EMPLOYEE_SORTIE` · `EMPLOYEE_REEMBAUCHE` | Créer, modifier, sortie, réembaucher | `0016_droits_employes` (KAN-338, remplace `EMPLOYEE_WRITE`) |
| | `EMPLOYEE_IDENTITE_WRITE` · `EMPLOYEE_EMPLOI_WRITE` · `EMPLOYEE_PERSONNEL_READ/WRITE` · `EMPLOYEE_REMUNERATION_READ/WRITE` · `EMPLOYEE_CNSS_READ/WRITE` | Lecture et écriture par groupe de champs ([droits Employé](../employee/droits.md)) | `0016_droits_employes` |
| | `EMPLOYEE_SORTIE_READ` | Voir le mois et le motif de sortie d'un employé (vues, fiche, export, assistant) ; à tout rôle qui consulte les employés, sauf `CHARGE_RH` | `0032_droits_sortie_documents` (KAN-368) |
| | `EMPLOYEE_CNSS_IMPORT` | Importer les déclarations CNSS | `0016_droits_employes` |
| | `ENTRANT_READ` · `ENTRANT_EXPORT` · `SORTIE_READ` · `SORTIE_EXPORT` | Écrans Entrants et STC / Sortie : consulter, exporter en PDF | `0016_droits_employes` |
| | `CYCLE_READ` · `CYCLE_EXPORT` | Écran Cycles d'emploi : consulter, exporter en Excel (donnés aux rôles qui ont la même action sur les sorties) | `0019_departs_dates_embauche` |
| | `EMPLOYEE_DELETE` | Supprimer | V4 |
| | `EMPLOYEE_IMPORT` | Importer depuis Excel (et télécharger le modèle) | V4 |
| | `EMPLOYEE_EXPORT` | Exporter la liste des employés en Excel (KAN-356) et générer le PDF « Mouvements du mois » de l'écran Employés (les PDF des écrans Entrants et STC / Sortie ont leurs propres permissions depuis `0016`) ; accordée à `SYSTEM_ADMIN` et aux rôles qui ont `PAIE_EXPORT` | V5 (`0005_permission_employee_export`) |
| | `DOCUMENT_ADMIN_EDITER` | Ouvrir la rubrique Documents administratifs ; accordée à `SYSTEM_ADMIN` et `CHARGE_RH`, puis à `PAIE_MANAGER` (`0016`) | `0012_documents_administratifs` (KAN-320) |
| | `DOCUMENT_TRAVAIL_EDITER` | Éditer l'attestation et le certificat de travail, qui impriment la CNSS, sans la voir ailleurs ; aux rôles qui les délivraient déjà | `0032_droits_sortie_documents` (KAN-368) |
| Fonction | `FUNCTION_READ` | Consulter | V4 |
| | `FUNCTION_WRITE` | Créer, modifier | V4 |
| | `FUNCTION_DELETE` | Supprimer | V4 |
| | `FUNCTION_IMPORT` | Importer depuis Excel (et télécharger le modèle) | V4 |
| Paie | `PAIE_READ` | Consulter les bulletins, lister les équipes d'un chantier | V4 |
| | `PAIE_WRITE` | Créer, modifier un bulletin | V4 |
| | `PAIE_DELETE` | Supprimer **un** bulletin | V4 |
| | `PAIE_PURGE` | Supprimer **en groupe** : un mois, un chantier ou une équipe d'un coup (séparation des pouvoirs : elle n'est pas contenue dans `PAIE_DELETE`) | V15 |
| | `PAIE_IMPORT` | Importer depuis Excel (et télécharger le modèle) | V4 |
| | `PAIE_EXPORT` | Exporter en Excel et générer le rapport PDF | V4 |
| | `PAIE_RESTORE` | Restaurer un groupe de bulletins depuis le journal d'audit | V17 |
| Heures supplémentaires | `HEURES_SUP_READ` | Consulter les heures, montants, STC et forfaits (avec `PAIE_READ`) | V40 |
| | `HEURES_SUP_IMPORT` | Importer les heures supplémentaires et saisir les forfaits | V40 |
| Équipe | `EQUIPE_READ` | Consulter | V9 |
| | `EQUIPE_WRITE` | Créer, modifier | V9 |
| | `EQUIPE_DELETE` | Supprimer | V9 |
| | `EQUIPE_IMPORT` | Importer depuis Excel (et télécharger le modèle) | V32 |
| Administration | `USER_MANAGE` | Gérer les comptes (création, rôles, refus individuels, mot de passe) | V4 |
| | `ROLE_MANAGE` | Gérer les rôles et consulter le catalogue des permissions | V4 |
| Paramètres | `PARAMETRE_READ` | Consulter les valeurs et métadonnées des paramètres de fonctionnement | V16 |
| | `PARAMETRE_WRITE` | Modifier les valeurs des paramètres de fonctionnement | V16 |
| Carte | `CARTE_READ` | Consulter la carte des chantiers (distincte de `CHANTIER_READ`) ; ouverte à `SYSTEM_ADMIN`, `PAIE_MANAGER`, `CHARGE_RH` et `DIRECTION` (`0016`) | V28 |
| Assistant IA | `IA_UTILISER` | Obtenir le jeton délégué de l'assistant IA et faire appeler les outils MCP en son nom ; relue à chaque appel ([ia.md](../../ia/vue-d-ensemble.md)) | V36 |
| Audit | `AUDIT_READ` | Consulter le journal d'audit et l'historique des enregistrements (données personnelles et montants : réservée à l'administrateur à l'installation) | V12 |

### Dépendances entre permissions

Certains écrans appellent plusieurs domaines ; un rôle doit alors porter **toutes** les permissions concernées :

| Pour… | Il faut aussi… | Pourquoi |
|---|---|---|
| Saisir un bulletin (`PAIE_WRITE`) | `EMPLOYEE_READ`, `FUNCTION_READ`, `CHANTIER_READ`, `EQUIPE_READ` | Les sélecteurs interrogent les domaines concernés; contrat Équipe dans le [dossier Équipe](../equipe/index.md#permissions) |
| Filtrer la liste Paie par fonction, chantier ou équipe | `FUNCTION_READ`, `CHANTIER_READ`, `EQUIPE_READ` | **Sans la permission correspondante, le sélecteur n'est pas proposé**; voir le contrat Équipe dans le [dossier Équipe](../equipe/index.md#permissions) |
| Voir le bouton « Historique » d'un bulletin ou d'un employé | `AUDIT_READ` | Il appelle `/logs/historique/...` |
| Saisir un employé (`EMPLOYEE_CREATE`, `EMPLOYEE_UPDATE`) | `FUNCTION_READ`, `CHANTIER_READ` | Sélecteurs fonction et chantier |
| Associer un employé à un compte (`USER_MANAGE`) | `EMPLOYEE_READ` | Sélecteur d'employé |
| Exporter (`PAIE_EXPORT`) | `PAIE_READ` | L'assistant d'export lit les mois, chantiers et tableaux matériel (`/paie/periodes`, `/paie/chantiers`, `/paie/materiel`) |
| Importer (Paie, Employé) | Aucune | Les référentiels sont résolus par le serveur (appels de service, pas HTTP) |
| Importer Heures supplémentaires (`HEURES_SUP_IMPORT`) | `PAIE_READ`, `EMPLOYEE_READ`, `CHANTIER_READ` ; pour corriger/créer une fiche : `EMPLOYEE_UPDATE` | Le wizard lit le mois de paie, les employés et le chantier ; la fonction vient du fichier et suit la correction de l'import Paie |

---

## Rôles de départ

| Rôle | Permissions |
|---|---|
| `SYSTEM_ADMIN` | Les 32 |
| `PAIE_MANAGER` | Les 24 permissions métier (tout sauf `USER_MANAGE`, `ROLE_MANAGE`, `AUDIT_READ`, `CARTE_READ`, `IA_UTILISER`, `PAIE_RESTORE` et `PARAMETRE_*`) ; depuis `0016_droits_employes` : tous les droits Employés sauf `EMPLOYEE_DELETE`, plus `CARTE_READ` et `DOCUMENT_ADMIN_EDITER` ; depuis `0032_droits_sortie_documents` : sans la CNSS (`EMPLOYEE_CNSS_READ/WRITE/IMPORT`), avec `DOCUMENT_TRAVAIL_EDITER` |
| `DIRECTION` (V28) | `CARTE_READ` seulement ; le Président et les directeurs |
| `CHARGE_RH` (révision `0010_role_charge_rh`) | Consultation seule, pour le chargé RH du département RH : `EMPLOYEE_READ`, `FUNCTION_READ`, `CHANTIER_READ`, `EQUIPE_READ`, `PAIE_READ`, `HEURES_SUP_READ`, `EMPLOYEE_EXPORT`, `PAIE_EXPORT`, `ACCUEIL_READ`, `ACCUEIL_WRITE`, `IA_UTILISER`, puis `DOCUMENT_ADMIN_EDITER` (révision `0012`, impression des documents administratifs) ; aucune écriture, aucun import, aucune suppression, ni administration, audit, paramètres ou carte (décision du propriétaire, 2026-11-25). Depuis `0016_droits_employes` (2026-12-04, KAN-338) : la gestion des fiches Employés sans suppression ni rémunération, Entrants et STC / Sortie, et `CARTE_READ`. Depuis `0030_charge_rh_sans_paie` (2026-12-22, KAN-358), le rôle n'a plus aucun droit `PAIE_*` ni `HEURES_SUP_*` : le chargé RH ne connaît pas les salaires. La révision `0010` crée aussi le compte de la personne chargée RH, sans mot de passe utilisable : elle choisit le sien par « Mot de passe oublié » |

D'autres rôles se créent depuis l'écran **Rôles** (`/admin/roles`), sans toucher au code.

---

## Matrice endpoint ↔ permission

Table de référence de `test_auth_acces.py` (`PERMISSIONS_ATTENDUES`) : toute modification doit être répercutée
dans ce test, dans ce tableau et dans le fichier du domaine.

| Domaine | Méthode et route | Permission |
|---|---|---|
| Fonction | `POST /functions` · `PUT /functions/{id}` | `FUNCTION_WRITE` |
| | `GET /functions/{id}` · `POST /functions/search` | `FUNCTION_READ` |
| | `DELETE /functions/{id}` | `FUNCTION_DELETE` |
| | `POST /functions/import` · `GET /functions/import/modele` | `FUNCTION_IMPORT` |
| Chantier | `POST /chantiers` · `PUT /chantiers/{id}` · `PUT /chantiers/{id}/statut` | `CHANTIER_WRITE` |
| | `GET /chantiers/{id}` · `POST /chantiers/search` | `CHANTIER_READ` |
| | `DELETE /chantiers/{id}` | `CHANTIER_DELETE` |
| | `POST /chantiers/sync` | `CHANTIER_SYNC` |
| Carte | `GET /chantiers/carte` | `CARTE_READ` |
| Équipe | `POST /equipes/import` · `GET /equipes/import/modele` | `EQUIPE_IMPORT` |
| | Voir les autres routes dans le [dossier Équipe](../equipe/index.md#permissions) | `EQUIPE_READ` · `EQUIPE_WRITE` · `EQUIPE_DELETE` |
| Employé | `POST /employees` · `PUT /employees/{id}` | `EMPLOYEE_CREATE` / `EMPLOYEE_UPDATE` et l'écriture de chaque groupe ([droits Employé](../employee/droits.md)) |
| | `GET /employees/{id}` · `POST /employees/search` | `EMPLOYEE_READ` |
| | `DELETE /employees/{id}` | `EMPLOYEE_DELETE` |
| | `POST /employees/import` | `EMPLOYEE_IMPORT` et les écritures de la création ; `POST /employees/import/cnss` et `/employees/import/cnss/analyse` : `EMPLOYEE_CNSS_IMPORT` et `EMPLOYEE_CNSS_WRITE` ; `/employees/import/statuts` (modèle, analyse, confirmation) : `EMPLOYEE_SORTIE` |
| | `GET /employees/import/modele` | `EMPLOYEE_IMPORT` |
| Paie | `POST /paie` · `PUT /paie/{id}` | `PAIE_WRITE` |
| | `GET /paie/{id}` · `POST /paie/search` · `GET /paie/periodes` · `GET /paie/chantiers` · `GET /paie/materiel` | `PAIE_READ` |
| | `DELETE /paie/{id}` | `PAIE_DELETE` |
| | `POST /paie/suppression` (suppression en groupe) | `PAIE_PURGE` |
| | `POST /paie/import` · `GET /paie/import/modele` | `PAIE_IMPORT` |
| | `POST /paie/export` · `POST /paie/report/pdf` | `PAIE_EXPORT` |
| Utilisateurs | `POST /users/search`, `GET /users/{id}`, `POST /users`, `PUT /users/{id}`, `PUT /users/{id}/permissions-refusees`, `POST /users/{id}/reset-password` | `USER_MANAGE` |
| Rôles | `POST /roles/search`, `GET /roles/{id}`, `POST /roles`, `PUT /roles/{id}`, `DELETE /roles/{id}`, `GET /permissions` | `ROLE_MANAGE` pour les rôles ; `ROLE_MANAGE` ou `USER_MANAGE` pour le catalogue |
| Accueil | `GET /accueil` | `ACCUEIL_READ` |
| | `PUT /accueil` · `DELETE /accueil` | `ACCUEIL_WRITE` |
| | `GET` · `PUT` · `DELETE /accueil/utilisateurs/{id}` | `ACCUEIL_ADMIN` |
| Paramètres | `GET /parametres` | `PARAMETRE_READ` |
| | `PUT /parametres/{id}` | `PARAMETRE_WRITE` |
| Audit | `POST /logs/search`, `GET /logs/{id}`, `GET /logs/{id}/details`, `GET /logs/historique/{entite}/{id}` | `AUDIT_READ` |
| Auth publique | `POST /auth/login`, `/auth/refresh`, `/auth/forgot-password`, `/auth/reset-password`, `GET /auth/password-policy` | Aucune |
| Auth connecté | `GET /auth/me`, `POST /auth/logout` | Jeton valide |
| Supervision | `GET /health` | Aucune |
| | Documentation (`/docs`, `/openapi.json`) | Aucune **si la documentation est allumée** (développement) ; éteinte par défaut, ces routes exigent un jeton |
| | `GET /metrics` | Interne : non relayé par nginx |

---

## Ajouter une permission ou un endpoint

1. **Révision Alembic** qui insère la permission (code, description) et l'attribue aux rôles concernés
   (voir `V9__seed_equipe_permissions.sql` dans `api/src/staport/migrations/base_v44` pour un exemple).
2. `dependencies=[Depends(exiger("…"))]` sur chaque route du routeur.
3. Ligne dans `PERMISSIONS_ATTENDUES` de `test_auth_acces.py` (le test échoue sinon).
4. Côté frontend : `permissionGuard` sur les routes, `canXxx()` sur les boutons, entrée dans `NAV_ITEMS` si
   c'est un écran.
5. Mettre à jour le fichier du domaine, ce catalogue et la section « Dépendances entre permissions ».
