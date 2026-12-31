"""Documents administratifs (KAN-320) : import des déclarations CNSS et attestation de travail (Word)."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime
from io import BytesIO
from typing import Any, cast

import pytest
from conftest import ADMIN, Plateforme
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from docx.styles.style import ParagraphStyle
from openpyxl import Workbook, load_workbook
from sqlalchemy import text

from staport.domains.employee.attestation import APOSTROPHE, Attestation, construire_docx
from staport.domains.employee.models import Civilite

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@dataclass
class Jeu:
    entetes: dict[str, str]
    fonction: dict[str, Any]
    chantier: dict[str, Any]
    marque: str


@pytest.fixture
def jeu(plateforme: Plateforme, connecter: Callable[[str, str], dict[str, Any]]) -> Jeu:
    entetes = {"Authorization": f"Bearer {connecter(*ADMIN)['accessToken']}"}
    marque = uuid.uuid4().hex[:8].upper()
    client = plateforme.client
    fonction = client.post("/functions", headers=entetes, json={"abreviation": f"CHAUFFEUR CAMION {marque}"}).json()
    chantier = client.post(
        "/chantiers",
        headers=entetes,
        json={"code": f"DOC{marque}", "designation": "Siège", "nature": "AO", "afficherSurCarte": False},
    ).json()
    return Jeu(entetes, fonction, chantier, marque)


def _employe(plateforme: Plateforme, jeu: Jeu, suffixe: str, **champs: Any) -> dict[str, Any]:
    corps = {
        "nomPrenom": f"ALAMI YOUSSEF {suffixe}",
        "cin": f"AB{jeu.marque}{suffixe}",
        "confirmerDoublon": True,  # les fiches du jeu ne diffèrent que par leur suffixe
        "dateNaissance": "1990-01-02",
        "dateEmbauche": "2024-06-01",
        "fonctionId": jeu.fonction["id"],
        "chantierId": jeu.chantier["id"],
        "salaire": 4000,
        "typeSalaire": "MENSUEL",
        **champs,
    }
    reponse = plateforme.client.post("/employees", headers=jeu.entetes, json=corps)
    assert reponse.status_code == 201, reponse.text
    return reponse.json()


def _classeur(lignes: list[list[Any]]) -> bytes:
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    feuille.title = "Employés"
    feuille.append(["N°", "Nom et prénom", "CIN", "Matricule CNSS", "Date de déclaration"])
    for ligne in lignes:
        feuille.append(ligne)
    sortie = BytesIO()
    classeur.save(sortie)
    return sortie.getvalue()


def _importer(plateforme: Plateforme, jeu: Jeu, contenu: bytes, etape: str = "") -> Any:
    return plateforme.client.post(
        f"/employees/import/cnss{etape}", headers=jeu.entetes, files={"file": ("cnss.xlsx", contenu, XLSX)}
    )


def _matricule() -> str:
    return str(uuid.uuid4().int)[:9]


def test_l_import_cnss_renseigne_les_fiches_et_ignore_les_non_declares(plateforme: Plateforme, jeu: Jeu) -> None:
    a, b = _employe(plateforme, jeu, "A"), _employe(plateforme, jeu, "B")
    matricule = _matricule()
    cin_ecrit_autrement = f"ab {jeu.marque}A"
    contenu = _classeur(
        [
            [1, a["nomPrenom"], cin_ecrit_autrement, f" {matricule} ", datetime(2024, 6, 1)],
            [2, b["nomPrenom"], b["cin"], None, None],
        ]
    )

    reponse = _importer(plateforme, jeu, contenu)

    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()
    assert (corps["totalLignes"], corps["misAJour"], corps["sansDeclaration"], corps["ignores"]) == (2, 1, 1, 0)
    fiche = plateforme.client.get(f"/employees/{a['id']}", headers=jeu.entetes).json()
    assert (fiche["matriculeCnss"], fiche["dateDeclarationCnss"]) == (matricule, "2024-06-01")
    deuxieme = _importer(plateforme, jeu, contenu).json()
    assert (deuxieme["misAJour"], deuxieme["inchanges"]) == (0, 1)  # rien n'est réécrit

    # Une modification de la fiche qui n'envoie pas la déclaration ne l'efface pas.
    modification = {k: fiche[k] for k in ("nomPrenom", "cin", "dateNaissance", "dateEmbauche", "statut", "version")} | {
        "fonctionId": jeu.fonction["id"],
        "chantierId": jeu.chantier["id"],
    }
    modifiee = plateforme.client.put(f"/employees/{a['id']}", headers=jeu.entetes, json=modification)
    assert modifiee.status_code == 200, modifiee.text
    assert modifiee.json()["matriculeCnss"] == matricule


def test_l_analyse_cnss_montre_les_remplacements_et_n_ecrit_rien(plateforme: Plateforme, jeu: Jeu) -> None:
    ancien, nouveau, autre = _matricule(), _matricule(), _matricule()
    a = _employe(plateforme, jeu, "K", matriculeCnss=ancien, dateDeclarationCnss="2024-06-01")
    b = _employe(plateforme, jeu, "L")
    contenu = _classeur(
        [
            [1, a["nomPrenom"], a["cin"], nouveau, datetime(2024, 6, 1)],
            [2, b["nomPrenom"], b["cin"], autre, datetime(2024, 7, 1)],
        ]
    )

    analyse = _importer(plateforme, jeu, contenu, "/analyse")

    assert analyse.status_code == 200, analyse.text
    corps = analyse.json()
    assert (corps["ecrit"], corps["misAJour"], corps["ignores"]) == (False, 2, 0)
    # Seule la fiche déjà déclarée est un remplacement ; l'autre ne fait que se compléter.
    assert [(r["employeId"], r["changements"]) for r in corps["remplacements"]] == [
        (a["id"], [{"champ": "Matricule CNSS", "avant": ancien, "apres": nouveau}])
    ]

    def lire(i: int) -> str | None:
        return plateforme.client.get(f"/employees/{i}", headers=jeu.entetes).json()["matriculeCnss"]

    assert (lire(a["id"]), lire(b["id"])) == (ancien, None), "la vérification n'écrit rien"

    confirme = _importer(plateforme, jeu, contenu).json()
    assert (confirme["ecrit"], confirme["misAJour"]) == (True, 2)
    assert (lire(a["id"]), lire(b["id"])) == (nouveau, autre)


def test_une_ligne_repetee_a_l_identique_est_un_doublon_sans_effet(plateforme: Plateforme, jeu: Jeu) -> None:
    a = _employe(plateforme, jeu, "E")
    matricule = _matricule()
    ligne = [1, a["nomPrenom"], a["cin"], matricule, datetime(2024, 6, 1)]
    contenu = _classeur([ligne, [2, *ligne[1:3], f" {matricule} ", datetime(2024, 6, 1)]])

    reponse = _importer(plateforme, jeu, contenu)

    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()
    assert (corps["totalLignes"], corps["misAJour"], corps["doublons"], corps["ignores"]) == (2, 1, 1, 0)
    fiche = plateforme.client.get(f"/employees/{a['id']}", headers=jeu.entetes).json()
    assert fiche["matriculeCnss"] == matricule


def test_l_import_cnss_enregistre_les_lignes_valides_et_explique_chaque_ligne_ignoree(
    plateforme: Plateforme, jeu: Jeu
) -> None:
    a, b = _employe(plateforme, jeu, "C"), _employe(plateforme, jeu, "D")
    matricule = _matricule()
    contenu = _classeur(
        [
            [1, "A", a["cin"], matricule, datetime(2024, 6, 1)],
            [2, "B", b["cin"], matricule, datetime(2024, 6, 1)],
            [3, "X", f"ZZ{jeu.marque}", _matricule(), datetime(2024, 6, 1)],
            [4, "Y", "9.00000E+11", _matricule(), datetime(2024, 6, 1)],
            [5, "Z", a["cin"], "12A", None],
        ]
    )

    reponse = _importer(plateforme, jeu, contenu)

    assert reponse.status_code == 200, reponse.text
    assert (reponse.json()["misAJour"], reponse.json()["ignores"]) == (1, 4)
    raisons = {ligne["numeroLigne"]: ligne["raison"] for ligne in reponse.json()["lignesIgnorees"]}
    assert raisons[3] == f"Matricule CNSS en doublon dans le fichier (CIN {a['cin']})"
    assert raisons[4] == "Aucun employé avec ce CIN"
    assert raisons[5].startswith("Le CIN ne contient")
    assert raisons[6] == "CIN en doublon dans le fichier"
    fiche = plateforme.client.get(f"/employees/{a['id']}", headers=jeu.entetes).json()
    assert fiche["matriculeCnss"] == matricule  # la ligne valide est enregistrée, sans attendre les autres (KAN-331)


def test_le_modele_cnss_porte_les_colonnes_attendues(plateforme: Plateforme, jeu: Jeu) -> None:
    modele = plateforme.client.get("/employees/import/cnss/modele", headers=jeu.entetes)

    assert modele.status_code == 200, modele.text
    entete = [c.value for c in next(load_workbook(BytesIO(modele.content)).worksheets[0].iter_rows(max_row=1))]
    assert entete == [
        "CIN", "Nom & prénom", "Mois de sortie", "Matricule CNSS", "Début de déclaration", "Fin de déclaration",
    ]  # fmt: skip


def test_un_fichier_sans_les_colonnes_cnss_est_refuse(plateforme: Plateforme, jeu: Jeu) -> None:
    classeur = Workbook()
    feuille = classeur.active
    assert feuille is not None
    feuille.append(["CIN", "Matricule"])
    sortie = BytesIO()
    classeur.save(sortie)

    reponse = _importer(plateforme, jeu, sortie.getvalue())

    assert reponse.status_code == 400
    assert "Matricule CNSS" in reponse.json()["message"]


def test_un_matricule_cnss_ne_peut_appartenir_qu_a_une_fiche(plateforme: Plateforme, jeu: Jeu) -> None:
    matricule = _matricule()
    _employe(plateforme, jeu, "E", matriculeCnss=matricule, dateDeclarationCnss="2024-06-01")
    doublon = plateforme.client.post(
        "/employees",
        headers=jeu.entetes,
        json={
            "nomPrenom": "AUTRE",
            "cin": f"AB{jeu.marque}F",
            "dateNaissance": "1990-01-02",
            "dateEmbauche": "2024-06-01",
            "fonctionId": jeu.fonction["id"],
            "chantierId": jeu.chantier["id"],
            "matriculeCnss": matricule,
            "salaire": 4000,
            "typeSalaire": "MENSUEL",
        },
    )
    assert doublon.status_code == 409, doublon.text
    invalide = plateforme.client.post(
        "/employees", headers=jeu.entetes, json={"matriculeCnss": "12 A", "nomPrenom": "X"}
    )
    assert invalide.status_code == 400


def test_l_attestation_word_suit_le_modele_et_accorde_la_civilite() -> None:
    attestation = Attestation(
        civilite=Civilite.MADAME,
        nom_prenom="Benali Sara",
        cin="AB123456",
        matricule_cnss="123456789",
        depuis=date(2024, 6, 1),
        fonction="CHAUFFEUR CAMION",
        fait_le=date(2025, 10, 10),
        capital_social=70_000_000,
    )

    document = Document(BytesIO(construire_docx(attestation)))

    paragraphes = [p.text for p in document.paragraphs]
    assert "MARRAKECH LE 10/10/2025" in paragraphes
    assert "ATTESTATION DE TRAVAIL" in paragraphes
    assert "La Direction" in paragraphes
    corps = next(p for p in document.paragraphs if p.text.startswith("Nous soussignés"))
    assert corps.text.startswith("Nous soussignés, la STE STAPORT S.A. attestons par la présente que Mme BENALI SARA ")
    assert "titulaire de la CIN N° AB123456, immatriculée à la CNSS sous N° 123456789" in corps.text
    assert f"en qualité de CHAUFFEUR CAMION depuis le 01/06/2024 jusqu{APOSTROPHE}à nos jours." in corps.text
    assert any("intéressée sur sa demande" in p for p in paragraphes)
    section = document.sections[0]
    assert section.header.part.blob.count(b"</pic:pic>") == 1  # l'en-tête ne garde que le logo
    assert "Direction des Ressources Humaines" not in "".join(p.text for p in section.header.paragraphs)
    pied = section.footer.tables[0].cell(0, 0).text
    assert pied.startswith("Société des Travaux d") and "Ponts et Routes - Société Anonyme" in pied
    assert "Capital Social : 70 000 000,00Dh | R.C : 96 537" in pied
    # Le modèle du propriétaire : Bahnschrift Light 14 pt, date en gras, titre en gras 16 pt sans soulignement,
    # corps aligné à gauche en interligne 1,5, « La Direction » centrée en 15 pt sans gras.
    normal = cast(ParagraphStyle, document.styles["Normal"])
    assert (normal.font.name, normal.font.size) == ("Bahnschrift Light", Pt(14))
    date_lieu = next(p for p in document.paragraphs if p.text.startswith("MARRAKECH"))
    assert date_lieu.alignment == WD_ALIGN_PARAGRAPH.RIGHT and date_lieu.runs[0].bold
    titre = next(p for p in document.paragraphs if p.text == "ATTESTATION DE TRAVAIL")
    assert titre.alignment == WD_ALIGN_PARAGRAPH.CENTER
    assert titre.runs[0].bold and not titre.runs[0].underline and titre.runs[0].font.size == Pt(16)
    assert corps.alignment is None and corps.paragraph_format.line_spacing == 1.5  # pyright: ignore[reportUnknownMemberType]
    signature = next(p for p in document.paragraphs if p.text == "La Direction")
    assert signature.alignment == WD_ALIGN_PARAGRAPH.CENTER
    assert not signature.runs[0].bold and signature.runs[0].font.size == Pt(15)
    assert {r.text for r in corps.runs if r.bold} == {
        "STE STAPORT S.A",
        "Mme BENALI SARA",
        "AB123456",
        "123456789",
        "CHAUFFEUR CAMION",
        "01/06/2024",
    }
    masculin = "".join(
        p.text for p in Document(BytesIO(construire_docx(replace(attestation, civilite=Civilite.MONSIEUR)))).paragraphs
    )
    assert "Mr. BENALI SARA titulaire" in masculin
    assert "immatriculé à la CNSS" in masculin and "intéressé sur" in masculin
    # « en qualité d'AGENT » : élision devant une voyelle.
    agent = Document(BytesIO(construire_docx(replace(attestation, fonction="AGENT ADMINISTRATIF"))))
    assert f"en qualité d{APOSTROPHE}AGENT ADMINISTRATIF depuis" in "".join(p.text for p in agent.paragraphs)


def test_l_attestation_se_telecharge_et_garde_la_civilite_choisie(
    plateforme: Plateforme,
    jeu: Jeu,
    creer_utilisateur: Callable[..., tuple[int, str]],
    connecter: Callable[[str, str], dict[str, Any]],
) -> None:
    sans_cnss = _employe(plateforme, jeu, "G")
    declare = _employe(plateforme, jeu, "H", matriculeCnss=_matricule(), dateDeclarationCnss="2024-06-01")
    _id, mdp = creer_utilisateur(roles=("CHARGE_RH",), username=f"charge-rh-{jeu.marque.lower()}")
    charge_rh = {"Authorization": f"Bearer {connecter(f'charge-rh-{jeu.marque.lower()}', mdp)['accessToken']}"}

    refusee = plateforme.client.post(
        f"/employees/{sans_cnss['id']}/attestation-travail", headers=charge_rh, json={"civilite": "MONSIEUR"}
    )
    assert refusee.status_code == 400
    assert refusee.json()["message"] == (
        "Attestation impossible : le matricule CNSS n'est pas renseigné ; "
        "la date de déclaration CNSS n'est pas renseignée."
    )

    reponse = plateforme.client.post(
        f"/employees/{declare['id']}/attestation-travail", headers=charge_rh, json={"civilite": "MONSIEUR"}
    )

    assert reponse.status_code == 200, reponse.text
    assert reponse.headers["content-type"] == (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert f"Attestation_de_travail_{declare['cin']}.docx" in reponse.headers["content-disposition"]
    document_word = Document(BytesIO(reponse.content))
    assert any("Mr. ALAMI YOUSSEF H" in p.text for p in document_word.paragraphs)
    # Sans libellé complet, l'attestation porte l'abréviation ; dès qu'il est renseigné, le libellé (2026-12-15).
    texte = "\n".join(p.text for p in document_word.paragraphs)
    assert f"CHAUFFEUR CAMION {jeu.marque}" in texte
    libelle = f"Chauffeur de camion porteur {jeu.marque}"
    complete = plateforme.client.put(
        f"/functions/{jeu.fonction['id']}",
        headers=jeu.entetes,
        json={"version": jeu.fonction["version"], "abreviation": jeu.fonction["abreviation"], "libelle": libelle},
    )
    assert complete.status_code == 200, complete.text
    avec_libelle = plateforme.client.post(
        f"/employees/{declare['id']}/attestation-travail", headers=charge_rh, json={"civilite": "MONSIEUR"}
    )
    texte = "\n".join(p.text for p in Document(BytesIO(avec_libelle.content)).paragraphs)
    assert libelle in texte and f"CHAUFFEUR CAMION {jeu.marque}" not in texte
    fiche_employe = plateforme.client.get(f"/employees/{declare['id']}", headers=jeu.entetes).json()
    assert fiche_employe["fonction"]["libelle"] == libelle
    assert "Capital Social : 70 000 000,00Dh" in document_word.sections[0].footer.tables[0].cell(0, 0).text
    fiche = plateforme.client.get(f"/employees/{declare['id']}", headers=jeu.entetes).json()
    assert fiche["civilite"] == "MONSIEUR"

    # Le capital se règle dans l'écran Paramètres et s'imprime sur les attestations suivantes.
    capital = next(
        p
        for p in plateforme.client.get("/parametres", headers=jeu.entetes).json()
        if p["cle"] == "societe.capital-social"
    )
    modifie = plateforme.client.put(
        f"/parametres/{capital['id']}", headers=jeu.entetes, json={"version": capital["version"], "valeur": "80000000"}
    )
    assert modifie.status_code == 200, modifie.text
    apres = plateforme.client.post(
        f"/employees/{declare['id']}/attestation-travail", headers=charge_rh, json={"civilite": "MONSIEUR"}
    )
    pied = Document(BytesIO(apres.content)).sections[0].footer.tables[0].cell(0, 0).text
    assert "Capital Social : 80 000 000,00Dh" in pied
    retour = {"version": modifie.json()["version"], "valeur": capital["valeur"]}
    assert plateforme.client.put(f"/parametres/{capital['id']}", headers=jeu.entetes, json=retour).status_code == 200
    mademoiselle = plateforme.client.post(
        f"/employees/{declare['id']}/attestation-travail", headers=charge_rh, json={"civilite": "MADEMOISELLE"}
    )
    assert mademoiselle.status_code == 400
    with plateforme.moteur.connect() as c:
        assert (
            c.execute(
                text(
                    "SELECT count(*) FROM audit_journal WHERE action = 'EMPLOYE_MODIFICATION' AND entite_id = :i "
                    "AND perimetre ->> 'origine' = 'ATTESTATION_TRAVAIL'"
                ),
                {"i": declare["id"]},
            ).scalar_one()
            == 1
        )

    # Le chargé RH gère les fiches (KAN-338), sans voir ni changer la rémunération.
    fiche = plateforme.client.get(f"/employees/{declare['id']}", headers=charge_rh).json()
    assert fiche["salaire"] is None and fiche["typeSalaire"] is None
    interdit = plateforme.client.put(
        f"/employees/{declare['id']}", headers=charge_rh, json={"version": fiche["version"], "salaire": 9000}
    )
    assert interdit.status_code == 403


def test_la_civilite_d_un_document_ne_reste_que_pour_qui_peut_modifier_l_identite(
    plateforme: Plateforme,
    jeu: Jeu,
    creer_utilisateur: Callable[..., tuple[int, str]],
    connecter: Callable[[str, str], dict[str, Any]],
) -> None:
    declare = _employe(plateforme, jeu, "J", matriculeCnss=_matricule(), dateDeclarationCnss="2024-06-01")
    nom = f"doc-{jeu.marque.lower()}"
    _id, mdp = creer_utilisateur(roles=("CHARGE_RH",), username=nom, refusees=("EMPLOYEE_IDENTITE_WRITE",))
    entetes = {"Authorization": f"Bearer {connecter(nom, mdp)['accessToken']}"}

    reponse = plateforme.client.post(
        f"/employees/{declare['id']}/attestation-travail", headers=entetes, json={"civilite": "MADAME"}
    )

    assert reponse.status_code == 200, reponse.text  # le document sort avec la civilité choisie
    assert any("Mme" in p.text for p in Document(BytesIO(reponse.content)).paragraphs)
    fiche = plateforme.client.get(f"/employees/{declare['id']}", headers=jeu.entetes).json()
    assert (fiche["civilite"], fiche["version"]) == (declare["civilite"], declare["version"])


def test_un_document_demande_aussi_la_lecture_de_ce_qu_il_imprime(
    plateforme: Plateforme,
    jeu: Jeu,
    creer_utilisateur: Callable[..., tuple[int, str]],
    connecter: Callable[[str, str], dict[str, Any]],
) -> None:
    """CNSS pour l'attestation, banque et RIB pour la lettre (KAN-358) : l'un manque, l'autre document reste ouvert."""
    declare = _employe(plateforme, jeu, "M", matriculeCnss=_matricule(), dateDeclarationCnss="2024-06-01")
    documents = ("attestation-travail", "domiciliation-salaire")

    def codes(suffixe: str, refusee: str) -> list[int]:
        nom = f"doc-{suffixe}-{jeu.marque.lower()}"
        _id, mdp = creer_utilisateur(roles=("CHARGE_RH",), username=nom, refusees=(refusee,))
        entetes = {"Authorization": f"Bearer {connecter(nom, mdp)['accessToken']}"}
        return [
            plateforme.client.post(
                f"/employees/{declare['id']}/{document}", headers=entetes, json={"civilite": "MONSIEUR"}
            ).status_code
            for document in documents
        ]

    # 400 : le droit est là, c'est la banque de la fiche qui manque.
    assert codes("cnss", "EMPLOYEE_CNSS_READ") == [200, 400], "le document a son propre droit (KAN-368)"
    assert codes("travail", "DOCUMENT_TRAVAIL_EDITER") == [403, 400]
    assert codes("banque", "EMPLOYEE_BANQUE_READ") == [200, 403]
    assert codes("fiche", "EMPLOYEE_READ") == [403, 403]


