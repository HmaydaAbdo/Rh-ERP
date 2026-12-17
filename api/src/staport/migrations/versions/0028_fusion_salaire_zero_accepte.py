"""Fusion des deux révisions 0027 et salaire de 0 de nouveau accepté.

`0027_salaire_nul_a_completer` (retirée, gardée vide) et `0027_banques_et_rib` partent toutes deux de la 0026. Cette
révision de fusion les réunit : une base arrêtée sur l'une reçoit l'autre, sans retoucher à la main. Elle remet la
contrainte `ck_employe_salaire` à `salaire >= 0`, resserrée à `> 0` sur les bases qui avaient exécuté la version
d'origine. Les salaires que celle-ci avait vidés restent vides (« Salaire à compléter ») : leur ancienne valeur est
dans l'audit.

Revision ID: 0028_fusion_salaire_zero_accepte
Revises: 0027_banques_et_rib, 0027_salaire_nul_a_completer
"""

from alembic import op

revision = "0028_fusion_salaire_zero_accepte"
down_revision = ("0027_banques_et_rib", "0027_salaire_nul_a_completer")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE employe DROP CONSTRAINT ck_employe_salaire;
    ALTER TABLE employe ADD CONSTRAINT ck_employe_salaire CHECK (salaire IS NULL OR salaire >= 0);
    """)


def downgrade() -> None:
    """La contrainte reste `>= 0`, celle des deux révisions 0027."""
