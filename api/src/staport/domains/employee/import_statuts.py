"""Import des statuts de sortie en lot (KAN-346) : un fichier Excel « CIN, Statut » marque des employés sortis en STC
ou en Abandon, au dernier mois de paie importé.

Seules deux colonnes sont lues, n'importe où dans l'en-tête (parmi les dix premières lignes) : le CIN (« CIN » ou
« N°C.I.N ») et le statut (« Statut »). Le nom, la fonction ou toute autre colonne ne sont pas lus. Le statut vaut
« STC » ou « Abandon » (« sortie », l'ancien mot, donne Abandon), sans tenir compte de la casse ni des espaces.

L'analyse n'écrit rien : elle classe chaque ligne en nouvelle sortie, motif à corriger (le mois a déjà une sortie avec
l'autre motif), déjà à jour, ou ligne non traitée avec sa raison (CIN inconnu, statut illisible, pas de paie au mois,
déjà sorti un mois antérieur...). La confirmation, ligne par ligne ou en lot dans l'assistant, applique les mêmes
effets qu'une sortie unitaire : la période se clôt, la fiche passe « Sorti », ses comptes sont désactivés et la règle
STC des heures sup s'applique. Une ligne confirmée devenue impossible entre l'analyse et la confirmation est ignorée
avec sa raison, sans bloquer les autres (KAN-331).
"""

import unicodedata
from dataclasses import dataclass
from io import BytesIO
from typing import Any, cast

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.common.audit_contexte import Auditeur, TypeOperation
from staport.domains.common.cles import CIN_REGLE, cin_canonique, cin_valide
from staport.domains.paie.models import Paie
from staport.domains.paie.observation import motif_de_observation
from staport.domains.paie.periode import afficher_periode

from . import propagation
from .comptes import ComptesEmploye
from .exceptions import ErreurImportEmployee
from .models import Employee, EmployeeSortie, EmployeeStatut
from .periodes import mois
from .schemas import (
    EmployeeLigneIgnoree,
    EmployeeStatutLigne,
    EmployeeStatutsAnalyse,
    EmployeeStatutsImportReponse,
    EmployeeStatutsImportRequete,
    MotifSortie,
)

_ENTETES_CIN = {"cin", "ncin", "numcin", "numerocin"}
_ENTETE_STATUT = "statut"
_LIGNES_ENTETE = 10


def _cle(valeur: Any) -> str:
    """Lettres et chiffres seulement, sans accent ni casse : « N°C.I.N » donne « ncin »."""
    texte = unicodedata.normalize("NFKD", str(valeur or ""))
    return "".join(c for c in texte if c.isascii() and c.isalnum()).lower()


def _lire(contenu: bytes) -> list[tuple[Any, ...]]:
    try:
        classeur = load_workbook(BytesIO(contenu), read_only=True, data_only=True)
        try:
            return list(classeur.worksheets[0].iter_rows(values_only=True))
        finally:
            classeur.close()
    except Exception as erreur:
        raise ErreurImportEmployee(
            "Fichier Excel illisible : le fichier n'est pas un classeur Excel (.xlsx) valide."
        ) from erreur


def _entete(lignes: list[tuple[Any, ...]]) -> tuple[int, int, int]:
    """La ligne d'en-tête (index), la colonne du CIN et celle du statut."""
    for index, ligne in enumerate(lignes[:_LIGNES_ENTETE]):
        cles = [_cle(v) for v in ligne]
        cin = next((i for i, c in enumerate(cles) if c in _ENTETES_CIN), None)
        statut = next((i for i, c in enumerate(cles) if c == _ENTETE_STATUT), None)
        if cin is not None and statut is not None:
            return index, cin, statut
    raise ErreurImportEmployee(
        "En-têtes introuvables : le fichier doit contenir une colonne CIN et une colonne Statut."
    )


def _cellule(ligne: tuple[Any, ...], i: int) -> Any:
    return ligne[i] if i < len(ligne) else None


def _statut(valeur: Any) -> MotifSortie | None:
    """Le motif que dit la colonne Statut, par le vocabulaire unique de la paie (STC, Abandon, ancien « sortie »)."""
    motif = motif_de_observation(str(valeur or ""))
    return None if motif is None else MotifSortie(motif)


def _en_clair(periode: int) -> str:
    return afficher_periode(periode)


async def _dernier_mois_paie(s: AsyncSession) -> int:
    periode = (await s.execute(select(func.max(Paie.periode)))).scalar()
    if periode is None:
        raise ErreurImportEmployee("Aucune paie importée : les sorties se posent au dernier mois de paie importé.")
    return periode


