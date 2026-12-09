"""Import des statuts de sortie en lot (CIN, Statut « STC » ou « Abandon ») au dernier mois de paie importé."""

# ruff: noqa: F811  (les fixtures `jeu` et `entetes` importées de test_heuresupp sont reprises par nom)

from io import BytesIO
from typing import Any

from conftest import Plateforme
from openpyxl import Workbook, load_workbook
from sqlalchemy import text
from test_heuresupp import MOIS, PERIODE, Jeu, entetes, jeu  # noqa: F401  # pyright: ignore[reportUnusedImport]

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _fichier(lignes: list[list[Any]], entete: list[str] | None = None) -> bytes:
    """Le fichier du métier : nom, fonction, N°C.I.N et statut ; seuls le CIN et le statut sont lus."""
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    feuille.append(entete or ["NOMS & PRENOMS", "FONCTION", "N°C.I.N", "STATUT"])
    for ligne in lignes:
        feuille.append(ligne)
    tampon = BytesIO()
    classeur.save(tampon)
    return tampon.getvalue()


def _cin(p: Plateforme, employe: int) -> str:
    with p.moteur.connect() as c:
        return c.execute(text("SELECT cin FROM employe WHERE id = :e"), {"e": employe}).scalar_one()


def _analyser(p: Plateforme, entetes: dict[str, str], contenu: bytes) -> Any:
    fichier = {"file": ("statuts.xlsx", contenu, XLSX)}
    return p.client.post("/employees/import/statuts/analyse", headers=entetes, files=fichier)


def _sorties(p: Plateforme, jeu: Jeu) -> dict[int, tuple[int, str]]:
    with p.moteur.connect() as c:
        lignes = c.execute(
            text("SELECT employee_id, periode, motif FROM employe_sortie WHERE employee_id = ANY(:e)"),
            {"e": jeu.employes},
        ).all()
    return {e: (periode, motif) for e, periode, motif in lignes}


def test_le_modele_porte_le_cin_et_le_statut(plateforme: Plateforme, entetes: dict[str, str]) -> None:
    reponse = plateforme.client.get("/employees/import/statuts/modele", headers=entetes)

    assert reponse.status_code == 200
    feuille = load_workbook(BytesIO(reponse.content)).worksheets[0]
    assert [c.value for c in feuille[1]] == ["CIN", "Nom & prénom", "Statut"]


def test_l_analyse_classe_chaque_ligne_sans_rien_ecrire(
    plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str]
) -> None:
    cins = [_cin(plateforme, e) for e in jeu.employes]
    with plateforme.moteur.begin() as c:
        # L'employé 2 a déjà une sortie Abandon ce mois-ci : le fichier la corrige en STC.
        c.execute(
            text("INSERT INTO employe_sortie (employee_id, periode, motif) VALUES (:e, :p, 'Abandon')"),
            {"e": jeu.employes[2], "p": PERIODE},
        )
        c.execute(
            text("UPDATE employe SET statut = 'INACTIF', chantier_id = NULL, equipe_id = NULL WHERE id = :e"),
            {"e": jeu.employes[2]},
        )
    contenu = _fichier(
        [
            ["Nom ignoré", "Fonction ignorée", cins[0].lower(), " Sortie "],
            ["", "", cins[1], "STC"],
            ["", "", cins[2], "stc"],
            ["", "", "ZZ999999", "STC"],
            ["", "", cins[0], "STC"],
            ["", "", "AB12", "congé"],
            [None, None, None, None],
        ]
    )

    reponse = _analyser(plateforme, entetes, contenu)

    assert reponse.status_code == 200, reponse.text
    analyse = reponse.json()
    assert analyse["periode"] == MOIS
    assert analyse["totalLignes"] == 6
    assert [(x["employeId"], x["motif"]) for x in analyse["sorties"]] == [
        (jeu.employes[0], "Abandon"),
        (jeu.employes[1], "STC"),
    ]
    assert [(x["employeId"], x["motif"], x["motifActuel"]) for x in analyse["corrections"]] == [
        (jeu.employes[2], "STC", "Abandon")
    ]
    assert analyse["dejaAJour"] == 0
    raisons = {x["numeroLigne"]: x["raison"] for x in analyse["lignesIgnorees"]}
    assert raisons[5] == "Aucun employé avec ce CIN"
    assert raisons[6] == "CIN en doublon dans le fichier"
    assert "inconnu" in raisons[7]
    assert _sorties(plateforme, jeu) == {jeu.employes[2]: (PERIODE, "Abandon")}


def test_sans_paie_au_dernier_mois_la_ligne_n_est_pas_traitee(
    plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str]
) -> None:
    with plateforme.moteur.begin() as c:
        c.execute(text("DELETE FROM paie WHERE id = :b"), {"b": jeu.bulletins[0]})

    analyse = _analyser(plateforme, entetes, _fichier([["", "", _cin(plateforme, jeu.employes[0]), "STC"]])).json()

    assert analyse["sorties"] == []
    assert analyse["lignesIgnorees"][0]["raison"].startswith("Pas de paie en")


