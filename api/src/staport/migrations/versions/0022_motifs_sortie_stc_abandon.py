"""Deux motifs de sortie seulement : STC et Abandon.

Décision du propriétaire (2026-12-09) : tout départ est soit « STC », soit « Abandon » (la « sortie » de l'ancienne
version, posée par l'observation « sortie » du fichier de paie, ou par l'absence d'un employé payé le mois précédent).
Les anciens motifs libres (Démission, « Absent du fichier », « Sortie », « Autre : … », motif vide…) deviennent
« Abandon » ; « STC » reste « STC », quelle que soit sa casse.

Revision ID: 0022_motifs_sortie_stc_abandon
Revises: 0021_forfait_en_stc
"""

from alembic import op

revision = "0022_motifs_sortie_stc_abandon"
down_revision = "0021_forfait_en_stc"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE employe_sortie SET motif = CASE WHEN lower(btrim(motif)) = 'stc' THEN 'STC' ELSE 'Abandon' END "
        "WHERE motif IS DISTINCT FROM 'STC' AND motif IS DISTINCT FROM 'Abandon'"
    )


def downgrade() -> None:
    """Rien : les motifs d'origine ne sont pas conservés."""
