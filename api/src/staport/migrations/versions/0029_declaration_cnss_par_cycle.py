"""Déclaration CNSS par période d'emploi, jamais antérieure à l'embauche (KAN-351).

Décisions du propriétaire (2026-12-18), prises sur l'export de production du même jour : on recrute d'abord, on déclare
ensuite ; le premier mois de paie est le mois d'embauche ; la déclaration appartient à sa période d'emploi (chaque
retour a sa nouvelle date d'embauche et sa nouvelle déclaration).

1. `employe_sortie` (et son audit) reçoit `date_declaration_cnss` : la déclaration de la période que la sortie a close.
2. Reprise des fiches dont la déclaration précède la date d'embauche :
   - la déclaration tombe dans la période de la fiche (aucune sortie avant cette embauche, ou déclaration d'un mois
     postérieur à la sortie précédente) : la date d'embauche devient la date de déclaration, ou le premier jour du
     premier mois payé de la période si un bulletin précède le mois de déclaration. La sortie qui a clos cette période
     (employé sorti) suit ;
   - la déclaration date d'une période précédente (réembauché) : elle est posée sur la sortie qui a clos cette
     période, dont la date d'embauche est alignée de la même façon si elle lui est postérieure. La fiche garde sa
     date : la période en cours reste « CNSS à déclarer » (règle calculée, `cnss.a_redeclarer`).

Sur une base saine, la reprise ne fait rien. Tables auditées : révision MIGRATION, lignes `_aud` et entrée de journal
(gabarit de `conventions/database.md`).

Revision ID: 0029_declaration_cnss_par_cycle
Revises: 0028_fusion_salaire_zero_accepte
"""

from alembic import op

