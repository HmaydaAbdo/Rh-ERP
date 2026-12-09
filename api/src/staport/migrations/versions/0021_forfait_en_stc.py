"""Le forfait des heures supplémentaires est permis pour un bulletin STC/sortie (KAN-345).

Décision du propriétaire (2026-12-09) : le gestionnaire de paie fait d'abord la paie, puis renseigne les heures
supplémentaires ; un employé déjà sorti ne doit donc pas se voir refuser le forfait. La contrainte
`ck_heures_supp_forfait_stc` (« pas de forfait si STC/sortie ») est retirée ; le Montant des heures reste porté en
STC, le Net à payer vaut alors le forfait.

Revision ID: 0021_forfait_en_stc
Revises: 0020_retours_sans_date
"""

from alembic import op

revision = "0021_forfait_en_stc"
down_revision = "0020_retours_sans_date"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE heures_supp DROP CONSTRAINT IF EXISTS ck_heures_supp_forfait_stc")


def downgrade() -> None:
    """Rien : des forfaits en STC ont pu être saisis depuis ; rétablir la contrainte les rendrait invalides."""
