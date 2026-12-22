"""Déclaration CNSS à faire : jamais déclaré, ou revenu après une sortie (KAN-343).

Décision du propriétaire (2026-12-15) : est « à déclarer » tout employé en poste sans date de déclaration CNSS, ou
revenu après une sortie (STC ou Abandon) sans déclaration postérieure à cette sortie. C'est la liste du filtre
« CNSS à déclarer » et de son export Excel.

Décision du propriétaire (2026-12-08) : un employé sorti puis revenu est à redéclarer à la CNSS. Le numéro est gardé,
seule la date de déclaration est à refaire. Rien n'est bloqué (réembauche, paie), sauf l'attestation de travail, qui
imprime cette date. La règle se calcule : aucune date n'est effacée, et elle vaut quel que soit le chemin du retour
(fenêtre « Réembaucher », import des employés, paie).

Décision du propriétaire (2026-12-18, KAN-351) : on recrute d'abord, on déclare ensuite. Une déclaration n'est jamais
antérieure à l'embauche, et elle appartient à sa période d'emploi : chaque retour a sa nouvelle date d'embauche et sa
nouvelle déclaration. Une déclaration antérieure à l'embauche de la période en cours est donc « à refaire », et
l'ancienne reste sur la période qu'elle concernait (`archiver_declaration`) quand la nouvelle la remplace.

Décision du propriétaire (2026-12-22, KAN-366) : une période close porte aussi sa fin de déclaration, facultative, que
le certificat de travail imprime. `refus_dates` est la règle unique des deux dates : fiche, sortie et import.
"""

from collections.abc import Sequence
from datetime import date
from io import BytesIO
from typing import cast

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.paie.periode import mois_en_toutes_lettres

from .models import Employee, EmployeeSortie, EmployeeStatut
from .periodes import mois
from .schemas import EmployeePeriodeReponse, EmployeeReponse

ENTETES: tuple[tuple[str, int], ...] = (
    ("Nom et prénom", 32),
    ("CIN", 14),
    ("Matricule CNSS", 18),
    ("Ancienne date de déclaration", 28),
    ("Date d'embauche ou de retour", 28),
    ("Fonction", 24),
    ("Chantier", 14),
)


DECLARATION_AVANT_EMBAUCHE = "La date de déclaration CNSS ne peut pas précéder la date d'embauche"


def avant_embauche(declaration: date | None, embauche: date) -> bool:
    """Vrai si la déclaration précède l'embauche : elle n'est pas celle de cette période d'emploi."""
    return declaration is not None and declaration < embauche


def a_redeclarer(
    statut: EmployeeStatut, declaration: date | None, derniere_sortie: int | None, embauche: date | None = None
) -> bool:
    """Vrai pour un employé en poste dont la déclaration n'est pas celle de la période en cours : déjà sorti une fois,
    sans déclaration d'un mois postérieur à cette sortie, ou déclaré avant sa date d'embauche."""
    if statut != EmployeeStatut.ACTIF:
        return False
    if embauche is not None and avant_embauche(declaration, embauche):
        return True
    if derniere_sortie is None:
        return False
    return declaration is None or mois(declaration) <= derniere_sortie


def a_declarer(
    statut: EmployeeStatut, declaration: date | None, derniere_sortie: int | None, embauche: date | None = None
) -> bool:
    """Vrai pour un employé en poste jamais déclaré à la CNSS, ou revenu et à redéclarer (`a_redeclarer`)."""
    if statut != EmployeeStatut.ACTIF:
        return False
    return declaration is None or a_redeclarer(statut, declaration, derniere_sortie, embauche)


