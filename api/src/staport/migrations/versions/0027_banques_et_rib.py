"""Banques et RIB des employés : domiciliation irrévocable du salaire (décisions du propriétaire, 2026-12-16).

- Nouvelle table `banque` (et `banque_aud`) : nom complet imprimé sur la lettre, sigle court (unique) et genre du
  directeur de la banque (`MONSIEUR` ou `MADAME`, facultatif tant que le propriétaire ne l'a pas choisi : la lettre
  ne s'imprime pas sans lui).
- `employe` et `employe_aud` reçoivent `banque_id` et `rib`, facultatifs et toujours ensemble. Le RIB compte 24
  chiffres, sa clé (les deux derniers) est celle de la norme RIB marocaine (97 - (22 premiers chiffres x 100 mod 97))
  et il est unique : un RIB ne peut être sur la fiche que d'un employé. La base refuse tout autre état (contraintes).
- Dix banques de départ, tirées du fichier de la RH normalisé (Wafacash est une agence d'Attijariwafa bank). Seule la
  banque du modèle de lettre fourni, Attijariwafa bank, porte un genre de directeur : le propriétaire choisit les
  autres depuis l'écran Banques.
- Six permissions, accordées à `SYSTEM_ADMIN` et `CHARGE_RH` : consulter, modifier et supprimer une banque
  (`BANQUE_READ`, `BANQUE_WRITE`, `BANQUE_DELETE`), voir et modifier la banque et le RIB d'un employé
  (`EMPLOYEE_BANQUE_READ`, `EMPLOYEE_BANQUE_WRITE`) et importer les domiciliations (`EMPLOYEE_BANQUE_IMPORT`). Elles
  restent ensuite administrables depuis l'écran Rôles.

Aucun RIB ni aucun CIN n'est écrit ici : les RIB des employés se chargent par l'import des domiciliations.
Tables auditées : révision MIGRATION, lignes `_aud` et entrée de journal (gabarit de `conventions/database.md`).
Les colonnes ajoutées à `employe` sont vides : rien n'est historisé pour `employe`.

Revision ID: 0027_banques_et_rib
Revises: 0026_fonction_abreviation
"""

from alembic import op

revision = "0027_banques_et_rib"
down_revision = "0026_fonction_abreviation"
branch_labels = None
depends_on = None

TABLE_BANQUE = r"""
CREATE TABLE banque (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    version         BIGINT       NOT NULL DEFAULT 0,
    nom             VARCHAR(150) NOT NULL,
    sigle           VARCHAR(30)  NOT NULL,
    genre_directeur VARCHAR(10),
    CONSTRAINT ck_banque_nom_normalise CHECK (nom = regexp_replace(btrim(nom), '\s+', ' ', 'g') AND nom <> ''),
    CONSTRAINT ck_banque_sigle_normalise CHECK (sigle = regexp_replace(btrim(sigle), '\s+', ' ', 'g') AND sigle <> ''),
    CONSTRAINT ck_banque_genre_directeur CHECK (genre_directeur IS NULL OR genre_directeur IN ('MONSIEUR', 'MADAME'))
);
CREATE UNIQUE INDEX uk_banque_nom_normalise ON banque (upper(nom));
CREATE UNIQUE INDEX uk_banque_sigle_normalise ON banque (upper(sigle));

CREATE TABLE banque_aud (
    id              BIGINT       NOT NULL,
    rev             BIGINT       NOT NULL,
    revtype         SMALLINT     NOT NULL,
    nom             VARCHAR(150),
    sigle           VARCHAR(30),
    genre_directeur VARCHAR(10),
    CONSTRAINT pk_banque_aud PRIMARY KEY (id, rev),
    CONSTRAINT fk_banque_aud_rev FOREIGN KEY (rev) REFERENCES audit_revision (id)
);
CREATE INDEX idx_banque_aud_rev ON banque_aud (rev);
"""

COLONNES_EMPLOYE = r"""
ALTER TABLE employe
    ADD COLUMN banque_id BIGINT,
    ADD COLUMN rib VARCHAR(24),
    ADD CONSTRAINT fk_employe_banque FOREIGN KEY (banque_id) REFERENCES banque (id),
    ADD CONSTRAINT ck_employe_rib_format CHECK (rib ~ '^[0-9]{24}$'),
    ADD CONSTRAINT ck_employe_rib_cle CHECK (
        rib IS NULL OR CASE WHEN rib ~ '^[0-9]{24}$'
            THEN (97 - ((left(rib, 22)::numeric * 100) % 97)) = right(rib, 2)::numeric ELSE false END
    ),
    ADD CONSTRAINT ck_employe_banque_avec_rib CHECK ((banque_id IS NULL) = (rib IS NULL)),
    ADD CONSTRAINT uk_employe_rib UNIQUE (rib);
CREATE INDEX idx_employe_banque ON employe (banque_id);
ALTER TABLE employe_aud
    ADD COLUMN banque_id BIGINT,
    ADD COLUMN rib VARCHAR(24);
"""

