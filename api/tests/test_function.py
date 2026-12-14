"""Référentiel function : CRUD (abréviation obligatoire, libellé facultatif), recherche, version et audit."""

from typing import Any

from conftest import ADMIN, Plateforme
from sqlalchemy import text


def _entete(connexion: dict[str, Any]) -> dict[str, str]:
    return {"Authorization": f"Bearer {connexion['accessToken']}"}


def test_crud_fonction_et_recherche_sont_proteges_et_audites(plateforme: Plateforme, connecter: Any) -> None:
    assert plateforme.client.post("/functions", json={"abreviation": "Chef de projet"}).status_code == 401
    connexion = connecter(*ADMIN)
    entete = _entete(connexion)

    creee = plateforme.client.post("/functions", headers=entete, json={"abreviation": "  Chef de projet  "})
    assert creee.status_code == 201
    fonction = creee.json()
    assert (fonction["abreviation"], fonction["libelle"]) == ("Chef de projet", None)
    identifiant = fonction["id"]

    recherche = plateforme.client.post("/functions/search", headers=entete, json={"recherche": "projet"})
    assert recherche.status_code == 200
    assert [ligne["id"] for ligne in recherche.json()["content"]] == [identifiant]

    modifiee = plateforme.client.put(
        f"/functions/{identifiant}",
        headers=entete,
        json={"version": fonction["version"], "abreviation": "CDT", "libelle": " Conducteur   de travaux "},
    )
    assert modifiee.status_code == 200
    assert (modifiee.json()["abreviation"], modifiee.json()["libelle"]) == ("CDT", "Conducteur de travaux")
    par_libelle = plateforme.client.post("/functions/search", headers=entete, json={"recherche": "conducteur de"})
    assert [ligne["id"] for ligne in par_libelle.json()["content"]] == [identifiant]
    vide = plateforme.client.put(
        f"/functions/{identifiant}", headers=entete, json={"version": 1, "abreviation": "CDT", "libelle": "  "}
    )
    assert vide.status_code == 200 and vide.json()["libelle"] is None, "un libellé fait d'espaces n'est pas saisi"
    conflit = plateforme.client.put(
        f"/functions/{identifiant}", headers=entete, json={"version": fonction["version"], "abreviation": "Autre"}
    )
    assert conflit.status_code == 409

    assert plateforme.client.delete(f"/functions/{identifiant}", headers=entete).status_code == 204
    assert plateforme.client.get(f"/functions/{identifiant}", headers=entete).status_code == 404
    with plateforme.moteur.connect() as connexion:
        entites = set(
            connexion.execute(
                text("SELECT entite FROM audit_revision_entite WHERE entite = 'staport.rh.function.entities.Function'")
            ).scalars()
        )
    assert entites == {"staport.rh.function.entities.Function"}


def test_la_version_demarre_a_zero_et_s_incremente(plateforme: Plateforme, connecter: Any) -> None:
    """KAN-226 : SQLAlchemy démarrait à 1, le contrat veut 0."""
    entete = _entete(connecter(*ADMIN))
    creee = plateforme.client.post("/functions", headers=entete, json={"abreviation": "Version zéro"}).json()
    assert creee["version"] == 0
    modifiee = plateforme.client.put(
        f"/functions/{creee['id']}", headers=entete, json={"version": 0, "abreviation": "Version un"}
    )
    assert modifiee.json()["version"] == 1
