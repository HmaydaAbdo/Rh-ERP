"""Le fichier d'import des fiches : son modèle Excel et le contrôle de ses en-têtes (KAN-331).

Le modèle porte trois feuilles : « Employés » (à remplir, la seule lue à l'import), « Mode d'emploi » (les règles de
chaque colonne) et « Listes » (fonctions et chantiers ouverts, proposés en liste déroulante). La colonne Salaire
n'existe que pour qui peut modifier la rémunération : pour les autres, le modèle et le fichier attendu s'arrêtent à la
date de naissance, et les fiches naissent « Salaire à compléter » (KAN-338). Le type de salaire n'est pas demandé : il
se déduit toujours du montant (KAN-352).
"""

import unicodedata
from collections.abc import Sequence
from io import BytesIO
from typing import Any, cast

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from staport.domains.common.cles import texte_canonique

from .exceptions import ErreurImportEmployee

FEUILLE_SAISIE = "Employés"
# Colonne, largeur à l'écran, format Excel, règle affichée dans « Mode d'emploi ».
_COLONNES: tuple[tuple[str, int, str | None, str], ...] = (
    ("Date d'embauche", 18, "dd/mm/yyyy", "Obligatoire. Une date Excel, pas future."),
    ("Nom & prénom", 32, None, "Obligatoire, 150 caractères au plus."),
    (
        "CIN",
        14,
        "@",
        "Obligatoire. Lettres et chiffres. Personne connue : mise à jour, ou réembauchée si sortie.",
    ),
    ("Fonction", 28, None, "Obligatoire. Choisie dans la liste ; absente, elle n'est créée que si vous le confirmez."),
    (
        "Chantier",
        16,
        None,
        "Obligatoire. Code d'un chantier ; clôturé, il est réactivé ; absent, il n'est créé que si vous le confirmez.",
    ),
    ("Date de naissance", 18, "dd/mm/yyyy", "Obligatoire. 15 ans au moins à l'embauche ; confirmation avant 18 ans."),
    (
        "Salaire",
        14,
        "#,##0",
        "Facultatif ; saisi, supérieur à 0, arrondi au dirham. Vide : « Salaire à compléter ». "
        "Jusqu'à 500 DH, c'est un tarif journalier ; au-delà, un salaire mensuel.",
    ),
)
ENTETES_IMPORT = tuple(nom for nom, *_ in _COLONNES)
_COLONNES_REMUNERATION = 1  # Salaire, en dernier
COLONNE_RETIREE = "Type de salaire"  # des modèles d'avant KAN-352 : acceptée en dernier, jamais lue


def colonnes_import(avec_remuneration: bool) -> tuple[tuple[str, int, str | None, str], ...]:
    return _COLONNES if avec_remuneration else _COLONNES[:-_COLONNES_REMUNERATION]


def entetes_import(avec_remuneration: bool) -> tuple[str, ...]:
    return tuple(nom for nom, *_ in colonnes_import(avec_remuneration))


_LIGNES_CONTROLEES = 2000


def _cle_entete(valeur: Any) -> str:
    """Comparaison d'un en-tête sans tenir compte de la casse, des accents, des espaces ni du type d'apostrophe."""
    texte = unicodedata.normalize("NFKD", texte_canonique(valeur).replace("2019", "'"))
    return "".join(c for c in texte if not unicodedata.combining(c)).casefold()


def sans_colonne_retiree(entete: Sequence[Any]) -> Sequence[Any]:
    """L'en-tête sans le « Type de salaire » des anciens modèles : un fichier déjà préparé reste importable."""
    rempli = [v for v in entete if texte_canonique(v)]
    if rempli and _cle_entete(rempli[-1]) == _cle_entete(COLONNE_RETIREE):
        return entete[: max(i for i, v in enumerate(entete) if texte_canonique(v))]
    return entete


def verifier_entetes(entete: Sequence[Any], attendus: Sequence[str] = ENTETES_IMPORT) -> None:
    """Les en-têtes du modèle, dans l'ordre, sans colonne en trop : sinon le fichier est refusé."""
    lus = [texte_canonique(v) for v in entete]
    while lus and not lus[-1]:
        lus.pop()
    ecarts: list[str] = []
    for position in range(max(len(lus), len(attendus))):
        colonne = get_column_letter(position + 1)
        lu = lus[position] if position < len(lus) else ""
        attendu = attendus[position] if position < len(attendus) else ""
        if _cle_entete(lu) == _cle_entete(attendu):
            continue
        if not attendu:
            ecarts.append(f"colonne {colonne} « {lu} » en trop")
        elif not lu:
            ecarts.append(f"colonne {colonne} « {attendu} » manquante")
        else:
            ecarts.append(f"colonne {colonne} : « {lu} » au lieu de « {attendu} »")
    if ecarts:
        raise ErreurImportEmployee(
            "En-têtes non conformes au modèle : " + " ; ".join(ecarts) + ". Téléchargez le modèle Excel et reprenez-le."
        )


