"""Règles d'affichage des employés par rôle, en permissions (KAN-368).

Décisions du propriétaire (2026-12-22) sur ce que chaque rôle voit d'un employé, dans les vues, la fiche et l'export :
- `EMPLOYEE_SORTIE_READ` (mois et motif de sortie) est créée et donnée à chaque rôle qui consulte les employés, sauf
  CHARGE_RH ;
- `DOCUMENT_TRAVAIL_EDITER` (attestation et certificat de travail) est créée et donnée à chaque rôle qui les délivrait
  déjà (documents administratifs et lecture de la CNSS) ; un compte à qui l'un de ces deux droits est refusé se voit
  refuser le nouveau, il ne gagne donc rien ;
- PAIE_MANAGER perd la CNSS des employés (`EMPLOYEE_CNSS_READ`, `EMPLOYEE_CNSS_WRITE`, `EMPLOYEE_CNSS_IMPORT` : écrire
  et importer exigent de lire), et garde l'attestation et le certificat par le nouveau droit.
Tout reste administrable dans les écrans Rôles et Comptes. Tables auditées : révision MIGRATION, lignes `_aud` et
entrée de journal (gabarit de `conventions/database.md`). Rejouée sur des droits déjà en place, elle ne change rien.

Revision ID: 0032_droits_sortie_documents
Revises: 0031_fin_declaration_cnss
"""

from alembic import op

revision = "0032_droits_sortie_documents"
down_revision = "0031_fin_declaration_cnss"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    DO $$
    DECLARE
        v_rev BIGINT;
        v_sortie BIGINT;
        v_documents BIGINT;
        v_nombre INTEGER;
    BEGIN
        IF EXISTS (SELECT 1 FROM permission WHERE code = 'EMPLOYEE_SORTIE_READ') THEN
            RETURN;
        END IF;

        INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
        VALUES (now(), NULL, 'Système', 'MIGRATION', gen_random_uuid()::text, NULL)
        RETURNING id INTO v_rev;

        INSERT INTO permission (code, description)
        VALUES ('EMPLOYEE_SORTIE_READ', 'Voir le mois et le motif de sortie d''un employé') RETURNING id INTO v_sortie;
        INSERT INTO permission (code, description)
        VALUES ('DOCUMENT_TRAVAIL_EDITER', 'Éditer l''attestation et le certificat de travail (dates CNSS imprimées)')
        RETURNING id INTO v_documents;
        INSERT INTO permission_aud (id, rev, revtype, code, description)
        SELECT id, v_rev, 0, code, description FROM permission WHERE id IN (v_sortie, v_documents);

        CREATE TEMPORARY TABLE droits_changes ON COMMIT DROP AS
        SELECT rp.role_id, v_sortie AS permission_id, 0 AS revtype
          FROM role_permission rp
          JOIN permission p ON p.id = rp.permission_id AND p.code = 'EMPLOYEE_READ'
          JOIN role r ON r.id = rp.role_id
         WHERE UPPER(r.nom) <> 'CHARGE_RH'
        UNION ALL
        SELECT rp.role_id, v_documents, 0
          FROM role_permission rp
          JOIN permission p ON p.id = rp.permission_id
         WHERE p.code IN ('DOCUMENT_ADMIN_EDITER', 'EMPLOYEE_CNSS_READ')
         GROUP BY rp.role_id HAVING count(*) = 2
        UNION ALL
        SELECT rp.role_id, rp.permission_id, 2
          FROM role_permission rp
          JOIN permission p ON p.id = rp.permission_id
          JOIN role r ON r.id = rp.role_id
         WHERE UPPER(r.nom) = 'PAIE_MANAGER'
           AND p.code IN ('EMPLOYEE_CNSS_READ', 'EMPLOYEE_CNSS_WRITE', 'EMPLOYEE_CNSS_IMPORT');

        INSERT INTO role_permission (role_id, permission_id)
        SELECT role_id, permission_id FROM droits_changes WHERE revtype = 0;
        DELETE FROM role_permission rp USING droits_changes d
         WHERE d.revtype = 2 AND rp.role_id = d.role_id AND rp.permission_id = d.permission_id;
        INSERT INTO role_permission_aud (rev, revtype, role_id, permission_id)
        SELECT v_rev, revtype, role_id, permission_id FROM droits_changes;
        INSERT INTO role_aud (id, rev, revtype, nom, description)
        SELECT id, v_rev, 1, nom, description FROM role WHERE id IN (SELECT role_id FROM droits_changes);

        CREATE TEMPORARY TABLE comptes_refuses ON COMMIT DROP AS
        SELECT DISTINCT upr.utilisateur_id
          FROM utilisateur_permission_refusee upr
          JOIN permission p ON p.id = upr.permission_id
         WHERE p.code IN ('DOCUMENT_ADMIN_EDITER', 'EMPLOYEE_CNSS_READ');
        INSERT INTO utilisateur_permission_refusee (utilisateur_id, permission_id)
        SELECT utilisateur_id, v_documents FROM comptes_refuses;
        INSERT INTO utilisateur_permission_refusee_aud (rev, revtype, utilisateur_id, permission_id)
        SELECT v_rev, 0, utilisateur_id, v_documents FROM comptes_refuses;
        INSERT INTO utilisateur_aud (id, rev, revtype, username, email, actif, employee_id)
        SELECT id, v_rev, 1, username, email, actif, employee_id FROM utilisateur
         WHERE id IN (SELECT utilisateur_id FROM comptes_refuses);

        INSERT INTO audit_revision_entite (revision_id, entite)
        VALUES (v_rev, 'staport.rh.auth.entities.Permission');
        IF EXISTS (SELECT 1 FROM droits_changes) THEN
            INSERT INTO audit_revision_entite (revision_id, entite) VALUES (v_rev, 'staport.rh.auth.entities.Role');
        END IF;
        IF EXISTS (SELECT 1 FROM comptes_refuses) THEN
            INSERT INTO audit_revision_entite (revision_id, entite)
            VALUES (v_rev, 'staport.rh.auth.entities.Utilisateur');
        END IF;

        SELECT count(*) INTO v_nombre FROM droits_changes;
        INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat, utilisateur_nom, origine,
                                   request_id, nombre_elements, perimetre, revision_id)
        SELECT now(), 'OPERATION', 'ROLE_MODIFICATION', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION', request_id,
               v_nombre,
               jsonb_build_object('migration', '0032_droits_sortie_documents',
                                  'attribuees', (SELECT count(*) FROM droits_changes WHERE revtype = 0),
                                  'retirees', (SELECT count(*) FROM droits_changes WHERE revtype = 2),
                                  'comptesRefuses', (SELECT count(*) FROM comptes_refuses)),
               id
          FROM audit_revision WHERE id = v_rev;
    END $$;
    """)


def downgrade() -> None:
    """Les deux permissions disparaissent ; les droits CNSS retirés se redonnent dans l'écran Rôles."""
    op.execute("""
    DELETE FROM utilisateur_permission_refusee WHERE permission_id IN (
        SELECT id FROM permission WHERE code IN ('EMPLOYEE_SORTIE_READ', 'DOCUMENT_TRAVAIL_EDITER'));
    DELETE FROM role_permission WHERE permission_id IN (
        SELECT id FROM permission WHERE code IN ('EMPLOYEE_SORTIE_READ', 'DOCUMENT_TRAVAIL_EDITER'));
    DELETE FROM permission WHERE code IN ('EMPLOYEE_SORTIE_READ', 'DOCUMENT_TRAVAIL_EDITER');
    """)
