"""Filtres de la recherche d'employés, règles de saisie et modification."""

import uuid
from datetime import date
from typing import Any

import pytest
from conftest import ADMIN, Plateforme


def _auth(connecter: Any) -> dict[str, str]:
    return {"Authorization": f"Bearer {connecter(*ADMIN)['accessToken']}"}


@pytest.fixture
def jeu(plateforme: Plateforme, connecter: Any) -> dict[str, Any]:
    """Une fonction, un chantier, une équipe et trois employés : avec équipe, sans équipe, puis inactif."""
    entetes = _auth(connecter)
    client = plateforme.client
    suffixe = uuid.uuid4().hex[:6].upper()
    fonction = client.post("/functions", headers=entetes, json={"abreviation": f"Recherche fonction {suffixe}"}).json()
    chantier = client.post(
        "/chantiers",
        headers=entetes,
        json={"code": f"REC-{suffixe}", "designation": "Chantier recherche", "nature": "AO", "afficherSurCarte": False},
    ).json()
    equipe = client.post(
        "/equipes", headers=entetes, json={"code": f"EQ-{suffixe}", "libelle": f"Équipe recherche {suffixe}"}
    ).json()

    def corps(nom: str, cin: str, equipe_id: int | None) -> dict[str, Any]:
        return {
            "nomPrenom": nom,
            "cin": cin,
            "dateNaissance": "1990-01-02",
            "dateEmbauche": "2024-01-02",
            "fonctionId": fonction["id"],
            "chantierId": chantier["id"],
            "equipeId": equipe_id,
            "statut": "ACTIF",
            "salaire": 4000,
            "typeSalaire": "MENSUEL",
        }

    def creer(nom: str, cin: str, equipe_id: int | None) -> dict[str, Any]:
        reponse = client.post(
            "/employees", headers=entetes, json=corps(nom, cin, equipe_id) | {"confirmerDoublon": True}
        )
        assert reponse.status_code == 201, reponse.text
        return reponse.json()

    noms = {cle: f"Rech{suffixe} {cle}" for cle in ("avec", "sans", "sorti")}
    avec = creer(noms["avec"], f"CIN{suffixe}1", equipe["id"])
    sans = creer(noms["sans"], f"CIN{suffixe}2", None)
    sorti = creer(noms["sorti"], f"CIN{suffixe}3", None)
    modif = client.post(
        f"/employees/{sorti['id']}/sortie",
        headers=entetes,
        json={"version": sorti["version"], "periode": date.today().strftime("%Y-%m"), "motif": "Abandon"},
    )
    assert modif.status_code == 200, modif.text
    return {
        "entetes": entetes,
        "client": client,
        "fonction": fonction,
        "chantier": chantier,
        "equipe": equipe,
        "avec": avec,
        "sans": sans,
        "sorti": sorti,
        "noms": noms,
        "motif": f"Rech{suffixe}",
        "corps": corps,
    }


def _noms(jeu: dict[str, Any], **criteres: Any) -> set[str]:
    page = jeu["client"].post("/employees/search", headers=jeu["entetes"], json=criteres)
    assert page.status_code == 200, page.text
    return {e["nomPrenom"] for e in page.json()["content"]}


def test_les_filtres_de_recherche_se_combinent(jeu: dict[str, Any]) -> None:
    n, motif = jeu["noms"], jeu["motif"].lower()
    tous = set(n.values())
    assert _noms(jeu, nomPrenom=motif) == tous
    assert _noms(jeu, cin=jeu["sans"]["cin"].lower()) == {n["sans"]}
    assert _noms(jeu, nomPrenom=motif, fonctionIds=[jeu["fonction"]["id"]]) == tous
    assert _noms(jeu, nomPrenom=motif, chantierIds=[jeu["chantier"]["id"]]) == {n["avec"], n["sans"]}
    assert _noms(jeu, nomPrenom=motif, equipeIds=[jeu["equipe"]["id"]]) == {n["avec"]}
    assert _noms(jeu, nomPrenom=motif, equipeIds=[0]) == {n["sans"], n["sorti"]}
    assert _noms(jeu, nomPrenom=motif, equipeIds=[0, jeu["equipe"]["id"]]) == tous
    assert _noms(jeu, nomPrenom=motif, statut="INACTIF") == {n["sorti"]}
    assert _noms(jeu, nomPrenom="   ", cin="  ", statut="INACTIF") >= {n["sorti"]}


