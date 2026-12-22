"""Import des déclarations CNSS (KAN-320) : matricule, début et fin de déclaration, retrouvés par le CIN.

Le fichier est la première feuille d'un classeur .xlsx dont l'en-tête contient « CIN » et au moins une des colonnes
« Matricule CNSS », « Début de déclaration » (ou « Date de déclaration », l'ancien titre) et « Fin de déclaration »,
dans n'importe quel ordre et parmi d'autres. Seul le CIN est obligatoire sur une ligne (KAN-366, décision du
propriétaire du 2026-12-22) : on remplit le début, la fin ou les deux, et une cellule vide ne change rien. Une ligne
sans aucune valeur est comptée et ne change rien, une ligne répétée à l'identique est un doublon sans effet.

Chaque ligne vise une période d'emploi : la période en cours d'un employé en poste, la période quittée d'un sorti, ou
celle que « Mois de sortie » désigne. Ce mois n'est demandé, pour une fin, qu'à quelqu'un parti plusieurs fois. Une fin
de déclaration n'existe que pour une période close. Les lignes valides sont enregistrées ; une ligne rejetée est ignorée
avec sa raison, sans bloquer le reste (KAN-331).

L'assistant analyse d'abord le fichier sans rien écrire (KAN-353) : il montre ce qui sera enregistré, les valeurs
déjà enregistrées que le fichier remplace, les fins de déclaration d'un autre mois que la sortie, et les lignes
ignorées ; l'écriture vient avec la confirmation. Le modèle se télécharge vide, ou prérempli avec les employés sortis à
qui une date manque, ou avec les employés en poste à déclarer.
"""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from io import BytesIO
from typing import Any, cast

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.common.audit_contexte import Auditeur, TypeOperation
from staport.domains.common.cles import CIN_REGLE, cin_canonique, cin_valide
from staport.domains.common.fichier import decrire_fichier

from .cnss import DECLARATION_AVANT_EMBAUCHE, archiver_declaration, poser_debut, refus_periode
from .cycles import cycles, dates_cnss_a_completer
from .exceptions import ErreurImportEmployee
from .models import Employee, EmployeeSortie
from .periodes import mois
from .schemas import (
    CNSS_REGLE,
    MATRICULE_MAX,
    CnssImportReponse,
    EmployeeCycleReponse,
    EmployeeImportChangement,
    EmployeeImportLigne,
    EmployeeLigneIgnoree,
    matricule_cnss_canonique,
)
from .service import date_cellule, texte_affiche

CIN = "CIN"
SORTIE = "Mois de sortie"
MATRICULE = "Matricule CNSS"
DEBUT = "Début de déclaration"
FIN = "Fin de déclaration"
# Titres acceptés pour chaque colonne ; le premier est celui du modèle.
TITRES: dict[str, tuple[str, ...]] = {
    CIN: (CIN,),
    SORTIE: (SORTIE,),
    MATRICULE: (MATRICULE,),
    DEBUT: (DEBUT, "Date de déclaration", "Date de début de déclaration"),
    FIN: (FIN, "Date de fin de déclaration"),
}
_MOIS_ECRIT = re.compile(r"(\d{1,2})[/-](\d{4})|(\d{4})-(\d{1,2})")


class SituationModele(StrEnum):
    """Qui préremplit le modèle : les sortis à qui une date manque, ou les employés en poste à déclarer."""

    SORTIS = "SORTIS"
    EN_POSTE = "EN_POSTE"


def cle_entete(valeur: Any) -> str:
    texte = unicodedata.normalize("NFKD", str(valeur or ""))
    return " ".join("".join(c for c in texte if not unicodedata.combining(c)).lower().split())


def lire_classeur(contenu: bytes) -> list[tuple[Any, ...]]:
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


def _colonnes(entete: tuple[Any, ...]) -> dict[str, int]:
    positions = {cle_entete(v): i for i, v in enumerate(entete)}
    trouvees = {
        nom: positions[cle_entete(titre)]
        for nom, titres in TITRES.items()
        for titre in reversed(titres)
        if cle_entete(titre) in positions
    }
    if CIN not in trouvees or not trouvees.keys() & {MATRICULE, DEBUT, FIN}:
        raise ErreurImportEmployee(
            f"En-têtes introuvables : le fichier doit contenir la colonne {CIN} et au moins une des colonnes "
            f"{MATRICULE}, {DEBUT}, {FIN}."
        )
    return trouvees


