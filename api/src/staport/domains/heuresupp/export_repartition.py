"""Export Excel et PDF du tableau « Répartition par … » de la vue Analytique des heures supplémentaires.

Mêmes filtres et mêmes groupes que l'écran (`POST /heures-supp/analytique`) : les chiffres exportés sont ceux affichés.
Le classeur suit la forme des autres exports Excel (en-tête gras figé, filtre automatique, valeurs numériques) ; le PDF
reprend le bandeau et le pied des rapports A4 paysage. Tout texte issu des données passe par `html.escape`.
"""

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from html import escape
from io import BytesIO
from pathlib import Path
from typing import cast

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.common.montant import arrondir_montant, formater_nombre
from staport.domains.common.pdf import css_paysage, entete_paysage, pied_edition, rendre_pdf
from staport.domains.paie import report as _rapport_paie
from staport.domains.paie.periode import afficher_periode, mois_en_toutes_lettres

from .schemas import DimensionRepartition, Groupe, HeuresSuppAnalytique, HeuresSuppRepartitionExportRequete
from .service import ServiceHeuresSupp

RESSOURCES = Path(__file__).with_name("report")
RESSOURCES_PAIE = Path(_rapport_paie.__file__).with_name("report")
LIBELLES = {"CHANTIER": "Chantier", "EQUIPE": "Équipe", "FONCTION": "Fonction"}
# Colonnes chiffrées, dans l'ordre de l'écran.
COLONNES = ("Effectif", "Heures", "Montant (DH)", "STC (DH)", "Forfait (DH)", "Net (DH)")
MEDIA_EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def titre(dimension: DimensionRepartition) -> str:
    return f"Répartition par {LIBELLES[dimension].lower()}"


def avec_code(dimension: DimensionRepartition) -> bool:
    """Le code distingue deux chantiers ou deux équipes de même nom ; une fonction n'a que son libellé."""
    return dimension != "FONCTION"


def groupes(analyse: HeuresSuppAnalytique, dimension: DimensionRepartition) -> list[Groupe]:
    if dimension == "CHANTIER":
        return analyse.par_chantier
    if dimension == "EQUIPE":
        return analyse.par_equipe
    return analyse.par_fonction


def _entier(valeur: Decimal) -> int:
    """Valeur entière, arrondie comme à l'écran (HALF_DOWN)."""
    return int(arrondir_montant(valeur))


def _chiffres(groupe: Groupe) -> list[int]:
    return [
        groupe.effectif,
        _entier(groupe.heures),
        _entier(groupe.montant_dh),
        _entier(groupe.stc_dh),
        _entier(groupe.forfait_dh),
        _entier(groupe.net_a_payer_dh),
    ]


def _totaux(analyse: HeuresSuppAnalytique) -> list[int]:
    """L'effectif total compte chaque employé une fois, même présent dans plusieurs groupes (comme l'indicateur)."""
    i = analyse.indicateurs
    return [
        i.employes,
        _entier(i.heures),
        _entier(i.montant_dh),
        _entier(i.stc_dh),
        _entier(i.forfait_dh),
        _entier(i.net_a_payer_dh),
    ]


def _suffixe(requete: HeuresSuppRepartitionExportRequete) -> str:
    return afficher_periode(requete.periode) if requete.periode is not None else "tous-les-mois"


def nom_fichier(requete: HeuresSuppRepartitionExportRequete, extension: str) -> str:
    nom = {"CHANTIER": "chantier", "EQUIPE": "equipe", "FONCTION": "fonction"}[requete.dimension]
    return f"Repartition_par_{nom}_{_suffixe(requete)}.{extension}"


def _pluriel(n: int, singulier: str, pluriel: str) -> str:
    return f"{n} {pluriel if n > 1 else singulier}"


def filtres(requete: HeuresSuppRepartitionExportRequete) -> list[tuple[str, str]]:
    """Uniquement les filtres réellement appliqués, un par ligne."""
    resultat: list[tuple[str, str]] = []
    if requete.periode is not None:
        resultat.append(("Mois", afficher_periode(requete.periode)))
    if requete.chantier_ids:
        resultat.append(("Chantiers", _pluriel(len(requete.chantier_ids), "chantier", "chantiers")))
    if requete.sur_carte is not None:
        resultat.append(("Carte", "Chantiers sur la carte" if requete.sur_carte else "Chantiers hors carte"))
    if requete.equipe_ids:
        resultat.append(("Équipes", _pluriel(len(requete.equipe_ids), "équipe", "équipes")))
    if requete.fonction_ids:
        resultat.append(("Fonctions", _pluriel(len(requete.fonction_ids), "fonction", "fonctions")))
    if requete.nom_prenom and requete.nom_prenom.strip():
        resultat.append(("Nom", requete.nom_prenom.strip()))
    if requete.cin and requete.cin.strip():
        resultat.append(("CIN", requete.cin.strip()))
    return resultat


