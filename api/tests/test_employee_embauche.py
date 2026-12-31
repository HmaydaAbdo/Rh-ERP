"""Embauche (KAN-326) : règles de création et d'import ; la fiche porte la période d'emploi en cours."""

from datetime import date, timedelta
from io import BytesIO
from typing import Any
from uuid import uuid4

from conftest import ADMIN, Plateforme
from openpyxl import Workbook, load_workbook
from sqlalchemy import text

from staport.domains.employee.modele_fiches import ENTETES_IMPORT

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _jeu(plateforme: Plateforme, connecter: Any) -> tuple[dict[str, str], dict[str, Any], dict[str, Any], str]:
    entetes = {"Authorization": f"Bearer {connecter(*ADMIN)['accessToken']}"}
    marque = uuid4().hex[:6].upper()
    fonction = plateforme.client.post("/functions", headers=entetes, json={"abreviation": f"Cycle {marque}"}).json()
    chantier = plateforme.client.post(
        "/chantiers",
        headers=entetes,
        json={"code": f"CY-{marque}", "designation": "Chantier cycle", "nature": "AO", "afficherSurCarte": False},
    ).json()
    return entetes, fonction, chantier, marque


def _corps(fonction: dict[str, Any], chantier: dict[str, Any], marque: str, **champs: Any) -> dict[str, Any]:
    return {
        "nomPrenom": "Cycle Essai",
        "cin": f"CY{marque}",
        "dateNaissance": "1990-01-02",
        "dateEmbauche": "2024-01-02",
        "fonctionId": fonction["id"],
        "chantierId": chantier["id"],
        "salaire": 4000,
        "typeSalaire": "MENSUEL",
        **champs,
    }


def _fiches(plateforme: Plateforme, cin: str) -> list[tuple[Any, ...]]:
    with plateforme.moteur.connect() as c:
        return [
            tuple(ligne)
            for ligne in c.execute(
                text("SELECT date_embauche, salaire, type_salaire, statut FROM employe WHERE cin = :cin"),
                {"cin": cin},
            )
        ]


def _fermer(plateforme: Plateforme, entetes: dict[str, str], chantier: dict[str, Any]) -> None:
    reponse = plateforme.client.put(
        f"/chantiers/{chantier['id']}/statut", headers=entetes, json={"actif": False, "version": chantier["version"]}
    )
    assert reponse.status_code == 200, reponse.text


def test_creer_enregistre_l_embauche_et_supprimer_retire_la_fiche(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque))
    assert cree.status_code == 201, cree.text
    assert _fiches(plateforme, f"CY{marque}") == [(date(2024, 1, 2), 4000, "MENSUEL", "ACTIF")]

    assert plateforme.client.delete(f"/employees/{cree.json()['id']}", headers=entetes).status_code == 204
    assert _fiches(plateforme, f"CY{marque}") == []


def test_supprimer_refuse_un_historique_et_detache_le_compte_d_une_fiche_creee_par_erreur(
    plateforme: Plateforme, connecter: Any, creer_utilisateur: Any
) -> None:
    """KAN-330 : le bilan est lu avant la confirmation ; une sortie interdit la suppression ; un compte se détache."""
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()
    compte, _ = creer_utilisateur(prefixe="erreur")
    with plateforme.moteur.begin() as c:
        c.execute(text("UPDATE utilisateur SET employee_id = :e WHERE id = :u"), {"e": cree["id"], "u": compte})

    bilan = plateforme.client.get(f"/employees/{cree['id']}/suppression", headers=entetes)
    assert bilan.status_code == 200, bilan.text
    assert (bilan.json()["supprimable"], bilan.json()["bulletins"], len(bilan.json()["comptes"])) == (True, 0, 1)

    assert plateforme.client.delete(f"/employees/{cree['id']}", headers=entetes).status_code == 204
    with plateforme.moteur.connect() as c:
        lie = c.execute(text("SELECT employee_id FROM utilisateur WHERE id = :u"), {"u": compte}).scalar_one()
    assert lie is None  # le compte reste, sans employé

    autre = plateforme.client.post(
        "/employees", headers=entetes, json=_corps(fonction, chantier, marque, cin=f"CZ{marque}")
    ).json()
    sortie = plateforme.client.post(
        f"/employees/{autre['id']}/sortie",
        headers=entetes,
        json={"version": autre["version"], "periode": "2024-06", "motif": "Abandon"},
    )
    assert sortie.status_code == 200, sortie.text
    bilan = plateforme.client.get(f"/employees/{autre['id']}/suppression", headers=entetes).json()
    assert (bilan["supprimable"], bilan["sorties"], bilan["statut"]) == (False, 1, "INACTIF")
    refus = plateforme.client.delete(f"/employees/{autre['id']}", headers=entetes)
    assert refus.status_code == 409
    assert "1 sortie" in refus.json()["message"] and "INACTIF" not in refus.json()["message"]


