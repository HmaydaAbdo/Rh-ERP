---
title: "Modèle de données"
sidebar_position: 3
---

:::note Page reprise de l'ancien dossier docs
Mis à jour à la clôture d'E2 (KAN-245) : le schéma est créé par Alembic (FastAPI, SQLAlchemy). Les révisions `V*` du tableau des migrations sont les scripts SQL de base, rejoués par la révision de base ; le comportement fait foi dans le code, le suivi dans Jira.
:::

> Schéma PostgreSQL complet, tel que créé par les migrations Alembic (`api/src/staport/migrations/versions` : `0001_base_v44` rejoue les scripts V1 à V44 de `api/src/staport/migrations/base_v44`).
> Le détail colonne par colonne de chaque domaine métier est dans son README (`docs/<domaine>/README.md`) ;
> ce document donne la vue d'ensemble, les contraintes d'intégrité et l'historique des migrations.

---

## Schéma

```mermaid
erDiagram
  FONCTION ||--o{ EMPLOYE : "occupe"
  BANQUE |o--o{ EMPLOYE : "domicilie le salaire"
  CHANTIER ||--o{ EMPLOYE : "affecté à"
  EMPLOYE  ||--o{ PAIE : "reçoit"
  EMPLOYE  ||--o{ HEURES_SUP : "réalise ou reçoit un forfait"
  PAIE     ||--o{ HEURES_SUP : "qualifie le mois et le STC"
  CHANTIER ||--o{ HEURES_SUP : "périmètre de l'import"
  FONCTION ||--o{ HEURES_SUP : "fonction du mois"
  FONCTION ||--o{ PAIE : "snapshot"
  CHANTIER ||--o{ PAIE : "snapshot"
  EQUIPE   |o--o{ PAIE : "snapshot"
  EMPLOYE  |o--o| UTILISATEUR : "lien optionnel"
  UTILISATEUR }o--o{ ROLE : "utilisateur_role"
  ROLE }o--o{ PERMISSION : "role_permission"
  UTILISATEUR }o--o{ PERMISSION : "utilisateur_permission_refusee"
  UTILISATEUR ||--o{ REFRESH_TOKEN : "sessions"
  UTILISATEUR ||--o{ RESET_PASSWORD_TOKEN : "liens de réinitialisation"
  AUDIT_REVISION ||--o{ AUDIT_JOURNAL : "revision_id"
  AUDIT_REVISION ||--o{ TABLE_AUD : "rev (instantanés, sans clé vers les tables métier)"
```

Les clés primaires sont toutes des `BIGINT GENERATED ALWAYS AS IDENTITY`. Les noms de table sont au
singulier et en français, sauf `fonction` (le modèle s'appelle `Function`), `employe` (modèle
`Employee`) et `utilisateur` (jamais `user`, mot réservé PostgreSQL).

---

## Tables métier

