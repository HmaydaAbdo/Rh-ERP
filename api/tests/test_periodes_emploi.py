"""Périodes d'emploi et bornes de la date d'embauche, calculées depuis les départs et les bulletins."""

from datetime import date

import pytest

from staport.domains.employee.periodes import Affectation, Depart, bornes_embauche, embauche_attendue, periodes_emploi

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


RETOUR = date(2024, 9, 15)
PREMIERE = date(2024, 2, 10)


@pytest.mark.parametrize(
    ("periode", "actif", "departs", "attendue"),
    [
        (202408, True, [], RETOUR),  # jamais sorti : avant l'embauche
        (202409, True, [], None),  # le mois de l'embauche, même commencé
        (202406, True, [(202406, PREMIERE)], None),  # période close : le mois de la sortie
        (202402, True, [(202406, PREMIERE)], None),
        (202401, True, [(202406, PREMIERE)], PREMIERE),  # avant la première embauche
        (202401, True, [(202406, None)], None),  # embauche de la période close inconnue : accepté
        (202408, True, [(202406, PREMIERE)], RETOUR),  # entre la sortie et le retour
        (202412, False, [(202410, RETOUR)], None),  # après la dernière sortie : relève de la réembauche
        (202408, False, [], RETOUR),  # sorti sans départ enregistré
    ],
)
def test_un_mois_sans_emploi_nomme_l_embauche_qu_il_precede(
    periode: int, actif: bool, departs: list[tuple[int, date | None]], attendue: date | None
) -> None:
    assert embauche_attendue(periode, embauche=RETOUR, actif=actif, departs=departs) == attendue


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


def _declarations(*, actif: bool, fiche: date, departs: list[Depart], declaration: date | None) -> list[date | None]:
    calculees = periodes_emploi(
        actif=actif,
        embauche_fiche=fiche,
        fiche=Affectation(7),
        departs=departs,
        bulletins={},
        declaration_fiche=declaration,
    )
    return [p.declaration_cnss for p in calculees]


def test_la_declaration_cnss_appartient_a_sa_periode() -> None:
    """KAN-351 : chaque période d'emploi a sa déclaration ; vide, elle est à déclarer."""
    premiere = Depart(202406, "STC", date(2024, 1, 2))
    # Revenu sans nouvelle déclaration : celle de la fiche reste à la période close, la période en cours attend.
    assert _declarations(actif=True, fiche=date(2024, 9, 1), departs=[premiere], declaration=date(2024, 1, 5)) == [
        date(2024, 1, 5),
        None,
    ]
    # Redéclaré : l'ancienne a été gardée sur le départ, la nouvelle est celle de la période en cours.
    gardee = Depart(202406, "STC", date(2024, 1, 2), declaration_cnss=date(2024, 1, 5))
    assert _declarations(actif=True, fiche=date(2024, 9, 1), departs=[gardee], declaration=date(2024, 9, 3)) == [
        date(2024, 1, 5),
        date(2024, 9, 3),
    ]
    # Une déclaration antérieure à l'embauche de la période en cours n'est pas la sienne.
    assert _declarations(actif=True, fiche=date(2024, 9, 10), departs=[premiere], declaration=date(2024, 9, 3)) == [
        None,
        None,
    ]
    assert _declarations(actif=True, fiche=date(2024, 1, 2), departs=[], declaration=date(2024, 1, 5)) == [
        date(2024, 1, 5)
    ]
    assert _declarations(actif=False, fiche=date(2024, 1, 2), departs=[premiere], declaration=date(2024, 1, 5)) == [
        date(2024, 1, 5)
    ]
