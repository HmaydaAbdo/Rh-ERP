"""Banques, RIB de l'employé et domiciliation de salaire (décisions du 2026-12-16).

Toutes les données sont synthétiques : aucun CIN, RIB ou nom réel ne figure ici.
"""

import uuid
from collections.abc import Callable
from datetime import date
from io import BytesIO
from typing import Any

import pytest
from conftest import ADMIN, Plateforme
from docx import Document
from openpyxl import Workbook

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _rib(base: int) -> str:
    """Un RIB synthétique de 24 chiffres à clé juste, dérivé d'un entier."""
    corps = f"{base:022d}"
    cle = 97 - (int(corps) * 100) % 97
    return f"{corps}{cle:02d}"


def _rib_unique() -> str:
    return _rib(uuid.uuid4().int % 10**21 + 10**21)


def _entetes(connexion: dict[str, Any]) -> dict[str, str]:
    return {"Authorization": f"Bearer {connexion['accessToken']}"}


class _Jeu:
    def __init__(self, plateforme: Plateforme, entetes: dict[str, str]) -> None:
        self.client = plateforme.client
        self.entetes = entetes
        self.marque = uuid.uuid4().hex[:8].upper()
        self.fonction = self.client.post(
            "/functions", headers=entetes, json={"abreviation": f"MACON {self.marque}"}
        ).json()
        self.chantier = self.client.post(
            "/chantiers",
            headers=entetes,
            json={"code": f"BQ{self.marque}", "designation": "Siège", "nature": "AO", "afficherSurCarte": False},
        ).json()

    def banque(self, genre: str | None = "MONSIEUR", **champs: Any) -> dict[str, Any]:
        corps = {"nom": f"Banque {uuid.uuid4().hex[:8]}", "sigle": f"B{uuid.uuid4().hex[:8]}", "genreDirecteur": genre}
        reponse = self.client.post("/banks", headers=self.entetes, json={**corps, **champs})
        assert reponse.status_code == 201, reponse.text
        return reponse.json()

    def employe(self, suffixe: str, **champs: Any) -> dict[str, Any]:
        corps = {
            "nomPrenom": f"BENNANI SAMIR {suffixe}",
            "cin": f"BQ{self.marque}{suffixe}",
            "confirmerDoublon": True,  # les fiches du jeu ne diffèrent que par leur suffixe
            "dateNaissance": "1990-01-02",
            "dateEmbauche": "2024-06-01",
            "fonctionId": self.fonction["id"],
            "chantierId": self.chantier["id"],
            "salaire": 4000,
            "typeSalaire": "MENSUEL",
            **champs,
        }
        reponse = self.client.post("/employees", headers=self.entetes, json=corps)
        assert reponse.status_code == 201, reponse.text
        return reponse.json()


@pytest.fixture
def jeu(plateforme: Plateforme, connecter: Callable[..., dict[str, Any]]) -> _Jeu:
    return _Jeu(plateforme, _entetes(connecter(*ADMIN)))


def _classeur(lignes: list[list[Any]]) -> bytes:
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    feuille.append(["LISTE DES VIREMENTS"])
    feuille.append([])
    feuille.append(["BENEFICIARE", "CIN", "BANQUE", "COMPTE N°"])
    for ligne in lignes:
        feuille.append(ligne)
    sortie = BytesIO()
    classeur.save(sortie)
    return sortie.getvalue()


def _importer(jeu: _Jeu, contenu: bytes, chemin: str = "", **requete: Any) -> Any:
    return jeu.client.post(
        f"/employees/import/domiciliation{chemin}",
        headers=jeu.entetes,
        params=requete,
        files={"file": ("dom.xlsx", contenu, XLSX)},
    )


