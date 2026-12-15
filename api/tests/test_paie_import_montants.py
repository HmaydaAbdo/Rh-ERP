from io import BytesIO
from typing import Any

from conftest import ADMIN, Plateforme
from openpyxl import Workbook


def test_analyse_nomme_la_cellule_de_montant_et_avertit_sur_salaire_zero(
    plateforme: Plateforme, connecter: Any
) -> None:
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    for _ in range(3):
        feuille.append([])
    feuille.append(["Amal", None, "AB123", 26, 0, 0, 123.456, 0, 0, 123.456, None, None, None])
    feuille.append(["Omar", None, "AB124", 26, 0, 0, 0, 0, 0, 0, None, None, None])
    feuille.append(["Nadia", "Fonction absente", "AB125", 1001, 0, 0, 4500, 0, 0, 4500, None, "X404", "E404"])
    contenu = BytesIO()
    classeur.save(contenu)
    jeton = connecter(*ADMIN)["accessToken"]

    reponse = plateforme.client.post(
        "/paie/import/analyse",
        headers={"Authorization": f"Bearer {jeton}"},
        data={"periode": "2026-11"},
        files={
            "file": (
                "paie.xlsx",
                contenu.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert reponse.status_code == 200, reponse.text
    analyse = reponse.json()
    assert analyse["periode"] == "2026-11"
    assert not any(
        erreur["numeroLigne"] == 4 and erreur["champ"] in ("salaireMensuel", "salaireTotal")
        for erreur in analyse["erreurs"]
    ), "123,456 est arrondi automatiquement à 123 : plus d'erreur de précision"
    assert any(
        avertissement["numeroLigne"] == 5
        and avertissement["champ"] == "salaireMensuel"
        and avertissement["codeAvertissement"] == "SALAIRE_ZERO"
        for avertissement in analyse["avertissements"]
    )
    assert any(
        erreur["numeroLigne"] == 6 and erreur["champ"] == "nombreJoursTravailles" and erreur["valeur"] == "1001"
        for erreur in analyse["erreurs"]
    )
    assert {
        erreur["champ"]
        for erreur in analyse["erreurs"]
        if erreur["numeroLigne"] == 6 and "introuvable" in erreur["raison"]
    } == {"chantier", "equipe"}, "l'administrateur a FUNCTION_WRITE : la fonction inconnue est créée, non bloquante"
    assert [f["abreviation"] for f in analyse["fonctionsACreer"]] == ["Fonction absente"]


def test_un_salaire_vide_ou_nul_n_est_pas_un_salaire() -> None:
    """Audit du 2026-12-15 : l'import ne remplace jamais le salaire de la fiche par 0 et ne crée pas de fiche à 0."""
    from decimal import Decimal

    from staport.domains.paie.import_service import salaire_ligne

    ligne: list[Any] = ["Amal", None, "AB123", 26, 0, 0]
    assert salaire_ligne([*ligne, 0]) is None
    assert salaire_ligne([*ligne, None]) is None
    assert salaire_ligne([*ligne, "illisible"]) is None
    assert salaire_ligne([*ligne, 4500.4]) == Decimal(4500)
