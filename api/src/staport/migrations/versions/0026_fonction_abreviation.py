"""Fonctions : l'ancien libellé devient l'abréviation, un libellé complet facultatif s'ajoute (2026-12-14).

La colonne `fonction.libelle` (texte court, unique, saisi jusqu'ici) est renommée `abreviation` : c'est elle que
l'application continue d'afficher partout (fiches, bulletins, heures sup, exports, imports). Une nouvelle colonne
`libelle` (255 caractères, nullable) accueille le libellé complet que le propriétaire remplit ensuite. Les contraintes
et l'index unique suivent le renommage ; le libellé, s'il est saisi, obéit à la même forme canonique (espaces
extérieurs retirés, espaces intérieurs réduits à un, jamais vide).

`RENAME COLUMN` ne copie ni ne perd aucune donnée et ne réécrit pas la table ; l'ajout d'une colonne nullable sans
défaut non plus. La table d'audit `fonction_aud` n'est jamais renommée (`conventions/database.md`) : sa colonne
`libelle` garde l'historique de l'abréviation, le libellé complet est historisé dans la nouvelle colonne
`libelle_complet`. Aucune donnée n'est modifiée, donc aucune révision MIGRATION n'est écrite.

Revision ID: 0026_fonction_abreviation
Revises: 0025_affectation_des_sorties
"""

from alembic import op

revision = "0026_fonction_abreviation"
down_revision = "0025_affectation_des_sorties"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(r"""
    ALTER TABLE fonction RENAME COLUMN libelle TO abreviation;
    ALTER TABLE fonction RENAME CONSTRAINT ck_fonction_libelle_canonique TO ck_fonction_abreviation_canonique;
    ALTER TABLE fonction RENAME CONSTRAINT ck_fonction_libelle_sans_espaces_exterieurs
        TO ck_fonction_abreviation_sans_espaces_exterieurs;
    ALTER INDEX uk_fonction_libelle_normalise RENAME TO uk_fonction_abreviation_normalise;
    ALTER TABLE fonction ADD COLUMN libelle VARCHAR(255);
    ALTER TABLE fonction ADD CONSTRAINT ck_fonction_libelle_canonique
        CHECK (libelle IS NULL OR (libelle = regexp_replace(btrim(libelle), '\s+', ' ', 'g') AND libelle <> ''));
    ALTER TABLE fonction_aud ADD COLUMN libelle_complet VARCHAR(255);
    """)


def downgrade() -> None:
    op.execute("""
    ALTER TABLE fonction_aud DROP COLUMN libelle_complet;
    ALTER TABLE fonction DROP CONSTRAINT ck_fonction_libelle_canonique;
    ALTER TABLE fonction DROP COLUMN libelle;
    ALTER INDEX uk_fonction_abreviation_normalise RENAME TO uk_fonction_libelle_normalise;
    ALTER TABLE fonction RENAME CONSTRAINT ck_fonction_abreviation_sans_espaces_exterieurs
        TO ck_fonction_libelle_sans_espaces_exterieurs;
    ALTER TABLE fonction RENAME CONSTRAINT ck_fonction_abreviation_canonique TO ck_fonction_libelle_canonique;
    ALTER TABLE fonction RENAME COLUMN abreviation TO libelle;
    """)
