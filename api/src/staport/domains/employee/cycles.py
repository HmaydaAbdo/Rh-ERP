"""Périodes d'emploi (KAN-339) : lecture (une requête par table), filtres de l'écran et export Excel. Le calcul est dans
`periodes.py`."""

from collections import defaultdict
from collections.abc import Collection
from datetime import date
from io import BytesIO
from typing import cast

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.chantier.models import Chantier
from staport.domains.equipe.models import Equipe
from staport.domains.function.models import Fonction
from staport.domains.paie.models import Paie

from .models import Employee, EmployeeSortie, EmployeeStatut
from .mouvements import anciennete_mois, correspond
from .periodes import Affectation, Depart, mois, periodes_emploi
from .schemas import EmployeeCycleReponse, EmployeeCyclesRecherche, EmployeePeriodeReponse, SituationPeriode

ENTETES_EXPORT = (
    ("Nom et prénom", 32),
    ("CIN", 14),
    ("Période", 9),
    ("Date d'embauche", 17),
    ("Mois de sortie", 15),
    ("Motif", 22),
    ("Durée (mois)", 13),
    ("Chantier", 14),
    ("Équipe", 22),
    ("Fonction", 28),
    ("Situation", 14),
    ("Déclaration CNSS", 18),
    ("Fin de déclaration CNSS", 24),
)


def situation(ligne: EmployeeCycleReponse) -> SituationPeriode:
    """À vérifier : date d'embauche inconnue, ou sortie sans mois enregistré."""
    if ligne.date_embauche is None or (not ligne.en_cours and ligne.sortie is None):
        return SituationPeriode.A_VERIFIER
    return SituationPeriode.EN_COURS if ligne.en_cours else SituationPeriode.TERMINEE


def dates_cnss_a_completer(ligne: EmployeePeriodeReponse) -> bool:
    """Période close à laquelle il manque le début ou la fin de déclaration CNSS : son certificat de travail est
    bloqué (KAN-366)."""
    if ligne.en_cours or ligne.sortie is None:
        return False
    return ligne.date_declaration_cnss is None or ligne.date_fin_declaration_cnss is None


def filtrer(
    lignes: list[EmployeeCycleReponse], r: EmployeeCyclesRecherche, carte: Collection[int] | None = None
) -> list[EmployeeCycleReponse]:
    """Les filtres des trois vues et de l'export : une règle, un seul endroit (`0` = sans chantier ou sans équipe)."""
    return [
        x
        for x in lignes
        if correspond(
            r,
            nom_prenom=x.nom_prenom,
            cin=x.cin,
            fonction_id=x.fonction_id,
            chantier_id=x.chantier_id or 0,
            equipe_id=x.equipe_id,
            carte=carte,
        )
        and (not r.reembauches or x.nombre_periodes > 1)
        and (r.situation is None or situation(x) == r.situation)
        and (not r.dates_cnss_a_completer or dates_cnss_a_completer(x))
    ]