def _entete(feuille: Worksheet, titres: Sequence[str]) -> None:
    feuille.append(list(titres))
    for cellule in feuille[1]:
        cellule.font = Font(bold=True)
        cellule.fill = PatternFill("solid", fgColor="D9E1F2")
    feuille.freeze_panes = "A2"


def _controle(feuille: Worksheet, colonne: str, message: str, **regle: Any) -> None:
    controle = DataValidation(allow_blank=True, showErrorMessage=True, errorTitle="Saisie", error=message, **regle)
    controle.add(f"{colonne}2:{colonne}{_LIGNES_CONTROLEES}")  # pyright: ignore[reportUnknownMemberType]
    feuille.add_data_validation(controle)


def generer_modele(fonctions: Sequence[str], chantiers: Sequence[str], *, avec_remuneration: bool = True) -> BytesIO:
    """Classeur à remplir ; `fonctions` et `chantiers` (ouverts) alimentent les listes déroulantes."""
    colonnes = colonnes_import(avec_remuneration)
    classeur = Workbook()
    saisie = cast(Worksheet, classeur.active)
    saisie.title = FEUILLE_SAISIE
    _entete(saisie, entetes_import(avec_remuneration))
    for numero, (_, largeur, format_excel, _regle) in enumerate(colonnes, 1):
        dimension = saisie.column_dimensions[get_column_letter(numero)]
        dimension.width = largeur
        if format_excel:
            dimension.number_format = format_excel

    aide = cast(Worksheet, classeur.create_sheet("Mode d'emploi"))
    _entete(aide, ("Colonne", "Règle"))
    for nom, *_, regle in colonnes:
        aide.append([nom, regle])
    if not avec_remuneration:
        aide.append(["Salaire", "Pas de colonne : le gestionnaire de paie complète le salaire de chaque fiche créée."])
    aide.append(
        [
            "Employé en poste",
            "Sa fonction et son salaire ne changent pas : la paie les tient. Un salaire vide se complète.",
        ]
    )
    aide.append(["Tout le fichier", "Les lignes valides sont enregistrées ; les autres sont listées avec leur raison."])
    aide.column_dimensions["A"].width = 20
    aide.column_dimensions["B"].width = 90
    for ligne in aide.iter_rows(min_row=2):
        for cellule in ligne:
            cellule.alignment = Alignment(wrap_text=True, vertical="top")

    listes = cast(Worksheet, classeur.create_sheet("Listes"))
    _entete(listes, ("Fonction", "Chantier"))
    for colonne, valeurs in enumerate((fonctions, chantiers), 1):
        for ligne, valeur in enumerate(valeurs, 2):
            cellule = listes.cell(ligne, colonne, valeur)
            cellule.data_type = "s"  # un libellé commençant par « = » reste un texte, jamais une formule
        listes.column_dimensions[get_column_letter(colonne)].width = 32

    _controle(saisie, "A", "Date attendue, pas future.", type="date", operator="lessThanOrEqual", formula1="TODAY()")
    _controle(saisie, "F", "Date attendue, passée.", type="date", operator="lessThan", formula1="TODAY()")
    if avec_remuneration:
        _controle(saisie, "G", "Nombre supérieur à 0 attendu.", type="decimal", operator="greaterThan", formula1="0")
    if fonctions:
        _controle(
            saisie, "D", "Cette fonction n'est pas dans la liste : l'import demandera de confirmer sa création.",
            type="list", formula1=f"=Listes!$A$2:$A${len(fonctions) + 1}", errorStyle="warning",
        )  # fmt: skip
    if chantiers:
        # Avertissement seulement : clôturé, le chantier est réactivé à l'import ; inconnu, sa création se confirme.
        _controle(
            saisie, "E", "Ce code n'est pas dans la liste des chantiers ouverts.",
            type="list", formula1=f"=Listes!$B$2:$B${len(chantiers) + 1}", errorStyle="warning",
        )  # fmt: skip

    sortie = BytesIO()
    classeur.save(sortie)
    sortie.seek(0)
    return sortie
