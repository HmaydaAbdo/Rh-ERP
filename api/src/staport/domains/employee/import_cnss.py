"""Import des déclarations CNSS (KAN-320) : matricule et date de déclaration de chaque employé, retrouvé par son CIN.

Le fichier est la première feuille d'un classeur .xlsx dont l'en-tête contient au moins « CIN », « Matricule CNSS » et
« Date de déclaration », dans n'importe quel ordre et parmi d'autres colonnes (N°, nom...). Une ligne sans matricule
ni date est un employé non déclaré : elle est comptée et ne change rien. Une ligne qui répète exactement une ligne
précédente (même CIN, même matricule, même date) est comptée comme doublon et ne change rien. Les lignes valides sont
enregistrées ; une ligne rejetée (CIN inconnu ou invalide, matricule invalide, date manquante, doublon contradictoire)
est ignorée avec sa raison, sans bloquer le reste (KAN-331) : une fois les fiches manquantes créées, le même fichier se
réimporte sans risque. Une fiche dont le matricule et la date sont déjà ceux du fichier n'est pas réécrite.

L'assistant analyse d'abord le fichier sans rien écrire (KAN-353) : il montre ce qui sera enregistré, les déclarations
déjà enregistrées que le fichier remplace, et les lignes ignorées ; l'écriture vient avec la confirmation.
"""

import unicodedata
from datetime import date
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

from .cnss import DECLARATION_AVANT_EMBAUCHE, archiver_declaration
from .exceptions import ErreurImportEmployee
from .models import Employee
from .schemas import (
    CNSS_REGLE,
    MATRICULE_MAX,
    CnssImportReponse,
    EmployeeImportChangement,
    EmployeeImportLigne,
    EmployeeLigneIgnoree,
    matricule_cnss_canonique,
)
from .service import date_cellule, texte_affiche

ENTETES_CNSS = ("CIN", "Matricule CNSS", "Date de déclaration")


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


def _colonnes(entete: tuple[Any, ...]) -> tuple[int, int, int]:
    positions = {cle_entete(v): i for i, v in enumerate(entete)}
    manquantes = [nom for nom in ENTETES_CNSS if cle_entete(nom) not in positions]
    if manquantes:
        raise ErreurImportEmployee(
            "En-têtes introuvables : le fichier doit contenir les colonnes " + ", ".join(ENTETES_CNSS) + "."
        )
    cin, matricule, declaration = (positions[cle_entete(nom)] for nom in ENTETES_CNSS)
    return cin, matricule, declaration


# Colonne, largeur, format Excel, règle affichée dans « Mode d'emploi ». « Nom & prénom » n'est qu'un repère.
_COLONNES_MODELE: tuple[tuple[str, int, str | None, str], ...] = (
    ("CIN", 14, "@", "Obligatoire. Le CIN d'un employé existant ; un CIN inconnu est ignoré et signalé."),
    ("Nom & prénom", 32, None, "Facultatif, repère pour la saisie : il n'est pas lu."),
    ("Matricule CNSS", 18, "@", "Chiffres seulement. Vide avec la date vide : employé non déclaré, rien ne change."),
    ("Date de déclaration", 20, "dd/mm/yyyy", "Une date Excel, pas future."),
)


def modele_cnss() -> BytesIO:
    """Classeur à remplir pour l'import des déclarations CNSS : une feuille de saisie et son mode d'emploi."""
    classeur = Workbook()
    saisie = cast(Worksheet, classeur.active)
    saisie.title = "Déclarations CNSS"
    aide = cast(Worksheet, classeur.create_sheet("Mode d'emploi"))
    for feuille, titres in ((saisie, [c[0] for c in _COLONNES_MODELE]), (aide, ["Colonne", "Règle"])):
        feuille.append(titres)
        for cellule in feuille[1]:
            cellule.font = Font(bold=True)
            cellule.fill = PatternFill("solid", fgColor="D9E1F2")
        feuille.freeze_panes = "A2"
    for numero, (nom, largeur, format_excel, regle) in enumerate(_COLONNES_MODELE, 1):
        colonne = get_column_letter(numero)
        saisie.column_dimensions[colonne].width = largeur
        if format_excel:
            saisie.column_dimensions[colonne].number_format = format_excel
        aide.append([nom, regle])
    aide.append(["Tout le fichier", "Les lignes valides sont enregistrées ; les autres sont listées avec leur raison."])
    aide.column_dimensions["A"].width = 22
    aide.column_dimensions["B"].width = 90
    sortie = BytesIO()
    classeur.save(sortie)
    sortie.seek(0)
    return sortie


def cellule(ligne: tuple[Any, ...], i: int) -> Any:
    return ligne[i] if i < len(ligne) else None


