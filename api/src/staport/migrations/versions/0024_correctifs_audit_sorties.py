"""Correctifs de l'audit des sorties du 2026-12-10 : une note sans sens, une sortie manquante, neuf dates de retour.

Décisions du propriétaire (2026-12-10), prises cas par cas sur l'audit de la base de production :

1. Bulletin de novembre 2026 de l'employé 6959 : l'observation « TER » est effacée (il reste en poste, rien d'autre ne
   change).
2. Employé 6971, inactif sans aucune sortie : recruté, quelques jours travaillés, parti en STC. Une sortie « STC » est
   posée en 2026-11, son bulletin porte « STC » et sa ligne d'heures sup de novembre suit la règle STC (STC = montant,
   net = forfait).
3. Employés inactifs dont la fiche porte encore la date d'embauche d'une période d'emploi antérieure à leur dernier
   retour (sortis, revenus, ressortis) : la date de la fiche devient celle de leur dernière période, déjà enregistrée
   sur leur dernière sortie (le premier jour du premier mois payé après le retour).

Chaque règle ne touche que les lignes qui présentent le défaut : sur une base saine, la révision ne fait rien. Tables
auditées : révision MIGRATION, lignes `_aud` et entrées de journal (gabarit de `conventions/database.md`).

Revision ID: 0024_correctifs_audit_sorties
Revises: 0023_observation_stc_abandon
"""

from alembic import op

