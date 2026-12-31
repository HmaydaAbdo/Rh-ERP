from datetime import date
from http import HTTPStatus

from staport.platform.erreurs import ErreurMetier

from .schemas import DoublonDetails, FicheProche


class EmployeeIntrouvable(ErreurMetier):
    statut = HTTPStatus.NOT_FOUND

    def __init__(self, i: int):
        super().__init__(f"Employé introuvable avec l'id : {i}")


class EmployeeDejaExistant(ErreurMetier):
    statut = HTTPStatus.CONFLICT

    def __init__(self, cin: str):
        super().__init__(f"Un employé existe déjà avec le CIN : {cin}")


class MatriculeCnssDejaUtilise(ErreurMetier):
    statut = HTTPStatus.CONFLICT

    def __init__(self, matricule: str):
        super().__init__(f"Le matricule CNSS {matricule} est déjà porté par un autre employé")


class RibDejaUtilise(ErreurMetier):
    statut = HTTPStatus.CONFLICT

    def __init__(self) -> None:
        super().__init__("Ce RIB est déjà porté par un autre employé")


class DomiciliationImpossible(ErreurMetier):
    """La fiche ne permet pas la domiciliation (HTTP 400) : employé sorti, banque ou RIB manquant."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self, raisons: list[str]):
        super().__init__("Domiciliation impossible : " + " ; ".join(raisons) + ".")


class AttestationImpossible(ErreurMetier):
    """La fiche ne permet pas d'attester (HTTP 400) : employé sorti ou déclaration CNSS incomplète."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self, raisons: list[str]):
        super().__init__("Attestation impossible : " + " ; ".join(raisons) + ".")


class CertificatImpossible(ErreurMetier):
    """La période d'emploi ne permet pas le certificat (HTTP 400) : employé en poste ou déclaration CNSS incomplète."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self, raisons: list[str]):
        super().__init__("Certificat impossible : " + " ; ".join(raisons) + ".")


class DeclarationInvalide(ErreurMetier):
    """Date de déclaration CNSS contraire à sa période d'emploi (HTTP 400)."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self, message: str):
        super().__init__(message)


class ReferenceInvalide(ErreurMetier):
    """Fonction, chantier ou équipe inexistant (HTTP 400)."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self, libelle: str, identifiant: int):
        super().__init__(f"{libelle} introuvable avec l'id : {identifiant}")


class EmployeeUtilise(ErreurMetier):
    """Fiche avec un historique (bulletins, heures supplémentaires, sorties) : jamais supprimée (HTTP 409, KAN-330)."""

    statut = HTTPStatus.CONFLICT

    def __init__(self, historique: str | None = None):
        porte = f" : {historique}" if historique else ""
        super().__init__(
            f"Cet employé a un historique{porte}. Il ne peut pas être supprimé : son historique doit rester. "
            "Pour un employé en poste, enregistrez sa sortie."
        )


class ErreurImportEmployee(ErreurMetier):
    """Fichier illisible, vide ou au mauvais format (HTTP 400)."""


class AgeInsuffisant(ErreurMetier):
    """Une date changée donne un âge sous le minimum à l'embauche (HTTP 400)."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self, message: str):
        super().__init__(message)


class ChangementCinNonConfirme(ErreurMetier):
    """Remplacement du CIN sans confirmation explicite (HTTP 409)."""

    statut = HTTPStatus.CONFLICT

    def __init__(self, ancien: str, nouveau: str):
        super().__init__(f"Confirmez le remplacement du CIN « {ancien} » par « {nouveau} ».")


class ChangementMatriculeNonConfirme(ErreurMetier):
    """Matricule CNSS enregistré changé ou effacé sans confirmation explicite (HTTP 409)."""

    statut = HTTPStatus.CONFLICT

    def __init__(self, ancien: str, nouveau: str | None):
        action = "l'effacement" if nouveau is None else f"le remplacement par « {nouveau} »"
        super().__init__(f"Confirmez {action} du matricule CNSS « {ancien} ».")


