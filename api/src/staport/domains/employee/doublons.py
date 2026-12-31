"""Doublon probable : un CIN nouveau à un caractère près d'un CIN connu (KAN-372).

Un chiffre mal tapé dans un fichier fait d'un employé connu un inconnu : les imports proposent alors de créer sa
fiche, et la personne existe deux fois. Tous les chemins qui créent une fiche (écran, imports Employés, Paie et
Heures sup.) passent par ce module : la fiche ressemblante est montrée avant la création, et le serveur refuse sans
confirmation explicite. La confirmation reste possible, car deux personnes peuvent avoir des CIN voisins.
"""

from collections.abc import Iterable, Mapping

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.common.cles import cin_canonique, cins_proches

from .exceptions import DoublonProbable
from .models import Employee
from .schemas import FicheProche


def fiches_proches(
    cin: str, fiches: Iterable[Employee], lignes: Mapping[str, tuple[int, str | None]] | None = None
) -> list[FicheProche]:
    """Les fiches, puis les nouvelles lignes du même fichier (`lignes` : CIN canonique vers numéro et nom), dont le CIN
    est à un caractère de `cin`."""
    canonique = cin_canonique(cin)
    proches = [
        FicheProche(employe_id=x.id, nom_prenom=x.nom_prenom, cin=x.cin)
        for x in fiches
        if cins_proches(canonique, cin_canonique(x.cin))
    ]
    proches += [
        FicheProche(numero_ligne=numero, nom_prenom=nom, cin=autre)
        for autre, (numero, nom) in (lignes or {}).items()
        if cins_proches(canonique, autre)
    ]
    return proches


async def exiger_cin_distinct(s: AsyncSession, cin: str, *, confirme: bool, sauf_id: int | None = None) -> None:
    """Écran Employés : création, ou remplacement du CIN d'une fiche (`sauf_id`)."""
    if confirme:
        return
    fiches = [x for x in await s.scalars(select(Employee)) if x.id != sauf_id]
    if proches := fiches_proches(cin, fiches):
        raise DoublonProbable(cin, proches)
