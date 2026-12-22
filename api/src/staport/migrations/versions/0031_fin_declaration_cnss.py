"""Fin de déclaration CNSS de chaque période d'emploi close (KAN-366).

Décision du propriétaire (2026-12-22) : le certificat de travail, réservé aux employés sortis, imprime le début et la
fin de la déclaration CNSS de la période quittée. La fin n'existe que pour une période close : la sortie la porte.
Colonnes vides ajoutées à `employe_sortie` et à son audit ; aucune donnée n'est modifiée.

Revision ID: 0031_fin_declaration_cnss
Revises: 0030_charge_rh_sans_paie
"""

from alembic import op

revision = "0031_fin_declaration_cnss"
down_revision = "0030_charge_rh_sans_paie"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE employe_sortie ADD COLUMN date_fin_declaration_cnss DATE;
    ALTER TABLE employe_sortie_aud ADD COLUMN date_fin_declaration_cnss DATE;
    """)


def downgrade() -> None:
    op.execute("""
    ALTER TABLE employe_sortie_aud DROP COLUMN date_fin_declaration_cnss;
    ALTER TABLE employe_sortie DROP COLUMN date_fin_declaration_cnss;
    """)
