"""Salaire nul : la fiche redevient « Salaire à compléter », et la base refuse désormais un salaire de 0.

Audit de la base de production du 2026-12-15 : des employés en poste portent un salaire de 0. Ils échappaient au filtre
« Salaire à compléter » (fiches sans salaire) alors qu'un salaire nul n'en est pas un : bulletin, heures
supplémentaires et salaire horaire en sortent faux. Deux chemins l'écrivaient : la modification d'une fiche (0 accepté)
et l'import de paie, qui remplaçait le salaire de la fiche par celui de la ligne, 0 quand la cellule était vide ou
nulle. Les deux refusent ou ignorent désormais un salaire nul ; cette révision vide les salaires nuls existants (et
leur type, déduit du montant) et resserre la contrainte `ck_employe_salaire` à un salaire strictement positif.

Sur une base saine, seule la contrainte change. Tables auditées : révision MIGRATION, lignes `_aud` et entrée de
journal (gabarit de `conventions/database.md`).

Revision ID: 0027_salaire_nul_a_completer
Revises: 0026_fonction_abreviation
"""

from alembic import op

revision = "0027_salaire_nul_a_completer"
down_revision = "0026_fonction_abreviation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    DO $$
    DECLARE
        v_rev BIGINT;
        v_request TEXT := gen_random_uuid()::text;
        v_fiches INTEGER := 0;
    BEGIN
        IF EXISTS (SELECT 1 FROM employe WHERE salaire = 0) THEN
            INSERT INTO audit_revision (horodatage, utilisateur_id, utilisateur_nom, origine, request_id, adresse_ip)
            VALUES (now(), NULL, 'Système', 'MIGRATION', v_request, NULL)
            RETURNING id INTO v_rev;

            WITH videes AS (
                UPDATE employe SET salaire = NULL, type_salaire = NULL, version = version + 1
                 WHERE salaire = 0
                RETURNING *
            )
            INSERT INTO employe_aud (id, rev, revtype, nom_prenom, cin, date_naissance, date_embauche, fonction_id,
                                     chantier_id, statut, equipe_id, salaire, type_salaire, matricule_cnss,
                                     date_declaration_cnss, civilite)
            SELECT id, v_rev, 1, nom_prenom, cin, date_naissance, date_embauche, fonction_id, chantier_id, statut,
                   equipe_id, salaire, type_salaire, matricule_cnss, date_declaration_cnss, civilite
              FROM videes;
            GET DIAGNOSTICS v_fiches = ROW_COUNT;

            INSERT INTO audit_revision_entite (revision_id, entite)
            VALUES (v_rev, 'staport.rh.employee.entities.Employee');
            INSERT INTO audit_journal (horodatage, categorie, action, type_operation, resultat,
                                       utilisateur_nom, origine, request_id, nombre_elements, perimetre, revision_id)
            VALUES (now(), 'OPERATION', 'EMPLOYE_MODIFICATION', 'UPDATE', 'SUCCES', 'Système', 'MIGRATION',
                    v_request, v_fiches,
                    jsonb_build_object('migration', '0027_salaire_nul_a_completer', 'regle', 'SALAIRE_NUL_A_COMPLETER'),
                    v_rev);
        END IF;

        ALTER TABLE employe DROP CONSTRAINT ck_employe_salaire;
        ALTER TABLE employe ADD CONSTRAINT ck_employe_salaire CHECK (salaire IS NULL OR salaire > 0);
    END $$;
    """)


def downgrade() -> None:
    """La contrainte revient à `>= 0` ; les salaires d'origine restent dans l'audit."""
    op.execute("""
    ALTER TABLE employe DROP CONSTRAINT ck_employe_salaire;
    ALTER TABLE employe ADD CONSTRAINT ck_employe_salaire CHECK (salaire IS NULL OR salaire >= 0);
    """)