def test_crud_banque_doublons_suppression_et_effectif(jeu: _Jeu) -> None:
    banque = jeu.banque(None)
    assert banque["genreDirecteur"] is None and banque["effectif"] == 0
    doublon = jeu.client.post(
        "/banks", headers=jeu.entetes, json={"nom": banque["nom"].upper(), "sigle": "AUTRE" + banque["sigle"]}
    )
    assert doublon.status_code == 409

    modifiee = jeu.client.put(
        f"/banks/{banque['id']}",
        headers=jeu.entetes,
        json={"version": banque["version"], "nom": banque["nom"], "sigle": banque["sigle"], "genreDirecteur": "MADAME"},
    )
    assert modifiee.status_code == 200 and modifiee.json()["genreDirecteur"] == "MADAME"
    perime = jeu.client.put(
        f"/banks/{banque['id']}",
        headers=jeu.entetes,
        json={"version": banque["version"], "nom": banque["nom"], "sigle": banque["sigle"]},
    )
    assert perime.status_code == 409

    employe = jeu.employe("A", banqueId=banque["id"], rib=_rib_unique())
    assert employe["banque"]["id"] == banque["id"]
    recherche = jeu.client.post("/banks/search", headers=jeu.entetes, json={"recherche": banque["sigle"][1:6]})
    assert [(x["id"], x["effectif"]) for x in recherche.json()["content"]] == [(banque["id"], 1)]
    assert jeu.client.delete(f"/banks/{banque['id']}", headers=jeu.entetes).status_code == 409

    libre = jeu.banque()
    assert jeu.client.delete(f"/banks/{libre['id']}", headers=jeu.entetes).status_code == 204
    assert jeu.client.get(f"/banks/{libre['id']}", headers=jeu.entetes).status_code == 404


def test_les_banques_de_depart_sont_creees_par_la_migration(jeu: _Jeu) -> None:
    sigles = {x["sigle"] for x in jeu.client.post("/banks/search", headers=jeu.entetes, json={}).json()["content"]}
    assert {"ABB", "AWB", "BP", "CIH", "CAM", "BOA", "CDM", "SAHAM", "BARID CASH", "CASH PLUS"} <= sigles


def test_banque_et_rib_vont_ensemble_avec_cle_juste_et_unicite(jeu: _Jeu) -> None:
    banque = jeu.banque()
    rib = _rib_unique()
    cree = jeu.employe("A", banqueId=banque["id"], rib=rib)
    assert cree["rib"] == rib

    faux = rib[:-2] + ("00" if not rib.endswith("00") else "01")
    corps = {
        "nomPrenom": "BENNANI SAMIR B",
        "cin": f"BQ{jeu.marque}B",
        "dateNaissance": "1990-01-02",
        "dateEmbauche": "2024-06-01",
        "fonctionId": jeu.fonction["id"],
        "chantierId": jeu.chantier["id"],
    }
    for ajout, attendu in (
        ({"banqueId": banque["id"], "rib": faux}, 400),
        ({"banqueId": banque["id"]}, 400),
        ({"rib": _rib_unique()}, 400),
        ({"banqueId": banque["id"], "rib": rib}, 409),
    ):
        reponse = jeu.client.post("/employees", headers=jeu.entetes, json={**corps, **ajout})
        assert reponse.status_code == attendu, (ajout, reponse.text)

    sans = jeu.employe("C")
    assert sans["banque"] is None and sans["rib"] is None
    modifie = jeu.client.put(
        f"/employees/{sans['id']}",
        headers=jeu.entetes,
        json={"version": sans["version"], "banqueId": banque["id"], "rib": _rib_unique()},
    )
    assert modifie.status_code == 200, modifie.text
    assert modifie.json()["banque"]["sigle"] == banque["sigle"]


