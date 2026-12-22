"""Le chargé RH ne connaît pas les salaires : la Paie et les Heures sup. lui sont retirées (KAN-358).

Décision du propriétaire (2026-12-22). `0016_droits_employes` lui avait caché la Rémunération des fiches, mais il lisait
encore les salaires dans les bulletins, leurs exports et les heures sup. Le rôle CHARGE_RH perd toute
permission `PAIE_*` et `HEURES_SUP_*` ; rien d'autre ne change : ni ses autres droits, ni les autres rôles, ni les refus
individuels.
Le droit reste administrable dans l'écran Rôles. Tables auditées : révision MIGRATION, lignes `_aud` et entrée de
journal (gabarit de `conventions/database.md`). Sans permission à retirer, rien n'est écrit.

Revision ID: 0030_charge_rh_sans_paie
Revises: 0029_declaration_cnss_par_cycle
"""

from alembic import op

revision = "0030_charge_rh_sans_paie"
down_revision = "0029_declaration_cnss_par_cycle"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    DO $$
    DECLARE
        v_rev BIGINT;
        v_nombre INTEGER;
        v_codes JSONB;
    BEGIN
        CREATE TEMPORARY TABLE droits_paie_retires ON COMMIT DROP AS
        SELECT rp.role_id, rp.permission_id, p.code
        FROM role_permission rp
        JOIN role r ON r.id = rp.role_id
        JOIN permission p ON p.id = rp.permission_id
        WHERE UPPER(r.nom) = 'CHARGE_RH' AND (starts_with(p.code, 'PAIE_') OR starts_with(p.code, 'HEURES_SUP_'));
        SELECT count(*), jsonb_agg(code ORDER BY code) INTO v_nombre, v_codes FROM droits_paie_retires;
        IF v_nombre = 0 THEN
            RETURN;
        END IF;

        INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
        VALUES (now(), NULL, 'Système', 'MIGRATION', gen_random_uuid()::text, NULL)
        RETURNING id INTO v_rev;

        DELETE FROM role_permission rp USING droits_paie_retires d
        WHERE rp.role_id = d.role_id AND rp.permission_id = d.permission_id;
        INSERT INTO role_permission_aud (rev, revtype, role_id, permission_id)
        SELECT v_rev, 2, role_id, permission_id FROM droits_paie_retires;
        INSERT INTO role_aud (id, rev, revtype, nom, description)
        SELECT id, v_rev, 1, nom, description FROM role WHERE id IN (SELECT role_id FROM droits_paie_retires);

        INSERT INTO audit_revision_entite (revision_id, entite) VALUES (v_rev, 'staport.rh.auth.entities.Role');
        INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat, utilisateur_nom, origine,
                                   request_id, nombre_elements, perimetre, revision_id)
        SELECT now(), 'OPERATION', 'ROLE_MODIFICATION', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION', request_id,
               v_nombre,
               jsonb_build_object('migration', '0030_charge_rh_sans_paie', 'role', 'CHARGE_RH',
                                  'permissionsRetirees', v_codes),
               id
        FROM audit_revision WHERE id = v_rev;
    END $$;
    """)


def downgrade() -> None:
    """Rien : rendre ces droits montrerait de nouveau les salaires ; l'écran Rôles permet de les redonner."""
