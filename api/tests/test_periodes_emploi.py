"""Bornes de la date d'embauche, calculées depuis les départs et les bulletins."""

import pytest

from staport.domains.employee.periodes import bornes_embauche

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
