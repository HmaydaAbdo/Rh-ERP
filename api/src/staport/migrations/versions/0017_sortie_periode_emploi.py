"""Sortie d'un employé (KAN-328) : chaque départ garde la période d'emploi qu'il clôt.

- `employe_sortie` et `employe_sortie_aud` reçoivent `date_embauche`, `chantier_id` et `equipe_id` : la date
  d'embauche de la période close, et l'affectation que l'annulation d'une sortie rétablit ;
- reprise : le dernier départ de chaque employé sorti reçoit la date d'embauche de sa fiche, et le chantier et l'équipe
  de son dernier bulletin à ce mois ou avant. Les départs plus anciens restent vides : leur période n'est pas connue.

Tables auditées : révision MIGRATION, lignes `_aud` et entrée de journal (gabarit de `conventions/database.md`).

Revision ID: 0017_sortie_periode_emploi
Revises: 0016_droits_employes
"""

from alembic import op

revision = "0017_sortie_periode_emploi"
down_revision = "0016_droits_employes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE employe_sortie
        ADD COLUMN date_embauche DATE,
        ADD COLUMN chantier_id BIGINT,
        ADD COLUMN equipe_id BIGINT,
        ADD CONSTRAINT fk_employe_sortie_chantier FOREIGN KEY (chantier_id) REFERENCES chantier (id) ON DELETE SET NULL,
        ADD CONSTRAINT fk_employe_sortie_equipe FOREIGN KEY (equipe_id) REFERENCES equipe (id) ON DELETE SET NULL;
    ALTER TABLE employe_sortie_aud
        ADD COLUMN date_embauche DATE,
        ADD COLUMN chantier_id BIGINT,
        ADD COLUMN equipe_id BIGINT;

    DO $$
    DECLARE
        v_rev BIGINT;
        v_sorties INTEGER := 0;
        v_request TEXT := gen_random_uuid()::text;
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM employe WHERE statut = 'INACTIF') THEN
            RETURN;
        END IF;

        INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
        VALUES (now(), NULL, 'Système', 'MIGRATION', v_request, NULL)
        RETURNING id INTO v_rev;

        WITH dernieres AS (
            SELECT DISTINCT ON (es.employee_id) es.id, es.periode, e.date_embauche, e.id AS employe
              FROM employe_sortie es
              JOIN employe e ON e.id = es.employee_id
             WHERE e.statut = 'INACTIF'
             ORDER BY es.employee_id, es.periode DESC
        ), reprises AS (
            UPDATE employe_sortie es
               SET date_embauche = d.date_embauche,
                   chantier_id = b.chantier_id,
                   equipe_id = b.equipe_id,
                   version = es.version + 1
              FROM dernieres d
              LEFT JOIN LATERAL (
                  SELECT p.chantier_id, p.equipe_id FROM paie p
                   WHERE p.employee_id = d.employe AND p.periode <= d.periode
                   ORDER BY p.periode DESC LIMIT 1
              ) b ON TRUE
             WHERE es.id = d.id
            RETURNING es.*
        )
        INSERT INTO employe_sortie_aud (id, rev, revtype, employee_id, periode, motif, date_embauche, chantier_id,
                                        equipe_id)
        SELECT id, v_rev, 1, employee_id, periode, motif, date_embauche, chantier_id, equipe_id FROM reprises;
        GET DIAGNOSTICS v_sorties = ROW_COUNT;

        INSERT INTO audit_revision_entite (revision_id, entite)
        VALUES (v_rev, 'staport.rh.employee.entities.EmployeeSortie');
        INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat,
                                   utilisateur_nom, origine, request_id, nombre_elements, perimetre, revision_id)
        VALUES (now(), 'OPERATION', 'EMPLOYE_SORTIE', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION',
                v_request, v_sorties,
                jsonb_build_object('migration', '0017_sortie_periode_emploi', 'regle', 'PERIODE_CLOSE'), v_rev);
    END $$;
    """)


def downgrade() -> None:
    op.execute("""
    ALTER TABLE employe_sortie_aud DROP COLUMN date_embauche, DROP COLUMN chantier_id, DROP COLUMN equipe_id;
    ALTER TABLE employe_sortie DROP COLUMN date_embauche, DROP COLUMN chantier_id, DROP COLUMN equipe_id;
    """)
