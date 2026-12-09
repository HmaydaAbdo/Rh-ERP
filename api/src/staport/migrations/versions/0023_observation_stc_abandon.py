"""L'observation d'un bulletin ne dit plus « sortie » : « STC » ou « Abandon », fidèle à la sortie du mois.

Décision du propriétaire (2026-12-09) : le mot « sortie » disparaît de l'application, l'observation d'un bulletin sorti
est exactement le motif de sa sortie. Les observations « sortie » deviennent « Abandon », « stc » (toute casse) devient
« STC », et chaque bulletin d'un mois de sortie porte le motif de cette sortie, en écrasant l'ancienne observation.

Revision ID: 0023_observation_stc_abandon
Revises: 0022_motifs_sortie_stc_abandon
"""

from alembic import op

revision = "0023_observation_stc_abandon"
down_revision = "0022_motifs_sortie_stc_abandon"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE paie SET observation = CASE lower(btrim(observation)) WHEN 'stc' THEN 'STC' ELSE 'Abandon' END "
        "WHERE lower(btrim(observation)) IN ('stc', 'sortie', 'abandon') "
        "AND observation IS DISTINCT FROM CASE lower(btrim(observation)) WHEN 'stc' THEN 'STC' ELSE 'Abandon' END"
    )
    op.execute(
        "UPDATE paie SET observation = s.motif FROM employe_sortie s "
        "WHERE paie.employee_id = s.employee_id AND paie.periode = s.periode "
        "AND s.motif IN ('STC', 'Abandon') AND paie.observation IS DISTINCT FROM s.motif"
    )


def downgrade() -> None:
    """Rien : les observations d'origine ne sont pas conservées."""