def test_le_groupe_banque_est_reserve_et_masque_aux_autres(
    jeu: _Jeu, plateforme: Plateforme, connecter: Callable[..., dict[str, Any]], creer_utilisateur: Any
) -> None:
    banque = jeu.banque()
    employe = jeu.employe("A", banqueId=banque["id"], rib=_rib_unique())
    nom = f"paie-{uuid.uuid4().hex[:8]}"
    _, mot_de_passe = creer_utilisateur(username=nom, roles=("PAIE_MANAGER",))
    entetes = _entetes(connecter(nom, mot_de_passe))

    fiche = plateforme.client.get(f"/employees/{employe['id']}", headers=entetes)
    assert fiche.status_code == 200, fiche.text
    assert "rib" not in fiche.text.lower() or fiche.json().get("rib") is None
    assert not fiche.json().get("banque")
    assert plateforme.client.post("/banks/search", headers=entetes, json={}).status_code == 403
    interdit = plateforme.client.post(
        "/employees/import/domiciliation/analyse",
        headers=entetes,
        files={"file": ("dom.xlsx", _classeur([]), XLSX)},
    )
    assert interdit.status_code == 403


def test_l_assistant_analyse_puis_importe_les_domiciliations(jeu: _Jeu) -> None:
    banque = jeu.banque()
    a, b, existant = jeu.employe("A"), jeu.employe("B"), jeu.employe("C")
    d, e = jeu.employe("D"), jeu.employe("E")
    rib_a, rib_b, rib_c = _rib_unique(), _rib_unique(), _rib_unique()
    jeu.client.put(
        f"/employees/{existant['id']}",
        headers=jeu.entetes,
        json={"version": existant["version"], "banqueId": banque["id"], "rib": rib_c},
    )
    contenu = _classeur(
        [
            ["A", f" {a['cin'].lower()} ", banque["sigle"].lower(), rib_a],
            ["B", b["cin"], banque["nom"], rib_b],
            ["C", existant["cin"], banque["nom"], rib_c],
            ["Inconnu", f"ZZ{jeu.marque}9", banque["nom"], _rib_unique()],
            ["Banque ?", d["cin"], "Banque introuvable", _rib_unique()],
            ["Clé fausse", e["cin"], banque["nom"], rib_b[:-2] + ("00" if not rib_b.endswith("00") else "01")],
        ]
    )
    analyse = _importer(jeu, contenu, "/analyse")
    assert analyse.status_code == 200, analyse.text
    corps = analyse.json()
    assert corps["ecrit"] is False
    assert (corps["totalLignes"], corps["aRenseigner"], corps["inchanges"], corps["ignores"]) == (6, 2, 1, 3)
    raisons = " | ".join(x["raison"] for x in corps["lignesIgnorees"])
    assert "Aucun employé" in raisons and "Banque inconnue" in raisons and "RIB" in raisons
    assert jeu.client.get(f"/employees/{a['id']}", headers=jeu.entetes).json()["rib"] is None, "l'analyse n'écrit rien"

    ecrit = _importer(jeu, contenu)
    assert ecrit.status_code == 200, ecrit.text
    assert (ecrit.json()["ecrit"], ecrit.json()["aRenseigner"]) == (True, 2)
    fiche_a = jeu.client.get(f"/employees/{a['id']}", headers=jeu.entetes).json()
    assert (fiche_a["rib"], fiche_a["banque"]["id"]) == (rib_a, banque["id"])
    assert jeu.client.get(f"/employees/{b['id']}", headers=jeu.entetes).json()["rib"] == rib_b


def test_un_rib_different_est_signale_et_ne_change_que_si_la_mise_a_jour_est_demandee(jeu: _Jeu) -> None:
    banque = jeu.banque()
    ancien, nouveau = _rib_unique(), _rib_unique()
    employe = jeu.employe("A", banqueId=banque["id"], rib=ancien)
    contenu = _classeur([["A", employe["cin"], banque["nom"], nouveau]])

    signale = _importer(jeu, contenu)
    assert signale.status_code == 200, signale.text
    corps = signale.json()
    assert (corps["differents"], corps["misAJour"]) == (1, 0)
    ligne = corps["lignesDifferentes"][0]
    assert ligne["ribActuelMasque"].endswith(ancien[-4:]) and ancien not in signale.text and nouveau not in signale.text
    assert jeu.client.get(f"/employees/{employe['id']}", headers=jeu.entetes).json()["rib"] == ancien

    change = _importer(jeu, contenu, mettreAJour="true")
    assert change.status_code == 200 and change.json()["misAJour"] == 1
    assert jeu.client.get(f"/employees/{employe['id']}", headers=jeu.entetes).json()["rib"] == nouveau


