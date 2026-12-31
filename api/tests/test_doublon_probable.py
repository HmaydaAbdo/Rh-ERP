"""KAN-372 : un CIN nouveau à un caractère près d'un CIN connu n'est jamais créé sans confirmation, où que ce soit."""

# Les outils de fichier d'import sont repris des tests de chaque domaine.
# pyright: reportPrivateUsage=false

import json
from datetime import date
from typing import Any

import pytest
from conftest import Plateforme
from sqlalchemy import text
from test_employee_embauche import _classeur as _classeur_employes
from test_employee_embauche import _corps, _importer, _jeu
from test_heuresupp import entetes, jeu  # noqa: F401  # pyright: ignore[reportUnusedImport]
from test_heuresupp_import import _appel
from test_heuresupp_import import _classeur as _classeur_heures
from test_paie_import_http import ANALYSE, CORRECTIONS, PERIODE, _classeur, _fichier, _ligne, _poster

from staport.domains.common.cles import cins_proches


@pytest.mark.parametrize(
    ("autre", "proche"),
    [
        ("ZD372001", False),  # le même CIN n'est pas « proche » : c'est la même fiche
        ("ZD372081", True),  # un chiffre remplacé
        ("ZD37201", True),  # un chiffre oublié
        ("ZD3720001", True),  # un chiffre ajouté
        ("ZD372010", True),  # deux chiffres voisins inversés
        ("DZ372001", True),
        ("ZD372082", False),  # deux chiffres différents
        ("ZD372100", False),
        ("ZD37200123", False),
    ],
)
def test_une_seule_faute_de_frappe_rapproche_deux_cin(autre: str, proche: bool) -> None:
    assert cins_proches("ZD372001", autre) is proche
    assert cins_proches(autre, "ZD372001") is proche


def test_deux_codes_courts_ne_se_comparent_pas() -> None:
    assert not cins_proches("ZK1", "ZK2")


def _nombre(plateforme: Plateforme, cin: str) -> int:
    with plateforme.moteur.connect() as c:
        return c.execute(text("SELECT count(*) FROM employe WHERE cin = :cin"), {"cin": cin}).scalar_one()


def test_le_formulaire_refuse_puis_accepte_sur_confirmation(plateforme: Plateforme, connecter: Any) -> None:
    acces, fonction, chantier, marque = _jeu(plateforme, connecter)
    connu, voisin, ailleurs = f"DA{marque}", f"DB{marque}", f"KL{marque}"

    def creer(cin: str, **champs: Any) -> Any:
        corps = _corps(fonction, chantier, marque, cin=cin, **champs)
        return plateforme.client.post("/employees", headers=acces, json=corps)

    existant = creer(connu).json()
    refus = creer(voisin)
    assert refus.status_code == 428, refus.text
    assert "Doublon probable" in refus.json()["message"]
    assert [x["employeId"] for x in refus.json()["details"]["fichesProches"]] == [existant["id"]]
    assert _nombre(plateforme, voisin) == 0

    # Remplacer le CIN d'une autre fiche par un CIN voisin : même garde-fou.
    autre = creer(ailleurs).json()

    def modifier(**champs: Any) -> Any:
        corps = {"version": autre["version"], "cin": voisin, "confirmerCin": True, **champs}
        return plateforme.client.put(f"/employees/{autre['id']}", headers=acces, json=corps)

    assert "Doublon probable" in modifier().json()["message"]
    assert modifier(confirmerDoublon=True).status_code == 200

    # Corriger une faute dans le CIN de sa propre fiche n'est pas un doublon.
    corrige = {"version": existant["version"], "cin": f"XA{marque}", "confirmerCin": True}
    assert plateforme.client.put(f"/employees/{existant['id']}", headers=acces, json=corrige).status_code == 200
    assert creer(f"XB{marque}", confirmerDoublon=True).status_code == 201