def test_la_zone_unique_cherche_le_nom_ou_le_cin_dans_n_importe_quel_ordre(jeu: dict[str, Any]) -> None:
    n, motif = jeu["noms"], jeu["motif"].lower()
    cin_sans = jeu["sans"]["cin"].lower()
    assert _noms(jeu, recherche=cin_sans) == {n["sans"]}  # le CIN seul
    assert _noms(jeu, recherche=f"sans {motif}") == {n["sans"]}  # mots inversés
    assert _noms(jeu, recherche=f"  {motif}   {cin_sans}  ") == {n["sans"]}  # nom et CIN ensemble, espaces multiples
    assert _noms(jeu, recherche=motif) == set(n.values())

    def total(**criteres: Any) -> int:
        page = jeu["client"].post("/employees/search", headers=jeu["entetes"], json=criteres)
        return page.json()["page"]["totalElements"]

    # Vide : sans effet. Les totaux se comparent, la première page ne contient pas forcément ces trois fiches.
    assert total(recherche="   ") == total() >= len(n)
    assert _noms(jeu, recherche="100%") == set()  # les jokers sont échappés


def test_saisie_invalide_refusee(jeu: dict[str, Any]) -> None:
    base = jeu["corps"]("Invalide", f"CININV{uuid.uuid4().hex[:6].upper()}", None)
    for variante in (
        {"salaire": None},  # type sans salaire
        {"dateNaissance": "2999-01-01"},  # naissance future
    ):
        reponse = jeu["client"].post("/employees", headers=jeu["entetes"], json={**base, **variante})
        assert reponse.status_code == 400, (variante, reponse.text)
    actif_sans_chantier = {**base, "version": jeu["avec"]["version"], "statut": "ACTIF", "chantierId": None}
    actif_sans_chantier["cin"] = jeu["avec"]["cin"]
    reponse = jeu["client"].put(f"/employees/{jeu['avec']['id']}", headers=jeu["entetes"], json=actif_sans_chantier)
    assert reponse.status_code == 400, reponse.text
    assert reponse.json()["message"] == "Un employé en poste doit avoir un chantier."


@pytest.mark.parametrize(
    ("salaire", "type_attendu"),
    [
        (5500, "MENSUEL"),
        (4000, "MENSUEL"),
        (501, "MENSUEL"),
        (500, "JOURNALIER"),
        (150, "JOURNALIER"),
    ],
)
def test_le_type_de_salaire_se_deduit_du_montant_s_il_n_est_pas_choisi(
    jeu: dict[str, Any], salaire: int, type_attendu: str
) -> None:
    base = jeu["corps"]("Deduit", f"CINTYP{uuid.uuid4().hex[:6].upper()}", None)
    # Le type n'est pas demandé : il se déduit du montant à la création comme à la modification.
    sans_type = {k: v for k, v in base.items() if k != "typeSalaire"}
    sans_type["cin"] = f"CINSANS{uuid.uuid4().hex[:5].upper()}"
    if salaire > 0:
        deduit = jeu["client"].post("/employees", headers=jeu["entetes"], json={**sans_type, "salaire": salaire})
        assert deduit.status_code == 201, deduit.text
        assert deduit.json()["typeSalaire"] == type_attendu
    cree = jeu["client"].post("/employees", headers=jeu["entetes"], json=base).json()
    modification = {k: v for k, v in base.items() if k != "typeSalaire"} | {
        "salaire": salaire,
        "version": cree["version"],
    }
    reponse = jeu["client"].put(f"/employees/{cree['id']}", headers=jeu["entetes"], json=modification)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["typeSalaire"] == type_attendu


def test_l_utilisateur_peut_choisir_le_type_de_salaire_a_la_creation_et_a_la_modification(
    jeu: dict[str, Any],
) -> None:
    base = jeu["corps"]("Choisi", f"CINCHX{uuid.uuid4().hex[:6].upper()}", None)
    reponse = jeu["client"].post(
        "/employees", headers=jeu["entetes"], json={**base, "salaire": 5500, "typeSalaire": "JOURNALIER"}
    )
    assert reponse.status_code == 201, reponse.text
    cree = reponse.json()
    assert cree["typeSalaire"] == "JOURNALIER"  # le choix explicite l'emporte sur la déduction
    modification = {**base, "version": cree["version"], "statut": "ACTIF", "salaire": 5500, "typeSalaire": None}
    reponse = jeu["client"].put(f"/employees/{cree['id']}", headers=jeu["entetes"], json=modification)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["typeSalaire"] == "MENSUEL"  # type vidé : redéduit du montant


def test_references_inconnues_et_doublon_de_cin_refuses(jeu: dict[str, Any]) -> None:
    base = jeu["corps"]("Reference", f"CINREF{uuid.uuid4().hex[:6].upper()}", None)
    for variante in ({"fonctionId": 999_999}, {"chantierId": 999_999}, {"equipeId": 999_999}):
        reponse = jeu["client"].post("/employees", headers=jeu["entetes"], json={**base, **variante})
        assert reponse.status_code in (400, 404), (variante, reponse.text)
    doublon = jeu["client"].post("/employees", headers=jeu["entetes"], json={**base, "cin": jeu["avec"]["cin"].lower()})
    assert doublon.status_code == 409, doublon.text
    assert jeu["client"].get("/employees/999999", headers=jeu["entetes"]).status_code == 404
