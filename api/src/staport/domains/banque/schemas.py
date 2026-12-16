"""Contrats HTTP du domaine banque : nom complet, sigle et genre du directeur."""

from typing import Annotated

from pydantic import Field

from staport.domains.common.cles import TexteCanonique
from staport.domains.common.schemas import ModeleApi, Page

from .models import GenreDirecteur

NOM_MAX = 150
SIGLE_MAX = 30


class BanqueCreationRequete(ModeleApi):
    nom: Annotated[TexteCanonique, Field(max_length=NOM_MAX)]
    sigle: Annotated[TexteCanonique, Field(max_length=SIGLE_MAX)]
    genre_directeur: GenreDirecteur | None = None


class BanqueModificationRequete(BanqueCreationRequete):
    version: int


class BanqueRecherche(ModeleApi):
    recherche: Annotated[str | None, Field(max_length=NOM_MAX)] = None
    """Texte cherché dans le nom ou le sigle."""


class BanqueReponse(ModeleApi):
    id: int
    version: int
    nom: str
    sigle: str
    genre_directeur: GenreDirecteur | None
    effectif: int = 0
    """Employés domiciliés dans cette banque."""


BanquesPage = Page[BanqueReponse]
