"""Reprise après une absence (KAN-373) : de nouveau payé après un ou plusieurs mois sans bulletin ni sortie.

Décision du propriétaire (2026-12-31) : un mois sans bulletin et sans sortie enregistrée est une absence. Rien n'est
corrigé ; un avertissement paraît au mois de la paie suivante. Il ne bloque ni la saisie d'un bulletin, ni l'import.
"""

from collections.abc import Iterable, Mapping

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.employee.models import EmployeeSortie

from .models import Paie


def mois_sans_paie(
    periode: int, *, dernier_paye: int | None, depart: int | None, mois_payes: Iterable[int]
) -> list[int]:
    """Les mois sautés par l'employé entre son dernier bulletin et `periode`. `mois_payes` : les mois où l'entreprise a
    une paie ; un mois sans aucune paie n'est l'absence de personne. Une sortie depuis le dernier bulletin (`depart`)
    explique l'interruption : c'est un retour, pas une reprise."""
    if dernier_paye is None or (depart is not None and depart >= dernier_paye):
        return []
    return sorted(m for m in set(mois_payes) if dernier_paye < m < periode)


async def reprises(s: AsyncSession, periode: int, employes: Iterable[int]) -> Mapping[int, list[int]]:
    """Les mois sans paie de chaque employé qui reprend à `periode` ; les autres n'y sont pas."""
    ids = set(employes)
    payes = select(Paie.employee_id, func.max(Paie.periode)).where(Paie.periode < periode).group_by(Paie.employee_id)
    departs = (
        select(EmployeeSortie.employee_id, func.max(EmployeeSortie.periode))
        .where(EmployeeSortie.periode < periode)
        .group_by(EmployeeSortie.employee_id)
    )
    if len(ids) == 1:  # un bulletin saisi : inutile de lire toutes les fiches
        payes = payes.where(Paie.employee_id.in_(ids))
        departs = departs.where(EmployeeSortie.employee_id.in_(ids))
    derniers = {i: mois for i, mois in (await s.execute(payes)).all() if i in ids}
    sorties = {i: mois for i, mois in (await s.execute(departs)).all()}
    mois_payes = list((await s.execute(select(Paie.periode).where(Paie.periode < periode).distinct())).scalars())
    trouves = {
        i: mois_sans_paie(periode, dernier_paye=dernier, depart=sorties.get(i), mois_payes=mois_payes)
        for i, dernier in derniers.items()
    }
    return {i: mois for i, mois in trouves.items() if mois}
