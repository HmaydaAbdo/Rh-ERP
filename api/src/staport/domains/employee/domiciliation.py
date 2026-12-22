"""Domiciliation irrévocable du salaire : lettre Word à la banque de l'employé (décisions du 2026-12-16).

Elle reprend le modèle de la Direction : papier à en-tête de la société (comme l'attestation de travail), date et lieu
à droite, « A MONSIEUR LE DIRECTEUR D'Attijariwafa Bank », objet, trois paragraphes, « La Direction ». Le genre du
directeur et la civilité de l'employé se choisissent à l'impression, pré-remplis par la banque et la fiche ; un choix
nouveau y reste (audité) pour la lettre suivante, seulement si l'appelant peut modifier la banque ou la fiche. Elle
n'est délivrée qu'à un employé en poste, avec banque et RIB (décision du 2026-12-18 : le genre du directeur ne bloque
plus, il se choisit sur place).
"""

from dataclasses import dataclass
from datetime import date
from io import BytesIO

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.banque.models import Banque, GenreDirecteur
from staport.domains.common.audit_contexte import Auditeur, TypeOperation

from . import repository
from .attestation import (
    APOSTROPHE,
    FORMULES,
    LIEU,
    SIGNATAIRE,
    TAILLE_CONTENU,
    TAILLE_SIGNATURE,
    TAILLE_VIDE,
    VOYELLES,
    DocumentGenere,
    LecteurCapitalSocial,
    creer_papier,
    lignes_vides,
)
from .exceptions import DomiciliationImpossible, EmployeeIntrouvable
from .models import Civilite, Employee, EmployeeStatut

OBJET = "OBJET\u00a0: Domiciliation irrévocable du salaire."
INTERLIGNE_CORPS = 1.5

# Paragraphe : des segments (texte, gras ?).
Paragraphe = list[tuple[str, bool]]


@dataclass(frozen=True)
class Domiciliation:
    civilite: Civilite
    nom_prenom: str
    cin: str
    rib: str
    banque: str
    genre_directeur: GenreDirecteur
    fait_le: date
    capital_social: int


def manques(x: Employee, banque: Banque | None, genre: GenreDirecteur | None) -> list[str]:
    """Ce qui empêche de domicilier : en poste, banque et RIB renseignés, destinataire choisi."""
    raisons: list[str] = []
    if x.statut != EmployeeStatut.ACTIF:
        raisons.append("l'employé n'est plus en poste")
    if banque is None or not x.rib:
        raisons.append("la banque et le RIB ne sont pas renseignés")
    elif genre is None:
        raisons.append(f"choisissez le destinataire : le directeur ou la directrice de {banque.nom}")
    return raisons


def _de(nom: str, *, majuscule: bool = True) -> str:
    """« D'Attijariwafa Bank », « DE CIH Bank » : élision devant une voyelle."""
    d, de = ("D", "DE") if majuscule else ("d", "de")
    return f"{d}{APOSTROPHE}{nom}" if nom[:1].upper() in VOYELLES else f"{de} {nom}"


def destinataire(genre: GenreDirecteur, banque: str) -> str:
    ligne = "A MONSIEUR LE DIRECTEUR" if genre is GenreDirecteur.MONSIEUR else "A MADAME LA DIRECTRICE"
    return f"{ligne} {_de(banque)}"


def corps(d: Domiciliation) -> list[Paragraphe]:
    formule = FORMULES[d.civilite][0]
    pronom = "il" if d.civilite is Civilite.MONSIEUR else "elle"
    return [
        [
            ("Nous avons bien reçu les instructions de ", False),
            (f"{formule} {d.nom_prenom.upper()},", True),
            (" CIN N°", False),
            (d.cin, True),
            (
                " pour virer irrévocablement à son compte ouvert chez votre établissement sous le numéro : "
                f"{d.rib} le montant des appointements et des primes dont {pronom} pourrait bénéficier.",
                False,
            ),
        ],
        [
            (
                "Nous vous donnons par la présente, accord sur cette domiciliation irrévocable qui ne pourra être "
                f"annulée qu{APOSTROPHE}avec le consentement préalable {_de(d.banque, majuscule=False)}. ",
                False,
            )
        ],
        [
            ("Dans le cas où ", False),
            (f"{formule} {d.nom_prenom.upper()}", True),
            (
                " ne fait plus partie de notre personnel, vous en serez informés et son solde de tout compte sera "
                "viré à votre agence.",
                False,
            ),
        ],
    ]