revision = "0024_correctifs_audit_sorties"
down_revision = "0023_observation_stc_abandon"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    DO $$
    DECLARE
        v_rev BIGINT;
        v_request TEXT := gen_random_uuid()::text;
        v_ter INTEGER := 0;
        v_sorties INTEGER := 0;
        v_bulletins INTEGER := 0;
        v_heures INTEGER := 0;
        v_fiches INTEGER := 0;
    BEGIN
        -- 1. Observation « TER » du bulletin de novembre de l'employé 6959, resté en poste et sans sortie.
        CREATE TEMPORARY TABLE ter_a_effacer ON COMMIT DROP AS
        SELECT p.id FROM paie p JOIN employe e ON e.id = p.employee_id
         WHERE p.employee_id = 6959 AND p.periode = 202611 AND p.observation = 'TER'
           AND e.statut = 'ACTIF'
           AND NOT EXISTS (SELECT 1 FROM employe_sortie s WHERE s.employee_id = p.employee_id);

        -- 2. Employé 6971 : inactif sans sortie, avec un bulletin de novembre.
        CREATE TEMPORARY TABLE a_sortir ON COMMIT DROP AS
        SELECT e.id AS employee_id, e.date_embauche, p.id AS paie_id, p.chantier_id, p.equipe_id
          FROM employe e JOIN paie p ON p.employee_id = e.id AND p.periode = 202611
         WHERE e.id = 6971 AND e.statut = 'INACTIF'
           AND NOT EXISTS (SELECT 1 FROM employe_sortie s WHERE s.employee_id = e.id);

        -- 3. Inactifs sortis deux fois ou plus dont la fiche date d'une période antérieure à leur dernier retour.
        CREATE TEMPORARY TABLE a_dater ON COMMIT DROP AS
        WITH classees AS (
            SELECT s.employee_id, s.periode, s.date_embauche,
                   lag(s.periode) OVER (PARTITION BY s.employee_id ORDER BY s.periode) AS precedente,
                   row_number() OVER (PARTITION BY s.employee_id ORDER BY s.periode DESC) AS rang
              FROM employe_sortie s
        )
        SELECT e.id AS employee_id, c.date_embauche AS date_retour
          FROM classees c JOIN employe e ON e.id = c.employee_id
         WHERE c.rang = 1 AND c.precedente IS NOT NULL AND e.statut = 'INACTIF'
           AND c.date_embauche IS NOT NULL
           AND e.date_embauche IS DISTINCT FROM c.date_embauche
           AND (extract(year FROM e.date_embauche) * 100 + extract(month FROM e.date_embauche)) <= c.precedente
           AND (extract(year FROM c.date_embauche) * 100 + extract(month FROM c.date_embauche)) > c.precedente;

        IF NOT EXISTS (SELECT 1 FROM ter_a_effacer) AND NOT EXISTS (SELECT 1 FROM a_sortir)
           AND NOT EXISTS (SELECT 1 FROM a_dater) THEN
            RETURN;
        END IF;

        INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
        VALUES (now(), NULL, 'Système', 'MIGRATION', v_request, NULL)
        RETURNING id INTO v_rev;

        -- 1. Observation effacée.
        WITH effacees AS (
            UPDATE paie p SET observation = NULL, version = p.version + 1
              FROM ter_a_effacer t WHERE p.id = t.id
            RETURNING p.*
        )
        INSERT INTO paie_aud (id, rev, revtype, employee_id, periode, fonction_id, chantier_id, equipe_id,
                              nombre_jours_travailles, jours_recuperation_ouvrable, jours_recuperation_dimanche,
                              salaire_mensuel, prime_roulage_ordinaire, prime_roulage_dimanche, salaire_total,
                              observation)
        SELECT id, v_rev, 1, employee_id, periode, fonction_id, chantier_id, equipe_id, nombre_jours_travailles,
               jours_recuperation_ouvrable, jours_recuperation_dimanche, salaire_mensuel, prime_roulage_ordinaire,
               prime_roulage_dimanche, salaire_total, observation
          FROM effacees;
        GET DIAGNOSTICS v_ter = ROW_COUNT;

        -- 2. Sortie STC, bulletin STC, heures sup en règle STC.
        WITH posees AS (
            INSERT INTO employe_sortie (employee_id, periode, motif, date_embauche, chantier_id, equipe_id, import_paie)
            SELECT employee_id, 202611, 'STC', date_embauche, chantier_id, equipe_id, false FROM a_sortir
            RETURNING *
        )
        INSERT INTO employe_sortie_aud (id, rev, revtype, employee_id, periode, motif, date_embauche, chantier_id,
                                        equipe_id, import_paie)
        SELECT id, v_rev, 0, employee_id, periode, motif, date_embauche, chantier_id, equipe_id, import_paie
          FROM posees;
        GET DIAGNOSTICS v_sorties = ROW_COUNT;

        WITH marquees AS (
            UPDATE paie p SET observation = 'STC', version = p.version + 1
              FROM a_sortir a WHERE p.id = a.paie_id AND p.observation IS DISTINCT FROM 'STC'
            RETURNING p.*
        )
        INSERT INTO paie_aud (id, rev, revtype, employee_id, periode, fonction_id, chantier_id, equipe_id,
                              nombre_jours_travailles, jours_recuperation_ouvrable, jours_recuperation_dimanche,
                              salaire_mensuel, prime_roulage_ordinaire, prime_roulage_dimanche, salaire_total,
                              observation)
        SELECT id, v_rev, 1, employee_id, periode, fonction_id, chantier_id, equipe_id, nombre_jours_travailles,
               jours_recuperation_ouvrable, jours_recuperation_dimanche, salaire_mensuel, prime_roulage_ordinaire,
               prime_roulage_dimanche, salaire_total, observation
          FROM marquees;
        GET DIAGNOSTICS v_bulletins = ROW_COUNT;

        WITH alignees AS (
            UPDATE heures_supp h
               SET est_stc_ou_sortie = TRUE, stc_dh = h.montant,
                   net_a_payer = h.montant - h.montant + COALESCE(h.forfait, 0), version = h.version + 1
              FROM a_sortir a
             WHERE h.employee_id = a.employee_id AND h.periode = 202611 AND NOT h.est_stc_ou_sortie
            RETURNING h.*
        )
        INSERT INTO heures_supp_aud (id, rev, revtype, employee_id, paie_id, fonction_id, chantier_id, periode,
                                     salaire_reference, type_salaire_reference, s_h, p_h, montant, est_stc_ou_sortie,
                                     stc_dh, forfait, net_a_payer)
        SELECT id, v_rev, 1, employee_id, paie_id, fonction_id, chantier_id, periode, salaire_reference,
               type_salaire_reference, s_h, p_h, montant, est_stc_ou_sortie, stc_dh, forfait, net_a_payer
          FROM alignees;
        GET DIAGNOSTICS v_heures = ROW_COUNT;

        -- 3. Dates d'embauche des fiches.
        WITH datees AS (
            UPDATE employe e SET date_embauche = d.date_retour, version = e.version + 1
              FROM a_dater d WHERE e.id = d.employee_id
            RETURNING e.*
        )
        INSERT INTO employe_aud (id, rev, revtype, nom_prenom, cin, date_naissance, date_embauche, fonction_id,
                                 chantier_id, statut, equipe_id, salaire, type_salaire, matricule_cnss,
                                 date_declaration_cnss, civilite)
        SELECT id, v_rev, 1, nom_prenom, cin, date_naissance, date_embauche, fonction_id, chantier_id, statut,
               equipe_id, salaire, type_salaire, matricule_cnss, date_declaration_cnss, civilite
          FROM datees;
        GET DIAGNOSTICS v_fiches = ROW_COUNT;

        INSERT INTO audit_revision_entite (revision_id, entite) VALUES
            (v_rev, 'staport.rh.paie.entities.Paie'),
            (v_rev, 'staport.rh.employee.entities.Employee'),
            (v_rev, 'staport.rh.employee.entities.EmployeeSortie'),
            (v_rev, 'staport.rh.heuresupp.entities.HeureSupp');
        IF v_ter + v_bulletins > 0 THEN
            INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat,
                                       utilisateur_nom, origine, request_id, nombre_elements, perimetre, revision_id)
            VALUES (now(), 'OPERATION', 'PAIE_MODIFICATION', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION', v_request,
                    v_ter + v_bulletins,
                    jsonb_build_object('migration', '0024_correctifs_audit_sorties',
                                       'regle', 'OBSERVATION_EFFACEE_OU_STC'), v_rev);
        END IF;
        IF v_sorties > 0 THEN
            INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat,
                                       utilisateur_nom, origine, request_id, nombre_elements, perimetre, revision_id)
            VALUES (now(), 'OPERATION', 'EMPLOYE_SORTIE', 'CREATE', 'SUCCES', 'Système', 'MIGRATION', v_request,
                    v_sorties,
                    jsonb_build_object('migration', '0024_correctifs_audit_sorties',
                                       'regle', 'INACTIF_SANS_SORTIE'), v_rev);
        END IF;
        IF v_heures > 0 THEN
            INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat,
                                       utilisateur_nom, origine, request_id, nombre_elements, perimetre, revision_id)
            VALUES (now(), 'OPERATION', 'HEURES_SUP_MODIFICATION', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION',
                    v_request, v_heures,
                    jsonb_build_object('migration', '0024_correctifs_audit_sorties', 'regle', 'REGLE_STC'), v_rev);
        END IF;
        IF v_fiches > 0 THEN
            INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat,
                                       utilisateur_nom, origine, request_id, nombre_elements, perimetre, revision_id)
            VALUES (now(), 'OPERATION', 'EMPLOYE_MODIFICATION', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION',
                    v_request, v_fiches,
                    jsonb_build_object('migration', '0024_correctifs_audit_sorties',
                                       'regle', 'DATE_DERNIER_RETOUR'), v_rev);
        END IF;
    END $$;
    """)


def downgrade() -> None:
    """Rien : les valeurs d'origine restent dans l'audit, et les fiches ont pu être corrigées depuis."""