def classeur(requete: HeuresSuppRepartitionExportRequete, analyse: HeuresSuppAnalytique) -> BytesIO:
    fichier = Workbook()
    feuille = cast(Worksheet, fichier.active)
    feuille.title = titre(requete.dimension)
    code = avec_code(requete.dimension)
    entetes = [*(["Code"] if code else []), LIBELLES[requete.dimension], *COLONNES]
    feuille.append(entetes)
    for groupe in groupes(analyse, requete.dimension):
        textes: list[object] = [groupe.code, groupe.libelle] if code else [groupe.libelle]
        feuille.append([*textes, *_chiffres(groupe)])
        for colonne in range(1, len(textes) + 1):
            if feuille.cell(feuille.max_row, colonne).value is not None:
                feuille.cell(feuille.max_row, colonne).data_type = "s"  # un texte commençant par « = » reste un texte
    feuille.append([*([""] if code else []), "Total", *_totaux(analyse)])
    total = feuille.max_row
    largeurs = [*([14] if code else []), 34, *(14 for _ in COLONNES)]
    for index, largeur in enumerate(largeurs, start=1):
        lettre = get_column_letter(index)
        feuille.column_dimensions[lettre].width = largeur
        feuille[f"{lettre}1"].font = Font(bold=True)
        feuille[f"{lettre}{total}"].font = Font(bold=True)
        if index > len(largeurs) - len(COLONNES):
            for rangee in range(2, total + 1):
                feuille[f"{lettre}{rangee}"].number_format = "#,##0"
    feuille.freeze_panes = "A2"
    feuille.auto_filter.ref = f"A1:{get_column_letter(len(largeurs))}{max(total - 1, 1)}"
    sortie = BytesIO()
    fichier.save(sortie)
    sortie.seek(0)
    return sortie


def _td(texte: str, classe: str = "") -> str:
    return f'<td class="{classe}">{escape(texte)}</td>' if classe else f"<td>{escape(texte)}</td>"


def _ligne(textes: Sequence[str], chiffres: Sequence[int], classe: str = "") -> str:
    debut = f'<tr class="{classe}">' if classe else "<tr>"
    return (
        debut
        + "".join(_td(texte) for texte in textes)
        + "".join(_td(formater_nombre(Decimal(valeur)), "num") for valeur in chiffres)
        + "</tr>"
    )


def construire_html(
    requete: HeuresSuppRepartitionExportRequete, analyse: HeuresSuppAnalytique, maintenant: datetime
) -> str:
    css = css_paysage() + (RESSOURCES / "rapport.css").read_text(encoding="utf-8")
    dimension = requete.dimension
    code = avec_code(dimension)
    lignes = groupes(analyse, dimension)
    nom = titre(dimension)
    entete = nom + (f" — {mois_en_toutes_lettres(requete.periode)}" if requete.periode is not None else "")
    groupe = LIBELLES[dimension].lower()
    contexte = (
        f"Heures supplémentaires · {_pluriel(len(lignes), groupe, groupe + 's')} · ordre : net décroissant"
        if lignes
        else "Aucune donnée sur ce périmètre."
    )
    colonnes_texte = [*(["Code"] if code else []), LIBELLES[dimension]]
    corps = [
        entete_paysage(entete, contexte, filtres(requete)),
        pied_edition(maintenant),
        f'<table class="repartition{" avec-code" if code else ""}"><thead><tr>',
        "".join(f"<th>{escape(nom_colonne)}</th>" for nom_colonne in colonnes_texte),
        "".join(f'<th class="num">{escape(nom_colonne)}</th>' for nom_colonne in COLONNES),
        "</tr></thead><tbody>",
    ]
    for groupe in lignes:
        textes = [groupe.code or "—", groupe.libelle or "—"] if code else [groupe.libelle or "—"]
        corps.append(_ligne(textes, _chiffres(groupe)))
    corps.append(_ligne([*([""] if code else []), "Total"], _totaux(analyse), "total"))
    corps.append("</tbody></table>")
    return (
        f'<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>{escape(nom)}</title>'
        f"<style>{css}</style></head><body>{''.join(corps)}</body></html>"
    )


class ServiceExportRepartitionHeuresSupp:
    """Les deux exports relisent l'analyse de l'écran : aucun calcul propre, donc aucun écart possible."""

    def __init__(self, heures_supp: ServiceHeuresSupp) -> None:
        self._heures_supp = heures_supp

    async def excel(self, s: AsyncSession, requete: HeuresSuppRepartitionExportRequete) -> BytesIO:
        return classeur(requete, await self._heures_supp.analyser(s, requete.criteres()))

    async def pdf(self, s: AsyncSession, requete: HeuresSuppRepartitionExportRequete) -> bytes:
        analyse = await self._heures_supp.analyser(s, requete.criteres())
        return await rendre_pdf(construire_html(requete, analyse, datetime.now()), RESSOURCES_PAIE)
