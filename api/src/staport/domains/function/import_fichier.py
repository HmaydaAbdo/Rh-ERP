"""Import et export Excel des fonctions : colonnes « Abréviation » et « Libellé », une ligne d'en-tête, import atomique.

L'export et le modèle ont le même format que l'import : on exporte, on complète les libellés, on réimporte.
Une abréviation déjà connue (sans tenir compte de la casse ni des espaces) reçoit le libellé du fichier ; une
abréviation nouvelle crée la fonction ; un libellé vide ne change rien. Une seule ligne invalide rejette tout le
fichier.
"""

from collections.abc import Iterable
from io import BytesIO
from typing import cast

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.common.audit_contexte import Auditeur, TypeOperation
from staport.domains.common.cles import cle, texte_canonique
from staport.domains.common.fichier import decrire_fichier, texte_cellule

from . import repository
from .exceptions import ErreurImportFonction
from .models import Fonction
from .schemas import ABREVIATION_MAX, LIBELLE_MAX, FonctionImportReponse, FonctionLigneIgnoree

ENTETES = ("Abréviation", "Libellé")


def _classeur(lignes: Iterable[tuple[str, str | None]]) -> BytesIO:
    classeur = Workbook()
    feuille = cast(Worksheet, classeur.active)
    feuille.title = "Fonctions"
    feuille.append(list(ENTETES))
    for ligne in lignes:
        feuille.append(list(ligne))
    feuille.column_dimensions["A"].width = 30
    feuille.column_dimensions["B"].width = 60
    feuille.freeze_panes = "A2"
    sortie = BytesIO()
    classeur.save(sortie)
    sortie.seek(0)
    return sortie


def generer_modele() -> BytesIO:
    """Classeur vierge : aucune ligne d'exemple, qu'on risquerait d'importer par oubli."""
    return _classeur(())


def generer_export(fonctions: Iterable[Fonction]) -> BytesIO:
    return _classeur((f.abreviation, f.libelle) for f in fonctions)


def _lignes_du_fichier(contenu: bytes) -> list[tuple[int, str, str]]:
    try:
        classeur = load_workbook(BytesIO(contenu), read_only=True, data_only=True)
        try:
            lignes = [
                (
                    numero,
                    texte_canonique(texte_cellule(cellules[0] if len(cellules) > 0 else None)),
                    texte_canonique(texte_cellule(cellules[1] if len(cellules) > 1 else None)),
                )
                for numero, cellules in enumerate(classeur.worksheets[0].iter_rows(values_only=True), start=1)
                if numero > 1
            ]
        finally:
            classeur.close()
    except Exception as erreur:
        raise ErreurImportFonction(
            "Fichier Excel illisible : le fichier n'est pas un classeur Excel (.xlsx) valide."
        ) from erreur
    return [(numero, abreviation, libelle) for numero, abreviation, libelle in lignes if abreviation or libelle]


def _raison(abreviation: str, libelle: str, deja_vues: set[str]) -> str | None:
    if not abreviation:
        return "Abréviation manquante"
    if len(abreviation) > ABREVIATION_MAX:
        return f"Abréviation trop longue (max {ABREVIATION_MAX} caractères)"
    if len(libelle) > LIBELLE_MAX:
        return f"Libellé trop long (max {LIBELLE_MAX} caractères)"
    if cle(abreviation) in deja_vues:
        return "Abréviation en double dans le fichier"
    return None


async def importer(
    auditeur: Auditeur, session: AsyncSession, nom_fichier: str | None, contenu: bytes
) -> FonctionImportReponse:
    action = auditeur.auditer(session, "FONCTION_IMPORT", TypeOperation.CREATE, "Function")
    async with session.begin(), action as cible:
        cible.perimetre.update(decrire_fichier(nom_fichier, contenu))
        lignes = _lignes_du_fichier(contenu)
        existantes = await repository.par_cle_abreviation(session)
        ignorees: list[FonctionLigneIgnoree] = []
        a_creer: list[Fonction] = []
        a_completer: list[tuple[Fonction, str]] = []
        deja_vues: set[str] = set()
        for numero, abreviation, libelle in lignes:
            raison = _raison(abreviation, libelle, deja_vues)
            if raison is not None:
                ignorees.append(FonctionLigneIgnoree(numero_ligne=numero, abreviation=abreviation, raison=raison))
                continue
            deja_vues.add(cle(abreviation))
            existante = existantes.get(cle(abreviation))
            if existante is None:
                a_creer.append(Fonction(abreviation=abreviation, libelle=libelle or None))
            elif libelle and libelle != existante.libelle:
                a_completer.append((existante, libelle))
        cible.perimetre["totalLignes"] = len(lignes)
        if ignorees:
            cible.nombre_elements = 0
            cible.motif_rejet = f"{len(ignorees)} ligne(s) rejetée(s) sur {len(lignes)}"
            return FonctionImportReponse(
                total_lignes=len(lignes), crees=0, modifies=0, ignores=len(ignorees), lignes_ignorees=ignorees
            )
        session.add_all(a_creer)
        for fonction, libelle in a_completer:
            fonction.libelle = libelle
        cible.nombre_elements = len(a_creer) + len(a_completer)
        return FonctionImportReponse(
            total_lignes=len(lignes), crees=len(a_creer), modifies=len(a_completer), ignores=0, lignes_ignorees=[]
        )
