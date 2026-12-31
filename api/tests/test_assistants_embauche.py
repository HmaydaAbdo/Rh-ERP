"""KAN-335 : les assistants d'import (Paie, heures supplémentaires) créent les fiches avec les règles d'Employés."""

# Les outils de fichier d'import sont repris de `test_paie_import_http`.
# pyright: reportPrivateUsage=false

import json
from datetime import date, timedelta
from typing import Any

import pytest
from conftest import ADMIN, Plateforme
from pydantic import ValidationError
from sqlalchemy import text
from test_paie_import_http import CORRECTIONS, PERIODE, _classeur, _fichier, _ligne, _poster

from staport.domains.employee.assistants import autoriser_creation, autoriser_mise_a_jour
from staport.domains.employee.droits import DroitsEmploye, Groupe
from staport.domains.employee.exceptions import ActionNonAutorisee, DoublonProbable, MineurNonConfirme
from staport.domains.employee.schemas import FicheProche
from staport.domains.heuresupp.schemas import ImportCreation
from staport.domains.paie.schemas import PaieImportCreationCorrection

ECRITURES = {
    "EMPLOYEE_READ",
    "EMPLOYEE_CREATE",
    "EMPLOYEE_UPDATE",
    "EMPLOYEE_IDENTITE_WRITE",
    "EMPLOYEE_EMPLOI_WRITE",
    "EMPLOYEE_PERSONNEL_READ",
    "EMPLOYEE_PERSONNEL_WRITE",
    "EMPLOYEE_REMUNERATION_READ",
    "EMPLOYEE_REMUNERATION_WRITE",
}
ADULTE = date(1990, 1, 1)
EMBAUCHE = date(2026, 1, 1)


@pytest.mark.parametrize("schema", [PaieImportCreationCorrection, ImportCreation])
@pytest.mark.parametrize(
    ("naissance", "embauche"),
    [
        (date.today(), EMBAUCHE),  # naissance non passée
        (ADULTE, date.today() + timedelta(days=1)),  # embauche future
        (date(2012, 1, 2), EMBAUCHE),  # moins de 15 ans à l'embauche
    ],
)
def test_les_deux_assistants_refusent_les_dates_qu_une_embauche_refuse(
    schema: type[PaieImportCreationCorrection] | type[ImportCreation], naissance: date, embauche: date
) -> None:
    with pytest.raises(ValidationError):
        schema.model_validate(
            {
                "numeroLigne": 4,
                "dateNaissance": naissance,
                "dateEmbauche": embauche,
                "fonctionId": 1,
                "salaire": 100,
            }
        )


def test_les_heures_supplementaires_refusent_un_salaire_nul() -> None:
    with pytest.raises(ValidationError):
        ImportCreation.model_validate(
            {"numeroLigne": 4, "dateNaissance": ADULTE, "dateEmbauche": EMBAUCHE, "fonctionId": 1, "salaire": 0}
        )


def _creer(droits: DroitsEmploye, naissance: date, **champs: Any) -> None:
    confirmations: dict[str, Any] = {"mineur_confirme": False, "proches": [], "doublon_confirme": False, **champs}
    autoriser_creation(droits, "ZD372002", naissance, EMBAUCHE, **confirmations)


@pytest.mark.parametrize("manquant", sorted(ECRITURES - {"EMPLOYEE_UPDATE"}))
def test_creer_une_fiche_demande_l_action_et_l_ecriture_de_chaque_groupe(manquant: str) -> None:
    with pytest.raises(ActionNonAutorisee):
        _creer(DroitsEmploye.de(ECRITURES - {manquant}), ADULTE)


def test_un_mineur_demande_une_confirmation() -> None:
    droits = DroitsEmploye.de(ECRITURES)
    with pytest.raises(MineurNonConfirme):
        _creer(droits, date(2010, 1, 1))
    _creer(droits, date(2010, 1, 1), mineur_confirme=True)


def test_un_cin_presque_identique_demande_une_confirmation() -> None:
    droits, proches = DroitsEmploye.de(ECRITURES), [FicheProche(employe_id=7, nom_prenom="Connu", cin="ZD372001")]
    with pytest.raises(DoublonProbable, match="Connu"):
        _creer(droits, ADULTE, proches=proches)
    _creer(droits, ADULTE, proches=proches, doublon_confirme=True)


def test_la_mise_a_jour_n_exige_que_les_groupes_qui_changent() -> None:
    sans_salaire = DroitsEmploye.de(ECRITURES - {"EMPLOYEE_REMUNERATION_WRITE"})
    autoriser_mise_a_jour(sans_salaire, [Groupe.IDENTITE, Groupe.EMPLOI])
    with pytest.raises(ActionNonAutorisee):
        autoriser_mise_a_jour(sans_salaire, [Groupe.REMUNERATION])
    with pytest.raises(ActionNonAutorisee):
        autoriser_mise_a_jour(DroitsEmploye.de(ECRITURES - {"EMPLOYEE_UPDATE"}), [])


def test_la_paie_ne_cree_un_mineur_qu_avec_confirmation(plateforme: Plateforme, connecter: Any) -> None:
    entetes = {"Authorization": f"Bearer {connecter(*ADMIN)['accessToken']}"}
    with plateforme.moteur.begin() as c:
        c.execute(text("INSERT INTO fonction (abreviation) VALUES ('Recrue KAN335') ON CONFLICT DO NOTHING"))
        c.execute(text("INSERT INTO chantier (code) VALUES ('CH-335') ON CONFLICT DO NOTHING"))
    ligne = _ligne("Jeune Recrue", "ZM335")
    ligne[1], ligne[11] = "Recrue KAN335", "CH-335"
    classeur = _classeur([ligne])

    def corriger(**champs: Any) -> Any:
        creation = {"numeroLigne": 4, "dateNaissance": "2010-01-01", "dateEmbauche": "2026-01-01", **champs}
        donnees = {"periode": PERIODE, "corrections": json.dumps({"creer": [creation]})}
        return _poster(plateforme, entetes, CORRECTIONS, files=_fichier(classeur), data=donnees)

    refus = corriger()
    assert refus.status_code == 409, refus.text
    assert "mineur" in refus.json()["message"]
    assert corriger(confirmerMineur=True).status_code == 200
    with plateforme.moteur.connect() as c:
        assert c.execute(text("SELECT count(*) FROM employe WHERE cin = 'ZM335'")).scalar_one() == 1
