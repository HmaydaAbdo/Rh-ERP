from collections.abc import Sequence

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.common.cles import cle
from staport.domains.common.pagination import Pagination
from staport.domains.common.recherche import ECHAPPEMENT, motif_contient
from staport.domains.employee.models import Employee

from .models import Banque


async def par_id(session: AsyncSession, identifiant: int) -> Banque | None:
    return (await session.execute(select(Banque).where(Banque.id == identifiant))).scalar_one_or_none()


async def existe(session: AsyncSession, nom: str, sigle: str, sauf_id: int | None = None) -> bool:
    filtres: list[ColumnElement[bool]] = [
        or_(func.upper(Banque.nom) == cle(nom), func.upper(Banque.sigle) == cle(sigle))
    ]
    if sauf_id is not None:
        filtres.append(Banque.id != sauf_id)
    return (await session.execute(select(func.count()).select_from(Banque).where(*filtres))).scalar_one() > 0


async def effectifs(session: AsyncSession, ids: Sequence[int]) -> dict[int, int]:
    """Employés domiciliés par banque, en une seule requête."""
    lignes = await session.execute(
        select(Employee.banque_id, func.count()).where(Employee.banque_id.in_(ids)).group_by(Employee.banque_id)
    )
    return {banque_id: nombre for banque_id, nombre in lignes.all() if banque_id is not None}


async def rechercher(
    session: AsyncSession, recherche: str | None, pagination: Pagination
) -> tuple[Sequence[Banque], int]:
    filtres: list[ColumnElement[bool]] = []
    if recherche and recherche.strip():
        motif = motif_contient(recherche)
        filtres.append(
            or_(
                func.lower(Banque.nom).like(motif, escape=ECHAPPEMENT),
                func.lower(Banque.sigle).like(motif, escape=ECHAPPEMENT),
            )
        )
    total = (await session.execute(select(func.count()).select_from(Banque).where(*filtres))).scalar_one()
    requete = select(Banque).where(*filtres)
    for champ, croissant in pagination.tri:
        requete = requete.order_by(getattr(Banque, champ).asc() if croissant else getattr(Banque, champ).desc())
    requete = requete.order_by(Banque.id.asc()).limit(pagination.taille).offset(pagination.decalage)
    return (await session.execute(requete)).scalars().all(), total