# Colonne, largeur, format Excel, règle affichée dans « Mode d'emploi ». « Nom & prénom » n'est qu'un repère.
_COLONNES_MODELE: tuple[tuple[str, int, str | None, str], ...] = (
    (CIN, 14, "@", "Seule colonne obligatoire. Le CIN d'un employé existant ; un CIN inconnu est ignoré et signalé."),
    ("Nom & prénom", 32, None, "Facultatif, repère pour la saisie : il n'est pas lu."),
    (SORTIE, 16, "mm/yyyy", "Seulement pour quelqu'un parti plusieurs fois : le mois de la sortie concernée."),
    (MATRICULE, 18, "@", "Facultatif. Chiffres seulement. Vide : le matricule de la fiche ne change pas."),
    (DEBUT, 22, "dd/mm/yyyy", "Facultatif. Une date Excel, ni future ni avant l'embauche. Vide : rien ne change."),
    (FIN, 22, "dd/mm/yyyy", "Facultatif, pour un employé sorti. Une date Excel, pas future. Vide : rien ne change."),
)


def modele_cnss(
    lignes: Sequence[EmployeeCycleReponse] = (), matricules: Mapping[int, str | None] | None = None
) -> BytesIO:
    """Classeur à remplir pour l'import des déclarations CNSS : une feuille de saisie et son mode d'emploi. `lignes` :
    les périodes d'emploi préremplies, avec ce qui est déjà connu."""
    classeur = Workbook()
    saisie = cast(Worksheet, classeur.active)
    saisie.title = "Déclarations CNSS"
    aide = cast(Worksheet, classeur.create_sheet("Mode d'emploi"))
    for feuille, titres in ((saisie, [c[0] for c in _COLONNES_MODELE]), (aide, ["Colonne", "Règle"])):
        feuille.append(titres)
        for case in feuille[1]:
            case.font = Font(bold=True)
            case.fill = PatternFill("solid", fgColor="D9E1F2")
        feuille.freeze_panes = "A2"
    for numero, (nom, largeur, format_excel, regle) in enumerate(_COLONNES_MODELE, 1):
        colonne = get_column_letter(numero)
        saisie.column_dimensions[colonne].width = largeur
        if format_excel:
            saisie.column_dimensions[colonne].number_format = format_excel
        aide.append([nom, regle])
    for rang, x in enumerate(lignes, 2):
        sortie = None if x.sortie is None else date(x.sortie // 100, x.sortie % 100, 1)
        matricule = (matricules or {}).get(x.employe_id)
        saisie.append([x.cin, x.nom_prenom, sortie, matricule, x.date_declaration_cnss, x.date_fin_declaration_cnss])
        for numero, (_, _, format_excel, _) in enumerate(_COLONNES_MODELE, 1):
            case = saisie.cell(rang, numero)
            if isinstance(case.value, str):
                case.data_type = "s"  # un texte commençant par « = » reste un texte
            if format_excel:
                case.number_format = format_excel
    aide.append(["Tout le fichier", "Les lignes valides sont enregistrées ; les autres sont listées avec leur raison."])
    aide.column_dimensions["A"].width = 22
    aide.column_dimensions["B"].width = 90
    flux = BytesIO()
    classeur.save(flux)
    flux.seek(0)
    return flux


async def modele_prerempli(s: AsyncSession, situation: SituationModele) -> BytesIO:
    """Une ligne par période à compléter : sortis sans début ou sans fin de déclaration, ou en poste à déclarer."""
    async with s.begin():
        periodes = await cycles(s, avec_cnss=True)
        matricules = {i: m for i, m in (await s.execute(select(Employee.id, Employee.matricule_cnss))).all()}
    if situation is SituationModele.SORTIS:
        lignes = [x for x in periodes if dates_cnss_a_completer(x)]
    else:
        lignes = [x for x in periodes if x.en_cours and x.date_declaration_cnss is None]
    return modele_cnss(lignes, matricules)


def cellule(ligne: tuple[Any, ...], i: int) -> Any:
    return ligne[i] if i < len(ligne) else None


def _mois_de_sortie(valeur: Any) -> int | None:
    """`AAAAMM` d'une date Excel, de « 08/2025 » ou de « 2025-08 » ; `None` si ce n'est pas un mois."""
    jour = date_cellule(valeur)
    if jour is not None:
        return mois(jour)
    ecrit = _MOIS_ECRIT.fullmatch(str(valeur).strip())
    if ecrit is None:
        return None
    annee, numero = int(ecrit[2] or ecrit[3]), int(ecrit[1] or ecrit[4])
    return annee * 100 + numero if 1 <= numero <= 12 else None


def _en_clair(periodes: Sequence[int]) -> str:
    return " ou ".join(f"{p % 100:02d}/{p // 100}" for p in periodes)


@dataclass(frozen=True, slots=True)
class _Ligne:
    """Les valeurs lues : `None` pour une cellule vide."""

    cin: str | None
    sortie: int | None
    matricule: str | None
    debut: date | None
    fin: date | None
    illisible: str | None

    @property
    def valeurs(self) -> tuple[str | None, date | None, date | None]:
        return self.matricule, self.debut, self.fin


def _lire(brute: tuple[Any, ...], colonnes: Mapping[str, int]) -> _Ligne:
    lues = {nom: cellule(brute, i) for nom, i in colonnes.items()}
    remplies = {nom for nom, valeur in lues.items() if texte_affiche(valeur) is not None}
    debut, fin = date_cellule(lues.get(DEBUT)), date_cellule(lues.get(FIN))
    sortie = _mois_de_sortie(lues[SORTIE]) if SORTIE in remplies else None
    illisible = None
    for nom, lu in ((DEBUT, debut), (FIN, fin)):
        if lu is None and nom in remplies:
            illisible = illisible or f"{nom} invalide : une date Excel est attendue"
    if sortie is None and SORTIE in remplies:
        illisible = illisible or f"{SORTIE} invalide : écrivez-le comme 08/2025"
    matricule = matricule_cnss_canonique(lues.get(MATRICULE)) or None
    return _Ligne(cin_canonique(lues[CIN]) or None, sortie, matricule, debut, fin, illisible)


@dataclass(frozen=True, slots=True)
class _Ecriture:
    fiche: Employee
    ligne: _Ligne
    periode: EmployeeCycleReponse
    derniere: bool


def _viser(ligne: _Ligne, periodes: Sequence[EmployeeCycleReponse]) -> EmployeeCycleReponse | str:
    """La période d'emploi que la ligne complète, ou la raison de l'ignorer."""
    closes = {p.sortie: p for p in periodes if p.sortie is not None}
    if ligne.sortie is not None:
        connues = f" (sorties connues : {_en_clair(list(closes))})" if closes else ""
        return closes.get(ligne.sortie) or f"Aucune sortie enregistrée en {_en_clair([ligne.sortie])}{connues}"
    derniere = periodes[-1]
    if ligne.fin is None:
        return derniere
    if derniere.en_cours:
        ancienne = f", ou donnez le mois de la sortie concernée ({_en_clair(list(closes))})" if closes else ""
        return f"Fin de déclaration pour un employé en poste : enregistrez d'abord sa sortie{ancienne}"
    if not closes:
        return "Le mois de sortie de cet employé n'est pas enregistré : la fin de déclaration n'a pas de période"
    if len(closes) > 1:
        return f"Employé parti plusieurs fois : donnez le mois de la sortie concernée ({_en_clair(list(closes))})"
    return derniere


def _refus_dates(
    ligne: _Ligne, fiche: Employee, visee: EmployeeCycleReponse, periodes: Sequence[EmployeeCycleReponse]
) -> str | None:
    if ligne.debut is None and ligne.fin is None:
        return None
    if visee.sortie is not None:
        debut = ligne.debut or visee.date_declaration_cnss
        return refus_periode(periodes, visee.sortie, debut, ligne.fin or visee.date_fin_declaration_cnss)
    if ligne.debut is not None and ligne.debut > date.today():
        return "Le début de déclaration CNSS ne peut pas être futur"
    if ligne.debut is not None and ligne.debut < fiche.date_embauche:
        quittees = [p.sortie for p in periodes if p.sortie is not None and p.sortie >= mois(ligne.debut)]
        precision = f" ; pour une période quittée, donnez son mois de sortie ({_en_clair(quittees)})"
        return f"{DECLARATION_AVANT_EMBAUCHE} ({fiche.date_embauche:%d/%m/%Y}){precision if quittees else ''}"
    return None


def _refus_matricule(
    matricule: str | None, cin: str, fichier: Mapping[str, str], porteurs: Mapping[str, str]
) -> str | None:
    """`fichier` et `porteurs` : le CIN de chaque matricule déjà lu dans le fichier, puis de chaque fiche."""
    if matricule is None:
        return None
    if not (matricule.isascii() and matricule.isdigit() and len(matricule) <= MATRICULE_MAX):
        return CNSS_REGLE
    if fichier.get(matricule, cin) != cin:
        return f"Matricule CNSS en doublon dans le fichier (CIN {fichier[matricule]})"
    if any(porteur == cin and autre != matricule for autre, porteur in fichier.items()):
        return "Deux matricules CNSS différents pour ce CIN dans le fichier"
    if porteurs.get(matricule, cin) != cin:
        return f"Matricule CNSS déjà porté par l'employé de CIN {porteurs[matricule]}"
    return None


def _changements(e: _Ecriture) -> list[EmployeeImportChangement]:
    """Les valeurs que la ligne ajoute ou remplace ; `avant` vide : la valeur manquait. La période en cours se compare à
    la date de la fiche, même quand elle est d'une période d'avant et donc à refaire."""

    def jour(valeur: date | None) -> str | None:
        return f"{valeur:%d/%m/%Y}" if valeur else None

    debut = e.fiche.date_declaration_cnss if e.periode.sortie is None else e.periode.date_declaration_cnss
    valeurs = (
        (MATRICULE, e.fiche.matricule_cnss, e.ligne.matricule),
        (DEBUT, jour(debut), jour(e.ligne.debut)),
        (FIN, jour(e.periode.date_fin_declaration_cnss), jour(e.ligne.fin)),
    )
    return [
        EmployeeImportChangement(champ=champ, avant=avant, apres=apres)
        for champ, avant, apres in valeurs
        if apres is not None and avant != apres
    ]


async def importer_cnss(
    auditeur: Auditeur, s: AsyncSession, nom_fichier: str | None, contenu: bytes, *, ecrire: bool
) -> CnssImportReponse:
    lignes = lire_classeur(contenu)
    if not lignes:
        raise ErreurImportEmployee("Fichier vide.")
    colonnes = _colonnes(lignes[0])
    if not ecrire:
        async with s.begin():
            return await _planifier(s, lignes, colonnes, ecrire=False)
    action = auditeur.auditer(s, "EMPLOYE_IMPORT_CNSS", TypeOperation.UPDATE, "Employee")
    async with s.begin(), action as cible:
        cible.perimetre.update(decrire_fichier(nom_fichier, contenu))
        reponse = await _planifier(s, lignes, colonnes, ecrire=True)
        cible.perimetre["totalLignes"] = reponse.total_lignes
        cible.perimetre["lignesIgnorees"] = reponse.ignores
        cible.nombre_elements = reponse.mis_a_jour
        return reponse


async def _planifier(
    s: AsyncSession, lignes: list[tuple[Any, ...]], colonnes: Mapping[str, int], *, ecrire: bool
) -> CnssImportReponse:
    employes = {x.cin: x for x in (await s.execute(select(Employee))).scalars()}
    porteurs = {x.matricule_cnss: x.cin for x in employes.values() if x.matricule_cnss}
    periodes: dict[int, list[EmployeeCycleReponse]] = defaultdict(list)
    for periode in await cycles(s, avec_cnss=True):
        periodes[periode.employe_id].append(periode)
    erreurs: list[EmployeeLigneIgnoree] = []
    a_verifier: list[EmployeeLigneIgnoree] = []
    a_ecrire: list[_Ecriture] = []
    remplacements: list[EmployeeImportLigne] = []
    vus: dict[tuple[str, int], tuple[str | None, date | None, date | None]] = {}
    vus_matricule: dict[str, str] = {}
    total = sans_declaration = inchanges = doublons = debuts = fins = 0
    for numero, brute in enumerate(lignes[1:], 2):
        if all(texte_affiche(v) is None for v in brute):
            continue
        total += 1
        ligne = _lire(brute, colonnes)
        if ligne.illisible is None and ligne.valeurs == (None, None, None):
            sans_declaration += 1
            continue
        cin = ligne.cin
        fiche = employes.get(cin) if cin is not None else None
        if cin is None or fiche is None:
            raison = "Aucun employé avec ce CIN"
            if cin is None or not cin_valide(cin):
                raison = "CIN manquant" if cin is None else CIN_REGLE
            erreurs.append(EmployeeLigneIgnoree(numero_ligne=numero, cin=cin, nom_prenom=None, raison=raison))
            continue
        visee = ligne.illisible or _viser(ligne, periodes[fiche.id])
        if isinstance(visee, str):
            refus = visee
        elif (deja := vus.get((cin, visee.numero))) is not None:
            if deja == ligne.valeurs:
                doublons += 1
                continue
            refus = "CIN en doublon dans le fichier"
        else:
            refus = _refus_matricule(ligne.matricule, cin, vus_matricule, porteurs) or _refus_dates(
                ligne, fiche, visee, periodes[fiche.id]
            )
        if refus is not None or isinstance(visee, str):
            raison = refus or "Ligne invalide"
            erreurs.append(
                EmployeeLigneIgnoree(numero_ligne=numero, cin=cin, nom_prenom=fiche.nom_prenom, raison=raison)
            )
            continue
        vus[cin, visee.numero] = ligne.valeurs
        if ligne.matricule is not None:
            vus_matricule[ligne.matricule] = cin
        ecriture = _Ecriture(fiche, ligne, visee, derniere=visee is periodes[fiche.id][-1])
        changements = _changements(ecriture)
        if not changements:
            inchanges += 1
            continue
        a_ecrire.append(ecriture)
        debuts += any(c.champ == DEBUT for c in changements)
        fins += any(c.champ == FIN for c in changements)
        if ligne.fin is not None and visee.sortie is not None and mois(ligne.fin) != visee.sortie:
            ecart = f"Fin de déclaration le {ligne.fin:%d/%m/%Y}, sortie en {_en_clair([visee.sortie])}"
            a_verifier.append(
                EmployeeLigneIgnoree(numero_ligne=numero, cin=cin, nom_prenom=fiche.nom_prenom, raison=ecart)
            )
        if remplaces := [c for c in changements if c.avant is not None]:
            remplacements.append(
                EmployeeImportLigne(
                    numero_ligne=numero,
                    cin=fiche.cin,
                    nom_prenom=fiche.nom_prenom,
                    employe_id=fiche.id,
                    changements=remplaces,
                )
            )
    if ecrire:
        await _ecrire(s, a_ecrire)
    return CnssImportReponse(
        ecrit=ecrire,
        total_lignes=total,
        mis_a_jour=len(a_ecrire),
        inchanges=inchanges,
        debuts=debuts,
        fins=fins,
        sans_declaration=sans_declaration,
        doublons=doublons,
        remplacements=remplacements,
        a_verifier=a_verifier,
        ignores=len(erreurs),
        lignes_ignorees=erreurs,
    )


async def _ecrire(s: AsyncSession, ecritures: list[_Ecriture]) -> None:
    """De la période la plus ancienne à la plus récente : l'archivage lit la fiche avant qu'une date plus récente la
    remplace. Un matricule déjà porté est refusé plus haut : l'unicité tient à chaque écriture."""
    ids = {e.fiche.id for e in ecritures if e.periode.sortie is not None}
    lues = (await s.execute(select(EmployeeSortie).where(EmployeeSortie.employee_id.in_(ids)))).scalars()
    sorties = {(x.employee_id, x.periode): x for x in lues}
    for e in sorted(ecritures, key=lambda e: (e.fiche.id, e.periode.numero)):
        debut, actuel = e.ligne.debut, e.periode.date_declaration_cnss
        if e.ligne.matricule is not None:
            e.fiche.matricule_cnss = e.ligne.matricule
        if e.periode.sortie is None:
            if debut is not None:
                await archiver_declaration(s, e.fiche, debut)
                e.fiche.date_declaration_cnss = debut
            continue
        sortie = sorties[e.fiche.id, e.periode.sortie]
        if debut is not None and debut != actuel:
            await poser_debut(s, e.fiche, sortie, debut, actuel=actuel, derniere=e.derniere)
        if e.ligne.fin is not None:
            sortie.date_fin_declaration_cnss = e.ligne.fin
    await s.flush()
