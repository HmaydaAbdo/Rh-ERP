"""Sorties sans affectation : chantier et équipe repris du bulletin du mois de sortie.

Audit de la base de production du 2026-12-10 (KAN-346) : des sorties enregistrées avant le 2026-11-08 (reprise
d'octobre, premières sorties à la main) n'ont ni chantier ni équipe, alors que la sortie fige l'affectation de la
période d'emploi qu'elle clôt (écran Cycles d'emploi, « Annuler la sortie », réembauche). Le chantier et l'équipe
deviennent ceux du dernier bulletin de l'employé au mois de la sortie ou avant. Une sortie sans aucun bulletin
jusque-là reste telle quelle.

Ne touche que les sorties sans chantier : sur une base saine, la révision ne fait rien. Tables auditées : révision
MIGRATION, lignes `_aud` et entrée de journal (gabarit de `conventions/database.md`).

Revision ID: 0025_affectation_des_sorties
Revises: 0024_correctifs_audit_sorties
"""

from alembic import op

revision = "0025_affectation_des_sorties"
down_revision = "0024_correctifs_audit_sorties"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    DO $$
    DECLARE
        v_rev BIGINT;
        v_request TEXT := gen_random_uuid()::text;
        v_sorties INTEGER := 0;
    BEGIN
        CREATE TEMPORARY TABLE a_affecter ON COMMIT DROP AS
        SELECT s.id, b.chantier_id, b.equipe_id
          FROM employe_sortie s
          JOIN LATERAL (
              SELECT p.chantier_id, p.equipe_id FROM paie p
               WHERE p.employee_id = s.employee_id AND p.periode <= s.periode
               ORDER BY p.periode DESC LIMIT 1
          ) b ON true
         WHERE s.chantier_id IS NULL;

        IF NOT EXISTS (SELECT 1 FROM a_affecter) THEN
            RETURN;
        END IF;

        INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
        VALUES (now(), NULL, 'Système', 'MIGRATION', v_request, NULL)
        RETURNING id INTO v_rev;

        WITH affectees AS (
            UPDATE employe_sortie s
               SET chantier_id = a.chantier_id, equipe_id = a.equipe_id, version = s.version + 1
              FROM a_affecter a WHERE s.id = a.id
            RETURNING s.*
        )
        INSERT INTO employe_sortie_aud (id, rev, revtype, employee_id, periode, motif, date_embauche, chantier_id,
                                        equipe_id, import_paie)
        SELECT id, v_rev, 1, employee_id, periode, motif, date_embauche, chantier_id, equipe_id, import_paie
          FROM affectees;
        GET DIAGNOSTICS v_sorties = ROW_COUNT;

        INSERT INTO audit_revision_entite (revision_id, entite)
        VALUES (v_rev, 'staport.rh.employee.entities.EmployeeSortie');
        INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat,
                                   utilisateur_nom, origine, request_id, nombre_elements, perimetre, revision_id)
        VALUES (now(), 'OPERATION', 'EMPLOYE_SORTIE', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION',
                v_request, v_sorties,
                jsonb_build_object('migration', '0025_affectation_des_sorties', 'regle', 'AFFECTATION_DU_BULLETIN'),
                v_rev);
    END $$;
    """)


def downgrade() -> None:
    """Rien : les valeurs d'origine restent dans l'audit."""
