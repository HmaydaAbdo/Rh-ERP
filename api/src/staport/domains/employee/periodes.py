"""Période d'emploi en cours, calculée depuis les départs et les bulletins (cycles calculés, KAN-325).

Un mois s'écrit `AAAAMM`. Rien n'est stocké : la date d'embauche de la fiche appartient à la période en cours (ou, pour
un employé sorti, à celle que son départ a close) et doit rester dans les bornes calculées ici."""

from collections.abc import Collection
from datetime import date


def mois(jour: date) -> int:
    return jour.year * 100 + jour.month


def bornes_embauche(
    departs: Collection[int], bulletins: Collection[int], *, actif: bool
) -> tuple[int | None, int | None]:
    """`(après, jusqu'à)` : le mois d'embauche est strictement après le premier, au plus égal au second.

    En poste, la période commence après le dernier départ. Sorti, elle est celle que le départ a close : elle commence
    après le dernier départ suivi d'un retour (un bulletin d'un mois postérieur)."""
    if actif:
        apres = max(departs, default=None)
    else:
        dernier = max(departs, default=0)
        apres = max((d for d in departs if d < dernier and any(b > d for b in bulletins)), default=None)
    suivants = [m for m in bulletins if apres is None or m > apres]
    if not actif:
        suivants += [d for d in departs if apres is None or d > apres]
    return apres, min(suivants, default=None)