class DateEmbaucheIncoherente(ErreurMetier):
    """La nouvelle date d'embauche sort de la période d'emploi en cours (HTTP 400)."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self, message: str):
        super().__init__(message)


class SortieImpossible(ErreurMetier):
    """Sortie ou annulation contraire aux règles de la période d'emploi (HTTP 400)."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self, message: str):
        super().__init__(message)


class ReembaucheImpossible(ErreurMetier):
    """Réembauche contraire aux règles de la période d'emploi (HTTP 400)."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self, message: str):
        super().__init__(message)


class StatutNonModifiable(ErreurMetier):
    """Le statut ne change plus dans « Modifier » (HTTP 400)."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self) -> None:
        super().__init__("Le statut ne se modifie pas ici : utilisez « Sortie » ou « Annuler la sortie ».")


class MineurNonConfirme(ErreurMetier):
    """Employé de moins de 18 ans à l'embauche, sans confirmation explicite (HTTP 409)."""

    statut = HTTPStatus.CONFLICT

    def __init__(self, age: int):
        super().__init__(f"L'employé a {age} ans à la date d'embauche : confirmez l'embauche d'un mineur.")


class DoublonProbable(ErreurMetier):
    """CIN nouveau à un caractère près d'un CIN connu, sans confirmation explicite (HTTP 428, KAN-372) :
    l'écran montre la fiche ressemblante et propose la confirmation sur place."""

    statut = HTTPStatus.PRECONDITION_REQUIRED

    def __init__(self, cin: str, proches: list[FicheProche]):
        connus = " ; ".join(f"{x.nom_prenom or 'sans nom'} (CIN {x.cin})" for x in proches)
        super().__init__(
            f"Doublon probable : le CIN {cin} est à un caractère près de celui de {connus}. Corrigez le CIN, ou "
            "confirmez que ce sont deux personnes différentes.",
            DoublonDetails(fiches_proches=proches),
        )


class ChantierClotureNonReactive(ErreurMetier):
    """Affectation à un chantier clôturé sans demande de réactivation (HTTP 409)."""

    statut = HTTPStatus.CONFLICT

    def __init__(self, code: str):
        super().__init__(f"Le chantier {code} est clôturé : réactivez-le pour y embaucher.")


class ReactivationNonAutorisee(ErreurMetier):
    statut = HTTPStatus.FORBIDDEN

    def __init__(self, code: str):
        super().__init__(
            f"Le chantier {code} est clôturé et vous n'avez pas le droit de le réactiver : "
            "demandez-le à un responsable des chantiers."
        )


class GroupeNonModifiable(ErreurMetier):
    """Un champ d'un groupe que l'appelant ne peut pas modifier a changé (HTTP 403) : voir `droits.py`."""

    statut = HTTPStatus.FORBIDDEN

    def __init__(self, message: str):
        super().__init__(message)


class ActionNonAutorisee(ErreurMetier):
    """Une valeur envoyée exige un droit que l'appelant n'a pas (HTTP 403)."""

    statut = HTTPStatus.FORBIDDEN

    def __init__(self, message: str):
        super().__init__(message)


class SalaireNonEffacable(ErreurMetier):
    """Un salaire saisi se remplace, il ne s'efface pas (HTTP 400)."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self) -> None:
        super().__init__("Un salaire saisi ne peut pas être effacé : saisissez le nouveau montant.")


class AffectationIncoherente(ErreurMetier):
    """Un employé en poste garde un chantier ; un employé sorti n'a ni chantier ni équipe (HTTP 400)."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self, message: str):
        super().__init__(message)


class DeclarationAvantEmbauche(ErreurMetier):
    """Déclaration CNSS antérieure à l'embauche : on recrute d'abord, on déclare ensuite (HTTP 400, KAN-351)."""

    statut = HTTPStatus.BAD_REQUEST

    def __init__(self, embauche: date):
        super().__init__(f"La date de déclaration CNSS ne peut pas précéder la date d'embauche ({embauche:%d/%m/%Y}).")