def test_le_modele_d_import_se_telecharge(jeu: _Jeu) -> None:
    reponse = jeu.client.get("/employees/import/domiciliation/modele", headers=jeu.entetes)
    assert reponse.status_code == 200 and reponse.content[:2] == b"PK"


def _texte(contenu: bytes) -> str:
    document = Document(BytesIO(contenu))
    return "\n".join(p.text for p in document.paragraphs)


def test_la_lettre_de_domiciliation_suit_le_genre_du_directeur_et_garde_la_civilite(jeu: _Jeu) -> None:
    directeur = jeu.banque("MONSIEUR")
    directrice = jeu.banque("MADAME")
    rib = _rib_unique()
    employe = jeu.employe("A", banqueId=directeur["id"], rib=rib)

    lettre = jeu.client.post(
        f"/employees/{employe['id']}/domiciliation-salaire", headers=jeu.entetes, json={"civilite": "MONSIEUR"}
    )
    assert lettre.status_code == 200, lettre.text
    assert f"Domiciliation_de_salaire_{employe['cin']}.docx" in lettre.headers["content-disposition"]
    texte = _texte(lettre.content)
    assert "MONSIEUR LE DIRECTEUR" in texte.upper() and rib in texte and employe["cin"] in texte

    jeu.client.put(
        f"/employees/{employe['id']}",
        headers=jeu.entetes,
        json={
            "version": jeu.client.get(f"/employees/{employe['id']}", headers=jeu.entetes).json()["version"],
            "banqueId": directrice["id"],
            "rib": rib,
        },
    )
    madame = jeu.client.post(
        f"/employees/{employe['id']}/domiciliation-salaire", headers=jeu.entetes, json={"civilite": "MADAME"}
    )
    assert madame.status_code == 200
    assert "MADAME LA DIRECTRICE" in _texte(madame.content).upper()
    assert jeu.client.get(f"/employees/{employe['id']}", headers=jeu.entetes).json()["civilite"] == "MADAME"


def test_la_lettre_est_refusee_sans_banque_rib_ou_genre_du_directeur(jeu: _Jeu) -> None:
    sans_banque = jeu.employe("A")
    sans_genre = jeu.employe("B", banqueId=jeu.banque(None)["id"], rib=_rib_unique())
    for employe in (sans_banque, sans_genre):
        reponse = jeu.client.post(
            f"/employees/{employe['id']}/domiciliation-salaire", headers=jeu.entetes, json={"civilite": "MONSIEUR"}
        )
        assert reponse.status_code == 400, reponse.text


def test_la_lettre_est_refusee_pour_un_employe_sorti(jeu: _Jeu) -> None:
    """KAN-365 : une seule raison, même si la banque et le RIB manquent aussi."""
    complet = jeu.employe("A", banqueId=jeu.banque()["id"], rib=_rib_unique())
    for employe in (complet, jeu.employe("B")):
        sortie = jeu.client.post(
            f"/employees/{employe['id']}/sortie",
            headers=jeu.entetes,
            json={"version": employe["version"], "periode": date.today().strftime("%Y-%m"), "motif": "Abandon"},
        )
        assert sortie.status_code == 200, sortie.text

        reponse = jeu.client.post(
            f"/employees/{employe['id']}/domiciliation-salaire",
            headers=jeu.entetes,
            json={"civilite": "MONSIEUR", "genreDirecteur": "MADAME"},
        )

        assert reponse.status_code == 400
        assert reponse.json()["message"] == "Domiciliation impossible : cet employé a quitté son poste."


