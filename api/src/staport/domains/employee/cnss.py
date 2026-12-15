"""Déclaration CNSS à faire : jamais déclaré, ou revenu après une sortie (KAN-343).

Décision du propriétaire (2026-12-15) : est « à déclarer » tout employé en poste sans date de déclaration CNSS, ou
revenu après une sortie (STC ou Abandon) sans déclaration postérieure à cette sortie. C'est la liste du filtre
« CNSS à déclarer » et de son export Excel.

Décision du propriétaire (2026-12-08) : un employé sorti puis revenu est à redéclarer à la CNSS. Le numéro est gardé,
seule la date de déclaration est à refaire. Rien n'est bloqué (réembauche, paie), sauf l'attestation de travail, qui
imprime cette date. La règle se calcule : aucune date n'est effacée, et elle vaut quel que soit le chemin du retour
(fenêtre « Réembaucher », import des employés, paie).
"""

from collections.abc import Sequence
from datetime import date
from io import BytesIO
from typing import cast

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

from .models import EmployeeStatut
from .periodes import mois
from .schemas import EmployeeReponse

ENTETES: tuple[tuple[str, int], ...] = (
    ("Nom et prénom", 32),
    ("CIN", 14),
    ("Matricule CNSS", 18),
    ("Ancienne date de déclaration", 28),
    ("Date d'embauche ou de retour", 28),
    ("Fonction", 24),
    ("Chantier", 14),
)


def a_redeclarer(statut: EmployeeStatut, declaration: date | None, derniere_sortie: int | None) -> bool:
    """Vrai pour un employé en poste, déjà sorti une fois, sans déclaration d'un mois postérieur à cette sortie."""
    if statut != EmployeeStatut.ACTIF or derniere_sortie is None:
        return False
    return declaration is None or mois(declaration) <= derniere_sortie


def a_declarer(statut: EmployeeStatut, declaration: date | None, derniere_sortie: int | None) -> bool:
    """Vrai pour un employé en poste jamais déclaré à la CNSS, ou revenu et à redéclarer (`a_redeclarer`)."""
    if statut != EmployeeStatut.ACTIF:
        return False
    return declaration is None or a_redeclarer(statut, declaration, derniere_sortie)


def classeur(employes: Sequence[EmployeeReponse]) -> BytesIO:
    """La liste à transmettre à la CNSS, en Excel."""
    fichier = Workbook()
    feuille = cast(Worksheet, fichier.active)
    feuille.title = "CNSS à déclarer"
    feuille.append([nom for nom, _ in ENTETES])
    for colonne, (_, largeur) in zip("ABCDEFG", ENTETES, strict=True):
        feuille[f"{colonne}1"].font = Font(bold=True)
        feuille.column_dimensions[colonne].width = largeur
    for x in employes:
        feuille.append(
            [
                x.nom_prenom,
                x.cin,
                x.matricule_cnss,
                x.date_declaration_cnss,
                x.date_embauche,
                x.fonction.abreviation,
                None if x.chantier is None else x.chantier.code,
            ]
        )
        rangee = feuille.max_row
        for colonne in "ABCFG":
            if feuille[f"{colonne}{rangee}"].value is not None:
                feuille[f"{colonne}{rangee}"].data_type = "s"  # un texte commençant par « = » reste un texte
        for colonne in "DE":
            feuille[f"{colonne}{rangee}"].number_format = "dd/mm/yyyy"
    feuille.freeze_panes = "A2"
    feuille.auto_filter.ref = feuille.dimensions
    sortie = BytesIO()
    fichier.save(sortie)
    sortie.seek(0)
    return sortie
