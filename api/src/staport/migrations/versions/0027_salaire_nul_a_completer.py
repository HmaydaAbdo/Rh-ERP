"""Révision retirée, conservée vide pour que les bases qui la portent restent reconnues.

Publiée le 2026-12-15 (salaire nul vidé, contrainte `salaire > 0`), appliquée en production, puis retirée sur décision
du propriétaire : un salaire de 0 est accepté. Elle ne fait plus rien ; son identifiant reste car la table
`alembic_version` de la production le porte. La contrainte est rétablie par la révision
`0028_fusion_salaire_zero_accepte`.

Revision ID: 0027_salaire_nul_a_completer
Revises: 0026_fonction_abreviation
"""

revision = "0027_salaire_nul_a_completer"
down_revision = "0026_fonction_abreviation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Volontairement vide : la règle de cette révision est abandonnée."""


def downgrade() -> None:
    """Rien à défaire : `upgrade` n'écrit rien."""
