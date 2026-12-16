"""Modèle SQLAlchemy du référentiel `banque`."""

from enum import StrEnum

from sqlalchemy import BigInteger, Identity, String
from sqlalchemy.orm import Mapped, mapped_column

from staport.platform.base_de_donnees import Base, version_suivante


class GenreDirecteur(StrEnum):
    """Le directeur de la banque est un homme ou une femme : la lettre dit « Monsieur le Directeur » ou « Madame la
    Directrice »."""

    MONSIEUR = "MONSIEUR"
    MADAME = "MADAME"


class Banque(Base):
    __tablename__ = "banque"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    version: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    __mapper_args__ = {"version_id_col": version, "version_id_generator": version_suivante}  # noqa: RUF012
    nom: Mapped[str] = mapped_column(String(150), nullable=False)
    """Nom complet, imprimé sur la lettre de domiciliation (« Attijariwafa Bank »)."""
    sigle: Mapped[str] = mapped_column(String(30), nullable=False)
    """Forme courte, unique, affichée dans les listes et les filtres (« AWB »)."""
    genre_directeur: Mapped[GenreDirecteur | None] = mapped_column(String(10))
    """Choisi par le propriétaire ; vide, la lettre de domiciliation ne s'imprime pas."""
