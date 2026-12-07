"""Règles d'Employés appliquées quand un assistant d'import (Paie, heures supplémentaires) écrit une fiche (KAN-335).

Les assistants gardent la création sur place, avec les règles de l'écran Employés (décision du 2026-12-07) : le droit de
l'action, l'écriture de chaque groupe de champs touché et, pour un mineur de 15 à 17 ans, une confirmation explicite.
Les règles de dates sont dans le schéma de la correction (`schemas.verifier_embauche`).
"""

from collections.abc import Iterable
from datetime import date

from .droits import GROUPES_EMBAUCHE, Action, DroitsEmploye, Groupe, message_refus
from .exceptions import ActionNonAutorisee, MineurNonConfirme
from .schemas import AGE_MAJORITE, age_a_l_embauche

CREATION_INTERDITE = "Créer un employé demande le droit correspondant."
MODIFICATION_INTERDITE = "Modifier une fiche employé demande le droit correspondant."
SORTIE_INTERDITE = "Enregistrer un départ demande le droit de sortie : décochez les départs."
DEPART_PAR_BULLETIN_INTERDIT = (
    "Ce bulletin « STC » ou « sortie » crée ou efface un départ : cela demande le droit de sortie."
)
RETOUR_INTERDIT = (
    "Le fichier contient un retour et réembaucher demande le droit correspondant : retirez sa ligne, "
    "ou faites importer par un utilisateur habilité."
)


def autoriser_creation(droits: DroitsEmploye, naissance: date, embauche: date, *, mineur_confirme: bool) -> None:
    """Créer une fiche avec le salaire du fichier ou de la saisie : la Rémunération est donc exigée aussi."""
    if not droits.peut(Action.CREER):
        raise ActionNonAutorisee(CREATION_INTERDITE)
    _exiger_groupes(droits, (*GROUPES_EMBAUCHE, Groupe.REMUNERATION))
    age = age_a_l_embauche(naissance, embauche)
    if age < AGE_MAJORITE and not mineur_confirme:
        raise MineurNonConfirme(age)


def autoriser_mise_a_jour(droits: DroitsEmploye, groupes_changes: Iterable[Groupe]) -> None:
    """Seuls les groupes dont une valeur change sont exigés : une valeur inchangée n'est pas une écriture."""
    if not droits.peut(Action.MODIFIER):
        raise ActionNonAutorisee(MODIFICATION_INTERDITE)
    _exiger_groupes(droits, groupes_changes)


def autoriser_sortie(droits: DroitsEmploye) -> None:
    if not droits.peut(Action.SORTIE):
        raise ActionNonAutorisee(SORTIE_INTERDITE)


def autoriser_depart_par_bulletin(droits: DroitsEmploye) -> None:
    if not droits.peut(Action.SORTIE):
        raise ActionNonAutorisee(DEPART_PAR_BULLETIN_INTERDIT)


def autoriser_retour(droits: DroitsEmploye, groupes_changes: Iterable[Groupe]) -> None:
    """Comme « Réembaucher » sur la fiche : l'action et l'écriture de l'Emploi, plus les groupes qui changent."""
    if not droits.peut(Action.REEMBAUCHER):
        raise ActionNonAutorisee(RETOUR_INTERDIT)
    _exiger_groupes(droits, (Groupe.EMPLOI, *groupes_changes))


def _exiger_groupes(droits: DroitsEmploye, groupes: Iterable[Groupe]) -> None:
    for groupe in groupes:
        if not droits.ecrit(groupe):
            raise ActionNonAutorisee(message_refus(groupe))