@dataclass
class _Etat:
    """Ce que la base dit d'un employé pour le mois des sorties."""

    paye: bool
    sortie: EmployeeSortie | None
    derniere_sortie: int | None


async def _etats(s: AsyncSession, ids: set[int], periode: int) -> dict[int, _Etat]:
    if not ids:
        return {}
    payes = set(
        (await s.execute(select(Paie.employee_id).where(Paie.employee_id.in_(ids), Paie.periode == periode))).scalars()
    )
    sorties = (await s.execute(select(EmployeeSortie).where(EmployeeSortie.employee_id.in_(ids)))).scalars().all()
    du_mois = {x.employee_id: x for x in sorties if x.periode == periode}
    derniere: dict[int, int] = {}
    for x in sorties:
        derniere[x.employee_id] = max(derniere.get(x.employee_id, x.periode), x.periode)
    return {i: _Etat(i in payes, du_mois.get(i), derniere.get(i)) for i in ids}


def _raison(x: Employee, etat: _Etat, periode: int) -> str | None:
    """Pourquoi la sortie de cet employé au mois `periode` n'est pas possible ; `None` si elle l'est."""
    if not etat.paye:
        return f"Pas de paie en {_en_clair(periode)} : non traité"
    if etat.sortie is None and x.statut == EmployeeStatut.INACTIF:
        quand = f" en {_en_clair(etat.derniere_sortie)}" if etat.derniere_sortie else ""
        return f"Déjà sorti{quand}"
    if etat.sortie is None and periode < mois(x.date_embauche):
        return "Embauché après le dernier mois de paie importé"
    return None


def modele_statuts() -> BytesIO:
    """Classeur à remplir : CIN et Statut, avec un mode d'emploi. « Nom & prénom » n'est qu'un repère."""
    colonnes: tuple[tuple[str, int, str], ...] = (
        ("CIN", 14, "Obligatoire. Le CIN d'un employé existant."),
        ("Nom & prénom", 32, "Facultatif, repère pour la saisie : il n'est pas lu."),
        ("Statut", 12, "« STC » ou « Abandon » (« sortie » est accepté comme Abandon)."),
    )
    classeur = Workbook()
    saisie = cast(Worksheet, classeur.active)
    saisie.title = "Statuts"
    aide = cast(Worksheet, classeur.create_sheet("Mode d'emploi"))
    for feuille, titres in ((saisie, [c[0] for c in colonnes]), (aide, ["Colonne", "Règle"])):
        feuille.append(titres)
        for cellule in feuille[1]:
            cellule.font = Font(bold=True)
            cellule.fill = PatternFill("solid", fgColor="D9E1F2")
        feuille.freeze_panes = "A2"
    for numero, (nom, largeur, regle) in enumerate(colonnes, 1):
        saisie.column_dimensions[get_column_letter(numero)].width = largeur
        aide.append([nom, regle])
    saisie.column_dimensions["A"].number_format = "@"
    aide.append(["Mois", "Toutes les sorties se posent au dernier mois de paie importé."])
    aide.append(["Tout le fichier", "Seuls le CIN et le statut sont lus ; chaque sortie se confirme dans l'assistant."])
    aide.column_dimensions["A"].width = 18
    aide.column_dimensions["B"].width = 90
    sortie = BytesIO()
    classeur.save(sortie)
    sortie.seek(0)
    return sortie