revision = "0029_declaration_cnss_par_cycle"
down_revision = "0028_fusion_salaire_zero_accepte"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE employe_sortie ADD COLUMN date_declaration_cnss DATE;
    ALTER TABLE employe_sortie_aud ADD COLUMN date_declaration_cnss DATE;

    DO $$
    DECLARE
        v_rev BIGINT;
        v_request TEXT := gen_random_uuid()::text;
        v_fiches INTEGER := 0;
        v_sorties INTEGER := 0;
    BEGIN
        CREATE TEMPORARY TABLE cnss_cas ON COMMIT DROP AS
        WITH fiches AS (
            SELECT e.id, e.date_embauche AS embauche, e.date_declaration_cnss AS declaration,
                   to_char(e.date_embauche, 'YYYYMM')::int AS mois_embauche,
                   to_char(e.date_declaration_cnss, 'YYYYMM')::int AS mois_declaration
              FROM employe e
             WHERE e.date_declaration_cnss < e.date_embauche
        )
        SELECT f.*,
               (SELECT max(s.periode) FROM employe_sortie s
                 WHERE s.employee_id = f.id AND s.periode < f.mois_embauche) AS precedente
          FROM fiches f;

        -- Période de la fiche : nouvelle date d'embauche.
        CREATE TEMPORARY TABLE cnss_fiches ON COMMIT DROP AS
        SELECT c.id, c.embauche AS ancienne, c.mois_embauche,
               COALESCE((SELECT make_date(min(p.periode) / 100, min(p.periode) % 100, 1) FROM paie p
                          WHERE p.employee_id = c.id AND p.periode < c.mois_declaration
                            AND (c.precedente IS NULL OR p.periode > c.precedente)),
                        c.declaration) AS nouvelle
          FROM cnss_cas c
         WHERE c.precedente IS NULL OR c.mois_declaration > c.precedente;

        -- Période précédente : la sortie qui l'a close garde la déclaration, et sa date d'embauche s'aligne.
        CREATE TEMPORARY TABLE cnss_sorties ON COMMIT DROP AS
        WITH cibles AS (
            SELECT c.id AS employee_id, c.declaration, c.mois_declaration,
                   (SELECT min(s.periode) FROM employe_sortie s
                     WHERE s.employee_id = c.id AND s.periode >= c.mois_declaration) AS periode
              FROM cnss_cas c
             WHERE c.precedente IS NOT NULL AND c.mois_declaration <= c.precedente
        )
        SELECT s.id, x.declaration,
               -- une date d'embauche inconnue le reste (LEAST ignore les valeurs vides)
               LEAST(s.date_embauche,
                     COALESCE((SELECT make_date(min(p.periode) / 100, min(p.periode) % 100, 1) FROM paie p
                                WHERE p.employee_id = x.employee_id AND p.periode < x.mois_declaration
                                  AND p.periode > COALESCE((SELECT max(a.periode) FROM employe_sortie a
                                                             WHERE a.employee_id = x.employee_id
                                                               AND a.periode < x.periode), 0)),
                              x.declaration) + (s.date_embauche - s.date_embauche)) AS embauche
          FROM cibles x JOIN employe_sortie s ON s.employee_id = x.employee_id AND s.periode = x.periode
         WHERE s.date_declaration_cnss IS NULL;

        -- La sortie qui a clos la période de la fiche (employé sorti) suit la nouvelle date d'embauche.
        INSERT INTO cnss_sorties (id, declaration, embauche)
        SELECT s.id, NULL, f.nouvelle
          FROM cnss_fiches f JOIN employe_sortie s
            ON s.employee_id = f.id AND s.date_embauche = f.ancienne AND s.periode >= f.mois_embauche;

        IF NOT EXISTS (SELECT 1 FROM cnss_fiches) AND NOT EXISTS (SELECT 1 FROM cnss_sorties) THEN
            RETURN;
        END IF;

        INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
        VALUES (now(), NULL, 'Système', 'MIGRATION', v_request, NULL)
        RETURNING id INTO v_rev;

        WITH datees AS (
            UPDATE employe e SET date_embauche = f.nouvelle, version = e.version + 1
              FROM cnss_fiches f WHERE e.id = f.id
            RETURNING e.*
        )
        INSERT INTO employe_aud (id, rev, revtype, nom_prenom, cin, date_naissance, date_embauche, fonction_id,
                                 chantier_id, statut, equipe_id, salaire, type_salaire, matricule_cnss,
                                 date_declaration_cnss, civilite, banque_id, rib)
        SELECT id, v_rev, 1, nom_prenom, cin, date_naissance, date_embauche, fonction_id, chantier_id, statut,
               equipe_id, salaire, type_salaire, matricule_cnss, date_declaration_cnss, civilite, banque_id, rib
          FROM datees;
        GET DIAGNOSTICS v_fiches = ROW_COUNT;

        WITH closes AS (
            UPDATE employe_sortie s
               SET date_declaration_cnss = COALESCE(c.declaration, s.date_declaration_cnss),
                   date_embauche = c.embauche, version = s.version + 1
              FROM cnss_sorties c WHERE s.id = c.id
            RETURNING s.*
        )
        INSERT INTO employe_sortie_aud (id, rev, revtype, employee_id, periode, motif, date_embauche, chantier_id,
                                        equipe_id, import_paie, date_declaration_cnss)
        SELECT id, v_rev, 1, employee_id, periode, motif, date_embauche, chantier_id, equipe_id, import_paie,
               date_declaration_cnss
          FROM closes;
        GET DIAGNOSTICS v_sorties = ROW_COUNT;

        INSERT INTO audit_revision_entite (revision_id, entite) VALUES
            (v_rev, 'staport.rh.employee.entities.Employee'),
            (v_rev, 'staport.rh.employee.entities.EmployeeSortie');
        INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat,
                                   utilisateur_nom, origine, request_id, nombre_elements, perimetre, revision_id)
        VALUES (now(), 'OPERATION', 'EMPLOYE_MODIFICATION', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION', v_request,
                v_fiches + v_sorties,
                jsonb_build_object('migration', '0029_declaration_cnss_par_cycle',
                                   'regle', 'DECLARATION_CNSS_AVANT_EMBAUCHE',
                                   'fiches', v_fiches, 'sorties', v_sorties), v_rev);
    END $$;
    """)


def downgrade() -> None:
    """Les colonnes partent ; les dates d'embauche reprises restent (leur ancienne valeur est dans l'audit)."""
    op.execute("""
    ALTER TABLE employe_sortie_aud DROP COLUMN date_declaration_cnss;
    ALTER TABLE employe_sortie DROP COLUMN date_declaration_cnss;
    """)