def test_la_confirmation_pose_les_sorties_et_corrige_les_motifs(
    plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str]
) -> None:
    with plateforme.moteur.begin() as c:
        c.execute(
            text("INSERT INTO employe_sortie (employee_id, periode, motif) VALUES (:e, :p, 'Abandon')"),
            {"e": jeu.employes[2], "p": PERIODE},
        )
        c.execute(
            text("UPDATE employe SET statut = 'INACTIF', chantier_id = NULL, equipe_id = NULL WHERE id = :e"),
            {"e": jeu.employes[2]},
        )
    corps = {
        "periode": MOIS,
        "lignes": [
            {"employeId": jeu.employes[0], "motif": "STC"},
            {"employeId": jeu.employes[2], "motif": "STC"},
        ],
    }

    reponse = plateforme.client.post("/employees/import/statuts", headers=entetes, json=corps)

    assert reponse.status_code == 200, reponse.text
    assert reponse.json() | {"lignesIgnorees": []} == {
        "periode": MOIS,
        "sorties": 1,
        "corrections": 1,
        "ignores": 0,
        "lignesIgnorees": [],
    }
    assert _sorties(plateforme, jeu) == {jeu.employes[0]: (PERIODE, "STC"), jeu.employes[2]: (PERIODE, "STC")}
    with plateforme.moteur.connect() as c:
        statut, chantier = c.execute(
            text("SELECT statut, chantier_id FROM employe WHERE id = :e"), {"e": jeu.employes[0]}
        ).one()
    assert (statut, chantier) == ("INACTIF", None)
    # L'employé 1, non confirmé, reste en poste.
    assert jeu.employes[1] not in _sorties(plateforme, jeu)


def test_une_paie_importee_depuis_l_analyse_demande_de_recommencer(
    plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str]
) -> None:
    corps = {"periode": "2098-06", "lignes": [{"employeId": jeu.employes[0], "motif": "STC"}]}

    reponse = plateforme.client.post("/employees/import/statuts", headers=entetes, json=corps)

    assert reponse.status_code == 400
    assert _sorties(plateforme, jeu) == {}


def test_un_motif_hors_stc_et_abandon_est_refuse(plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str]) -> None:
    corps = {"periode": MOIS, "lignes": [{"employeId": jeu.employes[0], "motif": "Démission"}]}

    assert plateforme.client.post("/employees/import/statuts", headers=entetes, json=corps).status_code in (400, 422)


def test_un_fichier_sans_colonne_statut_est_refuse(plateforme: Plateforme, entetes: dict[str, str]) -> None:
    reponse = _analyser(plateforme, entetes, _fichier([["X", "AB1"]], entete=["Nom", "CIN"]))

    assert reponse.status_code == 400
    assert "Statut" in reponse.text


def test_l_import_met_a_jour_les_heures_sup_comme_une_sortie_manuelle(
    plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str]
) -> None:
    """Le domaine heures sup suit l'import : toute sortie du mois (STC ou Abandon) applique la règle « STC ou sortie » à
    la ligne du mois, y compris quand le fichier corrige le motif. Même effet que `POST /employees/{id}/sortie`."""
    employe = jeu.employes[0]
    creation = plateforme.client.post(
        "/heures-supp",
        headers=entetes,
        json={
            "employeeId": employe,
            "periode": MOIS,
            "chantierId": jeu.chantier,
            "heuresSupplementaires": "2",
            "forfaitDh": "30",
        },
    )
    assert creation.status_code == 200, creation.text
    ligne = creation.json()["id"]

    def _etat() -> tuple[Any, ...]:
        corps = plateforme.client.get(f"/heures-supp/{ligne}", headers=entetes).json()
        return corps["stcOuSortie"], corps["stcDh"], corps["netAPayerDh"]

    def _confirmer(motif: str) -> Any:
        corps = {"periode": MOIS, "lignes": [{"employeId": employe, "motif": motif}]}
        return plateforme.client.post("/employees/import/statuts", headers=entetes, json=corps)

    avant = _etat()
    en_stc = _confirmer("STC")
    apres_stc = _etat()
    corrige = _confirmer("Abandon")
    apres_abandon = _etat()

    assert avant == (False, 0.0, 50.0)
    assert en_stc.status_code == 200, en_stc.text
    assert apres_stc == (True, 20.0, 30.0)
    assert corrige.status_code == 200, corrige.text
    assert corrige.json()["corrections"] == 1
    assert apres_abandon == apres_stc


def test_le_statut_abandon_du_fichier_est_accepte_comme_l_ancien_mot_sortie(
    plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str]
) -> None:
    contenu = _fichier(
        [
            ["", "", _cin(plateforme, jeu.employes[0]), "Abandon"],
            ["", "", _cin(plateforme, jeu.employes[1]), "SORTIE"],
        ]
    )

    analyse = _analyser(plateforme, entetes, contenu).json()

    assert [(x["employeId"], x["motif"]) for x in analyse["sorties"]] == [
        (jeu.employes[0], "Abandon"),
        (jeu.employes[1], "Abandon"),
    ]
    assert analyse["lignesIgnorees"] == []
