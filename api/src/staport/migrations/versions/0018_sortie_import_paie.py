"""Départs enregistrés par un import de paie (KAN-340) : la suppression du mois les efface avec lui.

- `employe_sortie` et `employe_sortie_aud` reçoivent `import_paie` (faux par défaut) : vrai pour un départ confirmé à
  l'import d'un mois (ligne STC ou sortie, ou employé absent du fichier) ;
- reprise : un départ créé dans la même révision qu'une entrée de journal `PAIE_IMPORT` vient de cet import. Les
  autres (saisis par les RH, déduits d'un bulletin) restent faux.

Tables auditées : révision MIGRATION, lignes `_aud` et entrée de journal (gabarit de `conventions/database.md`).

Revision ID: 0018_sortie_import_paie
Revises: 0017_sortie_periode_emploi
"""

from alembic import op

revision = "0018_sortie_import_paie"
down_revision = "0017_sortie_periode_emploi"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE employe_sortie ADD COLUMN import_paie BOOLEAN NOT NULL DEFAULT false;
    ALTER TABLE employe_sortie_aud ADD COLUMN import_paie BOOLEAN;

    DO $$
    DECLARE
        v_rev BIGINT;
        v_sorties INTEGER := 0;
        v_request TEXT := gen_random_uuid()::text;
    BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM employe_sortie_aud a
              JOIN audit_journal j ON j.revision_id = a.rev AND j.action = 'PAIE_IMPORT'
             WHERE a.revtype = 0
        ) THEN
            RETURN;
        END IF;

        INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
        VALUES (now(), NULL, 'Système', 'MIGRATION', v_request, NULL)
        RETURNING id INTO v_rev;

        WITH reprises AS (
            UPDATE employe_sortie es
               SET import_paie = true,
                   version = es.version + 1
             WHERE es.id IN (
                   SELECT a.id FROM employe_sortie_aud a
                     JOIN audit_journal j ON j.revision_id = a.rev AND j.action = 'PAIE_IMPORT'
                    WHERE a.revtype = 0
             )
            RETURNING es.*
        )
        INSERT INTO employe_sortie_aud (id, rev, revtype, employee_id, periode, motif, date_embauche, chantier_id,
                                        equipe_id, import_paie)
        SELECT id, v_rev, 1, employee_id, periode, motif, date_embauche, chantier_id, equipe_id, import_paie
          FROM reprises;
        GET DIAGNOSTICS v_sorties = ROW_COUNT;

        INSERT INTO audit_revision_entite (revision_id, entite)
        VALUES (v_rev, 'staport.rh.employee.entities.EmployeeSortie');
        INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat,
                                   utilisateur_nom, origine, request_id, nombre_elements, perimetre, revision_id)
        VALUES (now(), 'OPERATION', 'EMPLOYE_SORTIE', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION',
                v_request, v_sorties,
                jsonb_build_object('migration', '0018_sortie_import_paie', 'regle', 'DEPART_IMPORT_PAIE'), v_rev);
    END $$;
    """)


def downgrade() -> None:
    op.execute("""
    ALTER TABLE employe_sortie_aud DROP COLUMN import_paie;
    ALTER TABLE employe_sortie DROP COLUMN import_paie;
    """)
