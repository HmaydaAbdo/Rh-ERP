"""Import des domiciliations (banque et RIB) de salaire : chaque employé est retrouvé par son CIN (décisions du
2026-12-16).

Le fichier est la première feuille d'un classeur .xlsx. Son en-tête (cherché dans les quinze premières lignes, des
lignes vides ou un titre peuvent le précéder) contient au moins « CIN », « Banque » et « Compte N° » (ou « RIB »), dans
n'importe quel ordre, parmi d'autres colonnes (nom du bénéficiaire...). La banque se reconnaît par son nom complet ou
son sigle, sans tenir compte des majuscules, des accents ni des espaces ; une banque inconnue est à créer dans l'écran
Banques, puis le même fichier se réimporte sans risque.

Comme l'import CNSS, un CIN inconnu ou un RIB faux ignore la ligne avec sa raison, sans bloquer le reste. En plus :
- un employé sans domiciliation est renseigné ;
- un employé qui a déjà la même banque et le même RIB est compté « inchangé » ;
- un employé dont la domiciliation diffère est signalé (RIB masqué) et n'est mis à jour que si la mise à jour a été
  demandée, jamais en silence.

`ecrire=False` est l'analyse de l'assistant : mêmes lignes, mêmes raisons, rien n'est enregistré. Les comptes rendus
ne portent jamais un RIB entier, seulement ses quatre derniers chiffres.
"""

import unicodedata
from io import BytesIO
from typing import Any, cast

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.banque.models import Banque
from staport.domains.common.audit_contexte import Auditeur, TypeOperation
from staport.domains.common.cles import CIN_REGLE, cin_canonique, cin_valide
from staport.domains.common.fichier import decrire_fichier

from .exceptions import ErreurImportEmployee
from .import_cnss import cellule, cle_entete, lire_classeur
from .models import Employee
from .rib import RIB_REGLE, rib_canonique, rib_masque, rib_valide
from .schemas import DomiciliationImportReponse, DomiciliationRibDifferent, EmployeeLigneIgnoree
from .service import texte_affiche

LIGNES_ENTETE_MAX = 15
NOMS_CIN = frozenset({"cin"})
NOMS_BANQUE = frozenset({"banque"})
NOMS_RIB = frozenset({"rib", "compte n°", "compte no", "compte", "n° compte", "no compte", "numero de compte"})
ENTETES_ATTENDUES = "CIN, Banque, Compte N° (ou RIB)"


def _nom_banque(valeur: Any) -> str:
    """La forme de comparaison d'un nom de banque : sans accents, majuscules ni espaces en trop."""
    texte = unicodedata.normalize("NFKD", str(valeur or ""))
    return " ".join("".join(c for c in texte if not unicodedata.combining(c)).lower().split())


def _entete(lignes: list[tuple[Any, ...]]) -> tuple[int, int, int, int]:
    """La ligne d'en-tête et les positions des colonnes CIN, Banque et RIB."""
    for numero, ligne in enumerate(lignes[:LIGNES_ENTETE_MAX]):
        cles = [cle_entete(v) for v in ligne]
        cin = next((i for i, c in enumerate(cles) if c in NOMS_CIN), None)
        banque = next((i for i, c in enumerate(cles) if c in NOMS_BANQUE), None)
        rib = next((i for i, c in enumerate(cles) if c in NOMS_RIB), None)
        if cin is not None and banque is not None and rib is not None:
            return numero, cin, banque, rib
    raise ErreurImportEmployee(f"En-têtes introuvables : le fichier doit contenir les colonnes {ENTETES_ATTENDUES}.")


_COLONNES_MODELE: tuple[tuple[str, int, str | None, str], ...] = (
    ("CIN", 14, "@", "Obligatoire. Le CIN d'un employé existant ; un CIN inconnu est ignoré et signalé."),
    ("Nom & prénom", 32, None, "Facultatif, repère pour la saisie : il n'est pas lu."),
    (
        "Banque",
        26,
        "@",
        "Le nom complet ou le sigle d'une banque de l'écran Banques ; une banque inconnue : ligne ignorée.",
    ),
    ("Compte N°", 28, "@", "Le RIB : 24 chiffres, clé juste, jamais déjà porté par un autre employé."),
)


def modele_domiciliation() -> BytesIO:
    """Classeur à remplir pour l'import des domiciliations : une feuille de saisie et son mode d'emploi."""
    classeur = Workbook()
    saisie = cast(Worksheet, classeur.active)
    saisie.title = "Domiciliations"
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
    aide.append(["Tout le fichier", "Les lignes valides sont enregistrées ; les autres sont listées avec leur raison."])
    aide.append(
        [
            "Employé déjà domicilié",
            "Une domiciliation différente est signalée ; elle ne change que sur demande.",
        ]
    )
    aide.column_dimensions["A"].width = 24
    aide.column_dimensions["B"].width = 90
    sortie = BytesIO()
    classeur.save(sortie)
    sortie.seek(0)
    return sortie


