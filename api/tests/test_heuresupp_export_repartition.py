"""Export Excel et PDF du tableau « Répartition par … » de la vue Analytique des heures supplémentaires."""

# ruff: noqa: F811  (les fixtures `jeu` et `entetes` importées de test_heuresupp sont reprises par nom)

from datetime import datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import cast

import pytest
from conftest import Plateforme
from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet
from test_heuresupp import Jeu, _creer, entetes, jeu  # noqa: F401  # pyright: ignore[reportUnusedImport, reportPrivateUsage]

from staport.domains.heuresupp import export_repartition
from staport.domains.heuresupp.schemas import HeuresSuppAnalytique, HeuresSuppRepartitionExportRequete

MOIS = "2098-07"


def _groupe(identifiant: int, code: str | None, libelle: str | None, net: int, effectif: int = 1) -> dict[str, object]:
    return {
        "id": identifiant,
        "code": code,
        "libelle": libelle,
        "nombreLignes": effectif,
        "lignesHeures": effectif,
        "effectif": effectif,
        "heures": "7.5",
        "montantDh": net,
        "stcDh": 0,
        "forfaitDh": 0,
        "netAPayerDh": net,
    }


def _analyse() -> HeuresSuppAnalytique:
    return HeuresSuppAnalytique.model_validate(
        {
            "periode": "2026-10",
            "indicateurs": {
                "employes": 2,
                "lignesHeures": 3,
                "heures": "15",
                "montantDh": 1500,
                "stcDh": 0,
                "forfaitDh": 0,
                "netAPayerDh": 1500,
            },
            "parPeriode": [],
            "parChantier": [_groupe(1, "C1", "<b>Nador</b>", 1250, 2), _groupe(2, "=SOMME(A1)", "Rabat", 250)],
            "parFonction": [_groupe(3, "Maçon", "Maçon", 1500, 2)],
            "parEquipe": [_groupe(0, None, "Sans équipe", 1500, 2)],
            "definitions": {
                "heures": "h",
                "montantDh": "m",
                "stcDh": "s",
                "forfaitDh": "f",
                "netAPayerDh": "n",
            },
        }
    )


def _feuille(contenu: BytesIO) -> Worksheet:
    return cast(Worksheet, load_workbook(contenu).active)


def test_la_requete_vaut_par_chantier_et_garde_les_filtres_de_l_ecran() -> None:
    requete = HeuresSuppRepartitionExportRequete.model_validate({"periode": "2026-10", "equipeIds": [4]})

    assert requete.dimension == "CHANTIER"
    assert requete.criteres().model_dump(exclude_none=True) == {"periode": 202610, "equipe_ids": [4]}
    assert export_repartition.titre("CHANTIER") == "Répartition par chantier"
    assert export_repartition.nom_fichier(requete, "xlsx") == "Repartition_par_chantier_2026-10.xlsx"
    par_fonction = HeuresSuppRepartitionExportRequete.model_validate({"dimension": "FONCTION"})
    assert export_repartition.nom_fichier(par_fonction, "pdf") == "Repartition_par_fonction_tous-les-mois.pdf"


def test_le_classeur_reprend_les_lignes_de_l_ecran_et_leur_total() -> None:
    requete = HeuresSuppRepartitionExportRequete.model_validate({"periode": "2026-10"})

    feuille = _feuille(export_repartition.classeur(requete, _analyse()))
    lignes = [list(rangee) for rangee in feuille.iter_rows(values_only=True)]

    assert feuille.title == "Répartition par chantier"
    assert lignes[0] == [
        "Code",
        "Chantier",
        "Effectif",
        "Heures",
        "Montant (DH)",
        "STC (DH)",
        "Forfait (DH)",
        "Net (DH)",
    ]
    assert lignes[1] == ["C1", "<b>Nador</b>", 2, 7, 1250, 0, 0, 1250]  # heures arrondies HALF_DOWN, comme à l'écran
    assert lignes[2][0] == "=SOMME(A1)"  # un texte reste un texte, jamais une formule
    assert feuille["A3"].data_type == "s"
    assert lignes[3] == [None, "Total", 2, 15, 1500, 0, 0, 1500]  # effectif total : employés distincts
    assert feuille["A1"].font.bold and feuille["B4"].font.bold
    assert feuille.freeze_panes == "A2"
    assert feuille["H2"].number_format == "#,##0"