def test_salaire_type_date_future_et_age_minimum_sont_refuses(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    corps = _corps(fonction, chantier, marque)
    demain = (date.today() + timedelta(days=1)).isoformat()
    refus = [
        {k: v for k, v in corps.items() if k != "salaire"},  # un type sans salaire
        {**corps, "salaire": 0},
        {**corps, "dateEmbauche": demain},
        {**corps, "dateNaissance": "2009-01-03"},
    ]
    for demande in refus:
        reponse = plateforme.client.post("/employees", headers=entetes, json=demande)
        assert reponse.status_code == 400, reponse.text
    assert _fiches(plateforme, f"CY{marque}") == []


def test_un_mineur_exige_une_confirmation(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    corps = _corps(fonction, chantier, marque, dateNaissance="2008-01-02")
    refus = plateforme.client.post("/employees", headers=entetes, json=corps)
    accepte = plateforme.client.post("/employees", headers=entetes, json={**corps, "confirmerMineur": True})
    assert refus.status_code == 409, refus.text
    assert accepte.status_code == 201, accepte.text


def test_modifier_une_date_applique_la_regle_d_age(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()

    def modifier(**champs: Any) -> Any:
        corps = {"version": cree["version"], **champs}
        return plateforme.client.put(f"/employees/{cree['id']}", headers=entetes, json=corps)

    trop_jeune = modifier(dateNaissance="2012-01-02")
    mineur = modifier(dateNaissance="2008-01-02")
    confirme = modifier(dateNaissance="2008-01-02", confirmerMineur=True)

    assert trop_jeune.status_code == 400, trop_jeune.text
    assert mineur.status_code == 409, mineur.text
    assert confirme.status_code == 200, confirme.text


def test_un_chantier_cloture_est_reactive_seulement_sur_demande(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    _fermer(plateforme, entetes, chantier)
    corps = _corps(fonction, chantier, marque)
    refus = plateforme.client.post("/employees", headers=entetes, json=corps)
    accepte = plateforme.client.post("/employees", headers=entetes, json={**corps, "reactiverChantier": True})
    assert refus.status_code == 409, refus.text
    assert accepte.status_code == 201, accepte.text
    assert plateforme.client.get(f"/chantiers/{chantier['id']}", headers=entetes).json()["actif"] is True


def test_remplacer_le_cin_demande_une_confirmation(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()
    corps = {"version": cree["version"], "cin": f"CZ{marque}"}

    refus = plateforme.client.put(f"/employees/{cree['id']}", headers=entetes, json=corps)
    accepte = plateforme.client.put(f"/employees/{cree['id']}", headers=entetes, json={**corps, "confirmerCin": True})

    assert refus.status_code == 409, refus.text
    assert accepte.status_code == 200, accepte.text
    assert accepte.json()["cin"] == f"CZ{marque}"


def test_changer_ou_effacer_le_matricule_cnss_demande_une_confirmation(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    corps = _corps(fonction, chantier, marque) | {"matriculeCnss": f"8{uuid4().int % 10**8}"}
    cree = plateforme.client.post("/employees", headers=entetes, json=corps).json()
    efface = {"version": cree["version"], "matriculeCnss": None}

    refus = plateforme.client.put(f"/employees/{cree['id']}", headers=entetes, json=efface)
    accepte = plateforme.client.put(
        f"/employees/{cree['id']}", headers=entetes, json={**efface, "confirmerMatriculeCnss": True}
    )

    assert refus.status_code == 409, refus.text
    assert accepte.status_code == 200, accepte.text
    assert accepte.json()["matriculeCnss"] is None


def test_la_recherche_par_matricule_retrouve_le_seul_titulaire(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    matricule = f"7{uuid4().int % 10**8}"
    corps = _corps(fonction, chantier, marque) | {"matriculeCnss": matricule}
    cree = plateforme.client.post("/employees", headers=entetes, json=corps).json()

    page = plateforme.client.post("/employees/search", headers=entetes, json={"matriculeCnss": matricule}).json()

    assert [x["id"] for x in page["content"]] == [cree["id"]]


def test_une_date_d_embauche_future_est_refusee_a_la_modification(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()
    corps = {"version": cree["version"], "dateEmbauche": "2999-01-01"}

    refus = plateforme.client.put(f"/employees/{cree['id']}", headers=entetes, json=corps)

    assert refus.status_code == 400, refus.text


def _mois_courant() -> str:
    return date.today().strftime("%Y-%m")


def test_la_sortie_cloture_la_periode_puis_s_annule(
    plateforme: Plateforme, connecter: Any, creer_utilisateur: Any
) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()
    compte, _ = creer_utilisateur(prefixe="sortie")
    with plateforme.moteur.begin() as c:
        c.execute(text("UPDATE utilisateur SET employee_id = :e WHERE id = :u"), {"e": cree["id"], "u": compte})

    def actif() -> bool:
        with plateforme.moteur.connect() as c:
            return c.execute(text("SELECT actif FROM utilisateur WHERE id = :u"), {"u": compte}).scalar_one()

    sortie = plateforme.client.post(
        f"/employees/{cree['id']}/sortie",
        headers=entetes,
        json={"version": cree["version"], "periode": _mois_courant(), "motif": "Abandon"},
    )
    assert sortie.status_code == 200, sortie.text
    sorti = sortie.json()["employe"]
    assert (sorti["statut"], sorti["chantier"], len(sortie.json()["comptes"])) == ("INACTIF", None, 1)
    assert actif() is False
    with plateforme.moteur.connect() as c:
        ligne = c.execute(
            text("SELECT motif, date_embauche, chantier_id FROM employe_sortie WHERE employee_id = :e"),
            {"e": cree["id"]},
        ).one()
    assert tuple(ligne) == ("Abandon", date(2024, 1, 2), chantier["id"])

    modifier = plateforme.client.put(
        f"/employees/{cree['id']}", headers=entetes, json={"version": sorti["version"], "statut": "ACTIF"}
    )
    assert modifier.status_code == 400, modifier.text

    annulee = plateforme.client.post(
        f"/employees/{cree['id']}/sortie/annulation", headers=entetes, json={"version": sorti["version"]}
    )
    assert annulee.status_code == 200, annulee.text
    retour = annulee.json()["employe"]
    assert (retour["statut"], retour["chantier"]["id"]) == ("ACTIF", chantier["id"])
    assert retour["dateEmbauche"] == "2024-01-02"
    assert actif() is True


def test_la_sortie_respecte_ses_bornes_et_son_motif(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()

    def sortir(**champs: Any) -> Any:
        corps = {"version": cree["version"], "periode": _mois_courant(), "motif": "Abandon", **champs}
        return plateforme.client.post(f"/employees/{cree['id']}/sortie", headers=entetes, json=corps)

    assert sortir(periode="2999-01").status_code == 400  # futur
    assert sortir(periode="2023-12").status_code == 400  # avant l'embauche
    assert sortir(motif="Autre").status_code == 400  # seuls STC et Abandon existent
    assert sortir(motif="Démission").status_code == 400
    assert sortir(motif=None).status_code == 400  # le motif est obligatoire
    accepte = sortir(motif="STC")
    assert accepte.status_code == 200, accepte.text
    with plateforme.moteur.connect() as c:
        motif = c.execute(text("SELECT motif FROM employe_sortie WHERE employee_id = :e"), {"e": cree["id"]})
        assert motif.scalar_one() == "STC"


def test_reembaucher_ouvre_une_nouvelle_periode_et_garde_l_ancienne_sortie(
    plateforme: Plateforme, connecter: Any, creer_utilisateur: Any
) -> None:
    """KAN-329 : date après la sortie, affectation d'avant prérempli, compte réactivé seulement sur demande."""
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()
    compte, _ = creer_utilisateur(prefixe="retour")
    with plateforme.moteur.begin() as c:
        c.execute(text("UPDATE utilisateur SET employee_id = :e WHERE id = :u"), {"e": cree["id"], "u": compte})
    sortie = plateforme.client.post(
        f"/employees/{cree['id']}/sortie",
        headers=entetes,
        json={"version": cree["version"], "periode": "2024-06", "motif": "Abandon"},
    )
    assert sortie.status_code == 200, sortie.text
    sorti = sortie.json()["employe"]

    preparation = plateforme.client.get(f"/employees/{cree['id']}/reembauche", headers=entetes)
    assert preparation.status_code == 200, preparation.text
    assert preparation.json() | {"comptes": None} == {
        "periodeSortie": "2024-06",
        "motifSortie": "Abandon",
        "dateEmbaucheMinimale": "2024-07-01",
        "fonctionId": fonction["id"],
        "chantierId": chantier["id"],
        "equipeId": None,
        "salaire": 4000,
        "comptes": None,
    }
    assert len(preparation.json()["comptes"]) == 1

    def reembaucher(**champs: Any) -> Any:
        corps = {
            "version": sorti["version"],
            "dateEmbauche": "2024-09-01",
            "fonctionId": fonction["id"],
            "chantierId": chantier["id"],
            **champs,
        }
        return plateforme.client.post(f"/employees/{cree['id']}/reembauche", headers=entetes, json=corps)

    meme_mois = reembaucher(dateEmbauche="2024-06-20")
    assert meme_mois.status_code == 400 and "Annuler la sortie" in meme_mois.json()["message"]
    assert reembaucher(dateEmbauche="2999-01-01").status_code == 400  # future

    accepte = reembaucher()
    assert accepte.status_code == 200, accepte.text
    employe = accepte.json()["employe"]
    assert (employe["statut"], employe["dateEmbauche"], employe["chantier"]["id"]) == (
        "ACTIF",
        "2024-09-01",
        chantier["id"],
    )
    assert accepte.json()["comptes"] == []
    with plateforme.moteur.connect() as c:
        actif = c.execute(text("SELECT actif FROM utilisateur WHERE id = :u"), {"u": compte}).scalar_one()
        sorties = c.execute(
            text("SELECT periode, date_embauche FROM employe_sortie WHERE employee_id = :e"), {"e": cree["id"]}
        ).all()
        journal = c.execute(
            text(
                "SELECT count(*) FROM audit_journal WHERE action = 'EMPLOYE_REEMBAUCHE' "
                "AND resultat = 'SUCCES' AND entite_id = :e"
            ),
            {"e": cree["id"]},
        ).scalar_one()
    assert actif is False  # pas réactivé d'office
    assert [tuple(x) for x in sorties] == [(202406, date(2024, 1, 2))]  # l'ancienne période reste
    assert journal == 1
    deja = reembaucher(version=employe["version"])
    assert deja.status_code == 400  # déjà en poste

    periodes = plateforme.client.get(f"/employees/{cree['id']}/periodes", headers=entetes)
    assert periodes.status_code == 200, periodes.text
    assert [
        (p["numero"], p["dateEmbauche"], p["sortie"], p["motif"], p["enCours"], p["chantier"]) for p in periodes.json()
    ] == [
        (1, "2024-01-02", "2024-06", "Abandon", False, chantier["code"]),
        (2, "2024-09-01", None, None, True, chantier["code"]),
    ]
    assert periodes.json()[0]["dureeMois"] == 5
    cycles = plateforme.client.post("/employees/cycles", headers=entetes, json={})
    assert cycles.status_code == 200, cycles.text
    siennes = [ligne for ligne in cycles.json() if ligne["employeId"] == cree["id"]]
    assert [(x["cin"], x["nombrePeriodes"], x["numero"]) for x in siennes] == [
        (employe["cin"], 2, 1),
        (employe["cin"], 2, 2),
    ]

    def lignes(**filtres: Any) -> list[int]:
        trouvees = plateforme.client.post("/employees/cycles", headers=entetes, json=filtres).json()
        return [x["numero"] for x in trouvees if x["employeId"] == cree["id"]]

    assert lignes(cin=employe["cin"], reembauches=True, situation="TERMINEE") == [1]
    assert lignes(chantierIds=[chantier["id"]], fonctionIds=[fonction["id"]], equipeIds=[0]) == [1, 2]
    assert lignes(chantierIds=[0]) == []
    assert lignes(situation="EN_COURS") == [2]
    assert lignes(situation="A_VERIFIER") == []
    export = plateforme.client.post("/employees/cycles/export", headers=entetes, json={"cin": employe["cin"]})
    assert export.status_code == 200, export.text
    feuille = load_workbook(BytesIO(export.content)).active
    assert feuille is not None
    assert [(r[1].value, r[2].value, r[10].value) for r in feuille.iter_rows(min_row=2)] == [
        (employe["cin"], 1, "Terminée"),
        (employe["cin"], 2, "En cours"),
    ]
    assert plateforme.client.get("/employees/999999999/periodes", headers=entetes).status_code == 404


def test_au_retour_la_cnss_est_a_redeclarer_sans_bloquer_la_reembauche(plateforme: Plateforme, connecter: Any) -> None:
    """KAN-343 : le numéro est gardé, la date d'avant la sortie ne vaut plus ; seule l'attestation attend."""
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    matricule = f"8{uuid4().int % 10**8}"
    corps = _corps(fonction, chantier, marque, matriculeCnss=matricule, dateDeclarationCnss="2024-01-05")
    cree = plateforme.client.post("/employees", headers=entetes, json=corps).json()
    url = f"/employees/{cree['id']}"

    def liste() -> list[str]:
        trouves = plateforme.client.post(
            "/employees/search", headers=entetes, json={"cin": cree["cin"], "cnssADeclarer": True}
        ).json()["content"]
        return [x["cin"] for x in trouves]

    def attester() -> Any:
        return plateforme.client.post(f"{url}/attestation-travail", headers=entetes, json={"civilite": "MONSIEUR"})

    assert (cree["cnssARedeclarer"], liste()) == (False, [])
    sortie = plateforme.client.post(
        f"{url}/sortie",
        headers=entetes,
        json={"version": cree["version"], "periode": "2024-06", "motif": "Abandon"},
    )
    assert sortie.status_code == 200, sortie.text
    sorti = sortie.json()["employe"]
    retour = {
        "version": sorti["version"],
        "dateEmbauche": "2024-09-01",
        "fonctionId": fonction["id"],
        "chantierId": chantier["id"],
    }
    perimee = plateforme.client.post(
        f"{url}/reembauche", headers=entetes, json=retour | {"dateDeclarationCnss": "2024-06-30"}
    )
    # KAN-351 : une déclaration d'avant la nouvelle embauche (donc d'avant le départ) est refusée.
    assert perimee.status_code == 400 and "précéder la date d'embauche" in perimee.json()["message"], perimee.text

    revenu = plateforme.client.post(f"{url}/reembauche", headers=entetes, json=retour).json()["employe"]
    assert (revenu["cnssARedeclarer"], revenu["matriculeCnss"], revenu["dateDeclarationCnss"]) == (
        True,
        matricule,
        "2024-01-05",
    )
    assert liste() == [cree["cin"]]
    refus = attester()
    assert refus.status_code == 400 and "avant son retour" in refus.text, refus.text
    export = plateforme.client.post("/employees/cnss-a-declarer/export", headers=entetes, json={"cin": cree["cin"]})
    lignes = list(load_workbook(BytesIO(export.content)).worksheets[0].iter_rows(values_only=True))
    assert [ligne[1] for ligne in lignes[1:]] == [cree["cin"]]

    declare = plateforme.client.put(
        url, headers=entetes, json={"version": revenu["version"], "dateDeclarationCnss": "2024-09-03"}
    )
    assert declare.status_code == 200, declare.text
    assert (declare.json()["cnssARedeclarer"], liste()) == (False, [])
    assert attester().status_code == 200
    # KAN-351 : chaque période garde sa déclaration ; la première reste sur le départ qui l'a close.
    periodes = plateforme.client.get(f"{url}/periodes", headers=entetes).json()
    assert [p["dateDeclarationCnss"] for p in periodes] == ["2024-01-05", "2024-09-03"]
    cycles = plateforme.client.post("/employees/cycles", headers=entetes, json={"cin": cree["cin"]}).json()
    assert [c["dateDeclarationCnss"] for c in cycles] == ["2024-01-05", "2024-09-03"]
    with plateforme.moteur.connect() as c:
        gardee = c.execute(
            text("SELECT date_declaration_cnss FROM employe_sortie WHERE employee_id = :i"), {"i": cree["id"]}
        ).scalar_one()
    assert gardee == date(2024, 1, 5)


def test_une_declaration_cnss_ne_precede_jamais_l_embauche(plateforme: Plateforme, connecter: Any) -> None:
    """KAN-351 : on recrute d'abord, on déclare ensuite, à la création, à la modification et au retour."""
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    matricule = f"6{uuid4().int % 10**8}"
    avant = _corps(fonction, chantier, marque, matriculeCnss=matricule, dateDeclarationCnss="2024-01-01")
    refus = plateforme.client.post("/employees", headers=entetes, json=avant)
    assert refus.status_code == 400 and "précéder la date d'embauche" in refus.text, refus.text

    cree = plateforme.client.post("/employees", headers=entetes, json=avant | {"dateDeclarationCnss": "2024-01-02"})
    assert cree.status_code == 201, cree.text
    fiche = cree.json()
    url = f"/employees/{fiche['id']}"
    assert (fiche["cnssADeclarer"], fiche["cnssARedeclarer"]) == (False, False)

    for corps in ({"dateDeclarationCnss": "2023-12-31"}, {"dateEmbauche": "2024-01-10"}):
        refus = plateforme.client.put(url, headers=entetes, json={"version": fiche["version"]} | corps)
        assert refus.status_code == 400 and "précéder la date d'embauche" in refus.text, refus.text
    ensemble = {"version": fiche["version"], "dateEmbauche": "2024-01-10", "dateDeclarationCnss": "2024-01-12"}
    accepte = plateforme.client.put(url, headers=entetes, json=ensemble)
    assert accepte.status_code == 200, accepte.text

    sorti = plateforme.client.post(
        f"{url}/sortie",
        headers=entetes,
        json={"version": accepte.json()["version"], "periode": "2024-06", "motif": "STC"},
    ).json()["employe"]
    retour = {
        "version": sorti["version"],
        "dateEmbauche": "2024-09-10",
        "fonctionId": fonction["id"],
        "chantierId": chantier["id"],
        "dateDeclarationCnss": "2024-09-03",
    }
    refus = plateforme.client.post(f"{url}/reembauche", headers=entetes, json=retour)
    assert refus.status_code == 400 and "précéder la date d'embauche" in refus.text, refus.text


def test_jamais_declare_a_la_cnss_est_a_declarer(plateforme: Plateforme, connecter: Any) -> None:
    """Décision du 2026-12-15 : sans date de déclaration, un employé en poste est « à déclarer », même jamais sorti."""
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()

    def liste() -> list[str]:
        trouves = plateforme.client.post(
            "/employees/search", headers=entetes, json={"cin": cree["cin"], "cnssADeclarer": True}
        ).json()["content"]
        return [x["cin"] for x in trouves]

    assert liste() == [cree["cin"]]
    assert (cree["cnssADeclarer"], cree["cnssARedeclarer"]) == (True, False)
    export = plateforme.client.post("/employees/cnss-a-declarer/export", headers=entetes, json={"cin": cree["cin"]})
    lignes = list(load_workbook(BytesIO(export.content)).worksheets[0].iter_rows(values_only=True))
    assert [ligne[1] for ligne in lignes[1:]] == [cree["cin"]]

    corps = {
        "version": cree["version"],
        "matriculeCnss": f"7{uuid4().int % 10**8}",
        "dateDeclarationCnss": "2024-01-05",
    }
    declare = plateforme.client.put(f"/employees/{cree['id']}", headers=entetes, json=corps)
    assert declare.status_code == 200, declare.text
    assert liste() == []


def test_affecter_a_un_chantier_cloture_demande_la_reactivation(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    _, _, ferme, _ = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()
    _fermer(plateforme, entetes, ferme)
    corps = {"version": cree["version"], "chantierId": ferme["id"]}

    refus = plateforme.client.put(f"/employees/{cree['id']}", headers=entetes, json=corps)
    accepte = plateforme.client.put(
        f"/employees/{cree['id']}", headers=entetes, json={**corps, "reactiverChantier": True}
    )

    assert refus.status_code == 409, refus.text
    assert accepte.status_code == 200, accepte.text
    assert plateforme.client.get(f"/chantiers/{ferme['id']}", headers=entetes).json()["actif"] is True


def test_l_import_reactive_le_chantier_et_demande_la_confirmation_des_mineurs(
    plateforme: Plateforme, connecter: Any
) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    _fermer(plateforme, entetes, chantier)
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    feuille.append([*ENTETES_IMPORT])
    commun = [fonction["abreviation"], chantier["code"]]
    feuille.append([date(2024, 1, 2), "Majeur", f"IA{marque}", *commun, date(1990, 1, 2), 120])
    feuille.append([date(2024, 1, 2), "Mineur", f"JB{marque}", *commun, date(2008, 1, 2), 4000])
    flux = BytesIO()
    classeur.save(flux)

    def importer(parametres: str) -> Any:
        return plateforme.client.post(
            f"/employees/import{parametres}", headers=entetes, files={"file": ("e.xlsx", flux.getvalue(), XLSX)}
        )

    analyse = plateforme.client.post(
        "/employees/import/analyse", headers=entetes, files={"file": ("e.xlsx", flux.getvalue(), XLSX)}
    ).json()
    assert analyse["chantiersAReactiver"] == [chantier["code"]]
    assert [x["nomPrenom"] for x in analyse["mineurs"]] == ["Mineur"]
    assert _fiches(plateforme, f"IA{marque}") == [], "la vérification n'écrit rien"

    # Le chantier clôturé est réactivé d'office ; le mineur non confirmé est ignoré, sans bloquer le majeur.
    premier = importer("")
    assert premier.status_code == 200, premier.text
    assert premier.json()["chantiersReactives"] == [chantier["code"]]
    assert [x["code"] for x in premier.json()["lignesIgnorees"]] == ["MINEUR"]
    assert _fiches(plateforme, f"IA{marque}") == [(date(2024, 1, 2), 120, "JOURNALIER", "ACTIF")]
    assert _fiches(plateforme, f"JB{marque}") == []

    accepte = importer("?confirmerMineurs=true")
    assert accepte.status_code == 200, accepte.text
    assert (accepte.json()["crees"], accepte.json()["inchanges"]) == (1, 1)
    assert _fiches(plateforme, f"JB{marque}") == [(date(2024, 1, 2), 4000, "MENSUEL", "ACTIF")]


def test_l_import_reembauche_l_ancien_met_a_jour_l_employe_en_poste_et_cree_le_chantier(
    plateforme: Plateforme, connecter: Any
) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    en_poste = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()
    ancien = plateforme.client.post(
        "/employees", headers=entetes, json=_corps(fonction, chantier, marque, cin=f"AN{marque}")
    ).json()
    sortie = plateforme.client.post(
        f"/employees/{ancien['id']}/sortie",
        headers=entetes,
        json={"version": ancien["version"], "periode": "2024-06", "motif": "Abandon"},
    )
    assert sortie.status_code == 200, sortie.text
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    feuille.append([*ENTETES_IMPORT])
    nouveau_site = f"NV-{marque}"
    feuille.append(
        [
            date(2024, 1, 2),
            "Cycle Essai",
            f"CY{marque}",
            fonction["abreviation"],
            nouveau_site,
            date(1990, 1, 2),
            5000,
            None,
        ]
    )
    feuille.append(
        [
            date(2024, 6, 1),
            "Cycle Essai",
            f"AN{marque}",
            fonction["abreviation"],
            chantier["code"],
            date(1990, 1, 2),
            None,
            None,
        ]
    )
    feuille.append(
        [
            date(2024, 8, 1),
            "Cycle Essai",
            f"AN{marque}",
            fonction["abreviation"],
            chantier["code"],
            date(1990, 1, 2),
            None,
            None,
        ]
    )
    flux = BytesIO()
    classeur.save(flux)

    analyse = plateforme.client.post(
        "/employees/import/analyse", headers=entetes, files={"file": ("e.xlsx", flux.getvalue(), XLSX)}
    ).json()
    assert analyse["chantiersACreer"] == [nouveau_site]
    assert analyse["misesAJour"][0]["chantierACreer"] == nouveau_site
    assert [(c["champ"], c["apres"]) for c in analyse["misesAJour"][0]["changements"]] == [
        ("Chantier", nouveau_site),
    ]
    assert [(c["champ"], c["avant"], c["apres"]) for c in analyse["conserves"][0]["changements"]] == [
        ("Salaire", "4 000", "5 000"),
    ], "la paie gagne : le salaire de la fiche reste (KAN-352)"
    # Même mois que la sortie : refusé avec sa raison ; la ligne suivante (août) réembauche.
    assert analyse["lignesIgnorees"][0]["numeroLigne"] == 3
    assert "après 06/2024" in analyse["lignesIgnorees"][0]["raison"]
    assert [(r["employeId"], r["periodeSortie"]) for r in analyse["retours"]] == [(ancien["id"], 202406)]

    reponse = _importer(plateforme, entetes, classeur, creerChantiers=[nouveau_site])

    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()
    assert (corps["reembauches"], corps["misAJour"], corps["chantiersCrees"]) == (1, 1, [nouveau_site])
    assert _fiches(plateforme, f"AN{marque}") == [(date(2024, 8, 1), 4000, "MENSUEL", "ACTIF")]
    assert _fiches(plateforme, f"CY{marque}") == [(date(2024, 1, 2), 4000, "MENSUEL", "ACTIF")]
    fiche = plateforme.client.get(f"/employees/{en_poste['id']}", headers=entetes).json()
    assert fiche["chantier"]["code"] == nouveau_site
    journal = _journal(plateforme)
    assert journal["perimetre"]["reembauches"] == [ancien["id"]]
    assert journal["perimetre"]["misAJour"] == [en_poste["id"]]


def _importer(
    plateforme: Plateforme, entetes: dict[str, str], classeur: Any, chemin: str = "", **confirmations: list[str]
) -> Any:
    flux = BytesIO()
    classeur.save(flux)
    return plateforme.client.post(
        f"/employees/import{chemin}",
        headers=entetes,
        files={"file": ("fiches.xlsx", flux.getvalue(), XLSX)},
        data=confirmations,
    )


def _classeur(*lignes: list[Any], entete: Any = ENTETES_IMPORT) -> Any:
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    for ligne in ([*entete], *lignes):
        feuille.append(ligne)
    return classeur


def test_une_fonction_ou_un_chantier_inconnu_n_est_cree_que_confirme(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    voulue, faute, site = f"Voulue {marque}", f"Faute {marque}", f"ST-{marque}"
    ne = date(1990, 1, 2)
    classeur = _classeur(
        [date(2024, 1, 2), "Fonction Voulue", f"RA{marque}", voulue, chantier["code"], ne, 4000],
        [date(2024, 1, 2), "Fonction Fautive", f"SB{marque}", faute, chantier["code"], ne, 4000],
        [date(2024, 1, 2), "Deux Inconnus", f"TC{marque}", voulue, site, ne, 4000],
        [date(2024, 1, 2), "Tout Connu", f"VD{marque}", fonction["abreviation"], chantier["code"], ne, 4000],
    )

    rien = _importer(plateforme, entetes, classeur).json()
    assert (rien["crees"], rien["fonctionsCreees"], rien["chantiersCrees"]) == (1, [], [])
    assert {x["code"] for x in rien["lignesIgnorees"]} == {"REFERENCE"}
    assert rien["lignesIgnorees"][2]["raison"] == (
        f"Création non confirmée : fonction « {voulue} », chantier « {site} »"
    )

    # La casse ne compte pas ; la ligne dont le chantier reste à confirmer ne crée rien.
    partiel = _importer(plateforme, entetes, classeur, creerFonctions=[voulue.upper()]).json()
    assert (partiel["crees"], partiel["fonctionsCreees"], partiel["chantiersCrees"]) == (1, [voulue], [])
    assert [x["cin"] for x in partiel["lignesIgnorees"]] == [f"SB{marque}", f"TC{marque}"]

    complet = _importer(plateforme, entetes, classeur, creerChantiers=[site]).json()
    assert (complet["crees"], complet["fonctionsCreees"], complet["chantiersCrees"]) == (1, [], [site])
    assert _fiches(plateforme, f"SB{marque}") == []


def test_pour_un_employe_en_poste_la_paie_gagne_et_un_salaire_vide_se_complete(
    plateforme: Plateforme, connecter: Any
) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    corps = _corps(fonction, chantier, marque)
    sans_salaire = {k: v for k, v in corps.items() if k not in ("salaire", "typeSalaire")} | {"cin": f"SV{marque}"}
    paye = plateforme.client.post("/employees", headers=entetes, json=corps).json()
    assert plateforme.client.post("/employees", headers=entetes, json=sans_salaire).status_code == 201
    inconnue = f"Autre {marque}"
    commun = [inconnue, chantier["code"], date(1990, 1, 2)]
    classeur = _classeur(
        [date(2024, 1, 2), corps["nomPrenom"], corps["cin"], *commun, 120],
        [date(2024, 1, 2), corps["nomPrenom"], f"SV{marque}", *commun, 120],
    )

    reponse = _importer(plateforme, entetes, classeur).json()

    # La fonction inconnue n'est ni reprise ni à confirmer : elle ne concerne que des employés en poste.
    assert (reponse["misAJour"], reponse["inchanges"], reponse["ignores"]) == (1, 1, 0), reponse
    fiche = plateforme.client.get(f"/employees/{paye['id']}", headers=entetes).json()
    assert (fiche["fonction"]["id"], fiche["salaire"]) == (fonction["id"], corps["salaire"])
    assert _fiches(plateforme, f"SV{marque}") == [(date(2024, 1, 2), 120, "JOURNALIER", "ACTIF")]


def test_le_type_de_salaire_d_un_ancien_modele_n_est_pas_lu(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    ligne = [date(2024, 1, 2), "Ancien Modele", f"AM{marque}", fonction["abreviation"], chantier["code"]]
    classeur = _classeur([*ligne, date(1990, 1, 2), 120, "Mensuel"], entete=[*ENTETES_IMPORT, "Type de salaire"])

    reponse = _importer(plateforme, entetes, classeur)

    assert reponse.status_code == 200, reponse.text
    assert _fiches(plateforme, f"AM{marque}") == [(date(2024, 1, 2), 120, "JOURNALIER", "ACTIF")]


def _journal(plateforme: Plateforme) -> Any:
    with plateforme.moteur.connect() as c:
        requete = text(
            "SELECT resultat, nombre_elements, perimetre FROM audit_journal "
            "WHERE action = 'EMPLOYE_IMPORT' ORDER BY id DESC LIMIT 1"
        )
        return c.execute(requete).mappings().one()


def test_le_modele_rempli_s_importe_et_s_inscrit_au_journal(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    modele = plateforme.client.get("/employees/import/modele", headers=entetes)
    classeur = load_workbook(BytesIO(modele.content))
    listes = classeur["Listes"]
    assert fonction["abreviation"] in [c.value for c in listes["A"]]
    assert chantier["code"] in [c.value for c in listes["B"]]
    classeur.active = 1  # la feuille affichée à l'enregistrement ne change pas celle qui est lue
    ligne = [date(2024, 1, 2), "Modele", f"MD{marque}", fonction["abreviation"], chantier["code"], date(1990, 1, 2)]
    classeur["Employés"].append([*ligne, 4500.6])

    reponse = _importer(plateforme, entetes, classeur)

    assert reponse.status_code == 200, reponse.text
    assert _fiches(plateforme, f"MD{marque}") == [(date(2024, 1, 2), 4501, "MENSUEL", "ACTIF")]
    journal = _journal(plateforme)
    assert (journal["resultat"], journal["nombre_elements"]) == ("SUCCES", 1)
    assert (journal["perimetre"]["fichierNom"], journal["perimetre"]["totalLignes"]) == ("fiches.xlsx", 1)

    deja = _importer(plateforme, entetes, classeur)  # le même fichier : la fiche est déjà à jour
    assert deja.status_code == 200, deja.text
    assert (deja.json()["crees"], deja.json()["inchanges"]) == (0, 1)
    journal = _journal(plateforme)
    assert (journal["resultat"], journal["nombre_elements"]) == ("SUCCES", 0)


def test_le_salaire_a_decimales_est_arrondi_comme_a_l_import(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    corps = _corps(fonction, chantier, marque, salaire=4500.6)
    cree = plateforme.client.post("/employees", headers=entetes, json=corps)
    assert cree.status_code == 201, cree.text
    assert cree.json()["salaire"] == 4501


def test_des_entetes_deplaces_ou_en_trop_refusent_le_fichier(plateforme: Plateforme, connecter: Any) -> None:
    entetes, _, _, _ = _jeu(plateforme, connecter)
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    colonnes = [*ENTETES_IMPORT, "Équipe"]
    colonnes[1], colonnes[2] = colonnes[2], colonnes[1]
    feuille.append(colonnes)

    reponse = _importer(plateforme, entetes, classeur)

    assert reponse.status_code == 400, reponse.text
    message = reponse.json()["message"]
    assert "colonne B : « CIN » au lieu de « Nom & prénom »" in message
    assert "colonne H « Équipe » en trop" in message


def test_l_import_distingue_l_ancien_employe_de_celui_en_poste(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    for prefixe in ("PO", "SA"):
        corps = _corps(fonction, chantier, marque, cin=f"{prefixe}{marque}")
        assert plateforme.client.post("/employees", headers=entetes, json=corps).status_code == 201
    with plateforme.moteur.begin() as c:
        c.execute(
            text("UPDATE employe SET statut = 'INACTIF', chantier_id = NULL, equipe_id = NULL WHERE cin = :cin"),
            {"cin": f"SA{marque}"},
        )
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    feuille.append([*ENTETES_IMPORT])
    for prefixe in ("PO", "SA"):
        ligne = [date(2024, 1, 2), "Connu", f"{prefixe}{marque}", fonction["abreviation"], chantier["code"]]
        feuille.append([*ligne, date(1990, 1, 2), 4000])

    reponse = _importer(plateforme, entetes, classeur)

    assert reponse.status_code == 200, reponse.text
    assert (reponse.json()["reembauches"], reponse.json()["misAJour"]) == (1, 1)


def _compte(connecter: Any, creer_utilisateur: Any, marque: str, *refusees: str) -> dict[str, str]:
    nom = f"droits-{marque.lower()}-{len(refusees)}-{uuid4().hex[:4]}"
    _, mot_de_passe = creer_utilisateur(roles=("SYSTEM_ADMIN",), refusees=refusees, username=nom)
    return {"Authorization": f"Bearer {connecter(nom, mot_de_passe)['accessToken']}"}


def test_changer_le_salaire_exige_l_ecriture_de_la_remuneration(
    plateforme: Plateforme, connecter: Any, creer_utilisateur: Any
) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()
    sans_ecriture = _compte(connecter, creer_utilisateur, marque, "EMPLOYEE_REMUNERATION_WRITE")
    corps = _corps(fonction, chantier, marque, version=cree["version"], statut="ACTIF")

    for changement in ({"salaire": 5000}, {"typeSalaire": "JOURNALIER"}, {"salaire": None, "typeSalaire": None}):
        refus = plateforme.client.put(f"/employees/{cree['id']}", headers=sans_ecriture, json={**corps, **changement})
        assert refus.status_code == 403, refus.text
        assert refus.json()["message"] == "Modifier la rémunération demande le droit correspondant."

    inchange = {**corps, "nomPrenom": "Nom Corrige"}
    accepte = plateforme.client.put(f"/employees/{cree['id']}", headers=sans_ecriture, json=inchange)
    assert accepte.status_code == 200, accepte.text
    assert _fiches(plateforme, f"CY{marque}") == [(date(2024, 1, 2), 4000, "MENSUEL", "ACTIF")]

    avec = {**corps, "version": accepte.json()["version"], "salaire": 5000}
    reponse = plateforme.client.put(f"/employees/{cree['id']}", headers=entetes, json=avec)
    assert reponse.status_code == 200, reponse.text
    assert _fiches(plateforme, f"CY{marque}") == [(date(2024, 1, 2), 5000, "MENSUEL", "ACTIF")]


def test_un_salaire_saisi_ne_s_efface_pas(plateforme: Plateforme, connecter: Any) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()

    for valeur in (None, 0):  # 0 est un salaire vide (KAN-363)
        efface = {"version": cree["version"], "salaire": valeur, "typeSalaire": None}
        refus = plateforme.client.put(f"/employees/{cree['id']}", headers=entetes, json=efface)

        assert refus.status_code == 400, refus.text
        assert refus.json()["message"] == "Un salaire saisi ne peut pas être effacé : saisissez le nouveau montant."


def test_chaque_groupe_non_modifiable_est_refuse_et_un_champ_absent_reste_inchange(
    plateforme: Plateforme, connecter: Any, creer_utilisateur: Any
) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()
    cas = (
        ("EMPLOYEE_IDENTITE_WRITE", {"nomPrenom": "Autre Nom"}, "l'identité"),
        ("EMPLOYEE_EMPLOI_WRITE", {"dateEmbauche": "2024-01-03"}, "l'emploi"),
        ("EMPLOYEE_PERSONNEL_WRITE", {"dateNaissance": "1991-01-02"}, "les données personnelles"),
        ("EMPLOYEE_CNSS_WRITE", {"matriculeCnss": "123456"}, "la déclaration CNSS"),
    )
    for refusee, changement, libelle in cas:
        sans = _compte(connecter, creer_utilisateur, marque, refusee)
        refus = plateforme.client.put(
            f"/employees/{cree['id']}", headers=sans, json={"version": cree["version"], **changement}
        )
        assert refus.status_code == 403, (refusee, refus.text)
        assert refus.json()["message"] == f"Modifier {libelle} demande le droit correspondant."
    # Un seul champ envoyé : les autres (salaire compris) restent tels quels.
    seul = plateforme.client.put(
        f"/employees/{cree['id']}", headers=entetes, json={"version": cree["version"], "nomPrenom": "Seul Change"}
    )
    assert seul.status_code == 200, seul.text
    assert (seul.json()["nomPrenom"], seul.json()["salaire"]) == ("Seul Change", 4000)


def test_un_groupe_non_lisible_n_est_envoye_nulle_part(
    plateforme: Plateforme, connecter: Any, creer_utilisateur: Any
) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    corps = _corps(fonction, chantier, marque) | {"matriculeCnss": f"9{uuid4().int % 10**8}"}
    cree = plateforme.client.post("/employees", headers=entetes, json=corps).json()
    lecteur = _compte(
        connecter,
        creer_utilisateur,
        marque,
        "EMPLOYEE_PERSONNEL_READ",
        "EMPLOYEE_REMUNERATION_READ",
        "EMPLOYEE_CNSS_READ",
    )

    fiche = plateforme.client.get(f"/employees/{cree['id']}", headers=lecteur).json()
    liste = plateforme.client.post(
        "/employees/search?sort=salaire,desc", headers=lecteur, json={"cin": f"CY{marque}", "salaireACompleter": False}
    ).json()
    stats = plateforme.client.post("/employees/analytique", headers=lecteur, json={"cin": f"CY{marque}"}).json()

    masques = ("dateNaissance", "salaire", "typeSalaire", "matriculeCnss", "dateDeclarationCnss")
    assert [fiche[c] for c in masques] == [None] * 5
    assert [liste["content"][0][c] for c in masques] == [None] * 5
    assert (stats["ageMoyen"], stats["parAge"]) == (None, [])
    assert fiche["nomPrenom"] == corps["nomPrenom"], "Identité et Emploi viennent avec « Consulter »"


def test_sans_la_remuneration_la_fiche_nait_salaire_a_completer(
    plateforme: Plateforme, connecter: Any, creer_utilisateur: Any
) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    rh = _compte(connecter, creer_utilisateur, marque, "EMPLOYEE_REMUNERATION_READ", "EMPLOYEE_REMUNERATION_WRITE")
    sans_salaire = {k: v for k, v in _corps(fonction, chantier, marque).items() if k not in ("salaire", "typeSalaire")}

    refuse = plateforme.client.post("/employees", headers=rh, json=_corps(fonction, chantier, marque))
    cree = plateforme.client.post("/employees", headers=rh, json=sans_salaire)
    sans_au_gestionnaire = plateforme.client.post(
        "/employees", headers=entetes, json=sans_salaire | {"cin": f"DZ{marque}"}
    )
    a_completer = plateforme.client.post(
        "/employees/search", headers=entetes, json={"cin": f"CY{marque}", "salaireACompleter": True}
    ).json()

    assert refuse.status_code == 403, refuse.text
    assert refuse.json()["message"] == "Fixer le salaire demande le droit de modifier la rémunération."
    assert cree.status_code == 201, cree.text
    assert sans_au_gestionnaire.status_code == 201, "le salaire est facultatif, même avec la rémunération"
    assert [e["id"] for e in a_completer["content"]] == [cree.json()["id"]]

    # Un salaire à 0 manque aussi : la fiche reste signalée, et 0 ne se saisit pas (KAN-363).
    with plateforme.moteur.begin() as c:
        c.execute(text("UPDATE employe SET salaire = 0 WHERE id = :e"), {"e": cree.json()["id"]})
    recherche = {"cin": f"CY{marque}", "salaireACompleter": True}
    a_zero = plateforme.client.post("/employees/search", headers=entetes, json=recherche).json()
    assert [e["id"] for e in a_zero["content"]] == [cree.json()["id"]]
    with plateforme.moteur.begin() as c:
        c.execute(
            text("UPDATE employe SET salaire = NULL, type_salaire = NULL WHERE id = :e"), {"e": cree.json()["id"]}
        )
    assert _fiches(plateforme, f"CY{marque}") == [(date(2024, 1, 2), None, None, "ACTIF")]

    modele = plateforme.client.get("/employees/import/modele", headers=rh)
    entete = [c.value for c in next(load_workbook(BytesIO(modele.content))["Employés"].iter_rows(max_row=1))]
    assert entete == list(ENTETES_IMPORT[:6]), "pas de colonne Salaire pour qui n'écrit pas la rémunération"


def test_la_migration_convertit_les_droits_selon_les_roles(plateforme: Plateforme) -> None:
    with plateforme.moteur.connect() as c:
        lignes = c.execute(
            text("""
            SELECT r.nom, p.code FROM role r JOIN role_permission rp ON rp.role_id = r.id
            JOIN permission p ON p.id = rp.permission_id
            WHERE r.nom IN ('SYSTEM_ADMIN', 'PAIE_MANAGER', 'CHARGE_RH') AND p.code LIKE 'EMPLOYEE%'
              AND p.code NOT LIKE 'EMPLOYEE_BANQUE%'  -- droits de la révision 0027, vérifiés dans test_banque
            """)
        ).all()
        ancienne = c.execute(text("SELECT count(*) FROM permission WHERE code = 'EMPLOYEE_WRITE'")).scalar_one()
    droits: dict[str, set[str]] = {}
    for role, code in lignes:
        droits.setdefault(role, set()).add(code)
    remuneration = {"EMPLOYEE_REMUNERATION_READ", "EMPLOYEE_REMUNERATION_WRITE"}

    assert ancienne == 0
    # Révision 0032 : la CNSS quitte le gestionnaire de paie, la lecture de la sortie ne va pas au chargé RH.
    cnss = {"EMPLOYEE_CNSS_READ", "EMPLOYEE_CNSS_WRITE", "EMPLOYEE_CNSS_IMPORT"}
    assert len(droits["SYSTEM_ADMIN"]) == 18
    assert droits["PAIE_MANAGER"] == droits["SYSTEM_ADMIN"] - {"EMPLOYEE_DELETE"} - cnss
    assert droits["CHARGE_RH"] == droits["SYSTEM_ADMIN"] - {"EMPLOYEE_DELETE", "EMPLOYEE_SORTIE_READ"} - remuneration
    # Entrants, STC / Sortie, Carte et documents administratifs : ouverts aux trois rôles.
    with plateforme.moteur.connect() as c:
        ecrans = (
            c.execute(
                text("""
            SELECT r.nom, count(*) FROM role r JOIN role_permission rp ON rp.role_id = r.id
            JOIN permission p ON p.id = rp.permission_id
            WHERE r.nom IN ('SYSTEM_ADMIN', 'PAIE_MANAGER', 'CHARGE_RH') AND p.code IN (
                'ENTRANT_READ', 'ENTRANT_EXPORT', 'SORTIE_READ', 'SORTIE_EXPORT',
                'CARTE_READ', 'DOCUMENT_ADMIN_EDITER'
            )
            GROUP BY r.nom
            """)
            )
            .tuples()
            .all()
        )
    assert dict(ecrans) == {"SYSTEM_ADMIN": 6, "PAIE_MANAGER": 6, "CHARGE_RH": 6}


def test_un_fichier_sans_colonnes_de_salaire_s_importe_et_garde_les_salaires(
    plateforme: Plateforme, connecter: Any
) -> None:
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    corps = _corps(fonction, chantier, marque)
    assert plateforme.client.post("/employees", headers=entetes, json=corps).status_code == 201
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    feuille.append([*ENTETES_IMPORT[:6]])
    commun = [fonction["abreviation"], chantier["code"], date(1990, 1, 2)]
    feuille.append([date(2024, 1, 2), "Renomme", corps["cin"], *commun])
    feuille.append([date(2024, 1, 2), "Sans Salaire", f"SS{marque}", *commun, 9999])  # sans en-tête : non lu

    reponse = _importer(plateforme, entetes, classeur)

    assert reponse.status_code == 200, reponse.text
    assert (reponse.json()["crees"], reponse.json()["misAJour"]) == (1, 1)
    assert _fiches(plateforme, corps["cin"])[0][1] == corps["salaire"]
    assert _fiches(plateforme, f"SS{marque}")[0][1] is None


def test_modifier_la_fiche_ne_change_pas_le_statut(plateforme: Plateforme, connecter: Any) -> None:
    """Non-régression : l'ancien formulaire « Modifier » pouvait passer un employé INACTIF sans sortie (KAN-346)."""
    entetes, fonction, chantier, marque = _jeu(plateforme, connecter)
    cree = plateforme.client.post("/employees", headers=entetes, json=_corps(fonction, chantier, marque)).json()

    refus = plateforme.client.put(
        f"/employees/{cree['id']}", headers=entetes, json={"version": cree["version"], "statut": "INACTIF"}
    )
    identique = plateforme.client.put(
        f"/employees/{cree['id']}", headers=entetes, json={"version": cree["version"], "statut": cree["statut"]}
    )

    assert refus.status_code == 400, refus.text
    assert identique.status_code == 200, identique.text
    assert _fiches(plateforme, f"CY{marque}")[0][3] == cree["statut"]
