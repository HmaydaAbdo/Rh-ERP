"""Déclaration de l'historique de `banque` pour l'écouteur d'audit Python."""

from sqlalchemy import BigInteger, Column, ForeignKey, Index, SmallInteger, String, Table

from staport.domains.audit.api import ChampAudite, EntiteAuditee, registre
from staport.platform.base_de_donnees import Base

from .models import Banque

banque_aud = Table(
    "banque_aud",
    Base.metadata,
    Column("id", BigInteger, primary_key=True),
    Column("rev", BigInteger, ForeignKey("audit_revision.id", name="fk_banque_aud_rev"), primary_key=True),
    Column("revtype", SmallInteger, nullable=False),
    Column("nom", String(150)),
    Column("sigle", String(30)),
    Column("genre_directeur", String(10)),
)
Index("idx_banque_aud_rev", banque_aud.c.rev)


def enregistrer() -> None:
    registre.enregistrer(
        EntiteAuditee(
            classe=Banque,
            nom="Bank",
            nom_stocke="staport.rh.banque.entities.Banque",
            table_aud=banque_aud,
            champs=tuple(ChampAudite(c, c, c) for c in ("nom", "sigle", "genre_directeur")),
        )
    )


enregistrer()
