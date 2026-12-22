"""Salaire de référence d'une ligne d'heures supplémentaires et sa complétion sur place (KAN-355).

Une fiche sans salaire utilisable (vide, 0 ou trop bas pour un taux d'au moins 1 DH/h) donne des heures à 0 DH. La
saisie et l'import l'annoncent avant d'enregistrer : le salaire se complète sur place, ou le montant nul est confirmé.
"""

from decimal import Decimal

from staport.domains.employee.assistants import autoriser_mise_a_jour
from staport.domains.employee.droits import DroitsEmploye, Groupe
from staport.domains.employee.models import Employee, TypeSalaire, type_pour

from . import calcul
from .exceptions import SalaireDejaRenseigne


def reference(employe: Employee) -> tuple[Decimal, TypeSalaire, Decimal]:
    """Salaire, type et taux horaire figés sur la ligne ; une fiche sans salaire compte pour 0 DH."""
    salaire = calcul.ZERO if employe.salaire is None else employe.salaire
    type_salaire = type_pour(salaire) if employe.type_salaire is None else TypeSalaire(employe.type_salaire)
    return salaire, type_salaire, calcul.salaire_horaire(salaire, type_salaire)


def a_completer(taux: Decimal | None, heures: Decimal | None) -> bool:
    """Des heures travaillées sans taux : elles vaudraient 0 DH. Une ligne à 0 heure n'est pas concernée."""
    return heures is not None and heures > 0 and not taux


def completer(employe: Employee, salaire: Decimal, droits: DroitsEmploye) -> None:
    """Écrit le salaire manquant sur la fiche, avec les droits d'Employés ; un salaire utilisable n'est pas remplacé."""
    if reference(employe)[2] > 0:
        raise SalaireDejaRenseigne(employe.cin)
    autoriser_mise_a_jour(droits, [Groupe.REMUNERATION])
    employe.salaire = salaire  # le modèle Employee déduit le type du montant
