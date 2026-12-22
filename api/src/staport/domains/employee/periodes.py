"""Période d'emploi en cours, calculée depuis les départs et les bulletins (cycles calculés, KAN-325).

Un mois s'écrit `AAAAMM`. Rien n'est stocké : la date d'embauche de la fiche appartient à la période en cours (ou, pour
un employé sorti, à celle que son départ a close) et doit rester dans les bornes calculées ici."""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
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


def embauche_attendue(
    periode: int, *, embauche: date, actif: bool, departs: Collection[tuple[int, date | None]]
) -> date | None:
    """La date d'embauche que ce mois précède, si la personne n'était pas employée ce mois-là ; `None` s'il est couvert.

    `departs` : le mois de chaque départ et la date d'embauche de la période qu'il a close (vide : inconnue, le mois est
    alors accepté). Un mois postérieur au dernier départ d'un employé sorti n'est pas jugé ici : il relève de la
    réembauche."""
    apres = 0
    for fin, debut in sorted(departs, key=lambda d: d[0]):
        if periode <= fin:
            return debut if debut is not None and apres < mois(debut) <= fin and periode < mois(debut) else None
        apres = fin
    ouverte = actif or not departs
    return embauche if ouverte and apres < mois(embauche) and periode < mois(embauche) else None


@dataclass(frozen=True, slots=True)
class Affectation:
    chantier_id: int | None = None
    equipe_id: int | None = None
    fonction_id: int | None = None


@dataclass(frozen=True, slots=True)
class Depart:
    periode: int
    motif: str
    date_embauche: date | None = None
    chantier_id: int | None = None
    equipe_id: int | None = None
    declaration_cnss: date | None = None
    fin_declaration_cnss: date | None = None


@dataclass(frozen=True, slots=True)
class PeriodeEmploi:
    """Une embauche et, si elle est close, son départ. `date_embauche` vide : à vérifier sur la fiche."""

    numero: int
    date_embauche: date | None
    sortie: int | None
    motif: str | None
    en_cours: bool
    affectation: Affectation
    declaration_cnss: date | None = None
    fin_declaration_cnss: date | None = None


def _embauche(candidates: Sequence[date | None], payes: Collection[int], apres: int, jusqu_a: int) -> date | None:
    """La première date connue qui tombe dans la période ; à défaut, le premier jour de son premier mois payé."""
    for candidate in candidates:
        if candidate is not None and apres < mois(candidate) <= jusqu_a:
            return candidate
    premier = min((m for m in payes if apres < m <= jusqu_a), default=None)
    return None if premier is None else date(premier // 100, premier % 100, 1)


def periodes_emploi(
    *,
    actif: bool,
    embauche_fiche: date,
    fiche: Affectation,
    departs: Collection[Depart],
    bulletins: Mapping[int, Affectation],
    declaration_fiche: date | None = None,
) -> list[PeriodeEmploi]:
    """Les périodes d'emploi, de la plus ancienne à la plus récente. `bulletins` : l'affectation de chaque mois payé.

    Chaque départ clôt une période. Un employé en poste a une période de plus, ouverte à la date de la fiche si elle
    suit son dernier départ (sinon le retour n'a pas été daté). Un employé sorti sans départ enregistré garde une
    période close, au mois de sortie inconnu. L'affectation d'une période close vient de son départ, complétée par son
    dernier bulletin ; la fonction, à défaut de bulletin, est celle de la fiche.

    Déclaration CNSS (KAN-351) : une période close porte celle que son départ a gardée, sinon celle de la fiche si elle
    tombe dans ses mois ; la période en cours porte celle de la fiche si elle ne précède ni son embauche ni le dernier
    départ. Vide : à déclarer. La fin de déclaration (KAN-366) n'existe que sur le départ d'une période close."""

    def declaree(apres: int, jusqu_a: int) -> date | None:
        dans = declaration_fiche is not None and apres < mois(declaration_fiche) <= jusqu_a
        return declaration_fiche if dans else None

    def close(apres: int, jusqu_a: int, depart: Depart | None) -> Affectation:
        paye = max((m for m in bulletins if apres < m <= jusqu_a), default=None)
        dernier = Affectation() if paye is None else bulletins[paye]
        return Affectation(
            (depart and depart.chantier_id) or dernier.chantier_id,
            (depart and depart.equipe_id) or dernier.equipe_id,
            dernier.fonction_id or fiche.fonction_id,
        )

    periodes: list[PeriodeEmploi] = []
    apres = 0
    for numero, depart in enumerate(sorted(departs, key=lambda d: d.periode), start=1):
        embauche = _embauche((depart.date_embauche, embauche_fiche), bulletins, apres, depart.periode)
        affectation = close(apres, depart.periode, depart)
        cnss = depart.declaration_cnss or declaree(apres, depart.periode)
        fin = depart.fin_declaration_cnss
        periodes.append(PeriodeEmploi(numero, embauche, depart.periode, depart.motif, False, affectation, cnss, fin))
        apres = depart.periode
    if actif:
        embauche = embauche_fiche if mois(embauche_fiche) > apres else None
        cnss = declaree(apres, 999999)
        if cnss is not None and embauche is not None and cnss < embauche:
            cnss = None
        periodes.append(PeriodeEmploi(len(periodes) + 1, embauche, None, None, True, fiche, cnss))
    elif not periodes:
        periodes.append(PeriodeEmploi(1, embauche_fiche, None, None, False, close(0, 999999, None), declaration_fiche))
    return periodes