def test_le_destinataire_se_choisit_a_l_impression_et_reste_sur_la_banque(jeu: _Jeu) -> None:
    """Une banque sans genre du directeur ne bloque plus la lettre : le destinataire se choisit sur place."""
    banque = jeu.banque(None)
    employe = jeu.employe("A", banqueId=banque["id"], rib=_rib_unique())
    fiche = jeu.client.get(f"/employees/{employe['id']}", headers=jeu.entetes).json()
    assert fiche["banque"]["genreDirecteur"] is None

    lettre = jeu.client.post(
        f"/employees/{employe['id']}/domiciliation-salaire",
        headers=jeu.entetes,
        json={"civilite": "MONSIEUR", "genreDirecteur": "MADAME"},
    )
    assert lettre.status_code == 200, lettre.text
    assert "MADAME LA DIRECTRICE" in _texte(lettre.content).upper()
    assert jeu.client.get(f"/banks/{banque['id']}", headers=jeu.entetes).json()["genreDirecteur"] == "MADAME"
    fiche = jeu.client.get(f"/employees/{employe['id']}", headers=jeu.entetes).json()
    assert fiche["banque"]["genreDirecteur"] == "MADAME"

    suivante = jeu.client.post(
        f"/employees/{employe['id']}/domiciliation-salaire", headers=jeu.entetes, json={"civilite": "MONSIEUR"}
    )
    assert suivante.status_code == 200, suivante.text
    assert "MADAME LA DIRECTRICE" in _texte(suivante.content).upper()


def test_le_destinataire_ne_reste_sur_la_banque_que_pour_qui_peut_modifier_les_banques(
    jeu: _Jeu, connecter: Callable[..., dict[str, Any]], creer_utilisateur: Any
) -> None:
    banque = jeu.banque(None)
    employe = jeu.employe("A", banqueId=banque["id"], rib=_rib_unique())
    nom = f"dest-{uuid.uuid4().hex[:8]}"
    _, mot_de_passe = creer_utilisateur(username=nom, roles=("CHARGE_RH",), refusees=("BANQUE_WRITE",))

    lettre = jeu.client.post(
        f"/employees/{employe['id']}/domiciliation-salaire",
        headers=_entetes(connecter(nom, mot_de_passe)),
        json={"civilite": "MONSIEUR", "genreDirecteur": "MADAME"},
    )

    assert lettre.status_code == 200, lettre.text  # la lettre sort avec le destinataire choisi
    assert "MADAME LA DIRECTRICE" in _texte(lettre.content).upper()
    apres = jeu.client.get(f"/banks/{banque['id']}", headers=jeu.entetes).json()
    assert (apres["genreDirecteur"], apres["version"]) == (None, banque["version"])


def test_l_effectif_se_regroupe_par_banque_avec_les_sans_banque(
    jeu: _Jeu, plateforme: Plateforme, connecter: Callable[..., dict[str, Any]], creer_utilisateur: Any
) -> None:
    banque = jeu.banque()
    jeu.employe("A", banqueId=banque["id"], rib=_rib_unique())
    jeu.employe("B", banqueId=banque["id"], rib=_rib_unique())
    jeu.employe("C")
    reponse = jeu.client.post("/employees/regroupements", headers=jeu.entetes, params={"dimension": "BANQUE"}, json={})
    assert reponse.status_code == 200, reponse.text
    groupes = {g["code"]: g for g in reponse.json()}
    assert groupes[banque["sigle"]]["effectif"] == 2
    assert groupes[None]["libelle"] == "Sans banque" and groupes[None]["effectif"] >= 1

    nom = f"paie-{uuid.uuid4().hex[:8]}"
    _, mot_de_passe = creer_utilisateur(username=nom, roles=("PAIE_MANAGER",))
    entetes = _entetes(connecter(nom, mot_de_passe))
    interdit = plateforme.client.post(
        "/employees/regroupements", headers=entetes, params={"dimension": "BANQUE"}, json={}
    )
    assert interdit.status_code == 403