| Table | Clé métier (unique) | Colonnes | Clés étrangères |
|---|---|---|---|
| `banque` | `nom` et `sigle` (uniques sans casse, forme canonique) | `nom` (150), `sigle` (30), `genre_directeur` (`MONSIEUR`/`MADAME`, facultatif), `version` ; voir [Banque](../domaines/banque/index.md) | — |
| `fonction` | `abreviation` (unique sans casse, forme canonique imposée : espaces internes réduits, `0011` puis `0026`) | `abreviation` (100, non nul), `libelle` (255, facultatif, forme canonique s'il est renseigné), `version` | — |
| `chantier` | `code` (unique sans casse, forme canonique imposée, `0011`) | `code` (100, non nul), `designation` (500), `nom` (255), `nature` (30, nullable avant qualification), `localisation` (2048), `latitude`/`longitude` (`NUMERIC(11,8)`, paire nullable), `afficher_sur_carte` (booléen non nul, faux), `source_erp` (booléen, non nul, faux), `actif` (booléen, non nul, vrai), `version` | — |
| `equipe` | Voir le [modèle du domaine Équipe](../domaines/equipe/index.md#modèle-de-données) | `code` (50), `libelle` (100), tous deux non nuls, `version` | — |
| `employe` | `cin` (unique, forme canonique `^[A-Z0-9]+$` imposée, `0011`) | `nom_prenom` (150), `cin` (30), `date_naissance`, `date_embauche`, `statut` (`ACTIF`/`INACTIF`), tous non nuls, `version` ; `salaire` (`NUMERIC(10,0)`, ≥ 0) et `type_salaire` (`MENSUEL`/`JOURNALIER`), nullables — état courant dérivé de la Paie, voir [ADR 0010](../decisions/0010-employe-etat-du-dernier-mois-de-paie.md) ; `banque_id` (FK `banque`) et `rib` (24 chiffres, clé juste, unique), tous deux nuls ou tous deux renseignés (`0027`) |
| `employe_sortie` | `(employee_id, periode)` | `periode` (entier `aaaaMM`), `motif` (255 : « STC » ou « Abandon »), tous non nuls, `version`, `import_paie` ; nullables : `date_embauche`, `chantier_id`, `equipe_id` (affectation de la période close), `date_declaration_cnss` (déclaration CNSS de la période close, `0029`), `date_fin_declaration_cnss` (fin de cette déclaration, `0031`) — un départ de l'entreprise par mois au plus | `employee_id` (non nul), `chantier_id` et `equipe_id` (`ON DELETE SET NULL`) |
| `paie` | `(employee_id, periode)` | `periode` (entier `aaaaMM`), `nombre_jours_travailles` (`NUMERIC(5,0)`), `jours_recuperation_ouvrable` et `jours_recuperation_dimanche` (`NUMERIC(5,0)`), salaires/primes entiers, `observation` (nullable), `version` | `employee_id`, `fonction_id`, `chantier_id` (non nuls), `equipe_id` (nullable) |
| `heures_supp` | `(employee_id, periode, chantier_id)` | `periode` (`aaaaMM`), `salaire_reference`, `type_salaire_reference`, `s_h` (entier de dirhams, instantanés, nuls pour un forfait seul), `p_h` (heures entières), `montant`, `est_stc_ou_sortie`, `stc_dh`, `forfait`, `net_a_payer` (entiers, montant en `NUMERIC(16,0)`), `version` | `employee_id`, `paie_id`, `fonction_id`, `chantier_id` (non nuls) |

Détail et règles métier : [function](../domaines/function/index.md), [chantier](../domaines/chantier/index.md),
[equipe](../domaines/equipe/index.md), [employee](../domaines/employee/index.md), [paie](../domaines/paie/index.md),
[heures supplémentaires](../domaines/heures-supp/index.md).

## Tables d'authentification

| Table | Rôle |
|---|---|
| `permission` | Catalogue **fixe** des permissions (une ligne par domaine × action), alimenté par migration, jamais modifié depuis l'interface. Code unique, `version` |
| `role` | Rôles administrables via l'interface. Nom unique après trim et comparaison sans casse (V27), `version` |
| `role_permission` | Association rôle ↔ permission (`ON DELETE RESTRICT` des deux côtés depuis `V13` : l'application retire d'abord les liaisons d'un rôle supprimé, ce que l'audit voit) |
| `utilisateur` | Compte de connexion : `username` et `email` uniques après trim et comparaison sans casse (V27), `mot_de_passe_hash` (haché avec pwdlib : Argon2 pour les nouveaux hachages, BCrypt toujours vérifié), `actif`, `employee_id` optionnel, `version`, compteurs et échéance de verrouillage temporaire après échecs de connexion |
| `utilisateur_role` | Association utilisateur ↔ rôle (`ON DELETE RESTRICT` depuis `V13`) |
| `utilisateur_permission_refusee` | Refus individuel : une ligne = permission retirée à cet utilisateur, quels que soient ses rôles (`ON DELETE RESTRICT` depuis `V13`) |
| `refresh_token` | Jeton de rafraîchissement **haché** (jamais en clair), `expire_le`, `revoque`, `famille`, `version` (identifiant de session, voir [auth/README.md](../domaines/auth/index.md)) |
| `reset_password_token` | Lien « mot de passe oublié » **haché**, `expire_le`, `utilise`, `version` |
| `accueil_preference` | Choix des indicateurs de l'accueil d'un utilisateur : `utilisateur_id` unique (clé étrangère), codes séparés par des virgules dans l'ordre d'affichage, `version` ; détails dans [accueil/README.md](../domaines/accueil/index.md) |
| `parametre` | Catalogue de valeurs de fonctionnement administrables, clé fixe et valeur unique, `version` ; détails dans [parametre/README.md](../domaines/parametre/index.md) |

Toutes les entités persistées modifiables portent `version` (verrou optimiste SQLAlchemy `version_id_col`, migration `V18`) ; le client la renvoie pour
une modification. Une version périmée est refusée avec `409 Conflict`. Les instantanés d'audit et le journal append-only
restent immuables et ne portent pas de version.

Détail : [auth/README.md](../domaines/auth/index.md).

---

## Tables d'audit

Écrites par les écouteurs de session SQLAlchemy (`api/src/staport/domains/audit/ecouteur.py`) et par le service d'audit, jamais à la main (sauf par une migration qui suit le gabarit de
`conventions/database.md` (`conventions/database.md`)). Description fonctionnelle : [audit/README.md](../domaines/audit/index.md).

| Table | Rôle |
|---|---|
| `audit_revision` | Une ligne par transaction qui modifie des données auditées : `horodatage` (`TIMESTAMPTZ`), `utilisateur_id` (**sans clé étrangère** : l'historique survit au compte), `utilisateur_nom` (figé), `origine` (`API`, `TACHE_PLANIFIEE`, `DEMARRAGE`, `MIGRATION`, `INCONNUE`), `request_id`, `adresse_ip` |
| `audit_revision_entite` | Types d'entités modifiés par chaque révision (clé `(revision_id, entite)`) |
| `<table>_aud` | Une par entité auditée — `fonction_aud`, `banque_aud`, `chantier_aud`, `equipe_aud`, `employe_aud`, `employe_sortie_aud`, `paie_aud`, `heures_supp_aud`, `parametre_aud`, `accueil_preference_aud`, `permission_aud`, `role_aud`, `utilisateur_aud` — et une par liaison (`role_permission_aud`, `utilisateur_role_aud`, `utilisateur_permission_refusee_aud`). Colonnes : `id`, `rev` (→ `audit_revision`), `revtype` (`0` ajout, `1` modification, `2` suppression, avec tout le contenu de la ligne), puis les colonnes de l'entité, **toutes nullables** ; clé `(id, rev)` ; **aucune clé étrangère vers une table métier**. `utilisateur_aud` n'a pas de colonne de mot de passe |
| `audit_journal` | Le journal unique : `categorie` (`OPERATION`, `SECURITE`, `ACCES`), `action`, `type_operation`, `resultat` (`SUCCES`, `ECHEC`), identité et contexte, cible (`entite_type`, `entite_id`), `nombre_elements`, `perimetre` (`JSONB`), `motif`, `revision_id` (→ `audit_revision`), `hash_precedent` et `hash_entree` (chaîne SHA-256 locale). Index sur l'horodatage, l'utilisateur, la catégorie et l'action, la cible, l'identifiant de requête et la révision |

Le compte applicatif n'a que `SELECT` et `INSERT` sur ces tables (voir `afterMigrate.sql` ci-dessous et
[audit/README.md](../domaines/audit/index.md), « Intégrité »).

---

## Intégrité et suppression

### Unicité (aucun doublon)

| Donnée | Garantie en base | Garantie en service |
|---|---|---|
| Fonction (`abreviation`) | `V27` : index unique sur `UPPER(BTRIM(...))` ; `0011` : contrainte canonique (espaces internes réduits) ; `0026` : colonne renommée en `abreviation`, index `uk_fonction_abreviation_normalise` et contrainte `ck_fonction_abreviation_canonique` | Espaces réduits, comparaison insensible à la casse, `409` |
| Chantier (`code`) | `V27` : index unique sur `UPPER(BTRIM(code))` ; `0011` : contrainte `ck_chantier_code_canonique` | Espaces réduits, comparaison insensible à la casse, `409` |
| Équipe (`code`, `libelle`) | `V25` : index uniques sur `UPPER(BTRIM(...))` ; `0011` : contraintes `ck_equipe_code_canonique`, `ck_equipe_libelle_canonique` | Espaces réduits, comparaison insensible à la casse, `409` |
| Employé (`cin`) | `V27` : index unique sur `UPPER(BTRIM(cin))` ; `0011` : contrainte `ck_employe_cin_canonique` (`^[A-Z0-9]+$`) et fusion auditée des doublons | Espaces retirés, majuscules, lettres et chiffres seulement, `409` |
| Bulletin (employé, période) | `UNIQUE` | Contrôle avant création, `409` |
| Utilisateur (`username`, `email`) | `V27` : index uniques sur `UPPER(BTRIM(...))` et contraintes anti-espaces extérieurs | Valeur trimée, comparaison insensible à la casse, `409` |
| Rôle (`nom`) | `V27` : index unique sur `UPPER(BTRIM(nom))` et contrainte anti-espaces extérieurs | Valeur trimée, comparaison insensible à la casse, `409` |

Limites actuelles : les index fonctionnels bloquent l'égalité après normalisation, mais pas les
quasi-doublons sémantiques (`TECHNICIEN DE QUALITE` / `THECNICIEN DE QUALITE`). Ces cas et les
doublons préexistants éventuels sont instruits dans la
tâches « Qualité des données » (KAN-177 et KAN-160).

### Que se passe-t-il à la suppression ?

| Élément supprimé | Comportement |
|---|---|
| Fonction référencée par un employé ou un bulletin | Bloqué : `409` |
| Chantier référencé par un employé ou un bulletin | Bloqué : `409` |
| Équipe référencée par un bulletin | Bloqué : `409` |
| Employé **sans** bulletin ni compte lié | Supprimé |
| Employé **avec** des bulletins ou un compte utilisateur lié | Bloqué : `409`; les bulletins et le compte lié sont conservés |
| Bulletin | Supprimé (aucune contrainte) |
| Rôle **attribué** à au moins un compte | Bloqué : `409` (retirez-le d'abord des comptes) |
| Rôle `SYSTEM_ADMIN` | Bloqué : `409`, jamais supprimable |
| Rôle non attribué | Supprimé, avec ses associations rôle ↔ permission (retirées une à une, donc auditées) |
| Utilisateur | Pas d'endpoint de suppression : un compte se désactive (`actif = false`) |

### Snapshot du bulletin

`paie.fonction_id`, `paie.chantier_id` et `paie.equipe_id` figent la situation du **mois du bulletin**. Ils
ne suivent jamais les changements d'affectation de l'employé. Voir [paie/README.md](../domaines/paie/index.md).

### Valeurs monétaires et périodes

- Toute valeur numérique métier est entière et arrondie à la saisie, à l'import et dans les calculs avec `HALF_DOWN` (7,5 → 7 ; 7,51 → 8). Les coordonnées latitude/longitude (`NUMERIC(11,8)`) restent décimales.
- Montants en `NUMERIC(10,0)`, jours travaillés/récupération en `NUMERIC(5,0)` (0 à 1 000 après arrondi) et P/H en `NUMERIC(8,0)` (révisions `0003_montants_entiers` et `0004_nombres_metier_entiers`). Les instantanés d'audit déjà écrits ne sont pas réécrits ; les lignes actives migrées reçoivent une nouvelle révision système.
- La période est stockée en entier `aaaaMM` (ex. `202609`, comme `employe_sortie.periode`) ; l'API l'expose au format `aaaa-MM`.
- Aucun calcul de paie en base ni côté serveur : `salaire_total` est stocké tel que saisi ou importé.

---

## Historique des migrations

Les migrations appliquées ne sont **jamais modifiées** : toute évolution du schéma est une nouvelle migration.
Un commentaire d'une ancienne migration peut donc décrire un comportement qui a changé depuis (ex. V5 parle
d'une désignation « écrasée à chaque synchronisation », ce qui n'est plus vrai).

| Version | Contenu |
|---|---|
| `V1` | Extension `vector` (pgvector), activée par anticipation |
| `V2` | Schéma initial : `fonction`, `chantier`, `employe`, `paie` |
| `V3` | Authentification : `permission`, `role`, `role_permission`, `utilisateur`, `utilisateur_role`, `utilisateur_permission_refusee`, `refresh_token`, `reset_password_token` |
| `V4` | Catalogue de 19 permissions et rôles `SYSTEM_ADMIN` (tout) et `PAIE_MANAGER` (tout sauf gestion des comptes et des rôles) |
| `V5` | `chantier.nom` (nom d'usage, saisi à la main) |
| `V6` | Renseigne `chantier.nom` pour les chantiers connus (liste de la direction du 2026-09-29) |
| `V7` | Table `equipe` et 17 équipes de départ |
| `V8` | `paie.equipe` (texte libre) remplacé par `paie.equipe_id` (clé étrangère), avec reprise des données et garde-fou : la migration échoue plutôt que de perdre une valeur |
| `V9` | Permissions `EQUIPE_READ/WRITE/DELETE`, attribuées aux rôles qui portent déjà celles du chantier |
| `V10` | `refresh_token.famille` (révocation de toute la session en cas de réutilisation d'un jeton) |
| `V11` | Audit : `audit_revision`, `audit_revision_entite`, une table `_aud` par entité auditée et par liaison, `audit_journal` |
| `V12` | Permission `AUDIT_READ`, attribuée à `SYSTEM_ADMIN` seulement |
| `V13` | Liaisons rôle / permission / compte en `ON DELETE RESTRICT` (plus de retrait silencieux de droits par cascade SQL) |
| `V14` | **État initial de l'audit** : une révision (origine `MIGRATION`) qui enregistre toutes les lignes existantes, et son entrée `AUDIT_ETAT_INITIAL` |
| `V15` | Permission `PAIE_PURGE` (suppression en groupe), attribuée à `SYSTEM_ADMIN` et aux rôles qui ont `PAIE_DELETE` ; écrit sa révision d'audit (premier usage du gabarit de migration auditée) |
| `V16` | Paramètres de fonctionnement administrables et permissions `PARAMETRE_READ/WRITE` attribuées à `SYSTEM_ADMIN` |
| `V17` | Permission `PAIE_RESTORE`, attribuée à `SYSTEM_ADMIN` seul à l'installation et administrable ensuite depuis l'écran Rôles |
| `V18` | Verrou optimiste (colonne de version) sur les entités persistées modifiables |
| `V19` | Chaînage SHA-256 du journal d'audit |
| `V20` | Activation conditionnelle de pgAudit pour la base Staport Intelligence en production |
| `V21` | Compteur de tentatives et blocage temporaire après cinq échecs de connexion |
| `V22` | Unicité du CIN sans tenir compte de la casse |
| `V23` | Unicité du libellé de fonction sans tenir compte de la casse |
| `V24` | Unicité du code de chantier sans tenir compte de la casse |
| `V25` | Unicité du code et du libellé d'équipe après trim et sans tenir compte de la casse |
| `V26` | `paie.nombre_jours_travailles` en `NUMERIC(5,2)` (jours travaillés fractionnaires), table `paie_aud` comprise |
| `V27` | Unicité des identifiants textuels (CIN, libellé de fonction, code de chantier, nom d'utilisateur, e-mail, nom de rôle) après trim et sans casse, et refus des espaces extérieurs en base ; les prérequis sont contrôlés avant de remplacer les index |
| `V28` | Permission `CARTE_READ` et rôle `DIRECTION`. `CARTE_READ` est attribuée à `SYSTEM_ADMIN` et à `DIRECTION`, pas à `PAIE_MANAGER` ; un rôle `DIRECTION` déjà existant est conservé. Écrit sa révision d'audit (une révision, deux entrées de journal) |
| `V29` | `employe.equipe_id`, `employe.salaire`, `employe.type_salaire` (nullables) et table `employe_sortie` (départs), avec leurs tables `_aud` |
| `V30` | **Reprise des employés depuis la paie** ([ADR 0010](../decisions/0010-employe-etat-du-dernier-mois-de-paie.md)) : fiche alignée sur le dernier bulletin, départs (STC, absence), statut, suppression des employés sans aucun bulletin (sauf ceux liés à un compte). Une révision d'audit et trois entrées de journal (`EMPLOYE_SORTIE`, `EMPLOYE_MODIFICATION`, `EMPLOYE_SUPPRESSION`) ; sans aucune paie en base, ne fait rien |
| `V31` | **Nettoyage des référentiels depuis la paie** (2026-10-19, joué une fois) : suppression des fonctions qu'aucun bulletin ni aucune fiche ne cite, **clôture** (`actif = false`) des chantiers qu'aucun bulletin ne cite (leur code perd aussi les espaces extérieurs hérités d'avant V27). Une révision d'audit et deux entrées de journal (`FONCTION_SUPPRESSION`, `CHANTIER_MODIFICATION`, origine `MIGRATION`) ; sans aucune paie en base, ne fait rien |
| `V32` | Permission `EQUIPE_IMPORT`, attribuée aux rôles qui administrent déjà le référentiel avec `EQUIPE_WRITE` |
| `V33` | `employe.chantier_id` devient nullable; les fiches INACTIF perdent leurs affectations courantes chantier/équipe, avec audit de données et contrainte assurant les affectations selon le statut; les bulletins historiques restent inchangés |
| `V34` | Supprime l'équipe `CH+OP` après reclassement de ses bulletins selon leur fonction (`CH.`/`COURSIER` → `CH`, `OP.` → `OP`, `CHEF DE POSTE` → `EE`) et des fiches actives selon la même règle. Une fonction non classée fait échouer la migration. La suppression et les mises à jour sont auditées. |
| `V35` | Reprise auditée des chantiers actifs absents de la dernière période de paie enregistrée : ils sont clôturés même s'ils ont des bulletins historiques; sans paie en base, aucune donnée ne change. |
| `V36` | Permission auditée `IA_UTILISER` (assistant IA), attribuée à `SYSTEM_ADMIN` seulement. |
| `V37` | Nature, localisation, coordonnées et affichage cartographique de Chantier et de son historique d'audit ; contraintes de nature, bornes, paire et qualification requise pour affichage. |
| `V38` | Reprise auditée de la qualification du référentiel par code ; conserve les statuts et toute qualification manuelle déjà présente. |
| `V39` | Table `heures_supp`, contraintes d'unicité/intégrité et instantanés audités `heures_supp_aud`. |
| `V40` | Permissions `HEURES_SUP_READ` et `HEURES_SUP_IMPORT`, attribuées et auditées pour `SYSTEM_ADMIN` et `PAIE_MANAGER`. |
| `V41` | Permissions auditées `HEURES_SUP_DELETE` et `HEURES_SUP_PURGE` pour la suppression unitaire et la purge mensuelle, attribuées à `SYSTEM_ADMIN` et `PAIE_MANAGER`. |
| `migrations/droits.py` | `recalculer_droits` appelé après **chaque** montée de version Alembic : crée le compte applicatif s'il n'existe pas et recalcule ses droits (`SELECT, INSERT` seulement sur les tables d'audit). Sans effet quand le compte applicatif est le propriétaire |

### Règles d'écriture d'une migration

- Nommage `V<n>__description_en_minuscules.sql`, numérotation continue.
- Une migration qui transforme des données doit vérifier qu'elle ne perd rien et échouer sinon (voir `V8`).
- Les permissions se créent par migration (catalogue fixe) ; l'attribution aux rôles existants est faite dans
  la même migration.
- **Depuis `V14`, une migration qui modifie des données d'une table auditée écrit aussi sa révision, ses lignes d'audit et son
  entrée de journal** (gabarit de `conventions/database.md`, exemple dans [audit/README.md](../domaines/audit/index.md)). Une
  entité auditée ou une colonne ajoutée à une entité auditée s'accompagne de sa table / colonne `_aud` dans la même migration.
- Les tests (`test_paie_contrat.py` et les tests d'intégration de l'audit) démarrent l'application sur une base vide :
  toute la chaîne de migrations est rejouée et validée contre les entités à chaque exécution.

Voir aussi `conventions/database.md`.
