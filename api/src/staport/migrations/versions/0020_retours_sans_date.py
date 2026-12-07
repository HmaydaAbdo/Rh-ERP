"""Employés en poste dont le retour n'était pas daté (KAN-337) : périodes « à vérifier » de l'écran Cycles d'emploi.

Décision du propriétaire (2026-12-07), selon le motif du dernier départ, quand une paie existe après lui :

- « STC » ou « Sortie » : c'est un retour. La date d'embauche de la fiche devient le premier jour du premier mois payé
  après le départ ;
- « conakry » ou « sans motif », avec un seul mois sans paie : simple absence. Le départ est retiré, l'emploi continue.

Tout autre cas reste « à vérifier » : l'application ne devine pas.

Tables auditées : révision MIGRATION, lignes `_aud` et entrées de journal (gabarit de `conventions/database.md`).

Revision ID: 0020_retours_sans_date
Revises: 0019_departs_dates_embauche
"""

from alembic import op

revision = "0020_retours_sans_date"
down_revision = "0019_departs_dates_embauche"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    DO $$
    DECLARE
        v_rev BIGINT;
        v_request TEXT := gen_random_uuid()::text;
        v_fiches INTEGER := 0;
        v_departs INTEGER := 0;
    BEGIN
        CREATE TEMPORARY TABLE a_reprendre ON COMMIT DROP AS
        WITH dernier AS (
            SELECT DISTINCT ON (employee_id) id, employee_id, periode, lower(btrim(motif)) AS motif
              FROM employe_sortie
             ORDER BY employee_id, periode DESC, id DESC
        )
        SELECT d.id AS sortie_id, d.employee_id, d.motif,
               make_date(d.periode / 100, d.periode % 100, 1) AS mois_depart,
               (SELECT make_date(min(p.periode) / 100, min(p.periode) % 100, 1) FROM paie p
                 WHERE p.employee_id = d.employee_id AND p.periode > d.periode) AS reprise
          FROM dernier d
          JOIN employe e ON e.id = d.employee_id
         WHERE e.statut = 'ACTIF'
           AND (e.date_embauche IS NULL
                OR (extract(year FROM e.date_embauche) * 100 + extract(month FROM e.date_embauche)) <= d.periode);

        IF NOT EXISTS (SELECT 1 FROM a_reprendre WHERE reprise IS NOT NULL
                          AND (motif IN ('stc', 'sortie')
                               OR (motif IN ('conakry', 'sans motif')
                                   AND reprise = mois_depart + interval '1 month'))) THEN
            RETURN;
        END IF;

        INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
        VALUES (now(), NULL, 'Système', 'MIGRATION', v_request, NULL)
        RETURNING id INTO v_rev;

        WITH modifiees AS (
            UPDATE employe e
               SET date_embauche = a.reprise,
                   version = e.version + 1
              FROM a_reprendre a
             WHERE e.id = a.employee_id AND a.reprise IS NOT NULL AND a.motif IN ('stc', 'sortie')
            RETURNING e.*
        )
        INSERT INTO employe_aud (id, rev, revtype, nom_prenom, cin, date_naissance, date_embauche, fonction_id,
                                 chantier_id, statut, equipe_id, salaire, type_salaire, matricule_cnss,
                                 date_declaration_cnss, civilite)
        SELECT id, v_rev, 1, nom_prenom, cin, date_naissance, date_embauche, fonction_id, chantier_id, statut,
               equipe_id, salaire, type_salaire, matricule_cnss, date_declaration_cnss, civilite
          FROM modifiees;
        GET DIAGNOSTICS v_fiches = ROW_COUNT;

        WITH retirees AS (
            DELETE FROM employe_sortie es
             USING a_reprendre a
             WHERE es.id = a.sortie_id AND a.motif IN ('conakry', 'sans motif')
               AND a.reprise = a.mois_depart + interval '1 month'
            RETURNING es.*
        )
        INSERT INTO employe_sortie_aud (id, rev, revtype, employee_id, periode, motif, date_embauche, chantier_id,
                                        equipe_id, import_paie)
        SELECT id, v_rev, 2, employee_id, periode, motif, date_embauche, chantier_id, equipe_id, import_paie
          FROM retirees;
        GET DIAGNOSTICS v_departs = ROW_COUNT;

        INSERT INTO audit_revision_entite (revision_id, entite) VALUES
            (v_rev, 'staport.rh.employee.entities.Employee'),
            (v_rev, 'staport.rh.employee.entities.EmployeeSortie');
        INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat,
                                   utilisateur_nom, origine, request_id, nombre_elements, perimetre, revision_id)
        VALUES
            (now(), 'OPERATION', 'EMPLOYE_MODIFICATION', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION', v_request,
             v_fiches, jsonb_build_object('migration', '0020_retours_sans_date', 'regle', 'RETOUR_DATE'), v_rev),
            (now(), 'OPERATION', 'EMPLOYE_SORTIE_SUPPRESSION', 'DELETE', 'SUCCES', 'Système', 'MIGRATION', v_request,
             v_departs, jsonb_build_object('migration', '0020_retours_sans_date', 'regle', 'SIMPLE_ABSENCE'), v_rev);
    END $$;
    """)


def downgrade() -> None:
    """Rien : les dates et les départs retirés restent dans l'audit, et les fiches ont pu être corrigées depuis."""
