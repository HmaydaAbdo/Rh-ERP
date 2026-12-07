"""Reprise des départs anciens (KAN-334) : la date d'embauche de la période que chacun clôt.

Décision du propriétaire (2026-12-07) : les dates déduites sont écrites. Sont repris les départs sans date, et ceux dont
la date précède le départ d'avant (retour non daté). La date retenue est celle de la fiche si elle tombe dans la
période, sinon le premier jour du premier mois payé de la période. Sans l'une ni l'autre, rien n'est écrit : l'écran
Cycles d'emploi montre la période « à vérifier ». Les fiches ne sont pas modifiées.

Droits de l'écran Cycles d'emploi (KAN-339) : `CYCLE_READ` aux rôles qui ont `SORTIE_READ`, `CYCLE_EXPORT` à ceux qui
ont `SORTIE_EXPORT` ; les refus individuels suivent.

Tables auditées : révision MIGRATION, lignes `_aud` et entrées de journal (gabarit de `conventions/database.md`).

Revision ID: 0019_departs_dates_embauche
Revises: 0018_sortie_import_paie
"""

from alembic import op

revision = "0019_departs_dates_embauche"
down_revision = "0018_sortie_import_paie"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    DO $$
    DECLARE
        v_rev BIGINT;
        v_request TEXT := gen_random_uuid()::text;
        v_sorties INTEGER := 0;
        v_permissions INTEGER := 0;
        v_roles INTEGER := 0;
        v_refus INTEGER := 0;
    BEGIN
        INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
        VALUES (now(), NULL, 'Système', 'MIGRATION', v_request, NULL)
        RETURNING id INTO v_rev;

        WITH ordonnes AS (
            SELECT id, employee_id, periode, date_embauche,
                   coalesce(lag(periode) OVER (PARTITION BY employee_id ORDER BY periode, id), 0) AS apres
              FROM employe_sortie
        ), a_dater AS (
            SELECT o.id,
                   CASE WHEN (extract(year FROM e.date_embauche) * 100 + extract(month FROM e.date_embauche))
                             > o.apres
                         AND (extract(year FROM e.date_embauche) * 100 + extract(month FROM e.date_embauche))
                             <= o.periode
                        THEN e.date_embauche
                        ELSE (SELECT make_date(min(p.periode) / 100, min(p.periode) % 100, 1) FROM paie p
                               WHERE p.employee_id = o.employee_id AND p.periode > o.apres AND p.periode <= o.periode)
                   END AS embauche
              FROM ordonnes o
              JOIN employe e ON e.id = o.employee_id
             WHERE o.date_embauche IS NULL
                OR (extract(year FROM o.date_embauche) * 100 + extract(month FROM o.date_embauche)) <= o.apres
        ), reprises AS (
            UPDATE employe_sortie es
               SET date_embauche = a.embauche,
                   version = es.version + 1
              FROM a_dater a
             WHERE es.id = a.id AND a.embauche IS NOT NULL
            RETURNING es.*
        )
        INSERT INTO employe_sortie_aud (id, rev, revtype, employee_id, periode, motif, date_embauche, chantier_id,
                                        equipe_id, import_paie)
        SELECT id, v_rev, 1, employee_id, periode, motif, date_embauche, chantier_id, equipe_id, import_paie
          FROM reprises;
        GET DIAGNOSTICS v_sorties = ROW_COUNT;

        WITH creees AS (
            INSERT INTO permission (code, description) VALUES
                ('CYCLE_READ', 'Consulter les cycles d''emploi'),
                ('CYCLE_EXPORT', 'Exporter les cycles d''emploi')
            ON CONFLICT (code) DO NOTHING RETURNING id, code, description
        )
        INSERT INTO permission_aud (id, rev, revtype, code, description)
        SELECT id, v_rev, 0, code, description FROM creees;
        GET DIAGNOSTICS v_permissions = ROW_COUNT;

        WITH equivalents (ancien, nouveau) AS (
            VALUES ('SORTIE_READ', 'CYCLE_READ'), ('SORTIE_EXPORT', 'CYCLE_EXPORT')
        ), attribuees AS (
            INSERT INTO role_permission (role_id, permission_id)
            SELECT rp.role_id, n.id
              FROM equivalents q
              JOIN permission a ON a.code = q.ancien
              JOIN permission n ON n.code = q.nouveau
              JOIN role_permission rp ON rp.permission_id = a.id
            ON CONFLICT DO NOTHING RETURNING role_id, permission_id
        ), tracees AS (
            INSERT INTO role_permission_aud (rev, revtype, role_id, permission_id)
            SELECT v_rev, 0, role_id, permission_id FROM attribuees RETURNING role_id
        )
        INSERT INTO role_aud (id, rev, revtype, nom, description)
        SELECT id, v_rev, 1, nom, description FROM role WHERE id IN (SELECT role_id FROM tracees);
        GET DIAGNOSTICS v_roles = ROW_COUNT;

        WITH equivalents (ancien, nouveau) AS (
            VALUES ('SORTIE_READ', 'CYCLE_READ'), ('SORTIE_EXPORT', 'CYCLE_EXPORT')
        ), reportes AS (
            INSERT INTO utilisateur_permission_refusee (utilisateur_id, permission_id)
            SELECT u.utilisateur_id, n.id
              FROM equivalents q
              JOIN permission a ON a.code = q.ancien
              JOIN permission n ON n.code = q.nouveau
              JOIN utilisateur_permission_refusee u ON u.permission_id = a.id
            ON CONFLICT DO NOTHING RETURNING utilisateur_id, permission_id
        ), tracees AS (
            INSERT INTO utilisateur_permission_refusee_aud (rev, revtype, utilisateur_id, permission_id)
            SELECT v_rev, 0, utilisateur_id, permission_id FROM reportes RETURNING utilisateur_id
        )
        INSERT INTO utilisateur_aud (id, rev, revtype, username, email, actif, employee_id)
        SELECT id, v_rev, 1, username, email, actif, employee_id FROM utilisateur
         WHERE id IN (SELECT utilisateur_id FROM tracees);
        GET DIAGNOSTICS v_refus = ROW_COUNT;

        INSERT INTO audit_revision_entite (revision_id, entite) VALUES
            (v_rev, 'staport.rh.employee.entities.EmployeeSortie'),
            (v_rev, 'staport.rh.auth.entities.Permission'),
            (v_rev, 'staport.rh.auth.entities.Role'),
            (v_rev, 'staport.rh.auth.entities.Utilisateur');
        INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat,
                                   utilisateur_nom, origine, request_id, nombre_elements, perimetre, revision_id)
        VALUES
            (now(), 'OPERATION', 'EMPLOYE_SORTIE', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION', v_request, v_sorties,
             jsonb_build_object('migration', '0019_departs_dates_embauche', 'regle', 'PERIODE_CLOSE'), v_rev),
            (now(), 'OPERATION', 'ROLE_MODIFICATION', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION', v_request,
             v_roles, jsonb_build_object('migration', '0019_departs_dates_embauche',
                                         'permissionsCreees', v_permissions, 'comptesRefusReportes', v_refus), v_rev);
    END $$;
    """)


def downgrade() -> None:
    """Rien : les dates déduites et les droits restent, ils ont pu être corrigés depuis."""