def construire_docx(d: Domiciliation) -> bytes:
    document = creer_papier(d.capital_social)
    date_lieu = document.add_paragraph()
    date_lieu.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    date_lieu.add_run(f"{LIEU} LE {d.fait_le:%d/%m/%Y}").bold = True
    lignes_vides(document, TAILLE_CONTENU)
    destinataire_p = document.add_paragraph()
    destinataire_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    destinataire_p.add_run(destinataire(d.genre_directeur, d.banque)).bold = True
    lignes_vides(document, TAILLE_CONTENU)
    document.add_paragraph().add_run(OBJET).bold = True
    lignes_vides(document, TAILLE_VIDE)
    salutation = document.add_paragraph()
    salutation.paragraph_format.left_indent = Pt(28)
    salutation.add_run("Monsieur," if d.genre_directeur is GenreDirecteur.MONSIEUR else "Madame,").bold = True
    lignes_vides(document, TAILLE_VIDE)
    for segments in corps(d):
        paragraphe = document.add_paragraph()
        paragraphe.paragraph_format.line_spacing = INTERLIGNE_CORPS
        for texte, gras in segments:
            paragraphe.add_run(texte).bold = gras
        lignes_vides(document, TAILLE_CONTENU)
    signature = document.add_paragraph()
    signature.alignment = WD_ALIGN_PARAGRAPH.CENTER
    signature.add_run(SIGNATAIRE).font.size = TAILLE_SIGNATURE
    flux = BytesIO()
    document.save(flux)
    return flux.getvalue()


class ServiceDomiciliation:
    def __init__(self, auditeur: Auditeur, parametres: LecteurCapitalSocial) -> None:
        self._auditeur = auditeur
        self._parametres = parametres

    async def generer(
        self,
        s: AsyncSession,
        i: int,
        civilite: Civilite,
        aujourd_hui: date,
        genre_directeur: GenreDirecteur | None = None,
        *,
        memoriser_civilite: bool,
        memoriser_destinataire: bool,
    ) -> DocumentGenere:
        """Le Word et son nom de fichier ; la civilité choisie ne reste sur la fiche, et le destinataire sur la banque,
        que si l'appelant peut les modifier (`memoriser_civilite`, `memoriser_destinataire`)."""
        async with s.begin():
            x = await repository.par_id(s, i)
            if x is None:
                raise EmployeeIntrouvable(i)
            banque = await s.get(Banque, x.banque_id) if x.banque_id is not None else None
            actuel = GenreDirecteur(banque.genre_directeur) if banque and banque.genre_directeur else None
            genre = genre_directeur or actuel
            raisons = manques(x, banque, genre)
            if raisons or banque is None or x.rib is None or genre is None:
                raise DomiciliationImpossible(raisons)
            domiciliation = Domiciliation(
                civilite=civilite,
                nom_prenom=x.nom_prenom,
                cin=x.cin,
                rib=x.rib,
                banque=banque.nom,
                genre_directeur=genre,
                fait_le=aujourd_hui,
                capital_social=await self._parametres.capital_social(s),
            )
            a_enregistrer = memoriser_civilite and x.civilite != civilite
            banque_id, genre_a_enregistrer = banque.id, memoriser_destinataire and genre != actuel
        if genre_a_enregistrer:
            action = self._auditeur.auditer(s, "BANQUE_MODIFICATION", TypeOperation.UPDATE, "Bank", banque_id)
            async with s.begin(), action as cible:
                fiche_banque = await s.get(Banque, banque_id)
                if fiche_banque is not None:
                    fiche_banque.genre_directeur = genre
                    cible.perimetre["origine"] = "DOMICILIATION_SALAIRE"
                    await s.flush()
        if a_enregistrer:
            action = self._auditeur.auditer(s, "EMPLOYE_MODIFICATION", TypeOperation.UPDATE, "Employee", i)
            async with s.begin(), action as cible:
                fiche = await repository.par_id(s, i)
                if fiche is None:
                    raise EmployeeIntrouvable(i)
                fiche.civilite = civilite
                cible.perimetre["origine"] = "DOMICILIATION_SALAIRE"
                await s.flush()
        return DocumentGenere(construire_docx(domiciliation), f"Domiciliation_de_salaire_{domiciliation.cin}.docx")