def classeur(lignes: list[EmployeeCycleReponse]) -> BytesIO:
    libelles = {"EN_COURS": "En cours", "TERMINEE": "Terminée", "A_VERIFIER": "À vérifier"}
    fichier = Workbook()
    feuille = cast(Worksheet, fichier.active)
    feuille.title = "Cycles d'emploi"
    feuille.append([nom for nom, _ in ENTETES_EXPORT])
    for colonne, (_, largeur) in zip("ABCDEFGHIJKLM", ENTETES_EXPORT, strict=True):
        feuille[f"{colonne}1"].font = Font(bold=True)
        feuille.column_dimensions[colonne].width = largeur
    for x in lignes:
        feuille.append(
            [
                x.nom_prenom,
                x.cin,
                x.numero,
                x.date_embauche,
                None if x.sortie is None else date(x.sortie // 100, x.sortie % 100, 1),
                x.motif,
                x.duree_mois,
                x.chantier,
                x.equipe,
                x.fonction,
                libelles[situation(x)],
                x.date_declaration_cnss,
                x.date_fin_declaration_cnss,
            ]
        )
        rangee = feuille.max_row
        for colonne in "ABFHIJ":
            if feuille[f"{colonne}{rangee}"].value is not None:
                feuille[f"{colonne}{rangee}"].data_type = "s"  # un texte commençant par « = » reste un texte
        feuille[f"D{rangee}"].number_format = "dd/mm/yyyy"
        feuille[f"E{rangee}"].number_format = "mm/yyyy"
        feuille[f"L{rangee}"].number_format = "dd/mm/yyyy"
        feuille[f"M{rangee}"].number_format = "dd/mm/yyyy"
    feuille.freeze_panes = "A2"
    feuille.auto_filter.ref = feuille.dimensions
    sortie = BytesIO()
    fichier.save(sortie)
    sortie.seek(0)
    return sortie


async def cycles(
    s: AsyncSession, employee_id: int | None = None, *, avec_cnss: bool = False
) -> list[EmployeeCycleReponse]:
    """Une ligne par période d'emploi, par nom puis de la plus ancienne à la plus récente ; d'un seul employé si
    `employee_id` est donné. `avec_cnss` : la déclaration CNSS de chaque période, pour qui lit la CNSS."""
    employes = select(
        Employee.id,
        Employee.nom_prenom,
        Employee.cin,
        Employee.statut,
        Employee.date_embauche,
        Employee.chantier_id,
        Employee.equipe_id,
        Employee.fonction_id,
        Employee.date_declaration_cnss,
    ).order_by(Employee.nom_prenom, Employee.id)
    sorties = select(
        EmployeeSortie.employee_id,
        EmployeeSortie.periode,
        EmployeeSortie.motif,
        EmployeeSortie.date_embauche,
        EmployeeSortie.chantier_id,
        EmployeeSortie.equipe_id,
        EmployeeSortie.date_declaration_cnss,
        EmployeeSortie.date_fin_declaration_cnss,
    )
    paies = select(Paie.employee_id, Paie.periode, Paie.chantier_id, Paie.equipe_id, Paie.fonction_id)
    if employee_id is not None:
        employes = employes.where(Employee.id == employee_id)
        sorties = sorties.where(EmployeeSortie.employee_id == employee_id)
        paies = paies.where(Paie.employee_id == employee_id)

    departs: dict[int, list[Depart]] = defaultdict(list)
    for employe, periode, motif, embauche, chantier, equipe, cnss, fin_cnss in (await s.execute(sorties)).all():
        motif = motif.strip() or "NON_PRECISE"
        departs[employe].append(Depart(periode, motif, embauche, chantier, equipe, cnss, fin_cnss))
    bulletins: dict[int, dict[int, Affectation]] = defaultdict(dict)
    for employe, periode, chantier, equipe, fonction in (await s.execute(paies)).all():
        bulletins[employe][periode] = Affectation(chantier, equipe, fonction)
    chantiers = dict((await s.execute(select(Chantier.id, Chantier.code))).all())
    equipes = dict((await s.execute(select(Equipe.id, Equipe.libelle))).all())
    fonctions = dict((await s.execute(select(Fonction.id, Fonction.abreviation))).all())

    ce_mois = mois(date.today())
    lignes: list[EmployeeCycleReponse] = []
    for employe, nom_prenom, cin, statut, embauche, chantier, equipe, fonction, cnss in (
        await s.execute(employes)
    ).all():
        periodes = periodes_emploi(
            actif=statut == EmployeeStatut.ACTIF,
            embauche_fiche=embauche,
            fiche=Affectation(chantier, equipe, fonction),
            departs=departs.get(employe, []),
            bulletins=bulletins.get(employe, {}),
            declaration_fiche=cnss,
        )
        for p in periodes:
            fin = ce_mois if p.en_cours else p.sortie
            lignes.append(
                EmployeeCycleReponse(
                    employe_id=employe,
                    nom_prenom=nom_prenom,
                    cin=cin,
                    nombre_periodes=len(periodes),
                    numero=p.numero,
                    date_embauche=p.date_embauche,
                    sortie=p.sortie,
                    motif=p.motif,
                    en_cours=p.en_cours,
                    duree_mois=(
                        None if p.date_embauche is None or fin is None else anciennete_mois(p.date_embauche, fin)
                    ),
                    chantier_id=p.affectation.chantier_id,
                    chantier=chantiers.get(p.affectation.chantier_id or 0),
                    equipe_id=p.affectation.equipe_id,
                    equipe=equipes.get(p.affectation.equipe_id or 0),
                    fonction_id=p.affectation.fonction_id,
                    fonction=fonctions.get(p.affectation.fonction_id or 0),
                    date_declaration_cnss=p.declaration_cnss if avec_cnss else None,
                    date_fin_declaration_cnss=p.fin_declaration_cnss if avec_cnss else None,
                )
            )
    return lignes


def sans_employe(ligne: EmployeeCycleReponse) -> EmployeePeriodeReponse:
    """La même période pour la fiche et l'assistant, qui connaissent déjà l'employé."""
    return EmployeePeriodeReponse.model_validate(ligne, from_attributes=True)
