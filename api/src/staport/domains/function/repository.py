from collections.abc import Sequence

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.common.cles import cle
from staport.domains.common.pagination import Pagination
from staport.domains.common.recherche import ECHAPPEMENT, motif_contient

from .models import Fonction


async def par_id(session: AsyncSession, identifiant: int) -> Fonction | None:
    return (await session.execute(select(Fonction).where(Fonction.id == identifiant))).scalar_one_or_none()


async def existe_par_abreviation(session: AsyncSession, abreviation: str, sauf_id: int | None = None) -> bool:
    filtres: list[ColumnElement[bool]] = [func.upper(Fonction.abreviation) == cle(abreviation)]
    if sauf_id is not None:
        filtres.append(Fonction.id != sauf_id)
    return (await session.execute(select(func.count()).select_from(Fonction).where(*filtres))).scalar_one() > 0


async def par_cle_abreviation(session: AsyncSession) -> dict[str, Fonction]:
    """Toutes les fonctions, indexées par la clé de comparaison de leur abréviation."""
    return {cle(f.abreviation): f for f in (await session.execute(select(Fonction))).scalars()}


async def toutes(session: AsyncSession) -> Sequence[Fonction]:
    return (await session.execute(select(Fonction).order_by(Fonction.abreviation, Fonction.id))).scalars().all()


async def rechercher(
    session: AsyncSession, recherche: str | None, pagination: Pagination
) -> tuple[Sequence[Fonction], int]:
    filtres: list[ColumnElement[bool]] = []
    if recherche and recherche.strip():
        motif = motif_contient(recherche)
        filtres.append(
            or_(
                func.lower(Fonction.abreviation).like(motif, escape=ECHAPPEMENT),
                func.lower(Fonction.libelle).like(motif, escape=ECHAPPEMENT),
            )
        )
    total = (await session.execute(select(func.count()).select_from(Fonction).where(*filtres))).scalar_one()
    requete = select(Fonction).where(*filtres)
    for champ, croissant in pagination.tri:
        requete = requete.order_by(getattr(Fonction, champ).asc() if croissant else getattr(Fonction, champ).desc())
    requete = requete.order_by(Fonction.id.asc()).limit(pagination.taille).offset(pagination.decalage)
    return (await session.execute(requete)).scalars().all(), total
