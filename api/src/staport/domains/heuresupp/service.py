"""Heures supplémentaires et forfaits mensuels."""

from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.chantier.models import Chantier
from staport.domains.common.audit_contexte import Auditeur, TypeOperation
from staport.domains.common.pagination import Pagination
from staport.domains.common.schemas import Page, creer_page
from staport.domains.employee.droits import DroitsEmploye
from staport.domains.employee.exceptions import EmployeeIntrouvable
from staport.domains.employee.models import Employee, TypeSalaire
from staport.domains.paie.periode import afficher_periode

from . import calcul, cumul, repository
from . import salaire as salaires
from .exceptions import (
    AutreChantierNonConfirme,
    HeuresSuppGroupeModifie,
    HeuresSuppInvalide,
    LigneIntrouvable,
    MontantNulNonConfirme,
)
from .models import HeureSupp
from .repository import Fiche, FicheEquipe
from .schemas import (
    Definitions,
    Groupe,
    HeuresSuppAnalytique,
    HeuresSuppCreationRequete,
    HeuresSuppModificationRequete,
    HeuresSuppRecherche,
    HeuresSuppSuppressionGroupe,
    HeureSuppReponse,
    Indicateurs,
)

ENTITE = "HeureSupp"
MESSAGE_DOUBLON = (
    "Une ligne d'heures supplémentaires existe déjà pour cet employé, ce mois-là, sur ce chantier : "
    "modifiez-la au lieu d'en ajouter une."
)
MESSAGE_SANS_PAIE = (
    "Aucun bulletin de paie pour cet employé ce mois-là : importez d'abord sa paie du mois, "
    "puis saisissez ses heures supplémentaires."
)
MESSAGE_AUTRE_CHANTIER = (
    "Cet employé a déjà des heures supplémentaires ce mois-là sur un autre chantier. "
    "Vérifiez les totaux, puis confirmez l'ajout."
)
MESSAGE_MONTANT_NUL = (
    "Net 0 DH, salaire à compléter : sans salaire utilisable sur la fiche, ces heures supplémentaires valent 0 DH. "
    "Complétez le salaire, ou confirmez l'enregistrement à 0 DH."
)
DEFINITIONS = Definitions(
    heures="Somme des P/H du mois, en heures décimales.",
    montant_dh="Somme de S/H × P/H, chaque ligne arrondie à l'entier de dirham (HALF_DOWN).",  # noqa: RUF001
    stc_dh="Somme du Montant pour les bulletins du même mois marqués exactement STC ou sortie.",
    forfait_dh="Somme des forfaits saisis séparément des heures, y compris pour un employé STC/sortie.",
    net_a_payer_dh="Somme de Montant − STC (DH) + Forfait.",  # noqa: RUF001
)


def rep(fiche: Fiche) -> HeureSuppReponse:
    ligne, employe, fonction, chantier = fiche
    return HeureSuppReponse(
        id=ligne.id,
        version=ligne.version,
        employee_id=employe.id,
        nom_prenom=employe.nom_prenom,
        cin=employe.cin,
        fonction_id=fonction.id,
        fonction=fonction.abreviation,
        chantier_id=chantier.id,
        code_chantier=chantier.code,
        chantier=chantier.nom,
        periode=ligne.periode,
        salaire_reference_dh=ligne.salaire_reference,
        type_salaire_reference=None
        if ligne.type_salaire_reference is None
        else TypeSalaire(ligne.type_salaire_reference),
        salaire_horaire_dh=ligne.salaire_horaire,
        heures_supplementaires=ligne.heures,
        montant_dh=ligne.montant,
        stc_ou_sortie=ligne.est_stc_ou_sortie,
        stc_dh=ligne.stc_dh,
        forfait_dh=ligne.forfait,
        net_a_payer_dh=ligne.net_a_payer,
    )