def _remplacement(numero: int, fiche: Employee, matricule: str, declaration: date) -> EmployeeImportLigne | None:
    """Ce que la ligne remplace sur une fiche déjà déclarée ; `None` si elle ne fait que compléter des valeurs vides."""

    def jour(valeur: date | None) -> str | None:
        return f"{valeur:%d/%m/%Y}" if valeur else None

    ecarts = (
        ("Matricule CNSS", fiche.matricule_cnss, matricule),
        ("Date de déclaration", jour(fiche.date_declaration_cnss), jour(declaration)),
    )
    changements = [
        EmployeeImportChangement(champ=champ, avant=avant, apres=apres)
        for champ, avant, apres in ecarts
        if avant is not None and avant != apres
    ]
    if not changements:
        return None
    return EmployeeImportLigne(
        numero_ligne=numero, cin=fiche.cin, nom_prenom=fiche.nom_prenom, employe_id=fiche.id, changements=changements
    )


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
    s: AsyncSession, lignes: list[tuple[Any, ...]], colonnes: tuple[int, int, int], *, ecrire: bool
) -> CnssImportReponse:
    col_cin, col_matricule, col_date = colonnes
    employes = {x.cin: x for x in (await s.execute(select(Employee))).scalars()}
    porteurs = {x.matricule_cnss: x.cin for x in employes.values() if x.matricule_cnss}
    erreurs: list[EmployeeLigneIgnoree] = []
    a_ecrire: list[tuple[Employee, str, date]] = []
    remplacements: list[EmployeeImportLigne] = []
    vus_cin: dict[str, tuple[str | None, date | None]] = {}
    vus_matricule: dict[str, str] = {}
    total = sans_declaration = inchanges = doublons = 0
    for numero, ligne in enumerate(lignes[1:], 2):
        if all(texte_affiche(v) is None for v in ligne):
            continue
        total += 1
        cin = cin_canonique(cellule(ligne, col_cin)) or None
        matricule = matricule_cnss_canonique(cellule(ligne, col_matricule)) or None
        declaration = date_cellule(cellule(ligne, col_date))
        if matricule is None and texte_affiche(cellule(ligne, col_date)) is None:
            sans_declaration += 1
            continue
        if cin is not None and vus_cin.get(cin, (None, None)) == (matricule, declaration) and matricule:
            doublons += 1
            continue
        raison: str | None = None
        if cin is None:
            raison = "CIN manquant"
        elif not cin_valide(cin):
            raison = CIN_REGLE
        elif cin not in employes:
            raison = "Aucun employé avec ce CIN"
        elif cin in vus_cin:
            raison = "CIN en doublon dans le fichier"
        elif matricule is None:
            raison = "Matricule CNSS manquant"
        elif not (matricule.isascii() and matricule.isdigit() and len(matricule) <= MATRICULE_MAX):
            raison = CNSS_REGLE
        elif declaration is None:
            raison = "Date de déclaration manquante ou invalide"
        elif declaration > date.today():
            raison = "La date de déclaration ne peut pas être future"
        elif declaration < employes[cin].date_embauche:
            raison = f"{DECLARATION_AVANT_EMBAUCHE} ({employes[cin].date_embauche:%d/%m/%Y})"
        elif matricule in vus_matricule:
            raison = f"Matricule CNSS en doublon dans le fichier (CIN {vus_matricule[matricule]})"
        elif porteurs.get(matricule, cin) != cin:
            raison = f"Matricule CNSS déjà porté par l'employé de CIN {porteurs[matricule]}"
        nom = texte_affiche(employes[cin].nom_prenom) if cin in employes else None
        if raison is not None or cin is None or matricule is None or declaration is None:
            motif = raison or "Ligne invalide"
            erreurs.append(EmployeeLigneIgnoree(numero_ligne=numero, cin=cin, nom_prenom=nom, raison=motif))
            continue
        vus_cin[cin] = (matricule, declaration)
        vus_matricule[matricule] = cin
        fiche = employes[cin]
        if (fiche.matricule_cnss, fiche.date_declaration_cnss) == (matricule, declaration):
            inchanges += 1
        else:
            a_ecrire.append((fiche, matricule, declaration))
            if (remplacement := _remplacement(numero, fiche, matricule, declaration)) is not None:
                remplacements.append(remplacement)
    if ecrire:
        # Un matricule déjà porté par une autre fiche est refusé plus haut : l'unicité tient à chaque écriture.
        for fiche, matricule, declaration in a_ecrire:
            await archiver_declaration(s, fiche, declaration)
            fiche.matricule_cnss, fiche.date_declaration_cnss = matricule, declaration
        await s.flush()
    return CnssImportReponse(
        ecrit=ecrire,
        total_lignes=total,
        mis_a_jour=len(a_ecrire),
        inchanges=inchanges,
        sans_declaration=sans_declaration,
        doublons=doublons,
        remplacements=remplacements,
        ignores=len(erreurs),
        lignes_ignorees=erreurs,
    )
