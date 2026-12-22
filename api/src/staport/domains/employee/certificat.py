"""Certificat de travail (KAN-366) : document Word A4 sur le modèle de la Direction, pour un employé sorti.

Décisions du propriétaire (2026-12-22) : il est réservé aux employés sortis (STC ou Abandon) ; « depuis … jusqu'au … »
imprime le début et la fin de la déclaration CNSS de la période d'emploi quittée, et le certificat est refusé tant que
l'une manque. Un employé parti plusieurs fois a une période par départ : on choisit laquelle. La fonction est celle de
cette période, en libellé complet, à défaut l'abréviation. La mise en page est celle de l'attestation de travail.
"""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.common.audit_contexte import Auditeur
from staport.domains.function.models import Fonction

from . import repository
from .attestation import (
    APOSTROPHE,
    FORMULES,
    SOCIETE,
    DocumentGenere,
    LecteurCapitalSocial,
    Paragraphe,
    mettre_en_page,
    qualite,
    retenir_civilite,
)
from .cycles import cycles
from .exceptions import CertificatImpossible, EmployeeIntrouvable
from .models import Civilite, Employee, EmployeeStatut
from .schemas import EmployeeCycleReponse

TITRE = "CERTIFICAT DE TRAVAIL"
EMPLOYE_EN_POSTE = "cet employé est encore en poste"


@dataclass(frozen=True)
class Certificat:
    civilite: Civilite
    nom_prenom: str
    cin: str
    matricule_cnss: str
    depuis: date
    jusqu_au: date
    fonction: str
    fait_le: date
    capital_social: int


def manques(x: Employee, periode: EmployeeCycleReponse | None) -> list[str]:
    """Ce qui empêche de certifier la période d'emploi choisie."""
    if x.statut == EmployeeStatut.ACTIF:
        return [EMPLOYE_EN_POSTE]
    if periode is None:
        return ["aucune sortie n'est enregistrée ce mois-là"]
    raisons: list[str] = []
    if not x.matricule_cnss:
        raisons.append("le matricule CNSS n'est pas renseigné")
    if periode.date_declaration_cnss is None:
        raisons.append("la date de début de déclaration CNSS n'est pas renseignée")
    if periode.date_fin_declaration_cnss is None:
        raisons.append("la date de fin de déclaration CNSS n'est pas renseignée")
    return raisons


def corps(c: Certificat) -> list[Paragraphe]:
    """Le texte du certificat ; la raison sociale et les données de l'employé sont en gras."""
    formule, accord = FORMULES[c.civilite]
    return [
        [
            ("Nous soussignés, la ", False),
            (SOCIETE, True),
            (". attestons par la présente que ", False),
            (f"{formule} {c.nom_prenom.upper()}", True),
            (" titulaire de la CIN N° ", False),
            (c.cin, True),
            (f", immatriculé{accord} à la CNSS sous N° ", False),
            (c.matricule_cnss, True),
            (f", a travaillé au sein de notre Société en qualité {qualite(c.fonction)}", False),
            (c.fonction, True),
            (" depuis le ", False),
            (f"{c.depuis:%d/%m/%Y}", True),
            (f" jusqu{APOSTROPHE}au ", False),
            (f"{c.jusqu_au:%d/%m/%Y}", True),
            (".", False),
        ],
        [
            (
                f"Le présent certificat est délivré à l{APOSTROPHE}intéressé{accord} sur sa demande pour servir et "
                "valoir ce que de droit.",
                False,
            )
        ],
    ]


def construire_docx(c: Certificat) -> bytes:
    return mettre_en_page(TITRE, corps(c), c.fait_le, c.capital_social)


class ServiceCertificat:
    def __init__(self, auditeur: Auditeur, parametres: LecteurCapitalSocial) -> None:
        self._auditeur = auditeur
        self._parametres = parametres

    async def generer(
        self,
        s: AsyncSession,
        i: int,
        sortie: int,
        civilite: Civilite,
        aujourd_hui: date,
        *,
        memoriser_civilite: bool,
    ) -> DocumentGenere:
        """Le Word de la période close au mois `sortie` ; la civilité suit la règle de l'attestation."""
        async with s.begin():
            x = await repository.par_id(s, i)
            if x is None:
                raise EmployeeIntrouvable(i)
            periode = next((p for p in await cycles(s, i, avec_cnss=True) if p.sortie == sortie), None)
            raisons = manques(x, periode)
            if (
                raisons
                or periode is None
                or x.matricule_cnss is None
                or periode.date_declaration_cnss is None
                or periode.date_fin_declaration_cnss is None
            ):
                raise CertificatImpossible(raisons)
            fonction_id = periode.fonction_id or x.fonction_id
            abreviation, libelle = (
                await s.execute(select(Fonction.abreviation, Fonction.libelle).where(Fonction.id == fonction_id))
            ).one()
            certificat = Certificat(
                civilite=civilite,
                nom_prenom=x.nom_prenom,
                cin=x.cin,
                matricule_cnss=x.matricule_cnss,
                depuis=periode.date_declaration_cnss,
                jusqu_au=periode.date_fin_declaration_cnss,
                fonction=libelle or abreviation,
                fait_le=aujourd_hui,
                capital_social=await self._parametres.capital_social(s),
            )
            a_enregistrer = memoriser_civilite and x.civilite != civilite
        if a_enregistrer:
            await retenir_civilite(self._auditeur, s, i, civilite, origine="CERTIFICAT_TRAVAIL")
        return DocumentGenere(construire_docx(certificat), f"Certificat_de_travail_{certificat.cin}.docx")
