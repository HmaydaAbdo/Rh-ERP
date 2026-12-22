from datetime import date
from http import HTTPStatus

from staport.platform.erreurs import ErreurMetier

from .periode import afficher_periode


class PaieIntrouvable(ErreurMetier):
    """Bulletin absent (HTTP 404)."""

    statut = HTTPStatus.NOT_FOUND

    def __init__(self, identifiant: int):
        super().__init__(f"Bulletin de paie introuvable avec l'id : {identifiant}")


class PaieDejaExistante(ErreurMetier):
    """Doublon employé/mois (HTTP 409) ; le mois s'affiche AAAA-MM."""

    statut = HTTPStatus.CONFLICT

    def __init__(self, employee_id: int, periode: int):
        mois = afficher_periode(periode)
        super().__init__(f"Un bulletin de paie existe déjà pour l'employé id={employee_id} sur la période {mois}")


class ReembaucheRequise(ErreurMetier):
    """Bulletin d'un mois postérieur à la sortie d'un employé (HTTP 428) : l'écran propose « Réembaucher » sur place,
    puis enregistre le bulletin (KAN-329). Jamais de remise en poste silencieuse avec l'ancienne date d'embauche."""

    statut = HTTPStatus.PRECONDITION_REQUIRED

    def __init__(self, nom: str, periode_sortie: int | None):
        quand = f" en {afficher_periode(periode_sortie)}" if periode_sortie is not None else ""
        super().__init__(f"{nom} est sorti(e){quand} : réembauchez-le/la avant d'enregistrer ce bulletin.")


def raison_avant_embauche(periode: int, embauche: date) -> str:
    return (
        f"la paie de {afficher_periode(periode)} est antérieure à l'embauche du {embauche:%d/%m/%Y} : corrigez la date "
        "d'embauche de la fiche, ou retirez ce bulletin"
    )


class BulletinAvantEmbauche(ErreurMetier):
    """Bulletin d'un mois où la personne n'était pas encore employée (HTTP 400, KAN-354)."""

    def __init__(self, nom: str, periode: int, embauche: date) -> None:
        super().__init__(f"{nom} : {raison_avant_embauche(periode, embauche)}.")


class PeriodeObligatoire(ErreurMetier):
    def __init__(self) -> None:
        super().__init__("La période est obligatoire pour supprimer un groupe de bulletins (format aaaa-MM)")


class PaieGroupeModifie(ErreurMetier):
    statut = HTTPStatus.CONFLICT

    def __init__(self, actuel: int, attendu: int) -> None:
        super().__init__(
            f"Le groupe a changé depuis son affichage : {actuel} bulletin(s) correspondent maintenant, "
            f"{attendu} étaient attendus. Rien n'a été supprimé, actualisez la page."
        )


class PaieGroupeRestaurationConflit(ErreurMetier):
    """Le groupe entier est refusé si un bulletin employé/mois existe déjà ou si une référence n'existe plus."""

    statut = HTTPStatus.CONFLICT

    def __init__(self, conflits: int) -> None:
        super().__init__(
            f"Restauration refusée : {conflits} conflit(s) employé/mois ou référence manquante. "
            "Aucun bulletin n'a été restauré."
        )


class ReferenceInvalide(ErreurMetier):
    """Employé, fonction, chantier ou équipe inexistant (HTTP 400)."""


class ErreurImportPaie(ErreurMetier):
    """Import de paie refusé (HTTP 400)."""


class PeriodeInvalide(ErreurMetier):
    """Mois absent ou invalide (HTTP 400)."""


class AucunePaiePeriode(ErreurMetier):
    statut = HTTPStatus.NOT_FOUND

    def __init__(self, periode: str) -> None:
        super().__init__(f"Aucun bulletin de paie pour la période {periode} : aucun rapport à générer.")


class PaieLiee(ErreurMetier):
    """Bulletin encore référencé par des heures supplémentaires (HTTP 409)."""

    statut = HTTPStatus.CONFLICT


class ReferenceExportRefusee(ErreurMetier):
    """Référence d'export de l'assistant expirée, illisible ou émise pour un autre utilisateur (HTTP 404 : elle n'existe
    pas pour l'appelant, sans lui dire laquelle de ces raisons s'applique)."""

    statut = HTTPStatus.NOT_FOUND

    def __init__(self) -> None:
        super().__init__("Référence d'export invalide, expirée ou réservée à un autre utilisateur.")
