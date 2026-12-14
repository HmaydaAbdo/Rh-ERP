"""Contrats HTTP du domaine function : l'abréviation (forme courte affichée partout) et le libellé complet."""

from typing import Annotated, Any

from pydantic import BeforeValidator, Field

from staport.domains.common.cles import TexteCanonique, texte_canonique
from staport.domains.common.schemas import ModeleApi, Page

ABREVIATION_MAX = 100
LIBELLE_MAX = 255


def _libelle_facultatif(valeur: Any) -> Any:
    """Forme canonique ; une saisie vide (ou faite d'espaces) vaut « pas de libellé »."""
    return (texte_canonique(valeur) or None) if isinstance(valeur, str) else valeur


LibelleFacultatif = Annotated[
    Annotated[str, Field(max_length=LIBELLE_MAX)] | None, BeforeValidator(_libelle_facultatif)
]


class FonctionCreationRequete(ModeleApi):
    abreviation: Annotated[TexteCanonique, Field(max_length=ABREVIATION_MAX)]
    libelle: LibelleFacultatif = None


class FonctionModificationRequete(FonctionCreationRequete):
    version: int


class FonctionRecherche(ModeleApi):
    recherche: Annotated[str | None, Field(max_length=LIBELLE_MAX)] = None
    """Texte cherché dans l'abréviation ou le libellé."""


class FonctionReponse(ModeleApi):
    id: int
    version: int
    abreviation: str
    libelle: str | None


FonctionsPage = Page[FonctionReponse]


class FonctionLigneIgnoree(ModeleApi):
    numero_ligne: int
    abreviation: str
    raison: str


class FonctionImportReponse(ModeleApi):
    total_lignes: int
    crees: int
    modifies: int
    """Fonctions existantes dont le libellé a été rempli ou changé."""
    ignores: int
    lignes_ignorees: list[FonctionLigneIgnoree]
