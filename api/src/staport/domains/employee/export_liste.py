"""Export Excel de la liste Employés filtrée (KAN-356) : les colonnes d'un groupe non lisible n'y sont pas."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from io import BytesIO
from typing import cast

from openpyxl import Workbook
from openpyxl.cell import Cell
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from staport.domains.paie.periode import afficher_periode

from .droits import DroitsEmploye, Groupe
from .models import EmployeeStatut, TypeSalaire, naissance_inconnue
from .schemas import EmployeeReponse

DATE_INCONNUE = "Date inconnue"


@dataclass(frozen=True, slots=True)
class Colonne:
    entete: str
    largeur: int
    valeur: Callable[[EmployeeReponse], object]
    groupe: Groupe | None = None


def _naissance(x: EmployeeReponse) -> date | str | None:
    return DATE_INCONNUE if naissance_inconnue(x.date_naissance) else x.date_naissance


def _mois_sortie(x: EmployeeReponse) -> str | None:
    return None if x.periode_sortie is None else afficher_periode(x.periode_sortie)


# Dans l'ordre des thèmes du tableau : Identité, Emploi, CNSS, Paiement, Sortie (KAN-368).
COLONNES: tuple[Colonne, ...] = (
    Colonne("CIN", 14, lambda x: x.cin),
    Colonne("Nom et prénom", 32, lambda x: x.nom_prenom),
    Colonne("Civilité", 12, lambda x: None if x.civilite is None else x.civilite.value),
    Colonne("Date de naissance", 18, _naissance, Groupe.PERSONNEL),
    Colonne("Chantier", 14, lambda x: None if x.chantier is None else x.chantier.code),
    Colonne("Fonction", 24, lambda x: x.fonction.abreviation),
    Colonne("Équipe", 24, lambda x: None if x.equipe is None else x.equipe.libelle),
    Colonne("Statut", 12, lambda x: "En poste" if x.statut == EmployeeStatut.ACTIF else "Sorti"),
    Colonne("Date d'embauche", 18, lambda x: x.date_embauche),
    Colonne("Ancienneté (mois)", 18, lambda x: x.anciennete_mois),
    Colonne("Matricule CNSS", 18, lambda x: x.matricule_cnss, Groupe.CNSS),
    Colonne("Déclaration CNSS", 18, lambda x: x.date_declaration_cnss, Groupe.CNSS),
    Colonne("Fin de déclaration CNSS", 24, lambda x: x.date_fin_declaration_cnss, Groupe.CNSS),
    Colonne("CNSS à déclarer", 16, lambda x: "Oui" if x.cnss_a_declarer else "Non", Groupe.CNSS),
    Colonne("Salaire (DH)", 14, lambda x: x.salaire, Groupe.REMUNERATION),
    Colonne(
        "Type de salaire",
        16,
        lambda x: (
            None if x.type_salaire is None else "Journalier" if x.type_salaire == TypeSalaire.JOURNALIER else "Mensuel"
        ),
        Groupe.REMUNERATION,
    ),
    Colonne("Banque", 28, lambda x: None if x.banque is None else x.banque.nom, Groupe.BANQUE),
    Colonne("RIB", 28, lambda x: x.rib, Groupe.BANQUE),
    Colonne("Motif de sortie", 18, lambda x: x.motif_sortie, Groupe.SORTIE),
    Colonne("Mois de sortie", 16, _mois_sortie, Groupe.SORTIE),
)


def classeur(employes: Sequence[EmployeeReponse], droits: DroitsEmploye) -> BytesIO:
    colonnes = [c for c in COLONNES if c.groupe is None or droits.lit(c.groupe)]
    fichier = Workbook()
    feuille = cast(Worksheet, fichier.active)
    feuille.title = "Employés"
    feuille.append([c.entete for c in colonnes])
    for rang, colonne in enumerate(colonnes, start=1):
        cast(Cell, feuille.cell(1, rang)).font = Font(bold=True)
        feuille.column_dimensions[get_column_letter(rang)].width = colonne.largeur
    for rangee, x in enumerate(employes, start=2):
        feuille.append([c.valeur(x) for c in colonnes])
        for rang in range(1, len(colonnes) + 1):
            cellule = cast(Cell, feuille.cell(rangee, rang))
            if isinstance(cellule.value, str):
                cellule.data_type = "s"  # un texte commençant par « = » reste un texte
            elif isinstance(cellule.value, date):
                cellule.number_format = "dd/mm/yyyy"
    feuille.freeze_panes = "A2"
    feuille.auto_filter.ref = feuille.dimensions
    sortie = BytesIO()
    fichier.save(sortie)
    sortie.seek(0)
    return sortie
