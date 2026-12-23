"""Une sortie a une seule vérité (`employe_sortie`) : les autres domaines la suivent, jamais l'inverse en conflit.

Le bulletin du mois porte « STC » ou « Abandon » dans son observation tant que l'employé est sorti à ce mois ; les
heures sup suivent ; modifier ensuite le bulletin ne défait pas la sortie."""

# ruff: noqa: F811  (les fixtures `jeu` et `entetes` importées de test_heuresupp sont reprises par nom)

from collections.abc import Callable
from typing import Any

from conftest import Plateforme
from sqlalchemy import text
from test_heuresupp import MOIS, PERIODE, Jeu, entetes, jeu  # noqa: F401  # pyright: ignore[reportUnusedImport]


def _confirmer(p: Plateforme, entetes: dict[str, str], employe: int, motif: str) -> Any:
    corps = {"periode": MOIS, "lignes": [{"employeId": employe, "motif": motif}]}
    return p.client.post("/employees/import/statuts", headers=entetes, json=corps)


def _bulletin(p: Plateforme, entetes: dict[str, str], jeu: Jeu) -> Any:
    return p.client.get(f"/paie/{jeu.bulletins[0]}", headers=entetes).json()


def _corps_bulletin(jeu: Jeu, bulletin: Any, observation: str | None) -> dict[str, Any]:
    return {
        "version": bulletin["version"],
        "fonctionId": jeu.fonction,
        "chantierId": jeu.chantier,
        "equipeId": jeu.equipe,
        "nombreJoursTravailles": "26",
        "salaireMensuel": "100.00",
        "salaireTotal": "100.00",
        "observation": observation,
    }


def _statut_et_sortie(p: Plateforme, employe: int) -> tuple[str, str | None]:
    with p.moteur.connect() as c:
        statut = c.execute(text("SELECT statut FROM employe WHERE id = :e"), {"e": employe}).scalar_one()
        motif = c.execute(
            text("SELECT motif FROM employe_sortie WHERE employee_id = :e AND periode = :p"),
            {"e": employe, "p": PERIODE},
        ).scalar_one_or_none()
    return statut, motif


def test_l_import_ecrit_le_motif_dans_l_observation_du_bulletin_et_ecrase_l_ancienne(
    plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str]
) -> None:
    employe = jeu.employes[0]
    bulletin = _bulletin(plateforme, entetes, jeu)
    plateforme.client.put(
        f"/paie/{jeu.bulletins[0]}", headers=entetes, json=_corps_bulletin(jeu, bulletin, "prime exceptionnelle")
    )

    en_stc = _confirmer(plateforme, entetes, employe, "STC")
    apres_stc = _bulletin(plateforme, entetes, jeu)["observation"]
    corrige = _confirmer(plateforme, entetes, employe, "Abandon")
    apres_abandon = _bulletin(plateforme, entetes, jeu)["observation"]

    assert en_stc.status_code == 200, en_stc.text
    assert apres_stc == "STC"
    assert corrige.status_code == 200, corrige.text
    assert apres_abandon == "Abandon"


def test_modifier_le_bulletin_apres_l_import_ne_defait_pas_la_sortie(
    plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str]
) -> None:
    employe = jeu.employes[0]
    assert _confirmer(plateforme, entetes, employe, "STC").status_code == 200
    bulletin = _bulletin(plateforme, entetes, jeu)

    retouche = plateforme.client.put(
        f"/paie/{jeu.bulletins[0]}",
        headers=entetes,
        json=_corps_bulletin(jeu, bulletin, bulletin["observation"]) | {"nombreJoursTravailles": "25"},
    )

    assert retouche.status_code == 200, retouche.text
    assert _statut_et_sortie(plateforme, employe) == ("INACTIF", "STC")


def test_le_mot_sortie_n_existe_plus_il_est_range_sous_abandon(
    plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str]
) -> None:
    bulletin = _bulletin(plateforme, entetes, jeu)

    reponse = plateforme.client.put(
        f"/paie/{jeu.bulletins[0]}", headers=entetes, json=_corps_bulletin(jeu, bulletin, " Sortie ")
    )

    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["observation"] == "Abandon"
    assert _statut_et_sortie(plateforme, jeu.employes[0]) == ("INACTIF", "Abandon")


def _compte_lie(p: Plateforme, creer_utilisateur: Callable[..., tuple[int, str]], employe: int) -> int:
    compte = creer_utilisateur(prefixe="coh")[0]
    with p.moteur.begin() as c:
        c.execute(text("UPDATE utilisateur SET employee_id = :e WHERE id = :u"), {"e": employe, "u": compte})
    return compte


def _actif(p: Plateforme, compte: int) -> bool:
    with p.moteur.connect() as c:
        return bool(c.execute(text("SELECT actif FROM utilisateur WHERE id = :u"), {"u": compte}).scalar_one())


def test_un_depart_constate_par_un_bulletin_coupe_les_acces_et_sa_correction_les_rend(
    plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str], creer_utilisateur: Callable[..., tuple[int, str]]
) -> None:
    employe = jeu.employes[0]
    compte = _compte_lie(plateforme, creer_utilisateur, employe)
    try:
        etats: list[tuple[str, bool]] = []
        for observation in ("STC", None):
            bulletin = _bulletin(plateforme, entetes, jeu)
            reponse = plateforme.client.put(
                f"/paie/{jeu.bulletins[0]}", headers=entetes, json=_corps_bulletin(jeu, bulletin, observation)
            )
            assert reponse.status_code == 200, reponse.text
            etats.append((_statut_et_sortie(plateforme, employe)[0], _actif(plateforme, compte)))
        assert etats == [("INACTIF", False), ("ACTIF", True)]
    finally:
        with plateforme.moteur.begin() as c:  # la fixture supprime l'employé
            c.execute(text("UPDATE utilisateur SET employee_id = NULL WHERE id = :u"), {"u": compte})


def test_un_bulletin_saisi_apres_la_sortie_porte_son_motif_et_ne_la_defait_pas(
    plateforme: Plateforme, jeu: Jeu, entetes: dict[str, str]
) -> None:
    """La RH enregistre la sortie avant la paie du mois : le dernier bulletin la reprend au lieu de l'effacer."""
    employe = jeu.employes[0]
    assert plateforme.client.delete(f"/paie/{jeu.bulletins[0]}", headers=entetes).status_code == 204
    with plateforme.moteur.begin() as c:  # le mois d'essai est futur : l'écran refuserait d'y poser la sortie
        c.execute(
            text(
                "INSERT INTO employe_sortie (employee_id, periode, motif, date_embauche) "
                "SELECT id, :p, 'STC', date_embauche FROM employe WHERE id = :e"
            ),
            {"e": employe, "p": PERIODE},
        )
        c.execute(
            text("UPDATE employe SET statut = 'INACTIF', chantier_id = NULL, equipe_id = NULL WHERE id = :e"),
            {"e": employe},
        )
    corps = _corps_bulletin(jeu, {"version": 0}, None) | {"employeeId": employe, "periode": MOIS}
    del corps["version"]

    reponse = plateforme.client.post("/paie", headers=entetes, json=corps)

    assert reponse.status_code == 201, reponse.text
    assert _statut_et_sortie(plateforme, employe) == ("INACTIF", "STC")
    assert reponse.json()["observation"] == "STC"
