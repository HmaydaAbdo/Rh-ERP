"""Heures sup. d'un employé sur plusieurs chantiers le même mois : permis, après confirmation (KAN-364).

Décision du propriétaire (2026-12-22) : une ligne par employé, mois et chantier. Quand l'employé a déjà des heures ou un
forfait ce mois-là sur un autre chantier, la saisie et l'import montrent le total de chaque chantier et celui du mois
avant d'ajouter. Une ligne à zéro, sans heures ni forfait, ne change aucun total et n'avertit pas.
"""

from collections.abc import Sequence
from decimal import Decimal

from staport.domains.chantier.models import Chantier

from .calcul import ZERO
from .models import HeureSupp
from .schemas import CumulMois, HeuresChantier


def _compte(heures: Decimal | None, forfait: Decimal | None) -> bool:
    return bool(heures) or bool(forfait)


def du_mois(
    existantes: Sequence[tuple[HeureSupp, Chantier]],
    chantier: Chantier,
    heures: Decimal | None,
    forfait: Decimal | None,
    net: Decimal,
) -> CumulMois | None:
    """Les totaux à confirmer avant d'ajouter la ligne sur `chantier`, ou rien s'il n'y a rien à confirmer."""
    deja = [
        HeuresChantier(
            chantier_id=c.id,
            code_chantier=c.code,
            heures=ZERO if x.heures is None else x.heures,
            net_a_payer_dh=x.net_a_payer,
        )
        for x, c in existantes
        if c.id != chantier.id and _compte(x.heures, x.forfait)
    ]
    if not deja or not _compte(heures, forfait):
        return None
    ajout = HeuresChantier(
        chantier_id=chantier.id,
        code_chantier=chantier.code,
        heures=ZERO if heures is None else heures,
        net_a_payer_dh=net,
    )
    return CumulMois(
        deja=deja,
        a_ajouter=ajout,
        heures=sum((x.heures for x in deja), ajout.heures),
        net_a_payer_dh=sum((x.net_a_payer_dh for x in deja), ajout.net_a_payer_dh),
    )
