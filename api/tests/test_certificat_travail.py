"""Certificat de travail et dates de déclaration CNSS par période d'emploi (KAN-366). Données fictives."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime
from io import BytesIO
from typing import Any

import pytest
from conftest import ADMIN, Plateforme
from docx import Document
from openpyxl import Workbook, load_workbook

from staport.domains.employee.attestation import APOSTROPHE
from staport.domains.employee.certificat import Certificat, construire_docx
from staport.domains.employee.droits import DroitsEmploye
from staport.domains.employee.models import Civilite, EmployeeStatut
from staport.domains.employee.schemas import EmployeeReponse, FonctionResume
from staport.domains.employee.service import masquer

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
ENTETE = ["CIN", "Mois de sortie", "Matricule CNSS", "Début de déclaration", "Fin de déclaration"]


@dataclass
class Rh:
    """Un chargé RH devant l'API : embauche, sorties et imports d'employés fictifs."""

    plateforme: Plateforme
    entetes: dict[str, str]
    fonction: int
    chantier: int
    marque: str

    def appeler(self, methode: str, chemin: str, corps: Any = None, statut: int = 200) -> Any:
        reponse = self.plateforme.client.request(methode, f"/employees{chemin}", headers=self.entetes, json=corps)
        assert reponse.status_code == statut, reponse.text
        return reponse.json()

    def embaucher(self, suffixe: str, **champs: Any) -> dict[str, Any]:
        corps = {
            "nomPrenom": f"SALMI NADIA {suffixe}",
            "cin": f"CT{self.marque}{suffixe}",
            "confirmerDoublon": True,  # les fiches du jeu ne diffèrent que par leur suffixe
            "dateNaissance": "1990-01-02",
            "dateEmbauche": "2024-02-01",
            "fonctionId": self.fonction,
            "chantierId": self.chantier,
            "salaire": 4000,
            "typeSalaire": "MENSUEL",
            **champs,
        }
        return self.appeler("POST", "", corps, 201)

    def sortir(self, i: int, periode: str, statut: int = 200, **champs: Any) -> Any:
        corps = {"version": self.fiche(i)["version"], "periode": periode, "motif": "STC", **champs}
        return self.appeler("POST", f"/{i}/sortie", corps, statut)

    def reembaucher(self, i: int, jour: str) -> None:
        corps = {
            "version": self.fiche(i)["version"],
            "dateEmbauche": jour,
            "fonctionId": self.fonction,
            "chantierId": self.chantier,
        }
        self.appeler("POST", f"/{i}/reembauche", corps)

    def fiche(self, i: int) -> dict[str, Any]:
        return self.appeler("GET", f"/{i}")

    def dates(self, i: int) -> list[tuple[str | None, str | None]]:
        periodes = self.appeler("GET", f"/{i}/periodes")
        return [(p["dateDeclarationCnss"], p["dateFinDeclarationCnss"]) for p in periodes]

    def importer(self, *lignes: list[Any], etape: str = "", entete: list[str] = ENTETE) -> dict[str, Any]:
        classeur = Workbook()
        feuille = classeur.active
        assert feuille is not None
        for ligne in (entete, *lignes):
            feuille.append(ligne)
        flux = BytesIO()
        classeur.save(flux)
        reponse = self.plateforme.client.post(
            f"/employees/import/cnss{etape}",
            headers=self.entetes,
            files={"file": ("cnss.xlsx", flux.getvalue(), XLSX)},
        )
        assert reponse.status_code == 200, reponse.text
        return reponse.json()

    def certificat(self, i: int, sortie: str) -> Any:
        return self.plateforme.client.post(
            f"/employees/{i}/certificat-travail", headers=self.entetes, json={"sortie": sortie, "civilite": "MADAME"}
        )


@pytest.fixture
def rh(plateforme: Plateforme, connecter: Callable[[str, str], dict[str, Any]]) -> Rh:
    entetes = {"Authorization": f"Bearer {connecter(*ADMIN)['accessToken']}"}
    marque = uuid.uuid4().hex[:8].upper()
    client = plateforme.client
    fonction = client.post("/functions", headers=entetes, json={"abreviation": f"AGENT ESSAI {marque}"}).json()
    chantier = client.post(
        "/chantiers",
        headers=entetes,
        json={"code": f"CT{marque}", "designation": "Essai", "nature": "AO", "afficherSurCarte": False},
    ).json()
    return Rh(plateforme, entetes, fonction["id"], chantier["id"], marque)


def _matricule() -> str:
    return str(uuid.uuid4().int)[:9]


def _parti_deux_fois(rh: Rh, suffixe: str, **champs: Any) -> dict[str, Any]:
    x = rh.embaucher(suffixe, **champs)
    rh.sortir(x["id"], "2024-06")
    rh.reembaucher(x["id"], "2024-09-02")
    rh.sortir(x["id"], "2025-03")
    return x


def test_le_certificat_suit_le_modele_et_accorde_la_civilite() -> None:
    certificat = Certificat(
        Civilite.MADAME, "Salmi Nadia", "CT123456", "123456789", date(2024, 2, 5), date(2025, 3, 31), "Agent d'essai",
        date(2026, 1, 15), 70_000_000,
    )  # fmt: skip

    textes = [p.text for p in Document(BytesIO(construire_docx(certificat))).paragraphs if p.text]

    assert textes == [
        "MARRAKECH LE 15/01/2026",
        "CERTIFICAT DE TRAVAIL",
        "Nous soussignés, la STE STAPORT S.A. attestons par la présente que Mme SALMI NADIA titulaire de la CIN N° "
        f"CT123456, immatriculée à la CNSS sous N° 123456789, a travaillé au sein de notre Société en qualité "
        f"d{APOSTROPHE}Agent d'essai depuis le 05/02/2024 jusqu{APOSTROPHE}au 31/03/2025.",
        f"Le présent certificat est délivré à l{APOSTROPHE}intéressée sur sa demande pour servir et valoir ce que de "
        "droit.",
        "La Direction",
    ]
    monsieur = Document(BytesIO(construire_docx(replace(certificat, civilite=Civilite.MONSIEUR))))
    assert "Mr. SALMI NADIA" in " ".join(p.text for p in monsieur.paragraphs)


def test_le_certificat_attend_la_sortie_puis_les_deux_dates(rh: Rh) -> None:
    x = rh.embaucher("A", matriculeCnss=_matricule(), dateDeclarationCnss="2024-02-05")

    en_poste = rh.certificat(x["id"], "2024-06")
    assert (en_poste.status_code, en_poste.json()["message"]) == (
        400,
        "Certificat impossible : cet employé est encore en poste.",
    )

    rh.sortir(x["id"], "2024-06")
    sans_fin = rh.certificat(x["id"], "2024-06")
    assert sans_fin.json()["message"] == (
        "Certificat impossible : la date de fin de déclaration CNSS n'est pas renseignée."
    )

    periodes = rh.appeler(
        "PUT",
        f"/{x['id']}/periodes/declaration-cnss",
        {"sortie": "2024-06", "dateFinDeclarationCnss": "2024-06-28"},
    )
    assert [(p["dateDeclarationCnss"], p["dateFinDeclarationCnss"]) for p in periodes] == [("2024-02-05", "2024-06-28")]
    document = rh.certificat(x["id"], "2024-06")
    assert document.status_code == 200, document.text
    assert f"Certificat_de_travail_{x['cin']}.docx" in document.headers["content-disposition"]
    texte = " ".join(p.text for p in Document(BytesIO(document.content)).paragraphs)
    assert f"depuis le 05/02/2024 jusqu{APOSTROPHE}au 28/06/2024" in texte
    assert rh.fiche(x["id"])["civilite"] == "MADAME"
    assert rh.certificat(x["id"], "2023-01").json()["message"].endswith("aucune sortie n'est enregistrée ce mois-là.")


def test_la_fin_se_saisit_a_la_sortie_et_part_avec_son_annulation(rh: Rh) -> None:
    x = rh.embaucher("B", dateDeclarationCnss="2024-02-05")

    refus = rh.sortir(x["id"], "2024-06", 400, dateFinDeclarationCnss="2024-02-01")
    assert refus["message"] == "La fin de déclaration CNSS ne peut pas précéder son début (05/02/2024)."
    assert rh.fiche(x["id"])["statut"] == "ACTIF"

    rh.sortir(x["id"], "2024-06", dateFinDeclarationCnss="2024-06-30")
    assert rh.dates(x["id"]) == [("2024-02-05", "2024-06-30")]
    rh.appeler("POST", f"/{x['id']}/sortie/annulation", {"version": rh.fiche(x["id"])["version"]})
    assert rh.dates(x["id"]) == [("2024-02-05", None)]


def test_chaque_periode_garde_ses_dates_apres_une_reembauche(rh: Rh) -> None:
    x = _parti_deux_fois(rh, "C", dateDeclarationCnss="2024-02-05")
    route = f"/{x['id']}/periodes/declaration-cnss"

    rh.appeler("PUT", route, {"sortie": "2024-06", "dateFinDeclarationCnss": "2024-06-30"})
    rh.appeler("PUT", route, {"sortie": "2025-03", "dateDeclarationCnss": "2024-09-10"})
    assert rh.dates(x["id"]) == [("2024-02-05", "2024-06-30"), ("2024-09-10", None)]

    rh.appeler("PUT", route, {"sortie": "2024-06", "dateDeclarationCnss": "2024-02-08"})
    rh.appeler("PUT", route, {"sortie": "2025-03", "dateDeclarationCnss": None})
    assert rh.dates(x["id"]) == [("2024-02-08", "2024-06-30"), (None, None)]

    chevauche = rh.appeler("PUT", route, {"sortie": "2024-06", "dateFinDeclarationCnss": "2024-09-02"}, 400)
    assert chevauche["message"] == "La fin de déclaration CNSS ne peut pas suivre l'embauche d'après (02/09/2024)."
    future = rh.appeler("PUT", route, {"sortie": "2025-03", "dateFinDeclarationCnss": "2999-01-01"}, 400)
    assert "future" in future["message"]
    tardif = rh.appeler("PUT", route, {"sortie": "2024-06", "dateDeclarationCnss": "2024-07-01"}, 400)
    assert "ne peut pas suivre la sortie (juin 2024)" in tardif["message"]
    assert "Aucune sortie" in rh.appeler("PUT", route, {"sortie": "2023-01"}, 400)["message"]


def test_l_import_accepte_le_debut_seul_la_fin_seule_ou_les_deux(rh: Rh) -> None:
    a, b, c = (rh.embaucher(s, dateDeclarationCnss=d) for s, d in (("D", None), ("E", "2024-02-05"), ("F", None)))
    for x in (a, b, c):
        rh.sortir(x["id"], "2024-06")
    matricule = _matricule()
    lignes = (
        [a["cin"], None, None, datetime(2024, 2, 3), None],
        [b["cin"], None, None, None, datetime(2024, 7, 2)],
        [c["cin"], None, matricule, datetime(2024, 2, 4), datetime(2024, 6, 30)],
    )

    analyse = rh.importer(*lignes, etape="/analyse")

    assert (analyse["misAJour"], analyse["debuts"], analyse["fins"], analyse["ignores"]) == (3, 2, 2, 0)
    assert analyse["remplacements"] == []
    assert [v["raison"] for v in analyse["aVerifier"]] == ["Fin de déclaration le 02/07/2024, sortie en 06/2024"]
    assert rh.dates(a["id"]) == [(None, None)], "la vérification n'écrit rien"

    rh.importer(*lignes)
    assert rh.dates(a["id"]) == [("2024-02-03", None)]
    assert rh.dates(b["id"]) == [("2024-02-05", "2024-07-02")], "la cellule vide ne change pas le début"
    assert rh.dates(c["id"]) == [("2024-02-04", "2024-06-30")]
    assert rh.fiche(c["id"])["matriculeCnss"] == matricule
    encore = rh.importer(*lignes)
    assert (encore["misAJour"], encore["inchanges"]) == (0, 3)


def test_l_import_demande_le_mois_de_sortie_a_qui_est_parti_plusieurs_fois(rh: Rh) -> None:
    x = _parti_deux_fois(rh, "G")

    sans_mois = rh.importer([x["cin"], None, None, None, datetime(2025, 3, 31)])
    assert [e["raison"] for e in sans_mois["lignesIgnorees"]] == [
        "Employé parti plusieurs fois : donnez le mois de la sortie concernée (06/2024 ou 03/2025)"
    ]
    inconnu = rh.importer([x["cin"], "05/2023", None, None, datetime(2024, 6, 30)])
    assert "Aucune sortie enregistrée en 05/2023" in inconnu["lignesIgnorees"][0]["raison"]

    # Dans le désordre, le mois en texte ou en date Excel : chaque date va à sa période.
    reussi = rh.importer(
        [x["cin"], datetime(2025, 3, 1), None, datetime(2024, 9, 5), datetime(2025, 3, 31)],
        [x["cin"], "06/2024", None, datetime(2024, 2, 5), datetime(2024, 6, 30)],
    )
    assert (reussi["misAJour"], reussi["ignores"]) == (2, 0)
    assert rh.dates(x["id"]) == [("2024-02-05", "2024-06-30"), ("2024-09-05", "2025-03-31")]


def test_l_import_refuse_une_fin_sans_sortie_et_une_date_illisible(rh: Rh) -> None:
    x = rh.embaucher("H")

    refus = rh.importer(
        [x["cin"], None, None, None, datetime(2024, 6, 30)],
        [x["cin"], None, None, "bientôt", None],
        [x["cin"], "juin", None, datetime(2024, 2, 5), None],
        [x["cin"], None, None, None, None],
    )

    assert [e["raison"] for e in refus["lignesIgnorees"]] == [
        "Fin de déclaration pour un employé en poste : enregistrez d'abord sa sortie",
        "Début de déclaration invalide : une date Excel est attendue",
        "Mois de sortie invalide : écrivez-le comme 08/2025",
    ]
    assert (refus["misAJour"], refus["sansDeclaration"]) == (0, 1)


def test_l_ancien_fichier_sans_colonne_de_fin_reste_accepte(rh: Rh) -> None:
    x = rh.embaucher("I")
    entete = ["CIN", "Matricule CNSS", "Date de déclaration"]

    assert rh.importer([x["cin"], _matricule(), datetime(2024, 2, 5)], entete=entete)["misAJour"] == 1
    assert rh.dates(x["id"]) == [("2024-02-05", None)]


def test_le_modele_prerempli_liste_les_periodes_a_completer_et_se_reimporte(rh: Rh) -> None:
    sorti = rh.embaucher("J", matriculeCnss=_matricule(), dateDeclarationCnss="2024-02-05")
    rh.sortir(sorti["id"], "2024-06")
    en_poste = rh.embaucher("K")

    def lire(situation: str) -> dict[str, tuple[Any, ...]]:
        modele = rh.plateforme.client.get(
            "/employees/import/cnss/modele/prerempli", headers=rh.entetes, params={"situation": situation}
        )
        assert modele.status_code == 200, modele.text
        lignes = load_workbook(BytesIO(modele.content)).worksheets[0].iter_rows(min_row=2, values_only=True)
        return {str(ligne[0]): ligne for ligne in lignes}

    sortis, a_declarer = lire("SORTIS"), lire("EN_POSTE")
    assert sortis[sorti["cin"]][2:] == (
        datetime(2024, 6, 1), sorti["matriculeCnss"], datetime(2024, 2, 5), None,
    )  # fmt: skip
    assert en_poste["cin"] not in sortis
    assert (en_poste["cin"] in a_declarer, sorti["cin"] in a_declarer) == (True, False)

    entete = ["CIN", "Nom & prénom", "Mois de sortie", "Matricule CNSS", "Début de déclaration", "Fin de déclaration"]
    complete = [*sortis[sorti["cin"]][:5], datetime(2024, 6, 30)]
    rapport = rh.importer(complete, entete=entete)
    assert (rapport["misAJour"], rapport["fins"], rapport["remplacements"]) == (1, 1, [])
    assert sorti["cin"] not in lire("SORTIS")


def test_les_cycles_filtrent_les_periodes_aux_dates_manquantes(rh: Rh) -> None:
    x = rh.embaucher("L", dateDeclarationCnss="2024-02-05")

    def trouvees() -> int:
        return len(rh.appeler("POST", "/cycles", {"cin": x["cin"], "datesCnssACompleter": True}))

    assert trouvees() == 0
    rh.sortir(x["id"], "2024-06")
    assert trouvees() == 1
    rh.importer([x["cin"], None, None, None, datetime(2024, 6, 30)])
    assert trouvees() == 0


def test_dates_et_certificat_suivent_les_droits_cnss(
    rh: Rh, creer_utilisateur: Callable[..., tuple[int, str]], connecter: Callable[[str, str], dict[str, Any]]
) -> None:
    x = rh.embaucher("M", matriculeCnss=_matricule(), dateDeclarationCnss="2024-02-05")
    rh.sortir(x["id"], "2024-06", dateFinDeclarationCnss="2024-06-30")
    y = rh.embaucher("N")
    nom = f"ct-{rh.marque.lower()}"
    _id, mdp = creer_utilisateur(roles=("CHARGE_RH",), username=nom, refusees=("EMPLOYEE_CNSS_READ",))
    limite = replace(rh, entetes={"Authorization": f"Bearer {connecter(nom, mdp)['accessToken']}"})

    assert limite.dates(x["id"]) == [(None, None)]
    assert limite.certificat(x["id"], "2024-06").status_code == 200, "le certificat a son propre droit (KAN-368)"
    limite.appeler("PUT", f"/{x['id']}/periodes/declaration-cnss", {"sortie": "2024-06"}, 403)
    limite.sortir(y["id"], "2024-06", 403, dateFinDeclarationCnss="2024-06-30")
    toutes = limite.appeler("POST", "/cycles", {"cin": x["cin"], "datesCnssACompleter": True})
    assert len(toutes) == 1, "sans la lecture CNSS, le filtre n'a pas d'effet"


def test_chaque_role_voit_la_sortie_et_la_cnss_selon_ses_permissions(
    rh: Rh, creer_utilisateur: Callable[..., tuple[int, str]], connecter: Callable[[str, str], dict[str, Any]]
) -> None:
    """Fiche, liste, périodes et export (KAN-368) ; l'attestation et le certificat restent au gestionnaire de paie."""
    x = rh.embaucher("P", matriculeCnss=_matricule(), dateDeclarationCnss="2024-02-05")
    rh.sortir(x["id"], "2024-06", dateFinDeclarationCnss="2024-06-30")

    def compte(role: str, **options: Any) -> Rh:
        nom = f"kr-{uuid.uuid4().hex[:8]}"
        _id, mdp = creer_utilisateur(roles=(role,), username=nom, **options)
        return replace(rh, entetes={"Authorization": f"Bearer {connecter(nom, mdp)['accessToken']}"})

    def entetes_export(qui: Rh) -> set[str]:
        reponse = rh.plateforme.client.post("/employees/export", headers=qui.entetes, json={"cin": x["cin"]})
        assert reponse.status_code == 200, reponse.text
        feuille = load_workbook(BytesIO(reponse.content)).worksheets[0]
        return {str(c.value) for c in next(feuille.iter_rows(max_row=1))}

    sortie, cnss = {"Mois de sortie", "Motif de sortie"}, {"Matricule CNSS", "Déclaration CNSS"}
    charge, paie = compte("CHARGE_RH"), compte("PAIE_MANAGER")

    fiche, [periode] = charge.fiche(x["id"]), charge.appeler("GET", f"/{x['id']}/periodes")
    assert (fiche["periodeSortie"], fiche["motifSortie"], fiche["statut"]) == (None, None, "INACTIF")
    assert fiche["matriculeCnss"] and fiche["ancienneteMois"] == 4, "l'ancienneté s'arrête au départ, sans le montrer"
    assert (periode["sortie"], periode["motif"], periode["enCours"]) == (None, None, False)
    assert entetes_export(charge) & (sortie | cnss) == cnss
    route = f"/{x['id']}/periodes/declaration-cnss"
    corps = {"numero": 1, "dateFinDeclarationCnss": "2024-06-29"}
    assert charge.appeler("PUT", route, corps)[0]["dateFinDeclarationCnss"] == "2024-06-29"
    charge.appeler("PUT", route, {"numero": 7}, 400)

    fiche, [periode] = paie.fiche(x["id"]), paie.appeler("GET", f"/{x['id']}/periodes")
    assert (fiche["periodeSortie"], fiche["motifSortie"]) == ("2024-06", "STC")
    assert [fiche[c] for c in ("matriculeCnss", "dateDeclarationCnss", "dateFinDeclarationCnss")] == [None] * 3
    assert (periode["sortie"], periode["dateDeclarationCnss"]) == ("2024-06", None)
    assert entetes_export(paie) & (sortie | cnss) == sortie
    dossier = paie.appeler("GET", f"/{x['id']}/dossier-travail")
    assert dossier["employe"]["matriculeCnss"] == x["matriculeCnss"]
    assert dossier["periodes"][0]["dateDeclarationCnss"] == "2024-02-05"
    assert paie.certificat(x["id"], "2024-06").status_code == 200

    # Un refus individuel suffit, sans toucher au rôle.
    prive = compte("PAIE_MANAGER", refusees=("DOCUMENT_TRAVAIL_EDITER", "EMPLOYEE_SORTIE_READ"))
    assert prive.fiche(x["id"])["periodeSortie"] is None
    prive.appeler("GET", f"/{x['id']}/dossier-travail", statut=403)
    assert prive.certificat(x["id"], "2024-06").status_code == 403