class _Cumul:
    def __init__(self, identifiant: int, code: str | None, libelle: str | None) -> None:
        self.identifiant, self.code = identifiant, code
        self.libelle = code if libelle is None else libelle
        self.lignes_heures = 0
        self.nombre_lignes = 0
        self.heures = self.montant = self.stc = self.forfait = self.net = calcul.ZERO
        self.employes: set[int] = set()

    def ajouter(self, ligne: HeureSupp) -> None:
        self.employes.add(ligne.employee_id)
        self.nombre_lignes += 1
        if ligne.heures is not None:
            self.lignes_heures += 1
            self.heures += ligne.heures
        self.montant += ligne.montant
        self.stc += ligne.stc_dh
        if ligne.forfait is not None:
            self.forfait += ligne.forfait
        self.net += ligne.net_a_payer

    def groupe(self) -> Groupe:
        return Groupe(
            id=self.identifiant,
            code=self.code,
            libelle=self.libelle,
            nombre_lignes=self.nombre_lignes,
            lignes_heures=self.lignes_heures,
            effectif=len(self.employes),
            heures=self.heures,
            montant_dh=self.montant,
            stc_dh=self.stc,
            forfait_dh=self.forfait,
            net_a_payer_dh=self.net,
        )


def _groupes(lignes: list[FicheEquipe], cle: str) -> list[Groupe]:
    cumuls: dict[int, _Cumul] = {}
    for ligne, _, fonction, chantier, equipe in lignes:
        if cle == "chantier":
            identifiant, code, libelle = chantier.id, chantier.code, chantier.nom or chantier.designation
        elif cle == "fonction":
            identifiant, code, libelle = fonction.id, fonction.abreviation, fonction.abreviation
        elif cle == "periode":
            identifiant = ligne.periode
            code = afficher_periode(identifiant)
            libelle = code
        else:
            identifiant = 0 if equipe is None else equipe.id
            code = None if equipe is None else equipe.code
            libelle = "Sans équipe" if equipe is None else equipe.libelle
        cumuls.setdefault(identifiant, _Cumul(identifiant, code, libelle)).ajouter(ligne)
    return sorted((c.groupe() for c in cumuls.values()), key=lambda g: g.net_a_payer_dh, reverse=True)


def _somme(valeurs: list[Decimal | None]) -> Decimal:
    return sum((v for v in valeurs if v is not None), calcul.ZERO)