def test_l_export_de_la_liste_suit_les_filtres_et_les_droits(
    plateforme: Plateforme,
    jeu: Jeu,
    creer_utilisateur: Callable[..., tuple[int, str]],
    connecter: Callable[[str, str], dict[str, Any]],
) -> None:
    inconnu = _employe(plateforme, jeu, "K", dateNaissance="1985-01-01")
    _employe(plateforme, jeu, "L", nomPrenom="=BENALI SARA")
    nom = f"exp-{jeu.marque.lower()}"
    refusees = ("EMPLOYEE_REMUNERATION_READ", "EMPLOYEE_CNSS_READ", "EMPLOYEE_BANQUE_READ", "EMPLOYEE_PERSONNEL_READ")
    refusees += ("EMPLOYEE_SORTIE_READ",)
    _id, mdp = creer_utilisateur(roles=("SYSTEM_ADMIN",), username=nom, refusees=refusees)
    limite = {"Authorization": f"Bearer {connecter(nom, mdp)['accessToken']}"}

    def exporter(entetes: dict[str, str], **criteres: Any) -> list[tuple[Any, ...]]:
        corps = {"chantierIds": [jeu.chantier["id"]], **criteres}
        reponse = plateforme.client.post("/employees/export", headers=entetes, json=corps)
        assert reponse.status_code == 200, reponse.text
        return list(load_workbook(BytesIO(reponse.content)).worksheets[0].iter_rows(values_only=True))

    entete, *lignes = exporter(jeu.entetes)
    assert len(entete) == 20
    assert [ligne[1] for ligne in lignes] == ["ALAMI YOUSSEF K", "=BENALI SARA"]
    par_colonne = dict(zip(entete, lignes[0], strict=True))
    assert (par_colonne["Date de naissance"], par_colonne["Salaire (DH)"], par_colonne["Statut"]) == (
        "Date inconnue",
        4000,
        "En poste",
    )
    assert [ligne[0] for ligne in exporter(jeu.entetes, cin=inconnu["cin"])[1:]] == [inconnu["cin"]]

    entete_limitee, *_ = exporter(limite)
    identite, emploi = ("CIN", "Nom et prénom", "Civilité"), ("Chantier", "Fonction", "Équipe", "Statut")
    assert entete_limitee == (*identite, *emploi, "Date d'embauche", "Ancienneté (mois)")


