"""Filtre commun « chantier sur la carte » : employés, paie, heures supplémentaires et sorties du mois."""

# ruff: noqa: F811  (les fixtures `jeu` et `entetes` importées de test_heuresupp sont reprises par nom)

from typing import Any

from conftest import Plateforme
from sqlalchemy import text
from test_heuresupp import MOIS, PERIODE, Jeu, entetes, jeu  # noqa: F401  # pyright: ignore[reportUnusedImport]

from staport.domains.chantier.carte_filtre import chantier_sur_carte_correspond


def _sur_la_carte(plateforme: Plateforme, jeu: Jeu) -> None:
    """Le chantier principal du jeu est sur la carte ; l'employé 1 est réaffecté à l'autre chantier, hors carte."""
    with plateforme.moteur.begin() as c:
        c.execute(
            text(
                "UPDATE chantier SET afficher_sur_carte = true, nature = 'AO', localisation = 'Casablanca', "
                "latitude = 33.5, longitude = -7.6 WHERE id = :c"
            ),
            {"c": jeu.chantier},
        )
        c.execute(
            text("UPDATE employe SET chantier_id = :c WHERE id = :e"), {"c": jeu.autre_chantier, "e": jeu.employes[1]}
        )
        c.execute(
            text("UPDATE paie SET chantier_id = :c WHERE id = :b"), {"c": jeu.autre_chantier, "b": jeu.bulletins[1]}
        )


def _ids(reponse: Any, cle: str = "id") -> set[int]:
    assert reponse.status_code == 200, reponse.text
    return {ligne[cle] for ligne in reponse.json()["content"]}


def test_la_regle_sur_carte_compte_une_ligne_sans_chantier_hors_de_la_carte() -> None:
    assert chantier_sur_carte_correspond(3, None, {3})
    assert chantier_sur_carte_correspond(3, True, {3})
    assert not chantier_sur_carte_correspond(4, True, {3})
    assert chantier_sur_carte_correspond(4, False, {3})
    assert chantier_sur_carte_correspond(None, False, {3})
    assert not chantier_sur_carte_correspond(None, True, {3})


def test_employes_paie_et_heures_sup_se_filtrent_sur_la_carte(
    plateforme: Plateforme, entetes: dict[str, str], jeu: Jeu
) -> None:
    _sur_la_carte(plateforme, jeu)
    for rang in (0, 1):
        plateforme.client.post(
            "/heures-supp",
            headers=entetes,
            json={
                "employeeId": jeu.employes[rang],
                "periode": MOIS,
                "chantierId": jeu.chantier if rang == 0 else jeu.autre_chantier,
                "heuresSupplementaires": "1",
            },
        )
    nos_employes = set(jeu.employes)

    def employes(sur_carte: bool) -> set[int]:
        corps = {"chantierIds": [jeu.chantier, jeu.autre_chantier], "surCarte": sur_carte}
        return _ids(plateforme.client.post("/employees/search?size=100", headers=entetes, json=corps)) & nos_employes

    def paie(sur_carte: bool) -> set[int]:
        corps = {"periode": MOIS, "chantierIds": [jeu.chantier, jeu.autre_chantier], "surCarte": sur_carte}
        reponse = plateforme.client.post("/paie/search?size=100", headers=entetes, json=corps)
        return {ligne["employee"]["id"] for ligne in reponse.json()["content"]} & nos_employes

    def heures(sur_carte: bool) -> set[int]:
        corps = {"periode": MOIS, "surCarte": sur_carte}
        reponse = plateforme.client.post("/heures-supp/search?size=100", headers=entetes, json=corps)
        return {ligne["employeeId"] for ligne in reponse.json()["content"]} & nos_employes

    sur_carte = {jeu.employes[0], jeu.employes[2]}
    assert employes(True) == sur_carte
    assert employes(False) == {jeu.employes[1]}
    assert paie(True) == sur_carte
    assert paie(False) == {jeu.employes[1]}
    assert heures(True) == {jeu.employes[0]}
    assert heures(False) == {jeu.employes[1]}


def test_les_sorties_du_mois_se_filtrent_sur_la_carte(
    plateforme: Plateforme, entetes: dict[str, str], jeu: Jeu
) -> None:
    _sur_la_carte(plateforme, jeu)
    with plateforme.moteur.begin() as c:
        for employe in jeu.employes[:2]:
            c.execute(
                text("INSERT INTO employe_sortie (employee_id, periode, motif) VALUES (:e, :p, 'Abandon')"),
                {"e": employe, "p": PERIODE},
            )

    def sortis(sur_carte: bool) -> set[int]:
        reponse = plateforme.client.post(
            "/employees/sorties-mois", headers=entetes, json={"periode": MOIS, "surCarte": sur_carte}
        )
        assert reponse.status_code == 200, reponse.text
        return {s["employeId"] for s in reponse.json()["sorties"]} & set(jeu.employes)

    assert sortis(True) == {jeu.employes[0]}
    assert sortis(False) == {jeu.employes[1]}
