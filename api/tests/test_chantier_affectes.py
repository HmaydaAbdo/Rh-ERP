"""Employés en poste affectés à un chantier, annoncés avant sa clôture."""

import uuid
from collections.abc import Callable
from typing import Any

from conftest import ADMIN, Plateforme
from sqlalchemy import text


def test_le_chantier_annonce_ses_employes_en_poste(
    plateforme: Plateforme,
    connecter: Callable[[str, str], dict[str, Any]],
    creer_utilisateur: Callable[..., tuple[int, str]],
) -> None:
    marque = uuid.uuid4().hex[:6].upper()
    with plateforme.moteur.begin() as c:
        fonction = c.execute(
            text("INSERT INTO fonction (abreviation) VALUES (:l) RETURNING id"), {"l": f"AF{marque}"}
        ).scalar_one()
        chantier = c.execute(
            text("INSERT INTO chantier (code) VALUES (:c) RETURNING id"), {"c": f"AF{marque}"}
        ).scalar_one()
        for numero, statut in enumerate(("ACTIF", "ACTIF", "INACTIF")):
            c.execute(
                text(
                    "INSERT INTO employe (nom_prenom, cin, date_naissance, date_embauche, fonction_id, chantier_id, "
                    "statut) VALUES (:n, :n, '1990-01-01', '2020-01-01', :f, :c, :s)"
                ),
                {"n": f"AF{numero}{marque}", "f": fonction, "c": chantier if statut == "ACTIF" else None, "s": statut},
            )
    admin = {"Authorization": f"Bearer {connecter(*ADMIN)['accessToken']}"}
    nom = f"affectes-{marque.lower()}"
    _, mot_de_passe = creer_utilisateur(roles=(), username=nom)
    sans_droit = {"Authorization": f"Bearer {connecter(nom, mot_de_passe)['accessToken']}"}

    reponse = plateforme.client.get(f"/chantiers/{chantier}/affectes", headers=admin)
    absent = plateforme.client.get("/chantiers/999999999/affectes", headers=admin)
    refus = plateforme.client.get(f"/chantiers/{chantier}/affectes", headers=sans_droit)

    assert reponse.status_code == 200, reponse.text
    assert reponse.json() == {"nombre": 2}
    assert absent.status_code == 404, absent.text
    assert refus.status_code == 403, refus.text
