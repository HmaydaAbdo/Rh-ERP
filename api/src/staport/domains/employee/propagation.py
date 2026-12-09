"""La sortie d'un employé a une seule vérité, `employe_sortie` ; ce module en fait suivre les autres domaines.

Appelé à chaque création, correction ou annulation d'une sortie, quel que soit l'écran d'origine (sortie à la main,
annulation, import des statuts) : le bulletin du mois porte le motif (« STC » ou « Abandon », en écrasant l'ancienne
observation) ou perd son marqueur, puis la ligne d'heures sup du mois reprend la règle STC. Rien n'est recopié
ailleurs : les autres lectures (chantiers, effectifs, CNSS, cycles, sorties du mois) partent de `employe_sortie`
en direct.

La paie qui constate un départ (bulletin « STC » ou « Abandon ») est l'autre sens : elle pose la sortie, et le bulletin
porte déjà le motif, rien à propager."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.heuresupp import ecouteur as ecouteur_heures_supp
from staport.domains.paie.models import Paie
from staport.domains.paie.observation import MOTIFS_SORTIE, est_sortie

from .models import EmployeeSortie


async def sortie_modifiee(s: AsyncSession, employee_id: int, periode: int) -> None:
    """La sortie de l'employé à ce mois vient d'être créée, corrigée ou annulée : les autres domaines la suivent."""
    motif = (
        await s.execute(
            select(EmployeeSortie.motif).where(
                EmployeeSortie.employee_id == employee_id, EmployeeSortie.periode == periode
            )
        )
    ).scalar_one_or_none()
    bulletin = (
        await s.execute(select(Paie).where(Paie.employee_id == employee_id, Paie.periode == periode))
    ).scalar_one_or_none()
    if bulletin is not None:
        if motif in MOTIFS_SORTIE:
            bulletin.observation = motif
        elif est_sortie(bulletin.observation):
            bulletin.observation = None
        await s.flush()
    await ecouteur_heures_supp.sortie_modifiee(s, employee_id, periode)