def test_le_charge_rh_complete_les_dates_et_delivre_le_certificat(
    rh: Rh, creer_utilisateur: Callable[..., tuple[int, str]], connecter: Callable[[str, str], dict[str, Any]]
) -> None:
    x = rh.embaucher("P", matriculeCnss=_matricule())
    rh.sortir(x["id"], "2024-06")
    nom = f"rh-{rh.marque.lower()}"
    _id, mdp = creer_utilisateur(roles=("CHARGE_RH",), username=nom)
    charge = replace(rh, entetes={"Authorization": f"Bearer {connecter(nom, mdp)['accessToken']}"})

    charge.importer([x["cin"], None, None, datetime(2024, 2, 5), datetime(2024, 6, 30)])
    assert charge.certificat(x["id"], "2024-06").status_code == 200


def test_liste_montre_la_sortie_d_un_employe_sorti(rh: Rh) -> None:
    """Vue Tableau (KAN-368) : dernière sortie d'un sorti, rien pour qui est revenu, et tri sur ces colonnes."""

    def liste(tri: str) -> list[dict[str, Any]]:
        return rh.appeler("POST", f"/search?sort={tri}", {"cin": f"CT{rh.marque}"})["content"]

    parti = rh.embaucher("Q", dateDeclarationCnss="2024-02-05")
    rh.sortir(parti["id"], "2024-06", dateFinDeclarationCnss="2024-06-28")
    revenu = rh.embaucher("R")
    rh.sortir(revenu["id"], "2024-05")
    rh.reembaucher(revenu["id"], "2024-09-02")
    tard = rh.embaucher("S")
    rh.sortir(tard["id"], "2024-08", motif="Abandon")
    ids = {parti["id"], revenu["id"], tard["id"]}

    lignes = {x["id"]: x for x in liste("nomPrenom,asc")}
    vus = {i: (lignes[i]["periodeSortie"], lignes[i]["motifSortie"], lignes[i]["dateFinDeclarationCnss"]) for i in ids}
    assert vus == {
        parti["id"]: ("2024-06", "STC", "2024-06-28"),
        revenu["id"]: (None, None, None),
        tard["id"]: ("2024-08", "Abandon", None),
    }

    def ordre(tri: str) -> list[int]:
        return [x["id"] for x in liste(tri) if x["id"] in ids]

    assert ordre("periodeSortie,desc") == [tard["id"], parti["id"], revenu["id"]]
    assert ordre("periodeSortie,asc") == [parti["id"], tard["id"], revenu["id"]]
    assert ordre("dateFinDeclarationCnss,desc")[0] == parti["id"]
    for tri in ("civilite", "rib", "matriculeCnss", "dateDeclarationCnss", "motifSortie"):
        assert set(ordre(f"{tri},asc")) == ids


def test_fin_de_declaration_et_tris_suivent_les_droits() -> None:
    lecteur = DroitsEmploye.de({"EMPLOYEE_READ"})
    assert {"dateFinDeclarationCnss", "matriculeCnss", "rib"} <= lecteur.tris_interdits()
    assert {"periodeSortie", "motifSortie"} <= lecteur.tris_interdits(), "KAN-368"
    assert "civilite" not in lecteur.tris_interdits()
    fiche = EmployeeReponse(
        id=1, version=0, nom_prenom="X", cin="X1", date_naissance=None, date_embauche=date(2024, 1, 1),
        fonction=FonctionResume(id=1, abreviation="F"), chantier=None, equipe=None, salaire=None, type_salaire=None,
        statut=EmployeeStatut.INACTIF, matricule_cnss=None, date_declaration_cnss=None, civilite=None,
        periode_sortie=202406, motif_sortie="STC", date_fin_declaration_cnss=date(2024, 6, 28),
    )  # fmt: skip
    vue = masquer(fiche, lecteur)
    assert (vue.periode_sortie, vue.motif_sortie, vue.date_fin_declaration_cnss) == (None, None, None)
