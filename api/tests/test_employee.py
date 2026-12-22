from datetime import date
from io import BytesIO
from typing import Any

from conftest import ADMIN, Plateforme
from openpyxl import Workbook, load_workbook

from staport.domains.employee.modele_fiches import ENTETES_IMPORT


def _auth(connecter: Any) -> dict[str, str]:
    return {"Authorization": f"Bearer {connecter(*ADMIN)['accessToken']}"}


def _xlsx(rows: list[list[Any]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.append([*ENTETES_IMPORT])
    for row in rows:
        sheet.append(row)
    flux = BytesIO()
    workbook.save(flux)
    return flux.getvalue()


def test_import_employee_xlsx_enregistre_les_lignes_valides(plateforme: Plateforme, connecter: Any) -> None:
    headers = _auth(connecter)
    fonction = plateforme.client.post("/functions", headers=headers, json={"abreviation": "Conducteur import"}).json()
    chantier = plateforme.client.post(
        "/chantiers",
        headers=headers,
        json={"code": "IMP-1", "designation": "Chantier import", "nature": "AO", "afficherSurCarte": False},
    ).json()
    assert fonction["id"] and chantier["id"]
    valide = _xlsx([[date(2024, 1, 2), "Ali Import", "CINIMP1", "Conducteur import", "IMP-1", date(1990, 1, 2), 4000]])
    resultat = plateforme.client.post(
        "/employees/import",
        headers=headers,
        files={"file": ("employes.xlsx", valide, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert resultat.status_code == 200, resultat.text
    assert resultat.json()["crees"] == 1
    # KAN-331 : un CIN connu met la fiche à jour, une fonction inconnue confirmée est créée,
    # une ligne invalide est ignorée seule.
    melange = _xlsx(
        [
            [date(2024, 1, 2), "Ali Import Modifie", "CINIMP1", "Conducteur import", "IMP-1", date(1990, 1, 2), 4000],
            [date(2024, 1, 2), "Nouveau", "CINIMP2", "Inconnue IMP", "IMP-1", date(1990, 1, 2), 4000],
            [date(2024, 1, 2), None, "CINIMP3", "Conducteur import", "IMP-1", date(1990, 1, 2), 4000],
        ]
    )
    resultat = plateforme.client.post(
        "/employees/import",
        headers=headers,
        files={"file": ("employes.xlsx", melange, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"creerFonctions": ["inconnue imp"]},
    )
    assert resultat.status_code == 200, resultat.text
    corps = resultat.json()
    assert (corps["crees"], corps["misAJour"], corps["ignores"], corps["totalLignes"]) == (1, 1, 1, 3)
    assert corps["fonctionsCreees"] == ["Inconnue IMP"]
    assert [ligne["numeroLigne"] for ligne in corps["lignesIgnorees"]] == [4]


def test_import_employee_fichier_illisible_ou_incomplet_est_un_400_avec_message(
    plateforme: Plateforme, connecter: Any
) -> None:
    headers = _auth(connecter)
    type_xlsx = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    etroit = Workbook()
    feuille = etroit.active
    assert feuille is not None
    feuille.append(["Date d'embauche", "Nom & prénom", "CIN"])
    flux = BytesIO()
    etroit.save(flux)

    illisible = plateforme.client.post(
        "/employees/import", headers=headers, files={"file": ("x.xlsx", b"pas un classeur", type_xlsx)}
    )
    incomplet = plateforme.client.post(
        "/employees/import", headers=headers, files={"file": ("x.xlsx", flux.getvalue(), type_xlsx)}
    )

    assert illisible.status_code == 400
    assert illisible.json()["message"].startswith("Fichier Excel illisible : ")
    assert incomplet.status_code == 400
    assert incomplet.json()["message"] == (
        "En-têtes non conformes au modèle : colonne D « Fonction » manquante ; colonne E « Chantier » manquante ; "
        "colonne F « Date de naissance » manquante. Téléchargez le modèle Excel et reprenez-le."
    )


def test_modele_import_employes_a_ses_entetes(plateforme: Plateforme, connecter: Any) -> None:
    jeton = connecter(*ADMIN)["accessToken"]
    reponse = plateforme.client.get("/employees/import/modele", headers={"Authorization": f"Bearer {jeton}"})

    assert reponse.status_code == 200
    assert reponse.headers["content-disposition"] == "attachment; filename=Modele_Import_Employes.xlsx"
    classeur = load_workbook(BytesIO(reponse.content))
    assert classeur.sheetnames == ["Employés", "Mode d'emploi", "Listes"]
    feuille = classeur["Employés"]
    assert feuille.freeze_panes == "A2"
    assert {str(v.sqref)[0] for v in feuille.data_validations.dataValidation} >= {"A", "F", "G"}
    assert [[c.value for c in ligne] for ligne in feuille.iter_rows()] == [
        [
            "Date d'embauche",
            "Nom & prénom",
            "CIN",
            "Fonction",
            "Chantier",
            "Date de naissance",
            "Salaire",
        ]
    ]


def test_la_reponse_imbrique_fonction_chantier_et_equipe(plateforme: Plateforme, connecter: Any) -> None:
    """Angular lit `employee.fonction.id` : la réponse plate `fonctionId` casserait l'édition d'un employé."""
    entetes = _auth(connecter)
    fonction = plateforme.client.post("/functions", headers=entetes, json={"abreviation": "Imbrique fonction"}).json()
    chantier = plateforme.client.post(
        "/chantiers",
        headers=entetes,
        json={"code": "IMB-1", "designation": "Chantier imbriqué", "nature": "AO", "afficherSurCarte": False},
    ).json()
    corps = {
        "nomPrenom": "Imbrique Employe",
        "cin": "CINIMB1",
        "dateNaissance": "1990-01-02",
        "dateEmbauche": "2024-01-02",
        "fonctionId": fonction["id"],
        "chantierId": chantier["id"],
        "statut": "ACTIF",
        "salaire": 4000,
        "typeSalaire": "MENSUEL",
    }
    cree = plateforme.client.post("/employees", headers=entetes, json=corps)
    assert cree.status_code == 201, cree.text
    attendu = {
        "fonction": {"id": fonction["id"], "abreviation": "Imbrique fonction", "libelle": None},
        "chantier": {"id": chantier["id"], "code": "IMB-1", "designation": "Chantier imbriqué"},
        "equipe": None,
    }
    lu = plateforme.client.get(f"/employees/{cree.json()['id']}", headers=entetes).json()
    page = plateforme.client.post("/employees/search", headers=entetes, json={"nomPrenom": "Imbrique"}).json()

    assert {k: cree.json()[k] for k in attendu} == attendu
    assert {k: lu[k] for k in attendu} == attendu
    assert {k: page["content"][0][k] for k in attendu} == attendu
    assert "fonctionId" not in lu and "chantierId" not in lu and "equipeId" not in lu


def _sortie_attendue(identifiant: int, nom: str, cin: str, motif: str, fonction_id: int) -> dict[str, Any]:
    """Sortie sans bulletin : détails de la fiche seulement (fonction de la fiche, aucune affectation de paie)."""
    return {
        "employeId": identifiant,
        "nomPrenom": nom,
        "cin": cin,
        "periode": "2097-03",
        "motif": motif,
        "dateEmbauche": "2024-01-02",
        "ancienneteMois": 878,
        "statutActuel": "ACTIF",
        "salaire": 4000,
        "typeSalaire": "MENSUEL",
        "fonctionId": fonction_id,
        "fonction": "Sortie fonction",
        "chantierId": None,
        "chantier": None,
        "chantierDesignation": None,
        "equipeId": None,
        "equipe": None,
        "dernierePaie": None,
        "joursTravailles": None,
        "montantDernierBulletin": None,
        "observation": None,
    }


def test_sorties_du_mois_nomment_l_employe_et_comptent_les_motifs(plateforme: Plateforme, connecter: Any) -> None:
    """Source du futur calcul des STC et du suivi des abandons de poste (décision du propriétaire, 2026-11-07)."""
    from sqlalchemy import text

    entetes = _auth(connecter)
    fonction = plateforme.client.post("/functions", headers=entetes, json={"abreviation": "Sortie fonction"}).json()
    chantier = plateforme.client.post(
        "/chantiers",
        headers=entetes,
        json={"code": "SOR-1", "designation": "Chantier sorties", "nature": "AO", "afficherSurCarte": False},
    ).json()
    ids: list[int] = []
    for nom, cin in (("Zoe Sortie", "CINSOR1"), ("Adam Sortie", "CINSOR2")):
        corps = {
            "nomPrenom": nom,
            "cin": cin,
            "dateNaissance": "1990-01-02",
            "dateEmbauche": "2024-01-02",
            "fonctionId": fonction["id"],
            "chantierId": chantier["id"],
            "salaire": 4000,
            "typeSalaire": "MENSUEL",
        }
        ids.append(plateforme.client.post("/employees", headers=entetes, json=corps).json()["id"])
    with plateforme.moteur.begin() as c:
        for identifiant, motif in zip(ids, ("ABANDON", " "), strict=True):
            c.execute(
                text("INSERT INTO employe_sortie (employee_id, periode, motif) VALUES (:e, 209703, :m)"),
                {"e": identifiant, "m": motif},
            )

    reponse = plateforme.client.post("/employees/sorties-mois", headers=entetes, json={"periode": "2097-03"})
    vide = plateforme.client.post("/employees/sorties-mois", headers=entetes, json={"periode": "2097-04"})
    invalide = plateforme.client.post("/employees/sorties-mois", headers=entetes, json={"periode": "209703"})

    assert reponse.status_code == 200, reponse.text
    assert reponse.json() == {
        "periode": "2097-03",
        "nombre": 2,
        "parMotif": {"ABANDON": 1, "NON_PRECISE": 1},
        "sorties": [
            _sortie_attendue(ids[1], "Adam Sortie", "CINSOR2", "NON_PRECISE", fonction["id"]),
            _sortie_attendue(ids[0], "Zoe Sortie", "CINSOR1", "ABANDON", fonction["id"]),
        ],
    }
    assert vide.json() == {"periode": "2097-04", "nombre": 0, "parMotif": {}, "sorties": []}
    assert invalide.status_code == 400


def test_une_cellule_numerique_sous_un_ne_donne_pas_de_date() -> None:
    """KAN-340 : 0 ou une fraction est une heure pour openpyxl, pas une date ; la ligne signale la date absente."""
    from staport.domains.employee.service import date_cellule

    assert date_cellule(0) is None
    assert date_cellule(0.5) is None
    assert date_cellule(45000) == date(2023, 3, 15)
