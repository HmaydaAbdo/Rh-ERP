"""Les lignes suivent leur bulletin et la sortie de l'employé, dans la transaction de la paie ou de la fiche.

Appelé par `paie.service`, l'import de paie et le service des employés : une modification du marqueur STC/sortie du
bulletin, ou une sortie en STC enregistrée (à la main ou par la paie) ou annulée, recalcule STC et net (le forfait,
permis en STC/sortie, est conservé) ; un changement de fonction du bulletin est repris ; la suppression d'un bulletin
lié est refusée. Ce module n'importe rien de `paie.service`.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.paie.exceptions import PaieLiee

from . import calcul, repository
from .models import HeureSupp


def _aligner(ligne: HeureSupp, stc: bool) -> None:
    if ligne.est_stc_ou_sortie == stc:
        return
    ligne.est_stc_ou_sortie = stc
    ligne.stc_dh = calcul.stc_dh(ligne.montant, stc)
    ligne.net_a_payer = calcul.net_a_payer(ligne.montant, ligne.stc_dh, ligne.forfait)


async def paie_modifiee(s: AsyncSession, paie_id: int, observation: str | None, fonction_id: int | None = None) -> None:
    for ligne in await repository.du_bulletin(s, paie_id):
        if fonction_id is not None and ligne.fonction_id != fonction_id:
            ligne.fonction_id = fonction_id
        _aligner(ligne, await repository.est_stc_du_mois(s, ligne.employee_id, ligne.periode, observation))
    await s.flush()


async def sortie_modifiee(s: AsyncSession, employee_id: int, periode: int) -> None:
    """Une sortie vient d'être enregistrée ou annulée à ce mois : ses lignes d'heures sup, une par chantier, reprennent
    la règle STC."""
    lignes = await repository.lignes_du_mois(s, employee_id, periode)
    if not lignes:
        return
    bulletin = await repository.paie_du_mois(s, employee_id, periode)
    observation = None if bulletin is None else bulletin.observation
    stc = await repository.est_stc_du_mois(s, employee_id, periode, observation)
    for ligne, _ in lignes:
        _aligner(ligne, stc)
    await s.flush()


async def suppression_demandee(s: AsyncSession, paie_ids: list[int]) -> None:
    if not paie_ids:
        return
    liees = await repository.nombre_liees(s, paie_ids)
    if liees > 0:
        raise PaieLiee(
            "Suppression impossible : une ligne d'heures supplémentaires s'appuie sur ce bulletin. "
            "Supprimez-la d'abord."
            if liees == 1
            else f"Suppression impossible : {liees} lignes d'heures supplémentaires s'appuient sur ces bulletins. "
            "Supprimez-les d'abord."
        )