def test_l_import_employes_signale_puis_ignore_les_doublons_non_confirmes(
    plateforme: Plateforme, connecter: Any
) -> None:
    acces, fonction, chantier, marque = _jeu(plateforme, connecter)
    connu = plateforme.client.post(
        "/employees", headers=acces, json=_corps(fonction, chantier, marque, cin=f"FA{marque}")
    ).json()
    commun = [fonction["abreviation"], chantier["code"], date(1990, 1, 2), 4000]
    voisin, un, deux, distinct = f"FB{marque}", f"MN{marque}", f"MP{marque}", f"QR{marque}"
    classeur = _classeur_employes(
        *([date(2024, 1, 2), nom, cin, *commun] for nom, cin in zip("ABCD", (voisin, un, deux, distinct), strict=True))
    )

    analyse = _importer(plateforme, acces, classeur, "/analyse").json()
    assert {
        x["cin"]: [(y["employeId"], y["numeroLigne"]) for y in x["fichesProches"]] for x in analyse["doublons"]
    } == {
        voisin: [(connu["id"], None)],
        un: [(None, 4)],  # deux lignes du même fichier se ressemblent aussi
        deux: [(None, 3)],
    }

    sans = _importer(plateforme, acces, classeur).json()
    assert sans["crees"] == 1
    assert [(x["cin"], x["code"]) for x in sans["lignesIgnorees"]] == [(c, "DOUBLON") for c in (voisin, un, deux)]

    avec = _importer(plateforme, acces, classeur, confirmerDoublons=[voisin]).json()
    assert (avec["crees"], avec["inchanges"]) == (1, 1)
    assert (_nombre(plateforme, voisin), _nombre(plateforme, un)) == (1, 0)


def test_l_import_de_paie_montre_la_fiche_et_exige_la_confirmation(plateforme: Plateforme, connecter: Any) -> None:
    acces, fonction, chantier, marque = _jeu(plateforme, connecter)
    connu = plateforme.client.post(
        "/employees", headers=acces, json=_corps(fonction, chantier, marque, cin=f"GA{marque}")
    ).json()
    voisin = f"GB{marque}"
    ligne = _ligne("Mal Tape", voisin)
    ligne[1], ligne[11] = fonction["abreviation"], chantier["code"]
    classeur = _classeur([ligne])

    analyse = _poster(plateforme, acces, ANALYSE, files=_fichier(classeur), data={"periode": PERIODE}).json()
    assert [x["employeId"] for x in analyse["cinInconnus"][0]["fichesProches"]] == [connu["id"]]

    def corriger(**champs: Any) -> Any:
        creation = {"numeroLigne": 4, "dateNaissance": "1990-01-01", "dateEmbauche": "2026-01-01", **champs}
        donnees = {"periode": PERIODE, "corrections": json.dumps({"creer": [creation]})}
        return _poster(plateforme, acces, CORRECTIONS, files=_fichier(classeur), data=donnees)

    refus = corriger()
    assert refus.status_code == 428, refus.text
    assert _nombre(plateforme, voisin) == 0
    assert corriger(confirmerDoublon=True).status_code == 200
    assert _nombre(plateforme, voisin) == 1


def test_l_import_des_heures_sup_montre_la_fiche_et_exige_la_confirmation(
    plateforme: Plateforme,
    connecter: Any,
    entetes: dict[str, str],  # noqa: F811
    jeu: Any,  # noqa: F811
) -> None:
    """Le cas réel : un CIN mal tapé dans le fichier d'heures sup. avait créé une seconde fiche vide."""
    acces, fonction, chantier, marque = _jeu(plateforme, connecter)
    connu = plateforme.client.post(
        "/employees", headers=acces, json=_corps(fonction, chantier, marque, cin=f"HA{marque}")
    ).json()
    voisin = f"HB{marque}"
    contenu = _classeur_heures([["Mal Tape", voisin, 2]])
    analyse = _appel(plateforme, entetes, "/analyse", contenu, jeu).json()
    assert [x["employeId"] for x in analyse["lignes"][0]["fichesProches"]] == [connu["id"]]

    def corriger(**champs: Any) -> Any:
        creation = {
            "numeroLigne": 2, "dateNaissance": "1995-05-05", "dateEmbauche": "2024-01-01",
            "fonctionId": jeu.fonction, "salaire": 3000, **champs,
        }  # fmt: skip
        return _appel(plateforme, entetes, "/corrections", contenu, jeu, corrections={"creer": [creation]})

    refus = corriger()
    assert refus.status_code == 428, refus.text
    assert _nombre(plateforme, voisin) == 0
    try:
        assert corriger(confirmerDoublon=True).status_code == 200
        assert _nombre(plateforme, voisin) == 1
    finally:
        with plateforme.moteur.begin() as c:
            c.execute(text("DELETE FROM employe WHERE cin = :cin"), {"cin": voisin})