def refus_dates(
    debut: date | None, fin: date | None, *, embauche: date | None, sortie: int, precedente: int = 0,
    suivante: date | None = None,
) -> str | None:  # fmt: skip
    """Pourquoi ces dates ne sont pas celles d'une période close, `None` si elles conviennent. `precedente` : le mois de
    la sortie d'avant ; `suivante` : l'embauche d'après."""
    en_clair = mois_en_toutes_lettres(sortie)
    if debut is not None:
        if debut > date.today():
            return "Le début de déclaration CNSS ne peut pas être futur"
        if embauche is not None and debut < embauche:
            return f"{DECLARATION_AVANT_EMBAUCHE} ({embauche:%d/%m/%Y})"
        if mois(debut) <= precedente:
            return f"Le début de déclaration CNSS date d'avant la sortie de {mois_en_toutes_lettres(precedente)}"
        if mois(debut) > sortie:
            return f"Le début de déclaration CNSS ne peut pas suivre la sortie ({en_clair})"
    if fin is not None:
        if fin > date.today():
            return "La fin de déclaration CNSS ne peut pas être future"
        if debut is not None and fin < debut:
            return f"La fin de déclaration CNSS ne peut pas précéder son début ({debut:%d/%m/%Y})"
        if embauche is not None and fin < embauche:
            return f"La fin de déclaration CNSS ne peut pas précéder l'embauche ({embauche:%d/%m/%Y})"
        if mois(fin) <= precedente:
            return f"La fin de déclaration CNSS date d'avant la sortie de {mois_en_toutes_lettres(precedente)}"
        if suivante is not None and fin >= suivante:
            return f"La fin de déclaration CNSS ne peut pas suivre l'embauche d'après ({suivante:%d/%m/%Y})"
    return None


def refus_periode(
    periodes: Sequence[EmployeePeriodeReponse], sortie: int, debut: date | None, fin: date | None
) -> str | None:
    """`refus_dates` pour la période close au mois `sortie`, parmi toutes celles de l'employé."""
    rang = next(i for i, p in enumerate(periodes) if p.sortie == sortie)
    return refus_dates(
        debut,
        fin,
        embauche=periodes[rang].date_embauche,
        sortie=sortie,
        precedente=(periodes[rang - 1].sortie or 0) if rang else 0,
        suivante=periodes[rang + 1].date_embauche if rang + 1 < len(periodes) else None,
    )


async def poser_debut(
    s: AsyncSession, x: Employee, sortie: EmployeeSortie, debut: date | None, *, actuel: date | None, derniere: bool
) -> None:
    """Écrit le début de déclaration d'une période close là où il se lit. `actuel` : celui que la période montre ;
    `derniere` : la période est la dernière de l'employé. La fiche porte celui de la dernière période d'un sorti, et
    parfois celui d'une période plus ancienne quand rien ne l'a encore remplacé ; sinon, c'est la sortie."""
    if sortie.date_declaration_cnss is None and actuel is not None:
        x.date_declaration_cnss = debut
    elif sortie.date_declaration_cnss is None and derniere and debut is not None:
        await archiver_declaration(s, x, debut)
        x.date_declaration_cnss = debut
    else:
        sortie.date_declaration_cnss = debut


async def archiver_declaration(s: AsyncSession, x: Employee, nouvelle: date) -> None:
    """Avant qu'une nouvelle déclaration remplace celle de la fiche : si l'ancienne concernait une période close (la
    première sortie à partir de son mois) et que la nouvelle est postérieure à cette sortie, elle y reste. Corriger la
    date de la période en cours, ou celle d'un employé sorti, n'archive rien."""
    ancienne = x.date_declaration_cnss
    if ancienne is None or ancienne == nouvelle:
        return
    sortie = (
        await s.execute(
            select(EmployeeSortie)
            .where(EmployeeSortie.employee_id == x.id, EmployeeSortie.periode >= mois(ancienne))
            .order_by(EmployeeSortie.periode)
            .limit(1)
        )
    ).scalar_one_or_none()
    if sortie is not None and sortie.date_declaration_cnss is None and mois(nouvelle) > sortie.periode:
        sortie.date_declaration_cnss = ancienne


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
