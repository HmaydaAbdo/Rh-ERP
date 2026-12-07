"""Périodes d'emploi et bornes de la date d'embauche, calculées depuis les départs et les bulletins."""

from datetime import date

import pytest

from staport.domains.employee.periodes import Affectation, Depart, bornes_embauche, periodes_emploi

AUCUN: set[int] = set()


@pytest.mark.parametrize(
    ("departs", "bulletins", "actif", "attendu"),
    [
        (AUCUN, AUCUN, True, (None, None)),
        (AUCUN, {202403, 202404}, True, (None, 202403)),
        ({202406}, {202401, 202406}, True, (202406, None)),
        ({202406}, {202401, 202406, 202409}, True, (202406, 202409)),
        ({202406}, {202401, 202406}, False, (None, 202401)),
        ({202406, 202412}, {202401, 202406, 202409, 202412}, False, (202406, 202409)),
        ({202406, 202407}, {202401, 202406}, False, (None, 202401)),
    ],
)
def test_bornes_de_la_periode(departs: set[int], bulletins: set[int], actif: bool, attendu: object) -> None:
    assert bornes_embauche(departs, bulletins, actif=actif) == attendu


def _periodes(
    *,
    actif: bool,
    fiche: date,
    departs: list[Depart],
    bulletins: dict[int, int] | None = None,
) -> list[tuple[date | None, int | None, bool, int | None]]:
    calculees = periodes_emploi(
        actif=actif,
        embauche_fiche=fiche,
        fiche=Affectation(7),
        departs=departs,
        bulletins={mois: Affectation(chantier) for mois, chantier in (bulletins or {}).items()},
    )
    return [(p.date_embauche, p.sortie, p.en_cours, p.affectation.chantier_id) for p in calculees]


def test_sans_depart_une_seule_periode_en_cours() -> None:
    assert _periodes(actif=True, fiche=date(2024, 1, 2), departs=[]) == [(date(2024, 1, 2), None, True, 7)]


def test_sortie_puis_retour_donne_deux_periodes() -> None:
    depart = Depart(202406, "Fin de chantier", date(2024, 1, 2), 3)
    assert _periodes(actif=True, fiche=date(2024, 9, 1), departs=[depart]) == [
        (date(2024, 1, 2), 202406, False, 3),
        (date(2024, 9, 1), None, True, 7),
    ]


def test_un_retour_sans_nouvelle_date_laisse_la_periode_en_cours_a_verifier() -> None:
    depart = Depart(202406, "STC", date(2024, 1, 2))
    assert _periodes(actif=True, fiche=date(2024, 1, 2), departs=[depart])[-1] == (None, None, True, 7)


def test_une_date_perimee_sur_un_depart_cede_au_premier_mois_paye_de_sa_periode() -> None:
    departs = [Depart(202406, "STC", date(2024, 1, 2)), Depart(202412, "STC", date(2024, 1, 2))]
    bulletins = {202401: 1, 202406: 1, 202409: 2, 202412: 3}
    assert _periodes(actif=False, fiche=date(2024, 1, 2), departs=departs, bulletins=bulletins) == [
        (date(2024, 1, 2), 202406, False, 1),
        (date(2024, 9, 1), 202412, False, 3),
    ]


def test_un_ancien_depart_sans_date_ni_bulletin_reste_a_verifier() -> None:
    departs = [Depart(202406, "STC"), Depart(202412, "STC")]
    assert [p[0] for p in _periodes(actif=False, fiche=date(2024, 1, 2), departs=departs)] == [date(2024, 1, 2), None]


def test_sorti_sans_depart_enregistre_garde_sa_periode_au_mois_inconnu() -> None:
    assert _periodes(actif=False, fiche=date(2024, 1, 2), departs=[], bulletins={202403: 5}) == [
        (date(2024, 1, 2), None, False, 5)
    ]