DONNEES = r"""
DO $$
DECLARE
    v_rev   BIGINT;
    v_roles INTEGER;
    v_perms INTEGER;
BEGIN
    INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
    VALUES (now(), NULL, 'Système', 'MIGRATION', gen_random_uuid()::text, NULL)
    RETURNING id INTO v_rev;

    WITH ajoutees AS (
        INSERT INTO banque (nom, sigle, genre_directeur) VALUES
            ('Al Barid Bank', 'ABB', NULL),
            ('Attijariwafa Bank', 'AWB', 'MONSIEUR'),
            ('Banque Populaire', 'BP', NULL),
            ('CIH Bank', 'CIH', NULL),
            ('Crédit Agricole du Maroc', 'CAM', NULL),
            ('Bank of Africa', 'BOA', NULL),
            ('Crédit du Maroc', 'CDM', NULL),
            ('Saham Bank', 'SAHAM', NULL),
            ('Barid Cash', 'BARID CASH', NULL),
            ('Cash Plus', 'CASH PLUS', NULL)
        RETURNING *
    )
    INSERT INTO banque_aud (id, rev, revtype, nom, sigle, genre_directeur)
    SELECT id, v_rev, 0, nom, sigle, genre_directeur FROM ajoutees;

    CREATE TEMPORARY TABLE nouvelles_permissions (code VARCHAR(100), description VARCHAR(255)) ON COMMIT DROP;
    INSERT INTO nouvelles_permissions VALUES
        ('BANQUE_READ', 'Consulter les banques'),
        ('BANQUE_WRITE', 'Créer et modifier une banque'),
        ('BANQUE_DELETE', 'Supprimer une banque'),
        ('EMPLOYEE_BANQUE_READ', 'Voir la banque et le RIB d''un employé'),
        ('EMPLOYEE_BANQUE_WRITE', 'Modifier la banque et le RIB d''un employé'),
        ('EMPLOYEE_BANQUE_IMPORT', 'Importer les domiciliations bancaires (banque et RIB)');

    WITH ajoutees AS (
        INSERT INTO permission (code, description)
        SELECT code, description FROM nouvelles_permissions
        RETURNING *
    )
    INSERT INTO permission_aud (id, rev, revtype, code, description)
    SELECT id, v_rev, 0, code, description FROM ajoutees;
    SELECT count(*) INTO v_perms FROM nouvelles_permissions;

    CREATE TEMPORARY TABLE roles_banque ON COMMIT DROP AS
    SELECT id, nom, description FROM role WHERE nom IN ('SYSTEM_ADMIN', 'CHARGE_RH');

    INSERT INTO role_permission (role_id, permission_id)
    SELECT r.id, p.id FROM roles_banque r CROSS JOIN permission p
    WHERE p.code IN (SELECT code FROM nouvelles_permissions);
    INSERT INTO role_permission_aud (rev, revtype, role_id, permission_id)
    SELECT v_rev, 0, r.id, p.id FROM roles_banque r CROSS JOIN permission p
    WHERE p.code IN (SELECT code FROM nouvelles_permissions);
    INSERT INTO role_aud (id, rev, revtype, nom, description)
    SELECT id, v_rev, 1, nom, description FROM roles_banque;
    SELECT count(*) INTO v_roles FROM roles_banque;

    INSERT INTO audit_revision_entite (revision_id, entite) VALUES
        (v_rev, 'staport.rh.banque.entities.Banque'),
        (v_rev, 'staport.rh.auth.entities.Permission'),
        (v_rev, 'staport.rh.auth.entities.Role');

    INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat, utilisateur_nom, origine,
                               request_id, nombre_elements, perimetre, revision_id)
    SELECT now(), 'OPERATION', 'BANQUE_CREATION', 'CREATE', 'SUCCES', 'Système', 'MIGRATION',
           request_id, 10 + v_perms + v_roles,
           jsonb_build_object('migration', '0027_banques_et_rib', 'banques', 10, 'permissions', v_perms,
                              'rolesAttribues', v_roles),
           id
    FROM audit_revision WHERE id = v_rev;
END $$;
"""


def upgrade() -> None:
    op.execute(TABLE_BANQUE)
    op.execute(COLONNES_EMPLOYE)
    op.execute(DONNEES)


def downgrade() -> None:
    op.execute("""
    DELETE FROM role_permission WHERE permission_id IN (
        SELECT id FROM permission WHERE code IN ('BANQUE_READ', 'BANQUE_WRITE', 'BANQUE_DELETE',
            'EMPLOYEE_BANQUE_READ', 'EMPLOYEE_BANQUE_WRITE', 'EMPLOYEE_BANQUE_IMPORT'));
    DELETE FROM permission WHERE code IN ('BANQUE_READ', 'BANQUE_WRITE', 'BANQUE_DELETE',
        'EMPLOYEE_BANQUE_READ', 'EMPLOYEE_BANQUE_WRITE', 'EMPLOYEE_BANQUE_IMPORT');
    ALTER TABLE employe_aud DROP COLUMN rib, DROP COLUMN banque_id;
    DROP INDEX idx_employe_banque;
    ALTER TABLE employe
        DROP CONSTRAINT uk_employe_rib,
        DROP CONSTRAINT ck_employe_banque_avec_rib,
        DROP CONSTRAINT ck_employe_rib_cle,
        DROP CONSTRAINT ck_employe_rib_format,
        DROP CONSTRAINT fk_employe_banque,
        DROP COLUMN rib,
        DROP COLUMN banque_id;
    DROP TABLE banque_aud;
    DROP TABLE banque;
    """)
