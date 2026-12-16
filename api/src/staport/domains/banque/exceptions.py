from http import HTTPStatus

from staport.platform.erreurs import ErreurMetier


class BanqueIntrouvable(ErreurMetier):
    statut = HTTPStatus.NOT_FOUND

    def __init__(self, identifiant: int) -> None:
        super().__init__(f"Banque introuvable avec l'id : {identifiant}")


class BanqueDejaExistante(ErreurMetier):
    statut = HTTPStatus.CONFLICT

    def __init__(self, valeur: str) -> None:
        super().__init__(f"Une banque existe déjà avec le nom ou le sigle : {valeur}")


class BanqueUtilisee(ErreurMetier):
    statut = HTTPStatus.CONFLICT

    def __init__(self) -> None:
        super().__init__("Cette banque est la banque d'au moins un employé et ne peut pas être supprimée.")
