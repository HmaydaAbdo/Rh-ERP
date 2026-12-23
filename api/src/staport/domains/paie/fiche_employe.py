"""La fiche employé reprend l'état de son dernier bulletin (décision du propriétaire, ADR 0010).

Même règle que l'import et que la reprise `V30`, appliquée à chaque écriture manuelle de bulletin (création,
modification, suppression, restauration) :

- un bulletin « STC » ou « Abandon » constate un départ à son mois (`employe_sortie`, motif « STC » ou « Abandon ») ;
  la fiche est INACTIVE tant qu'un départ est postérieur ou égal au dernier bulletin, sans chantier ni équipe
  (contrainte `ck_employe_affectations_statut`) ;
- sinon la fiche est ACTIVE et reprend fonction, chantier et équipe du dernier bulletin. Un employé sorti n'est jamais
  remis en poste ici avec son ancienne date d'embauche : un retour passe par « Réembaucher » (KAN-329). Seul un employé
  dont plus aucun départ ne reste (bulletin STC corrigé ou supprimé) redevient ACTIF ;
- un bulletin d'un mois plus ancien que le dernier ne change jamais la fiche ; pour un employé réembauché, les
  bulletins et les départs d'avant sa date d'embauche (période close) ne la changent pas non plus.

Quand la fiche passe à « Sorti », les comptes de connexion de la personne sont désactivés ; quand le départ disparaît,
ils sont réactivés, comme par « Sortie » et « Rétablir en poste » (KAN-369).
"""

from collections.abc import Collection, Mapping
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.chantier.models import Chantier
from staport.domains.employee.comptes import ComptesEmploye
from staport.domains.employee.models import Employee, EmployeeSortie, EmployeeStatut
from staport.domains.employee.periodes import mois
from staport.domains.equipe.models import Equipe

from .models import Paie
from .observation import MOTIF_ABANDON, MOTIFS_SORTIE, est_sortie, motif_de_observation

_MOTIFS_DU_BULLETIN = MOTIFS_SORTIE


def _motif(observation: str | None) -> str:
    return motif_de_observation(observation) or MOTIF_ABANDON


async def motif_du_depart(s: AsyncSession, employee_id: int, periode: int) -> str | None:
    """Le motif de la sortie déjà enregistrée à ce mois : le bulletin saisi ensuite le porte, il ne la défait pas."""
    return (
        await s.execute(
            select(EmployeeSortie.motif).where(
                EmployeeSortie.employee_id == employee_id, EmployeeSortie.periode == periode
            )
        )
    ).scalar_one_or_none()


async def _suivre_comptes(
    s: AsyncSession, comptes: ComptesEmploye | None, employe: Employee, avant: EmployeeStatut
) -> None:
    """Le statut vient de changer : les comptes de connexion suivent, comme pour une sortie saisie sur la fiche."""
    if comptes is None or employe.statut == avant:
        return
    if employe.statut == EmployeeStatut.INACTIF:
        await comptes.desactiver_comptes_employe(s, employe.id)
    else:
        await comptes.reactiver_comptes_employe(s, employe.id)


async def aligner_fiche(
    s: AsyncSession, employee_id: int, periodes_touchees: Collection[int], comptes: ComptesEmploye | None = None
) -> bool:
    """Remet la fiche en accord avec ses bulletins (idempotent), et les départs des mois touchés avec leurs bulletins.

    Seuls les départs des mois écrits, modifiés ou supprimés suivent leur bulletin : un départ d'un autre mois (import,
    absence, motif libre) n'est jamais effacé ni renommé ici.

    Retourne vrai si un départ d'un mois touché a été créé ou effacé : l'appelant vérifie alors le droit de sortie."""
    await s.flush()
    employe = await s.get(Employee, employee_id)
    if employe is None:
        return False
    depart_change = False
    bulletins = list((await s.execute(select(Paie).where(Paie.employee_id == employee_id))).scalars())
    departs = list((await s.execute(select(EmployeeSortie).where(EmployeeSortie.employee_id == employee_id))).scalars())

    constates = {b.periode: _motif(b.observation) for b in bulletins if est_sortie(b.observation)}
    periodes_depart = {d.periode for d in departs}
    for periode, motif in constates.items():
        if periode not in periodes_depart:
            bulletin = next(b for b in bulletins if b.periode == periode)
            s.add(
                EmployeeSortie(
                    employee_id=employee_id,
                    periode=periode,
                    motif=motif,
                    date_embauche=employe.date_embauche,
                    chantier_id=bulletin.chantier_id,
                    equipe_id=bulletin.equipe_id,
                )
            )
            periodes_depart.add(periode)
            depart_change = depart_change or periode in periodes_touchees
    for depart in departs:
        if depart.periode not in periodes_touchees or depart.motif not in _MOTIFS_DU_BULLETIN:
            continue
        if depart.periode not in constates:
            await s.delete(depart)
            periodes_depart.discard(depart.periode)
            depart_change = True
        else:
            depart.motif = constates[depart.periode]

    if not bulletins:
        return depart_change
    dernier = max(bulletins, key=lambda b: b.periode)
    pertinents = periodes_depart
    if employe.statut == EmployeeStatut.ACTIF:
        debut = mois(employe.date_embauche)
        if dernier.periode < debut:  # réembauché sans bulletin de la nouvelle période : la fiche ne bouge pas
            await s.flush()
            return depart_change
        pertinents = {periode for periode in periodes_depart if periode >= debut}
    avant = employe.statut
    employe.fonction_id = dernier.fonction_id
    reste_sorti = employe.statut == EmployeeStatut.INACTIF and bool(pertinents)
    if reste_sorti or any(periode >= dernier.periode for periode in pertinents):
        employe.statut = EmployeeStatut.INACTIF
        employe.chantier_id = None
        employe.equipe_id = None
    else:
        employe.statut = EmployeeStatut.ACTIF
        employe.chantier_id = dernier.chantier_id
        employe.equipe_id = dernier.equipe_id
    await s.flush()
    await _suivre_comptes(s, comptes, employe, avant)
    return depart_change