async def importer_domiciliations(
    auditeur: Auditeur,
    s: AsyncSession,
    nom_fichier: str | None,
    contenu: bytes,
    *,
    ecrire: bool,
    mettre_a_jour: bool,
) -> DomiciliationImportReponse:
    lignes = lire_classeur(contenu)
    if not lignes:
        raise ErreurImportEmployee("Fichier vide.")
    colonnes = _entete(lignes)
    if not ecrire:
        async with s.begin():
            return await _planifier(s, lignes, colonnes, ecrire=False, mettre_a_jour=mettre_a_jour)
    action = auditeur.auditer(s, "EMPLOYE_IMPORT_DOMICILIATION", TypeOperation.UPDATE, "Employee")
    async with s.begin(), action as cible:
        cible.perimetre.update(decrire_fichier(nom_fichier, contenu))
        reponse = await _planifier(s, lignes, colonnes, ecrire=True, mettre_a_jour=mettre_a_jour)
        cible.perimetre["totalLignes"] = reponse.total_lignes
        cible.perimetre["lignesIgnorees"] = reponse.ignores
        cible.perimetre["miseAJourDemandee"] = mettre_a_jour
        cible.nombre_elements = reponse.mis_a_jour
        return reponse


async def _planifier(
    s: AsyncSession,
    lignes: list[tuple[Any, ...]],
    colonnes: tuple[int, int, int, int],
    *,
    ecrire: bool,
    mettre_a_jour: bool,
) -> DomiciliationImportReponse:
    entete, col_cin, col_banque, col_rib = colonnes
    employes = {x.cin: x for x in (await s.execute(select(Employee))).scalars()}
    banques = {b.id: b for b in (await s.execute(select(Banque))).scalars()}
    par_nom: dict[str, Banque] = {}
    for b in banques.values():
        par_nom[_nom_banque(b.nom)] = b
        par_nom[_nom_banque(b.sigle)] = b
    porteurs = {x.rib: x.cin for x in employes.values() if x.rib}
    ignorees: list[EmployeeLigneIgnoree] = []
    differentes: list[DomiciliationRibDifferent] = []
    a_ecrire: list[tuple[Employee, Banque, str]] = []
    vus_cin: set[str] = set()
    vus_rib: dict[str, str] = {}
    total = a_renseigner = inchanges = 0
    for numero, ligne in enumerate(lignes[entete + 1 :], entete + 2):
        if all(texte_affiche(v) is None for v in ligne):
            continue
        total += 1
        cin = cin_canonique(cellule(ligne, col_cin)) or None
        nom_banque = texte_affiche(cellule(ligne, col_banque))
        rib = rib_canonique(cellule(ligne, col_rib)) or None
        banque = par_nom.get(_nom_banque(nom_banque)) if nom_banque else None
        fiche = employes.get(cin) if cin else None
        raison: str | None = None
        if cin is None:
            raison = "CIN manquant"
        elif not cin_valide(cin):
            raison = CIN_REGLE
        elif fiche is None:
            raison = "Aucun employé avec ce CIN"
        elif cin in vus_cin:
            raison = "CIN en doublon dans le fichier"
        elif nom_banque is None:
            raison = "Banque manquante"
        elif banque is None:
            raison = f"Banque inconnue : {nom_banque} (à créer dans l'écran Banques)"
        elif rib is None:
            raison = "RIB manquant"
        elif not rib_valide(rib):
            raison = RIB_REGLE
        elif rib in vus_rib:
            raison = f"RIB en doublon dans le fichier (CIN {vus_rib[rib]})"
        elif porteurs.get(rib, cin) != cin:
            raison = f"RIB déjà porté par l'employé de CIN {porteurs[rib]}"
        if raison is not None or cin is None or fiche is None or banque is None or rib is None:
            nom = texte_affiche(fiche.nom_prenom) if fiche is not None else None
            ignorees.append(EmployeeLigneIgnoree(numero_ligne=numero, cin=cin, nom_prenom=nom, raison=raison or ""))
            continue
        vus_cin.add(cin)
        vus_rib[rib] = cin
        if fiche.banque_id is None:
            a_renseigner += 1
            a_ecrire.append((fiche, banque, rib))
        elif (fiche.banque_id, fiche.rib) == (banque.id, rib):
            inchanges += 1
        else:
            actuelle = banques[fiche.banque_id]
            differentes.append(
                DomiciliationRibDifferent(
                    numero_ligne=numero,
                    cin=cin,
                    nom_prenom=fiche.nom_prenom,
                    banque_actuelle=actuelle.nom,
                    rib_actuel_masque=rib_masque(fiche.rib or ""),
                    banque_fichier=banque.nom,
                    rib_fichier_masque=rib_masque(rib),
                )
            )
            if mettre_a_jour:
                a_ecrire.append((fiche, banque, rib))
    if ecrire:
        # Écriture en deux temps : libérer les RIB remplacés avant d'en poser de nouveaux (unicité à chaque flush).
        for fiche, _, _ in a_ecrire:
            if fiche.rib is not None:
                fiche.banque_id = fiche.rib = None
        await s.flush()
        for fiche, banque, rib in a_ecrire:
            fiche.banque_id, fiche.rib = banque.id, rib
        await s.flush()
    return DomiciliationImportReponse(
        ecrit=ecrire,
        total_lignes=total,
        a_renseigner=a_renseigner,
        inchanges=inchanges,
        differents=len(differentes),
        mis_a_jour=len(a_ecrire),
        ignores=len(ignorees),
        lignes_differentes=differentes,
        lignes_ignorees=ignorees,
    )