def test_la_fonction_n_a_pas_de_colonne_code() -> None:
    requete = HeuresSuppRepartitionExportRequete.model_validate({"periode": "2026-10", "dimension": "FONCTION"})

    lignes = list(_feuille(export_repartition.classeur(requete, _analyse())).iter_rows(values_only=True))

    assert lignes[0][:2] == ("Fonction", "Effectif")
    assert lignes[1][:2] == ("Maçon", 2)


def test_le_pdf_echappe_les_donnees_et_rappelle_les_filtres() -> None:
    requete = HeuresSuppRepartitionExportRequete.model_validate(
        {"periode": "2026-10", "chantierIds": [1, 2], "surCarte": True, "nomPrenom": " Amal "}
    )

    html = export_repartition.construire_html(requete, _analyse(), datetime(2026, 12, 10, 13, 5))

    assert "<b>Nador</b>" not in html
    assert "&lt;b&gt;Nador&lt;/b&gt;" in html
    assert "Répartition par chantier — octobre 2026" in html
    assert "Heures supplémentaires · 2 chantiers · ordre : net décroissant" in html
    assert '<span class="lib">Mois</span><span>2026-10</span>' in html
    assert '<span class="lib">Chantiers</span><span>2 chantiers</span>' in html
    assert '<span class="lib">Carte</span><span>Chantiers sur la carte</span>' in html
    assert '<span class="lib">Nom</span><span>Amal</span>' in html
    assert "<th>Code</th><th>Chantier</th>" in html
    assert '<td class="num">1 250</td>' in html
    assert '<tr class="total"><td></td><td>Total</td><td class="num">2</td><td class="num">15</td>' in html
    assert "Édité le 10/12/2026 à 13:05" in html


def test_le_pdf_d_un_perimetre_vide() -> None:
    vide = _analyse().model_copy(update={"par_chantier": []})
    requete = HeuresSuppRepartitionExportRequete()

    html = export_repartition.construire_html(requete, vide, datetime(2026, 12, 10, 9, 0))

    assert "Aucune donnée sur ce périmètre." in html
    assert "Répartition par chantier</span>" in html


def test_les_routes_exportent_la_repartition_de_l_analytique(
    plateforme: Plateforme, entetes: dict[str, str], jeu: Jeu, monkeypatch: pytest.MonkeyPatch
) -> None:
    pages: list[str] = []

    async def faux_rendu(html: str, base: Path) -> bytes:
        pages.append(html)
        assert (base / "logo-staport.png").exists()
        return b"%PDF-1.7 essai"

    monkeypatch.setattr(export_repartition, "rendre_pdf", faux_rendu)
    _creer(plateforme, entetes, jeu, 0, heuresSupplementaires="1")
    _creer(plateforme, entetes, jeu, 1, heuresSupplementaires="5")
    corps = {"periode": MOIS, "chantierIds": [jeu.chantier]}

    analyse = plateforme.client.post("/heures-supp/analytique", headers=entetes, json=corps)
    excel = plateforme.client.post("/heures-supp/analytique/export/xlsx", headers=entetes, json=corps)
    pdf = plateforme.client.post("/heures-supp/analytique/export/pdf", headers=entetes, json=corps)
    sans_jeton = plateforme.client.post("/heures-supp/analytique/export/xlsx", json=corps)

    assert excel.status_code == 200, excel.text
    assert excel.headers["content-type"] == export_repartition.MEDIA_EXCEL
    assert excel.headers["content-disposition"] == f"attachment; filename=Repartition_par_chantier_{MOIS}.xlsx"
    lignes = list(_feuille(BytesIO(excel.content)).iter_rows(values_only=True))
    groupe = analyse.json()["parChantier"][0]
    assert lignes[1][:3] == (groupe["code"], groupe["libelle"], groupe["effectif"])
    assert lignes[1][-1] == groupe["netAPayerDh"]
    assert lignes[-1][1] == "Total"
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-disposition"] == f"attachment; filename=Repartition_par_chantier_{MOIS}.pdf"
    assert pdf.content == b"%PDF-1.7 essai"
    assert groupe["code"] in pages[0]
    assert sans_jeton.status_code == 401
    assert Decimal(groupe["netAPayerDh"]) > 0