async def retirer_departs_du_mois_importe(s: AsyncSession, periode: int, comptes: ComptesEmploye | None = None) -> bool:
    """Le mois n'a plus aucun bulletin : les départs que son import avait enregistrés disparaissent avec lui (KAN-340).

    L'employé d'un tel départ redevient « En poste » avec la date d'embauche, le chantier et l'équipe que le départ
    avait clos (à défaut, ceux de son dernier bulletin), sauf si un départ plus récent reste ou si le chantier est
    inconnu. Un départ saisi par les RH ou déduit d'un bulletin n'est jamais touché ici."""
    await s.flush()
    if await s.scalar(select(func.count()).select_from(Paie).where(Paie.periode == periode)):
        return False
    departs = list(
        (
            await s.execute(
                select(EmployeeSortie).where(EmployeeSortie.periode == periode, EmployeeSortie.import_paie.is_(True))
            )
        ).scalars()
    )
    for depart in departs:
        await s.delete(depart)
    await s.flush()
    for depart in departs:
        employe = await s.get(Employee, depart.employee_id)
        if employe is None or employe.statut != EmployeeStatut.INACTIF:
            continue
        plus_recent = await s.scalar(
            select(func.count())
            .select_from(EmployeeSortie)
            .where(EmployeeSortie.employee_id == employe.id, EmployeeSortie.periode > periode)
        )
        if plus_recent:
            continue
        chantier, equipe = depart.chantier_id, depart.equipe_id
        if chantier is None:
            dernier = (
                await s.execute(
                    select(Paie.chantier_id, Paie.equipe_id)
                    .where(Paie.employee_id == employe.id, Paie.periode < periode)
                    .order_by(Paie.periode.desc())
                    .limit(1)
                )
            ).first()
            if dernier is None:
                continue
            chantier, equipe = dernier
        if depart.date_embauche is not None:
            employe.date_embauche = depart.date_embauche
        employe.statut = EmployeeStatut.ACTIF
        employe.chantier_id = chantier
        employe.equipe_id = equipe
        await s.flush()
        await _suivre_comptes(s, comptes, employe, EmployeeStatut.INACTIF)
    await s.flush()
    return bool(departs)


async def retablir_departs_importes(
    s: AsyncSession, instantanes: Collection[Mapping[str, Any]], comptes: ComptesEmploye | None = None
) -> bool:
    """Mois restauré : les départs d'import retirés avec lui reviennent, et leurs employés ressortent (KAN-340).

    Rien n'est rétabli pour une personne dont la situation a changé depuis : réembauchée, déjà sortie ou avec un départ
    à ce mois ou après."""
    retablis = False
    for x in instantanes:
        if not x["import_paie"]:
            continue
        employe = await s.get(Employee, x["employee_id"])
        if employe is None or employe.statut != EmployeeStatut.ACTIF or mois(employe.date_embauche) > x["periode"]:
            continue
        posterieurs = await s.scalar(
            select(func.count())
            .select_from(EmployeeSortie)
            .where(EmployeeSortie.employee_id == employe.id, EmployeeSortie.periode >= x["periode"])
        )
        if posterieurs:
            continue
        chantier = x["chantier_id"] if x["chantier_id"] and await s.get(Chantier, x["chantier_id"]) else None
        equipe = x["equipe_id"] if x["equipe_id"] and await s.get(Equipe, x["equipe_id"]) else None
        s.add(
            EmployeeSortie(
                employee_id=employe.id,
                periode=x["periode"],
                motif=x["motif"],
                date_embauche=x["date_embauche"],
                chantier_id=chantier,
                equipe_id=equipe,
                import_paie=True,
            )
        )
        employe.statut = EmployeeStatut.INACTIF
        employe.chantier_id = None
        employe.equipe_id = None
        await s.flush()
        await _suivre_comptes(s, comptes, employe, EmployeeStatut.ACTIF)
        retablis = True
    await s.flush()
    return retablis
