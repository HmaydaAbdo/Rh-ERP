from http import HTTPStatus

from staport.platform.erreurs import ErreurMetier


class HeuresSuppInvalide(ErreurMetier):
    """Saisie refusée (HTTP 400, utilisée aussi pour « introuvable »)."""


class HeuresSuppGroupeModifie(ErreurMetier):
    statut = HTTPStatus.CONFLICT

    def __init__(self, actuel: int, confirme: int, sujet: str = "Le mois") -> None:
        super().__init__(
            f"{sujet} contient maintenant {actuel} lignes au lieu des {confirme} confirmées. "
            "Aucune ligne n'a été supprimée ; actualisez puis recommencez."
        )


class LigneIntrouvable(HeuresSuppInvalide):
    def __init__(self) -> None:
        super().__init__("La ligne d'heures supplémentaires demandée n'existe pas.")


class SalaireDejaRenseigne(HeuresSuppInvalide):
    def __init__(self, cin: str) -> None:
        super().__init__(
            f"Le salaire du CIN {cin} est déjà renseigné : il ne se remplace pas depuis les heures supplémentaires."
        )


class MontantNulNonConfirme(ErreurMetier):
    """Des heures vaudraient 0 DH faute de salaire, sans confirmation explicite (HTTP 409)."""

    statut = HTTPStatus.CONFLICT


class AutreChantierNonConfirme(ErreurMetier):
    """L'employé a déjà des heures sup. ce mois-là sur un autre chantier, sans confirmation explicite (HTTP 409)."""

    statut = HTTPStatus.CONFLICT


class InvalidHeuresSuppPeriode(ErreurMetier):
    def __init__(self, periode: str) -> None:
        super().__init__(f"Période invalide, format attendu aaaa-MM (ex. 2026-10) : {periode}")