async def analyser_statuts(s: AsyncSession, contenu: bytes) -> EmployeeStatutsAnalyse:
    lignes = _lire(contenu)
    if not lignes:
        raise ErreurImportEmployee("Fichier vide.")
    debut, col_cin, col_statut = _entete(lignes)
    async with s.begin():
        periode = await _dernier_mois_paie(s)
        lues: list[tuple[int, str | None, Any]] = []
        for numero, ligne in enumerate(lignes[debut + 1 :], debut + 2):
            cin_brut, statut_brut = _cellule(ligne, col_cin), _cellule(ligne, col_statut)
            if str(cin_brut or "").strip() == "" and str(statut_brut or "").strip() == "":
                continue
            lues.append((numero, cin_canonique(cin_brut) or None, statut_brut))
        cins = {cin for _, cin, _ in lues if cin}
        employes = (
            {x.cin: x for x in (await s.execute(select(Employee).where(Employee.cin.in_(cins)))).scalars()}
            if cins
            else {}
        )
        etats = await _etats(s, {x.id for x in employes.values()}, periode)
        sorties: list[EmployeeStatutLigne] = []
        corrections: list[EmployeeStatutLigne] = []
        ignorees: list[EmployeeLigneIgnoree] = []
        deja = 0
        vus: set[str] = set()
        for numero, cin, statut_brut in lues:
            motif = _statut(statut_brut)
            x = employes.get(cin) if cin else None
            raison: str | None = None
            if cin is None:
                raison = "CIN manquant"
            elif not cin_valide(cin):
                raison = CIN_REGLE
            elif motif is None:
                texte = str(statut_brut or "").strip()
                raison = f"Statut « {texte} » inconnu : STC ou Abandon" if texte else "Statut manquant"
            elif x is None:
                raison = "Aucun employé avec ce CIN"
            elif cin in vus:
                raison = "CIN en doublon dans le fichier"
            else:
                raison = _raison(x, etats[x.id], periode)
            if raison is not None or x is None or motif is None or cin is None:
                nom = x.nom_prenom if x else None
                ignorees.append(EmployeeLigneIgnoree(numero_ligne=numero, cin=cin, nom_prenom=nom, raison=raison or ""))
                continue
            vus.add(cin)
            actuel = etats[x.id].sortie
            ligne = EmployeeStatutLigne(
                numero_ligne=numero, employe_id=x.id, cin=cin, nom_prenom=x.nom_prenom, motif=motif
            )
            if actuel is None:
                sorties.append(ligne)
            elif actuel.motif == motif.value:
                deja += 1
            else:
                corrections.append(ligne.model_copy(update={"motif_actuel": MotifSortie(actuel.motif)}))
    return EmployeeStatutsAnalyse(
        periode=periode,
        total_lignes=len(lues),
        sorties=sorties,
        corrections=corrections,
        deja_a_jour=deja,
        lignes_ignorees=ignorees,
    )


async def importer_statuts(
    auditeur: Auditeur,
    comptes: ComptesEmploye | None,
    s: AsyncSession,
    r: EmployeeStatutsImportRequete,
) -> EmployeeStatutsImportReponse:
    """Enregistre en une transaction les sorties et corrections confirmées ; inscrit au journal des opérations."""
    action = auditeur.auditer(s, "EMPLOYE_SORTIE_IMPORT", TypeOperation.UPDATE, "Employee")
    async with s.begin(), action as cible:
        periode = await _dernier_mois_paie(s)
        if periode != r.periode:
            raise ErreurImportEmployee(
                f"Une paie plus récente ({_en_clair(periode)}) a été importée depuis l'analyse : choisissez de nouveau "
                "le fichier."
            )
        motifs: dict[int, MotifSortie] = {}
        for ligne in r.lignes:
            motifs.setdefault(ligne.employe_id, ligne.motif)
        employes = (
            {
                x.id: x
                for x in (await s.execute(select(Employee).where(Employee.id.in_(motifs)).with_for_update())).scalars()
            }
            if motifs
            else {}
        )
        etats = await _etats(s, set(employes), periode)
        corrections = 0
        sortis: list[int] = []
        ignorees: list[EmployeeLigneIgnoree] = []
        for numero, (employe_id, motif) in enumerate(motifs.items(), 1):
            x = employes.get(employe_id)
            if x is None:
                ignorees.append(
                    EmployeeLigneIgnoree(numero_ligne=numero, cin=None, nom_prenom=None, raison="Employé introuvable")
                )
                continue
            etat = etats[x.id]
            raison = _raison(x, etat, periode)
            if raison is not None:
                ignorees.append(
                    EmployeeLigneIgnoree(numero_ligne=numero, cin=x.cin, nom_prenom=x.nom_prenom, raison=raison)
                )
                continue
            if etat.sortie is not None:
                if etat.sortie.motif != motif.value:
                    etat.sortie.motif = motif.value
                    corrections += 1
                continue
            s.add(
                EmployeeSortie(
                    employee_id=x.id,
                    periode=periode,
                    motif=motif.value,
                    date_embauche=x.date_embauche,
                    chantier_id=x.chantier_id,
                    equipe_id=x.equipe_id,
                )
            )
            x.statut = EmployeeStatut.INACTIF
            x.chantier_id = None
            x.equipe_id = None
            sortis.append(x.id)
        await s.flush()
        for employe_id in motifs:
            if employe_id in employes:
                await propagation.sortie_modifiee(s, employe_id, periode)
        if comptes is not None:
            for employe_id in sortis:
                await comptes.desactiver_comptes_employe(s, employe_id)
        sorties = len(sortis)
        cible.perimetre.update({"periode": _en_clair(periode), "sorties": sorties, "corrections": corrections})
        cible.perimetre["lignesIgnorees"] = len(ignorees)
        cible.nombre_elements = sorties + corrections
        return EmployeeStatutsImportReponse(
            periode=periode, sorties=sorties, corrections=corrections, ignores=len(ignorees), lignes_ignorees=ignorees
        )
