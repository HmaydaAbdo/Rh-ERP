"""Filtre commun « chantier sur la carte » de tous les écrans qui filtrent par chantier.

`True` : le chantier est affiché sur la carte (`afficher_sur_carte`). `False` : il ne l'est pas, ou la ligne n'a pas de
chantier (employé sorti, sans affectation). `None` : pas de filtre. Une seule règle, appliquée en SQL par
`condition_sur_carte` et, pour les listes calculées en Python (mouvements, cycles), par `chantier_sur_carte_correspond`.
"""

from collections.abc import Collection
from typing import Any

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Chantier


def _sur_la_carte() -> Any:
    return select(Chantier.id).where(Chantier.afficher_sur_carte.is_(True))


def condition_sur_carte(colonne: Any, sur_carte: bool) -> ColumnElement[bool]:
    """La condition SQL sur une colonne `chantier_id` (employé, bulletin, heures supplémentaires)."""
    if sur_carte:
        return colonne.in_(_sur_la_carte())
    return or_(colonne.is_(None), colonne.not_in(_sur_la_carte()))


async def chantiers_sur_carte(s: AsyncSession) -> frozenset[int]:
    """Les chantiers affichés sur la carte, pour filtrer une liste déjà calculée."""
    return frozenset((await s.execute(_sur_la_carte())).scalars())


def chantier_sur_carte_correspond(
    chantier_id: int | None, sur_carte: bool | None, carte: Collection[int] | None
) -> bool:
    if sur_carte is None or carte is None:
        return True
    return (chantier_id is not None and chantier_id in carte) == sur_carte