def test_un_employe_sorti_n_a_pas_d_attestation_de_travail(plateforme: Plateforme, jeu: Jeu) -> None:
    sorti = _employe(plateforme, jeu, "I", matriculeCnss=_matricule(), dateDeclarationCnss="2024-06-01")
    sortie = {"version": sorti["version"], "periode": date.today().strftime("%Y-%m"), "motif": "Abandon"}
    enregistree = plateforme.client.post(f"/employees/{sorti['id']}/sortie", headers=jeu.entetes, json=sortie)
    assert enregistree.status_code == 200, enregistree.text

    reponse = plateforme.client.post(
        f"/employees/{sorti['id']}/attestation-travail", headers=jeu.entetes, json={"civilite": "MONSIEUR"}
    )

    assert reponse.status_code == 400
    assert reponse.json()["message"] == "Attestation impossible : cet employé a quitté son poste."


def test_l_import_cnss_refuse_une_declaration_anterieure_a_l_embauche(plateforme: Plateforme, jeu: Jeu) -> None:
    """KAN-351 : on recrute d'abord, on déclare ensuite ; la ligne est ignorée avec la date d'embauche."""
    employe = _employe(plateforme, jeu, "K")
    contenu = _classeur([[1, "K", employe["cin"], _matricule(), datetime(2024, 5, 31)]])
    reponse = _importer(plateforme, jeu, contenu)
    assert reponse.status_code == 200, reponse.text
    resultat = reponse.json()
    assert (resultat["misAJour"], resultat["ignores"]) == (0, 1)
    assert "précéder la date d'embauche (01/06/2024)" in resultat["lignesIgnorees"][0]["raison"]
    fiche = plateforme.client.get(f"/employees/{employe['id']}", headers=jeu.entetes).json()
    assert fiche["dateDeclarationCnss"] is None