class ServiceHeuresSupp:
    def __init__(self, auditeur: Auditeur) -> None:
        self._auditeur = auditeur

    async def rechercher(self, s: AsyncSession, c: HeuresSuppRecherche | None, p: Pagination) -> Page[HeureSuppReponse]:
        async with s.begin():
            lignes, total = await repository.rechercher(s, c or HeuresSuppRecherche(), p)
        return creer_page([rep(ligne) for ligne in lignes], p.taille, p.page, total)

    async def lire(self, s: AsyncSession, identifiant: int) -> HeureSuppReponse:
        async with s.begin():
            fiche = await repository.fiche(s, identifiant)
            if fiche is None:
                raise LigneIntrouvable
            return rep(fiche)

    async def periodes(self, s: AsyncSession) -> list[int]:
        async with s.begin():
            return await repository.periodes(s)

    async def analyser(self, s: AsyncSession, c: HeuresSuppRecherche | None) -> HeuresSuppAnalytique:
        criteres = c or HeuresSuppRecherche()
        async with s.begin():
            lignes = await repository.lignes_analytiques(s, criteres)
        entites = [ligne[0] for ligne in lignes]
        indicateurs = Indicateurs(
            employes=len({ligne.employee_id for ligne in entites}),
            lignes_heures=sum(1 for ligne in entites if ligne.heures is not None),
            heures=_somme([ligne.heures for ligne in entites]),
            montant_dh=_somme([ligne.montant for ligne in entites]),
            stc_dh=_somme([ligne.stc_dh for ligne in entites]),
            forfait_dh=_somme([ligne.forfait for ligne in entites]),
            net_a_payer_dh=_somme([ligne.net_a_payer for ligne in entites]),
        )
        return HeuresSuppAnalytique(
            periode=criteres.periode,
            indicateurs=indicateurs,
            par_periode=sorted(_groupes(lignes, "periode"), key=lambda groupe: groupe.id, reverse=True),
            par_chantier=_groupes(lignes, "chantier"),
            par_fonction=_groupes(lignes, "fonction"),
            par_equipe=_groupes(lignes, "equipe"),
            definitions=DEFINITIONS,
        )

    async def creer(self, s: AsyncSession, r: HeuresSuppCreationRequete, droits: DroitsEmploye) -> HeureSuppReponse:
        action = self._auditeur.auditer(s, "HEURES_SUP_CREATION_UNITAIRE", TypeOperation.CREATE, ENTITE)
        async with s.begin(), action as cible:
            if r.heures_supplementaires is None and r.forfait_dh is None:
                raise HeuresSuppInvalide("Saisissez des heures supplémentaires ou un forfait.")
            employe = await s.get(Employee, r.employee_id)
            if employe is None:
                raise EmployeeIntrouvable(r.employee_id)
            bulletin = await repository.paie_du_mois(s, r.employee_id, r.periode)
            if bulletin is None:
                raise HeuresSuppInvalide(MESSAGE_SANS_PAIE)
            chantier = await s.get(Chantier, r.chantier_id)
            if chantier is None:
                raise HeuresSuppInvalide("Le chantier sélectionné n'existe plus.")
            existantes = await repository.lignes_du_mois(s, r.employee_id, r.periode)
            if any(x.chantier_id == chantier.id for x, _ in existantes):
                raise HeuresSuppInvalide(MESSAGE_DOUBLON)
            stc = await repository.est_stc_du_mois(s, r.employee_id, r.periode, bulletin.observation)
            reference = None if r.heures_supplementaires is None else self._reference(employe, r, droits)
            taux = None if reference is None else reference[2]
            montant = calcul.montant(taux, r.heures_supplementaires)
            stc_dh = calcul.stc_dh(montant, stc)
            net = calcul.net_a_payer(montant, stc_dh, r.forfait_dh)
            totaux = cumul.du_mois(existantes, chantier, r.heures_supplementaires, r.forfait_dh, net)
            if totaux is not None and not r.confirmer_autre_chantier:
                raise AutreChantierNonConfirme(MESSAGE_AUTRE_CHANTIER, totaux)
            cible.perimetre["autreChantierConfirme"] = totaux is not None
            ligne = HeureSupp(
                employee_id=employe.id,
                paie_id=bulletin.id,
                fonction_id=bulletin.fonction_id,
                chantier_id=r.chantier_id,
                periode=r.periode,
                heures=r.heures_supplementaires,
                salaire_reference=None if reference is None else reference[0],
                type_salaire_reference=None if reference is None else reference[1],
                salaire_horaire=taux,
                montant=montant,
                est_stc_ou_sortie=stc,
                stc_dh=stc_dh,
                forfait=r.forfait_dh,
                net_a_payer=net,
            )
            s.add(ligne)
            try:
                await s.flush()
            except IntegrityError as erreur:  # deux saisies simultanées : la contrainte d'unicité tranche
                raise HeuresSuppInvalide(MESSAGE_DOUBLON) from erreur
            cible.identifiant = ligne.id
            fiche = await repository.fiche(s, ligne.id)
            if fiche is None:
                raise LigneIntrouvable
            return rep(fiche)

    @staticmethod
    def _reference(
        employe: Employee, r: HeuresSuppCreationRequete | HeuresSuppModificationRequete, droits: DroitsEmploye
    ) -> tuple[Decimal, TypeSalaire, Decimal]:
        """Salaire, type et taux de la fiche, complétée si la requête le demande ; des heures à 0 DH se confirment."""
        if r.salaire_dh is not None:
            salaires.completer(employe, r.salaire_dh, droits)
        reference = salaires.reference(employe)
        if salaires.a_completer(reference[2], r.heures_supplementaires) and not r.confirmer_montant_nul:
            raise MontantNulNonConfirme(MESSAGE_MONTANT_NUL)
        return reference

    async def modifier(
        self, s: AsyncSession, identifiant: int, r: HeuresSuppModificationRequete, droits: DroitsEmploye
    ) -> HeureSuppReponse:
        action = self._auditeur.auditer(s, "HEURES_SUP_MODIFICATION", TypeOperation.UPDATE, ENTITE, identifiant)
        async with s.begin(), action:
            ligne = await repository.par_id(s, identifiant)
            if ligne is None:
                raise LigneIntrouvable
            if ligne.version != r.version:
                raise HeuresSuppInvalide("Cette ligne a été modifiée entre-temps. Actualisez-la avant de réessayer.")
            if r.heures_supplementaires is None and r.forfait_dh is None:
                raise HeuresSuppInvalide("Saisissez des heures supplémentaires ou un forfait.")
            if r.heures_supplementaires is not None and not ligne.salaire_horaire:
                # Un taux enregistré reste figé ; une ligne sans taux (ou à 0) prend celui de la fiche.
                employe = await s.get_one(Employee, ligne.employee_id)
                ligne.salaire_reference, ligne.type_salaire_reference, ligne.salaire_horaire = self._reference(
                    employe, r, droits
                )
            taux = ligne.salaire_horaire
            montant = calcul.montant(taux, r.heures_supplementaires)
            stc_dh = calcul.stc_dh(montant, ligne.est_stc_ou_sortie)
            ligne.heures = r.heures_supplementaires
            if r.heures_supplementaires is None:
                ligne.salaire_reference = None
                ligne.type_salaire_reference = None
                ligne.salaire_horaire = None
            ligne.montant = montant
            ligne.stc_dh = stc_dh
            ligne.forfait = r.forfait_dh
            ligne.net_a_payer = calcul.net_a_payer(montant, stc_dh, r.forfait_dh)
            await s.flush()
            fiche = await repository.fiche(s, identifiant)
            if fiche is None:
                raise LigneIntrouvable
            return rep(fiche)

    async def supprimer(self, s: AsyncSession, identifiant: int) -> None:
        action = self._auditeur.auditer(s, "HEURES_SUP_SUPPRESSION", TypeOperation.DELETE, ENTITE, identifiant)
        async with s.begin(), action:
            ligne = await repository.par_id(s, identifiant)
            if ligne is None:
                raise LigneIntrouvable
            await s.delete(ligne)
            await s.flush()

    async def supprimer_mois(self, s: AsyncSession, periode: int, nombre_attendu: int) -> int:
        action = self._auditeur.auditer(s, "HEURES_SUP_SUPPRESSION_MOIS", TypeOperation.DELETE, ENTITE)
        async with s.begin(), action as cible:
            cible.perimetre = {"periode": afficher_periode(periode)}
            lignes = await repository.du_mois(s, periode)
            if len(lignes) != nombre_attendu:
                raise HeuresSuppGroupeModifie(len(lignes), nombre_attendu)
            for ligne in lignes:
                await s.delete(ligne)
            await s.flush()
            cible.nombre_elements = len(lignes)
            return len(lignes)

    async def supprimer_groupe(self, s: AsyncSession, criteres: HeuresSuppSuppressionGroupe) -> int:
        action = self._auditeur.auditer(s, "HEURES_SUP_SUPPRESSION_GROUPE", TypeOperation.DELETE, ENTITE)
        async with s.begin(), action as cible:
            cible.perimetre = {
                "periode": afficher_periode(criteres.periode),
                "chantierIds": criteres.chantier_ids,
                "equipeIds": criteres.equipe_ids,
                "fonctionIds": criteres.fonction_ids,
                "filtreCin": bool(criteres.cin and criteres.cin.strip()),
                "filtreNom": bool(criteres.nom_prenom and criteres.nom_prenom.strip()),
            }
            criteres_recherche = HeuresSuppRecherche.model_validate(criteres.model_dump(exclude={"nombre_attendu"}))
            lignes = await repository.pour_suppression(s, criteres_recherche)
            if len(lignes) != criteres.nombre_attendu:
                raise HeuresSuppGroupeModifie(len(lignes), criteres.nombre_attendu, "Le périmètre")
            for ligne in lignes:
                await s.delete(ligne)
            await s.flush()
            cible.nombre_elements = len(lignes)
            return len(lignes)
