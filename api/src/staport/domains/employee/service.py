from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Any, cast

from openpyxl import load_workbook
from openpyxl.utils.datetime import from_excel  # pyright: ignore
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from staport.domains.banque.models import Banque
from staport.domains.chantier.carte_filtre import chantiers_sur_carte
from staport.domains.chantier.models import Chantier
from staport.domains.common.audit_contexte import Auditeur, TypeOperation
from staport.domains.common.cles import CIN_REGLE, cin_canonique, cin_valide, cle
from staport.domains.common.fichier import decrire_fichier
from staport.domains.common.montant import arrondir_montant
from staport.domains.common.optimiste import verifier_version
from staport.domains.common.pagination import Pagination
from staport.domains.common.schemas import Page, creer_page
from staport.domains.equipe.models import Equipe
from staport.domains.function.models import Fonction
from staport.domains.heuresupp.models import HeureSupp
from staport.domains.paie.models import Paie
from staport.domains.paie.periode import afficher_periode

from . import propagation, repository
from .cnss import a_declarer, a_redeclarer, archiver_declaration, avant_embauche, poser_debut, refus_periode
from .comptes import ComptesEmploye
from .cycles import cycles as lire_cycles
from .cycles import filtrer, sans_employe
from .doublons import exiger_cin_distinct, fiches_proches
from .droits import GROUPES, DroitsEmploye, Groupe, message_refus
from .exceptions import (
    ActionNonAutorisee,
    AffectationIncoherente,
    AgeInsuffisant,
    ChangementCinNonConfirme,
    ChangementMatriculeNonConfirme,
    ChantierClotureNonReactive,
    DateEmbaucheIncoherente,
    DeclarationAvantEmbauche,
    DeclarationInvalide,
    DoublonProbable,
    EmployeeDejaExistant,
    EmployeeIntrouvable,
    EmployeeUtilise,
    ErreurImportEmployee,
    GroupeNonModifiable,
    MatriculeCnssDejaUtilise,
    MineurNonConfirme,
    ReactivationNonAutorisee,
    ReembaucheImpossible,
    ReferenceInvalide,
    RibDejaUtilise,
    SalaireNonEffacable,
    SortieImpossible,
    StatutNonModifiable,
)
from .import_statuts import analyser_statuts, importer_statuts
from .modele_fiches import FEUILLE_SAISIE, entetes_import, generer_modele, sans_colonne_retiree, verifier_entetes
from .models import Employee, EmployeeSortie, EmployeeStatut, type_pour
from .mouvements import anciennete_mois, correspond, derniers_bulletins, entrants_mois
from .periodes import bornes_embauche, mois
from .schemas import (
    AGE_INSUFFISANT,
    AGE_MAJORITE,
    AGE_MINIMUM,
    EMBAUCHE_FUTURE,
    BanqueResume,
    ChantierResume,
    CodeLigneImport,
    DeclarationPeriodeRequete,
    DimensionEmployes,
    DossierTravailReponse,
    EmployeeAnalytiqueReponse,
    EmployeeCreationRequete,
    EmployeeCycleReponse,
    EmployeeCyclesRecherche,
    EmployeeEntrantsMoisReponse,
    EmployeeEntrantsRecherche,
    EmployeeImportAnalyse,
    EmployeeImportChangement,
    EmployeeImportLigne,
    EmployeeImportReponse,
    EmployeeLigneIgnoree,
    EmployeeModificationRequete,
    EmployeePeriodeReponse,
    EmployeeRecherche,
    EmployeeReembauchePreparation,
    EmployeeReembaucheRequete,
    EmployeeRegroupementReponse,
    EmployeeReponse,
    EmployeeSortieAnnulationRequete,
    EmployeeSortieReponse,
    EmployeeSortieRequete,
    EmployeeSortieResultat,
    EmployeeSortiesMoisReponse,
    EmployeeSortiesRecherche,
    EmployeeStatutsAnalyse,
    EmployeeStatutsImportReponse,
    EmployeeStatutsImportRequete,
    EmployeeSuppressionBilan,
    EquipeResume,
    FicheProche,
    FonctionResume,
    TrancheReponse,
    TriRegroupement,
    age_a_l_embauche,
)


def _annees_revolues(depuis: date, jour: date) -> int:
    """Années entières écoulées (`Period.between(depuis, jour).getYears()`)."""
    return jour.year - depuis.year - ((jour.month, jour.day) < (depuis.month, depuis.day))


def _moins_un_an(jour: date) -> date:
    """`LocalDate.minusYears(1)` : un 29 février devient le 28."""
    try:
        return jour.replace(year=jour.year - 1)
    except ValueError:
        return jour.replace(year=jour.year - 1, day=28)


def _annees_moyennes(jours: int, effectif: int) -> Decimal | None:
    """Moyenne de jours en années à une décimale (HALF_UP sur 365,2425 jours) ; `None` sans employé."""
    if effectif == 0:
        return None
    return arrondir_montant(Decimal(jours) / (Decimal(effectif) * Decimal("365.2425")))


def _valeur_texte(valeur: str | None) -> str:
    """`String.valueOf` comparé sans casse : une valeur absente se lit « null »."""
    return "null" if valeur is None else valeur.lower()


async def reponses(s: AsyncSession, employes: list[Employee]) -> list[EmployeeReponse]:
    """Résumés de la fonction, du chantier et de l'équipe, chargés en lot (une requête par table, jamais par ligne)."""
    fonctions = {
        i: FonctionResume(id=i, abreviation=abreviation, libelle=libelle)
        for i, abreviation, libelle in (
            await s.execute(
                select(Fonction.id, Fonction.abreviation, Fonction.libelle).where(
                    Fonction.id.in_({x.fonction_id for x in employes})
                )
            )
        ).all()
    }
    chantiers = {
        i: ChantierResume(id=i, code=code, designation=designation)
        for i, code, designation in (
            await s.execute(
                select(Chantier.id, Chantier.code, Chantier.designation).where(
                    Chantier.id.in_({x.chantier_id for x in employes if x.chantier_id is not None})
                )
            )
        ).all()
    }
    equipes = {
        i: EquipeResume(id=i, code=code, libelle=libelle)
        for i, code, libelle in (
            await s.execute(
                select(Equipe.id, Equipe.code, Equipe.libelle).where(
                    Equipe.id.in_({x.equipe_id for x in employes if x.equipe_id is not None})
                )
            )
        ).all()
    }
    banques = {
        i: BanqueResume(id=i, nom=nom, sigle=sigle, genre_directeur=genre)
        for i, nom, sigle, genre in (
            await s.execute(
                select(Banque.id, Banque.nom, Banque.sigle, Banque.genre_directeur).where(
                    Banque.id.in_({x.banque_id for x in employes if x.banque_id is not None})
                )
            )
        ).all()
    }
    departs = await repository.derniers_departs(s, [x.id for x in employes])
    sorties = {i: periode for i, (periode, _, _) in departs.items()}
    # Seul un employé sorti montre sa sortie : revenu, il est dans une nouvelle période.
    partis = {x.id: departs[x.id] for x in employes if x.statut == EmployeeStatut.INACTIF and x.id in departs}
    sans_depart = (None, None, None)
    return [
        EmployeeReponse(
            id=x.id,
            version=x.version,
            nom_prenom=x.nom_prenom,
            cin=x.cin,
            date_naissance=x.date_naissance,
            date_embauche=x.date_embauche,
            anciennete_mois=anciennete(x.date_embauche, periode),
            fonction=fonctions[x.fonction_id],
            chantier=chantiers.get(x.chantier_id) if x.chantier_id is not None else None,
            equipe=equipes.get(x.equipe_id) if x.equipe_id is not None else None,
            salaire=x.salaire,
            type_salaire=x.type_salaire,
            statut=x.statut,
            matricule_cnss=x.matricule_cnss,
            date_declaration_cnss=x.date_declaration_cnss,
            cnss_a_redeclarer=a_redeclarer(x.statut, x.date_declaration_cnss, sorties.get(x.id), x.date_embauche),
            cnss_a_declarer=a_declarer(x.statut, x.date_declaration_cnss, sorties.get(x.id), x.date_embauche),
            civilite=x.civilite,
            banque=banques.get(x.banque_id) if x.banque_id is not None else None,
            rib=x.rib,
            periode_sortie=periode,
            motif_sortie=motif,
            date_fin_declaration_cnss=fin,
        )
        for x in employes
        for periode, motif, fin in (partis.get(x.id, sans_depart),)
    ]


def anciennete(embauche: date, sortie: int | None) -> int:
    """Mois entiers depuis l'embauche : jusqu'au mois de sortie, comme les Cycles d'emploi, ou jusqu'à aujourd'hui."""
    if sortie is not None:
        return anciennete_mois(embauche, sortie)
    jour = date.today()
    return max(0, (jour.year - embauche.year) * 12 + jour.month - embauche.month - (jour.day < embauche.day))


async def reponse(s: AsyncSession, x: Employee) -> EmployeeReponse:
    return (await reponses(s, [x]))[0]


def masquer(r: EmployeeReponse, droits: DroitsEmploye) -> EmployeeReponse:
    """Vide les champs des groupes que l'appelant ne lit pas : ils ne quittent jamais le serveur."""
    if not droits.lit(Groupe.PERSONNEL):
        r.date_naissance = None
    if not droits.lit(Groupe.REMUNERATION):
        r.salaire = None
        r.type_salaire = None
    if not droits.lit(Groupe.CNSS):
        r.matricule_cnss = None
        r.date_declaration_cnss = None
        r.date_fin_declaration_cnss = None
        r.cnss_a_redeclarer = False
        r.cnss_a_declarer = False
    if not droits.lit(Groupe.BANQUE):
        r.banque = None
        r.rib = None
    if not droits.lit(Groupe.SORTIE):
        r.periode_sortie = None
        r.motif_sortie = None
    return r


def periodes_lisibles(cycles: Sequence[EmployeeCycleReponse], droits: DroitsEmploye) -> list[EmployeePeriodeReponse]:
    """Les périodes de la fiche ; sans la lecture de la Sortie, ni le mois ni le motif du départ."""
    periodes = [sans_employe(x) for x in cycles]
    if not droits.lit(Groupe.SORTIE):
        for periode in periodes:
            periode.sortie = None
            periode.motif = None
    return periodes


def criteres_autorises(c: EmployeeRecherche | None, droits: DroitsEmploye) -> EmployeeRecherche:
    """Les critères de recherche sans les filtres sur un groupe que l'appelant ne lit pas."""
    criteres = (c or EmployeeRecherche()).model_copy()
    if not droits.lit(Groupe.REMUNERATION):
        criteres.salaire_a_completer = None
    if not droits.lit(Groupe.CNSS):
        criteres.matricule_cnss = None
        criteres.cnss_a_declarer = None
    if not droits.lit(Groupe.BANQUE):
        criteres.banque_ids = None
        criteres.rib_manquant = None
    return criteres


SALAIRE_INTERDIT = "Fixer le salaire demande le droit de modifier la rémunération."
CNSS_INTERDITE = "Renseigner la déclaration CNSS demande le droit de la modifier."
BANQUE_ILLISIBLE = "Regrouper par banque demande le droit de lire la banque et le RIB."
BANQUE_INTERDITE = "Renseigner la banque et le RIB demande le droit de les modifier."


SALAIRE_MAX = Decimal("9999999999")
LONGUEUR_REFERENCE = 100  # libellé d'une fonction, code d'un chantier


def salaire_cellule(valeur: Any) -> Decimal | None:
    """Salaire strictement positif arrondi à l'entier ; `None` si la cellule est vide ou inutilisable."""
    if valeur is None or isinstance(valeur, bool):
        return None
    try:
        nombre = Decimal(str(valeur).strip())
    except InvalidOperation:
        return None
    if not nombre.is_finite():
        return None
    montant = arrondir_montant(nombre)
    return montant if 0 < montant <= SALAIRE_MAX else None


def texte_affiche(valeur: Any) -> str | None:
    """Le texte affiché de la cellule, `None` si elle est vide ou blanche."""
    if valeur is None or isinstance(valeur, bool):
        texte = None if valeur is None else str(valeur).upper()
    elif isinstance(valeur, float) and valeur.is_integer():
        texte = str(int(valeur))
    elif isinstance(valeur, datetime | date):
        texte = valeur.isoformat()
    else:
        texte = str(valeur)
    return None if texte is None or not texte.strip() else texte


def date_cellule(valeur: Any) -> date | None:
    """`getCellAsLocalDate` : seule une cellule numérique (date ou nombre de série) donne une date."""
    if isinstance(valeur, datetime):
        return valeur.date()
    if isinstance(valeur, date):
        return valeur
    if isinstance(valeur, int | float) and not isinstance(valeur, bool):
        try:
            converti: object = from_excel(valeur)  # pyright: ignore[reportUnknownVariableType]
        except ValueError, OverflowError, TypeError:
            return None
        # Sous 1, openpyxl rend une heure (time) et non une date : la cellule n'en porte pas (KAN-340).
        return converti.date() if isinstance(converti, datetime) else None
    return None


def _raison_ligne(
    nom: str | None, cin: str | None, naissance: date | None, embauche: date | None, fonction: str | None,
    chantier: str | None,
) -> str | None:  # fmt: skip
    """Validation d'une ligne d'import, dans cet ordre : champs, longueurs, date de naissance, puis références."""
    manquants = [
        libelle
        for libelle, valeur in (
            ("Nom & prénom", nom), ("CIN", cin), ("Date de naissance", naissance), ("Date d'embauche", embauche),
            ("Fonction", fonction), ("Chantier", chantier),
        )
        if valeur is None
    ]  # fmt: skip
    if manquants:
        return "Champs obligatoires manquants ou invalides : " + ", ".join(manquants)
    if len((nom or "").strip()) > 150 or len((cin or "").strip()) > 30:
        return "Nom/prénom ou CIN trop long"
    if cast(date, naissance) >= date.today():
        return "La date de naissance doit être antérieure à aujourd" + chr(0x2019) + "hui"
    if cast(date, embauche) > date.today():
        return EMBAUCHE_FUTURE
    if age_a_l_embauche(cast(date, naissance), cast(date, embauche)) < AGE_MINIMUM:
        return AGE_INSUFFISANT
    return None


def _en_clair(periode: int) -> str:
    return f"{periode % 100:02d}/{periode // 100}"


def _lendemain_du_mois(periode: int) -> date:
    """Le 1er du mois qui suit `periode` (AAAAMM)."""
    annee, numero = divmod(periode, 100)
    return date(annee + numero // 12, numero % 12 + 1, 1)


COMPTES_INTERDITS = "Réactiver un compte de connexion demande le droit de gérer les comptes."
DETACHER_INTERDIT = "Détacher le compte de connexion de la fiche demande le droit de gérer les comptes."


def _historique(bulletins: int, heures_supp: int, sorties: int) -> str | None:
    """« 8 bulletins de paie et 1 sortie » ; `None` sans historique."""
    parties = [
        f"{n} {un if n == 1 else plusieurs}"
        for n, un, plusieurs in (
            (bulletins, "bulletin de paie", "bulletins de paie"),
            (heures_supp, "ligne d'heures supplémentaires", "lignes d'heures supplémentaires"),
            (sorties, "sortie", "sorties"),
        )
        if n
    ]
    if not parties:
        return None
    return parties[0] if len(parties) == 1 else ", ".join(parties[:-1]) + " et " + parties[-1]


@dataclass(frozen=True)
class PermisImport:
    """Ce que l'import peut faire de plus qu'ajouter des fiches, selon les droits de l'utilisateur (KAN-331)."""

    modifier: bool = False
    reembaucher: bool = False
    creer_fonctions: bool = False
    creer_chantiers: bool = False


@dataclass
class _LigneImport:
    numero: int
    nom: str
    cin: str
    naissance: date
    embauche: date
    fonction: str
    chantier: str
    salaire: Decimal | None
    # Références inconnues dont la ligne dépend, telles que l'import les créera (KAN-352).
    fonction_a_creer: str | None = None
    chantier_a_creer: str | None = None


@dataclass
class _PlanImport:
    fonctions: dict[str, int]
    chantiers: dict[str, Chantier]
    total: int = 0
    inchanges: int = 0
    nouveaux: list[_LigneImport] = field(default_factory=list[_LigneImport])
    retours: list[tuple[_LigneImport, Employee]] = field(default_factory=list[tuple[_LigneImport, Employee]])
    mises_a_jour: list[tuple[_LigneImport, Employee, list[EmployeeImportChangement]]] = field(
        default_factory=list[tuple[_LigneImport, Employee, list[EmployeeImportChangement]]]
    )
    conserves: list[EmployeeImportLigne] = field(default_factory=list[EmployeeImportLigne])
    mineurs: list[EmployeeImportLigne] = field(default_factory=list[EmployeeImportLigne])
    doublons: list[EmployeeImportLigne] = field(default_factory=list[EmployeeImportLigne])
    fonctions_a_creer: dict[str, str] = field(default_factory=dict[str, str])
    chantiers_a_creer: dict[str, str] = field(default_factory=dict[str, str])
    a_reactiver: list[Chantier] = field(default_factory=list[Chantier])
    erreurs: list[EmployeeLigneIgnoree] = field(default_factory=list[EmployeeLigneIgnoree])


def _raison_reference(
    cin: str, vus: set[str], salaire: Decimal | None, salaire_saisi: Any, fonction: str, chantier: str,
    plan: _PlanImport, permis: PermisImport, *, en_poste: bool,
) -> str | None:  # fmt: skip
    """Suite de `_raison_ligne` : CIN, doublon, salaire, puis fonction et chantier (créés si le droit le permet). La
    fonction d'un employé en poste n'est pas reprise du fichier : inconnue, elle ne refuse pas la ligne."""
    if not cin_valide(cin):
        return CIN_REGLE
    if cin in vus:
        return "CIN en doublon dans le fichier"
    if salaire is None and texte_affiche(salaire_saisi) is not None:
        return "Salaire invalide : un nombre supérieur à 0, ou laisser vide"
    for quoi, valeur, connus, peut in (
        ("Fonction", fonction, plan.fonctions, permis.creer_fonctions),
        ("Chantier", chantier, plan.chantiers, permis.creer_chantiers),
    ):
        if cle(valeur) in connus or (en_poste and quoi == "Fonction"):
            continue
        if not peut:
            return f"{quoi} introuvable : {valeur.strip()} (la créer demande le droit sur les {quoi.lower()}s)"
        if len(valeur.strip()) > LONGUEUR_REFERENCE:
            return f"{quoi} introuvable : trop longue pour être créée ({LONGUEUR_REFERENCE} caractères au plus)"
    return None


def _jour(valeur: date | None) -> str | None:
    return valeur.strftime("%d/%m/%Y") if valeur else None


def _montant(valeur: Decimal | None) -> str | None:
    return f"{valeur:,.0f}".replace(",", " ") if valeur is not None else None


def _changements(
    x: Employee, ligne: _LigneImport, libelles: dict[int, str], codes: dict[int, str]
) -> list[EmployeeImportChangement]:
    """Ce que la ligne change sur la fiche d'un employé en poste. La paie gagne (KAN-352) : la fonction et le salaire de
    la fiche restent, voir `_conserves` ; le fichier ne fait que compléter un salaire vide."""
    chantier = codes.get(x.chantier_id) if x.chantier_id is not None else None
    salaire_complete = ligne.salaire is not None and not x.salaire
    ecarts = (
        ("Nom & prénom", x.nom_prenom.strip(), ligne.nom, x.nom_prenom.strip() != ligne.nom),
        ("Date de naissance", _jour(x.date_naissance), _jour(ligne.naissance), x.date_naissance != ligne.naissance),
        ("Date d'embauche", _jour(x.date_embauche), _jour(ligne.embauche), x.date_embauche != ligne.embauche),
        ("Chantier", chantier, ligne.chantier, cle(chantier or "") != cle(ligne.chantier)),
        ("Salaire", _montant(x.salaire), _montant(ligne.salaire), salaire_complete),
    )
    return [EmployeeImportChangement(champ=c, avant=a, apres=b) for c, a, b, change in ecarts if change]


def _conserves(x: Employee, ligne: _LigneImport, libelles: dict[int, str]) -> list[EmployeeImportChangement]:
    """Les valeurs du fichier non reprises pour un employé en poste : la paie tient sa fonction et son salaire."""
    fonction = libelles.get(x.fonction_id)
    salaire_differe = ligne.salaire is not None and bool(x.salaire) and ligne.salaire != x.salaire
    ecarts = (
        ("Fonction", fonction, ligne.fonction, cle(fonction or "") != cle(ligne.fonction)),
        ("Salaire", _montant(x.salaire), _montant(ligne.salaire), salaire_differe),
    )
    return [EmployeeImportChangement(champ=c, avant=a, apres=b) for c, a, b, differe in ecarts if differe]


def _vue(
    ligne: _LigneImport,
    existant: Employee | None,
    *,
    age: int | None = None,
    periode_sortie: int | None = None,
    changements: list[EmployeeImportChangement] | None = None,
    proches: list[FicheProche] | None = None,
) -> EmployeeImportLigne:
    return EmployeeImportLigne(
        numero_ligne=ligne.numero,
        cin=ligne.cin,
        nom_prenom=ligne.nom,
        employe_id=existant.id if existant is not None else None,
        date_embauche=ligne.embauche,
        periode_sortie=periode_sortie,
        age=age,
        fonction_a_creer=ligne.fonction_a_creer,
        chantier_a_creer=ligne.chantier_a_creer,
        changements=changements or [],
        fiches_proches=proches or [],
    )


class ServiceEmployee:
    def __init__(self, auditeur: Auditeur, comptes: ComptesEmploye | None = None):
        self._auditeur = auditeur
        self._comptes = comptes

    async def rechercher(
        self, s: AsyncSession, c: EmployeeRecherche | None, p: Pagination, droits: DroitsEmploye
    ) -> Page[EmployeeReponse]:
        """Le tri et les filtres sur un groupe non lisible sont retirés : ils feraient deviner ses valeurs."""
        criteres = criteres_autorises(c, droits)
        interdits = droits.tris_interdits()
        p = replace(p, tri=tuple(t for t in p.tri if t[0] not in interdits))
        async with s.begin():
            rows, total = await repository.rechercher(s, criteres, p)
            contenu = await reponses(s, list(rows))
        return creer_page([masquer(r, droits) for r in contenu], p.taille, p.page, total)

    async def lister(
        self, s: AsyncSession, c: EmployeeRecherche | None, droits: DroitsEmploye
    ) -> list[EmployeeReponse]:
        """Tous les employés des filtres, par nom, sans les champs que l'appelant ne lit pas (export Excel)."""
        async with s.begin():
            trouves = await s.execute(
                select(Employee)
                .where(*repository.filtres(criteres_autorises(c, droits)))
                .order_by(Employee.nom_prenom, Employee.id)
            )
            contenu = await reponses(s, list(trouves.scalars()))
        return [masquer(r, droits) for r in contenu]

    async def a_declarer_cnss(
        self, s: AsyncSession, c: EmployeeRecherche | None, droits: DroitsEmploye
    ) -> list[EmployeeReponse]:
        """Tous les employés à déclarer à la CNSS parmi ceux des filtres, par nom."""
        criteres = criteres_autorises(c, droits).model_copy(update={"cnss_a_declarer": True})
        async with s.begin():
            trouves = await s.execute(
                select(Employee).where(*repository.filtres(criteres)).order_by(Employee.nom_prenom, Employee.id)
            )
            return await reponses(s, list(trouves.scalars()))

    async def lire(self, s: AsyncSession, i: int, droits: DroitsEmploye) -> EmployeeReponse:
        async with s.begin():
            x = await self._obtenir(s, i)
            r = await reponse(s, x)
        return masquer(r, droits)

    async def departs(self, s: AsyncSession, i: int) -> list[tuple[int, int, str]]:
        """Départs enregistrés d'un employé `(employé, mois, motif)`, du plus ancien au plus récent."""
        async with s.begin():
            return await repository.sorties(s, i)

    async def cycles(
        self, s: AsyncSession, recherche: EmployeeCyclesRecherche, droits: DroitsEmploye
    ) -> list[EmployeeCycleReponse]:
        """La déclaration CNSS de chaque période ne sort que pour qui lit la CNSS."""
        async with s.begin():
            carte = await chantiers_sur_carte(s) if recherche.sur_carte is not None else None
            if not droits.lit(Groupe.CNSS):
                # Le filtre des dates manquantes dirait qui est déclaré.
                recherche = recherche.model_copy(update={"dates_cnss_a_completer": False})
            return filtrer(await lire_cycles(s, avec_cnss=droits.lit(Groupe.CNSS)), recherche, carte)

    async def periodes(self, s: AsyncSession, i: int, droits: DroitsEmploye) -> list[EmployeePeriodeReponse]:
        async with s.begin():
            await self._obtenir(s, i)
            return periodes_lisibles(await lire_cycles(s, i, avec_cnss=droits.lit(Groupe.CNSS)), droits)

    async def dossier_travail(self, s: AsyncSession, i: int, droits: DroitsEmploye) -> DossierTravailReponse:
        """La fiche et les périodes, avec la CNSS et la sortie qu'impriment l'attestation et le certificat."""
        droits = droits.pour_documents()
        return DossierTravailReponse(employe=await self.lire(s, i, droits), periodes=await self.periodes(s, i, droits))

    @staticmethod
    async def _verifier_references(
        s: AsyncSession, fonction_id: int, chantier_id: int | None, equipe_id: int | None
    ) -> None:
        """Résolution des références : fonction, chantier, équipe, dans cet ordre."""
        if await s.get(Fonction, fonction_id) is None:
            raise ReferenceInvalide("Fonction", fonction_id)
        if chantier_id is not None and await s.get(Chantier, chantier_id) is None:
            raise ReferenceInvalide("Chantier", chantier_id)
        if equipe_id is not None and await s.get(Equipe, equipe_id) is None:
            raise ReferenceInvalide("Équipe", equipe_id)

    @staticmethod
    async def _verifier_domiciliation(
        s: AsyncSession, banque_id: int | None, rib: str | None, sauf_id: int | None = None
    ) -> None:
        """La banque existe et le RIB n'est sur la fiche d'aucun autre employé."""
        if banque_id is not None and await s.get(Banque, banque_id) is None:
            raise ReferenceInvalide("Banque", banque_id)
        if rib is not None and await repository.existe_rib(s, rib, sauf_id):
            raise RibDejaUtilise

    @staticmethod
    async def _verifier_nouvelle_embauche(s: AsyncSession, x: Employee, embauche: date) -> None:
        """Pas de date future, ni après le premier mois payé de la période, ni avant la sortie qui la précède."""
        if embauche > date.today():
            raise DateEmbaucheIncoherente(EMBAUCHE_FUTURE)
        departs = (await s.execute(select(EmployeeSortie.periode).where(EmployeeSortie.employee_id == x.id))).scalars()
        bulletins = (await s.execute(select(Paie.periode).where(Paie.employee_id == x.id))).scalars()
        apres, jusqua = bornes_embauche(set(departs), set(bulletins), actif=x.statut == EmployeeStatut.ACTIF)

        if apres is not None and mois(embauche) <= apres:
            raise DateEmbaucheIncoherente(
                f"La date d'embauche doit être postérieure à la sortie de {_en_clair(apres)}."
            )
        if jusqua is not None and mois(embauche) > jusqua:
            raise DateEmbaucheIncoherente(
                f"La date d'embauche ne peut pas dépasser {_en_clair(jusqua)}, premier mois d'activité de la période."
            )

    @staticmethod
    async def _reactiver_si_cloture(s: AsyncSession, chantier_id: int, *, demande: bool, permis: bool) -> None:
        """Affecter à un chantier clôturé le réactive, sur demande explicite et avec le droit sur les chantiers."""
        chantier = await s.get_one(Chantier, chantier_id)
        if not chantier.actif:
            if not demande:
                raise ChantierClotureNonReactive(chantier.code)
            if not permis:
                raise ReactivationNonAutorisee(chantier.code)
            chantier.actif = True

    async def creer(
        self, s: AsyncSession, r: EmployeeCreationRequete, droits: DroitsEmploye, *, peut_reactiver_chantier: bool
    ) -> EmployeeReponse:
        """Embauche : la fiche porte la période d'emploi en cours (cycles calculés, KAN-325). Sans l'écriture de la
        Rémunération, le salaire est refusé. Le salaire est facultatif pour tous : sans lui, la fiche naît « Salaire à
        compléter »."""
        action = self._auditeur.auditer(s, "EMPLOYE_CREATION", TypeOperation.CREATE, "Employee")
        async with s.begin(), action as cible:
            if not droits.ecrit(Groupe.REMUNERATION) and r.salaire is not None:
                raise ActionNonAutorisee(SALAIRE_INTERDIT)
            if not droits.ecrit(Groupe.CNSS) and (r.matricule_cnss or r.date_declaration_cnss):
                raise ActionNonAutorisee(CNSS_INTERDITE)
            if not droits.ecrit(Groupe.BANQUE) and (r.banque_id is not None or r.rib is not None):
                raise ActionNonAutorisee(BANQUE_INTERDITE)
            cin = r.cin.strip()
            if await repository.existe_cin(s, cin):
                raise EmployeeDejaExistant(cin)
            if r.matricule_cnss is not None and await repository.existe_matricule_cnss(s, r.matricule_cnss):
                raise MatriculeCnssDejaUtilise(r.matricule_cnss)
            await self._verifier_domiciliation(s, r.banque_id, r.rib)
            await self._verifier_references(s, r.fonction_id, r.chantier_id, r.equipe_id)
            age = age_a_l_embauche(r.date_naissance, r.date_embauche)
            if age < AGE_MAJORITE and not r.confirmer_mineur:
                raise MineurNonConfirme(age)
            await self._reactiver_si_cloture(
                s, r.chantier_id, demande=r.reactiver_chantier, permis=peut_reactiver_chantier
            )
            await exiger_cin_distinct(s, cin, confirme=r.confirmer_doublon)
            x = Employee(
                nom_prenom=r.nom_prenom,
                cin=cin,
                date_naissance=r.date_naissance,
                date_embauche=r.date_embauche,
                fonction_id=r.fonction_id,
                chantier_id=r.chantier_id,
                equipe_id=r.equipe_id,
                salaire=r.salaire,
                matricule_cnss=r.matricule_cnss,
                date_declaration_cnss=r.date_declaration_cnss,
                civilite=r.civilite,
                banque_id=r.banque_id,
                rib=r.rib,
            )
            if r.type_salaire is not None:
                x.type_salaire = r.type_salaire  # choix explicite de l'utilisateur
            s.add(x)
            await s.flush()
            cible.identifiant = x.id
            return await reponse(s, x)

    async def modifier(
        self,
        s: AsyncSession,
        i: int,
        r: EmployeeModificationRequete,
        droits: DroitsEmploye,
        *,
        peut_reactiver_chantier: bool,
    ) -> EmployeeReponse:
        """Seuls les champs envoyés changent. Un champ changé d'un groupe non modifiable est refusé (403) ; renvoyé
        inchangé, il est accepté. Un salaire saisi ne s'efface pas. Le statut ne change pas ici (Sortie, Annuler la
        sortie) ; un employé en poste garde un chantier."""
        action = self._auditeur.auditer(s, "EMPLOYE_MODIFICATION", TypeOperation.UPDATE, "Employee", i)
        async with s.begin(), action:
            x = await self._obtenir(s, i)
            verifier_version(r.version, x.version)
            confirmations = {
                "confirmer_mineur", "reactiver_chantier", "confirmer_cin", "confirmer_doublon",
                "confirmer_matricule_cnss",
            }  # fmt: skip
            fournis = r.model_fields_set - confirmations - {"version"}
            nouveau = {champ: getattr(r, champ) for champ in fournis}
            if "cin" in nouveau:
                nouveau["cin"] = nouveau["cin"].strip()
            if x.statut == EmployeeStatut.INACTIF:
                nouveau |= {"chantier_id": None, "equipe_id": None}  # un employé sorti ne garde aucune affectation
            changes = {champ for champ, valeur in nouveau.items() if valeur != getattr(x, champ)}
            if "statut" in changes:
                raise StatutNonModifiable
            for groupe, declaration in GROUPES.items():
                if changes & declaration.champs and not droits.ecrit(groupe):
                    raise GroupeNonModifiable(message_refus(groupe))
            # Un salaire à 0 est un salaire vide : il ne remplace rien (KAN-363).
            if "salaire" in changes and not nouveau["salaire"] and (x.salaire or nouveau["salaire"] is not None):
                raise SalaireNonEffacable
            if "cin" in changes and await repository.existe_cin(s, nouveau["cin"], i):
                raise EmployeeDejaExistant(nouveau["cin"])
            # Une simple différence de majuscules ne change pas l'identité : rien à confirmer.
            if "cin" in changes and nouveau["cin"].upper() != x.cin.strip().upper():
                if not r.confirmer_cin:
                    raise ChangementCinNonConfirme(x.cin, nouveau["cin"])
                await exiger_cin_distinct(s, nouveau["cin"], confirme=r.confirmer_doublon, sauf_id=i)
            if "matricule_cnss" in changes and nouveau["matricule_cnss"] is not None:
                if await repository.existe_matricule_cnss(s, nouveau["matricule_cnss"], i):
                    raise MatriculeCnssDejaUtilise(nouveau["matricule_cnss"])
            if "matricule_cnss" in changes and x.matricule_cnss is not None and not r.confirmer_matricule_cnss:
                raise ChangementMatriculeNonConfirme(x.matricule_cnss, nouveau["matricule_cnss"])
            if changes & {"banque_id", "rib"}:
                await self._verifier_domiciliation(s, nouveau["banque_id"], nouveau["rib"], i)
            chantier = nouveau.get("chantier_id", x.chantier_id)
            equipe = nouveau.get("equipe_id", x.equipe_id)
            if x.statut == EmployeeStatut.ACTIF and chantier is None:
                raise AffectationIncoherente("Un employé en poste doit avoir un chantier.")
            await self._verifier_references(
                s, nouveau.get("fonction_id", x.fonction_id), chantier if "chantier_id" in changes else None,
                equipe if "equipe_id" in changes else None,
            )  # fmt: skip
            if changes & {"date_naissance", "date_embauche"}:
                # Les fiches anciennes ne sont pas bloquées : la règle d'âge ne joue que si une date change.
                age = age_a_l_embauche(
                    nouveau.get("date_naissance", x.date_naissance), nouveau.get("date_embauche", x.date_embauche)
                )
                if age < AGE_MINIMUM:
                    raise AgeInsuffisant(AGE_INSUFFISANT)
                if age < AGE_MAJORITE and not r.confirmer_mineur:
                    raise MineurNonConfirme(age)
            if "chantier_id" in changes and chantier is not None:
                await self._reactiver_si_cloture(
                    s, chantier, demande=r.reactiver_chantier, permis=peut_reactiver_chantier
                )
            if "date_embauche" in changes:
                await self._verifier_nouvelle_embauche(s, x, nouveau["date_embauche"])
            if changes & {"date_embauche", "date_declaration_cnss"}:
                # On recrute d'abord, on déclare ensuite (KAN-351). Une déclaration déjà antérieure à l'embauche (celle
                # d'une période précédente, à refaire) ne bloque pas la correction de la date d'embauche.
                embauche = nouveau.get("date_embauche", x.date_embauche)
                declaration = nouveau.get("date_declaration_cnss", x.date_declaration_cnss)
                etait_en_regle = not avant_embauche(x.date_declaration_cnss, x.date_embauche)
                if avant_embauche(declaration, embauche) and ("date_declaration_cnss" in changes or etait_en_regle):
                    raise DeclarationAvantEmbauche(embauche)
            if "date_declaration_cnss" in changes and nouveau["date_declaration_cnss"] is not None:
                await archiver_declaration(s, x, nouveau["date_declaration_cnss"])
            for champ in changes - {"salaire", "type_salaire"}:
                setattr(x, champ, nouveau[champ])
            if "salaire" in changes:
                x.salaire = nouveau["salaire"]  # le modèle Employee déduit le type du montant
            if "type_salaire" in changes:
                # Un choix explicite l'emporte ; un type vidé se redéduit du montant.
                choix = nouveau["type_salaire"]
                x.type_salaire = choix or (None if x.salaire is None else type_pour(x.salaire))
            await s.flush()
            return masquer(await reponse(s, x), droits)

    async def sortir(
        self, s: AsyncSession, i: int, r: EmployeeSortieRequete, droits: DroitsEmploye
    ) -> EmployeeSortieResultat:
        """Clôt la période en cours au mois choisi : la sortie garde sa date d'embauche, son chantier et son équipe ; la
        fiche passe « Sorti » et ses comptes de connexion sont désactivés. Ni mois futur, ni avant l'embauche, ni avant
        le dernier mois payé."""
        action = self._auditeur.auditer(s, "EMPLOYE_SORTIE", TypeOperation.UPDATE, "Employee", i)
        async with s.begin(), action:
            x = await self._obtenir(s, i)
            verifier_version(r.version, x.version)
            if x.statut == EmployeeStatut.INACTIF:
                raise SortieImpossible("L'employé est déjà sorti.")
            if r.periode > mois(date.today()):
                raise SortieImpossible("Le mois de sortie ne peut pas être futur.")
            if r.periode < mois(x.date_embauche):
                raise SortieImpossible(
                    f"Le mois de sortie ne peut pas précéder l'embauche ({_en_clair(mois(x.date_embauche))})."
                )
            paye = select(func.max(Paie.periode)).where(Paie.employee_id == i)
            dernier_paye = (await s.execute(paye)).scalar()
            if dernier_paye is not None and r.periode < dernier_paye:
                raise SortieImpossible(
                    f"Le mois de sortie ne peut pas précéder le dernier mois payé ({_en_clair(dernier_paye)})."
                )
            deja = await s.execute(
                select(EmployeeSortie.id).where(EmployeeSortie.employee_id == i, EmployeeSortie.periode == r.periode)
            )
            if deja.scalar_one_or_none() is not None:
                raise SortieImpossible("Une sortie est déjà enregistrée pour ce mois.")
            fin = r.date_fin_declaration_cnss
            if fin is not None and not droits.ecrit(Groupe.CNSS):
                raise GroupeNonModifiable(message_refus(Groupe.CNSS))
            s.add(
                EmployeeSortie(
                    employee_id=i,
                    periode=r.periode,
                    motif=r.libelle(),
                    date_embauche=x.date_embauche,
                    chantier_id=x.chantier_id,
                    equipe_id=x.equipe_id,
                    date_fin_declaration_cnss=fin,
                )
            )
            x.statut = EmployeeStatut.INACTIF
            x.chantier_id = None
            x.equipe_id = None
            await s.flush()
            if fin is not None:
                periodes = await lire_cycles(s, i, avec_cnss=True)
                debut = periodes[-1].date_declaration_cnss
                if (refus := refus_periode(periodes, r.periode, debut, fin)) is not None:
                    raise SortieImpossible(f"{refus}.")
            await propagation.sortie_modifiee(s, i, r.periode)
            comptes = await self._comptes.desactiver_comptes_employe(s, i) if self._comptes else []
            return EmployeeSortieResultat(employe=masquer(await reponse(s, x), droits), comptes=comptes)

    async def modifier_declaration_periode(
        self, s: AsyncSession, i: int, r: DeclarationPeriodeRequete, droits: DroitsEmploye
    ) -> list[EmployeePeriodeReponse]:
        """Début et fin de déclaration CNSS d'une période close, désignée par son mois de sortie ou son numéro."""
        action = self._auditeur.auditer(s, "EMPLOYE_MODIFICATION", TypeOperation.UPDATE, "Employee", i)
        async with s.begin(), action as cible:
            x = await self._obtenir(s, i)
            periodes = await lire_cycles(s, i, avec_cnss=True)
            cherche = r.sortie or next((p.sortie for p in periodes if p.numero == r.numero), None)
            sortie = (
                await s.execute(
                    select(EmployeeSortie).where(EmployeeSortie.employee_id == i, EmployeeSortie.periode == cherche)
                )
            ).scalar_one_or_none()
            if cherche is None or sortie is None:
                quand = "pour cette période" if r.sortie is None else f"en {_en_clair(r.sortie)}"
                raise DeclarationInvalide(f"Aucune sortie enregistrée {quand}.")
            periode = next(p for p in periodes if p.sortie == cherche)
            actuel = periode.date_declaration_cnss
            debut = r.date_declaration_cnss if "date_declaration_cnss" in r.model_fields_set else actuel
            fin = sortie.date_fin_declaration_cnss
            if "date_fin_declaration_cnss" in r.model_fields_set:
                fin = r.date_fin_declaration_cnss
            if (refus := refus_periode(periodes, cherche, debut, fin)) is not None:
                raise DeclarationInvalide(f"{refus}.")
            if debut != actuel:
                await poser_debut(s, x, sortie, debut, actuel=actuel, derniere=periode is periodes[-1])
            sortie.date_fin_declaration_cnss = fin
            cible.perimetre["sortie"] = afficher_periode(cherche)
            await s.flush()
            return periodes_lisibles(await lire_cycles(s, i, avec_cnss=droits.lit(Groupe.CNSS)), droits)

    async def annuler_sortie(
        self,
        s: AsyncSession,
        i: int,
        r: EmployeeSortieAnnulationRequete,
        droits: DroitsEmploye,
        *,
        peut_reactiver_chantier: bool,
    ) -> EmployeeSortieResultat:
        """Rétablit en poste l'employé de sa dernière sortie (STC ou Abandon, posée à la main, par l'import des
        statuts ou par l'import de paie), sans réembauche : la fiche reprend la date d'embauche, le chantier et
        l'équipe de la période, ses comptes sont réactivés, et le bulletin et les heures sup du mois de la sortie
        repassent en règle normale. Une paie postérieure à la sortie n'est pas un obstacle : l'employé est resté."""
        action = self._auditeur.auditer(s, "EMPLOYE_SORTIE_ANNULATION", TypeOperation.UPDATE, "Employee", i)
        async with s.begin(), action:
            x = await self._obtenir(s, i)
            verifier_version(r.version, x.version)
            if x.statut != EmployeeStatut.INACTIF:
                raise SortieImpossible("L'employé n'est pas sorti.")
            sortie = (
                await s.execute(
                    select(EmployeeSortie)
                    .where(EmployeeSortie.employee_id == i)
                    .order_by(EmployeeSortie.periode.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if sortie is None:
                raise SortieImpossible("Aucune sortie enregistrée à annuler.")
            bulletins = (
                await s.execute(
                    select(Paie.periode, Paie.observation, Paie.chantier_id, Paie.equipe_id)
                    .where(Paie.employee_id == i, Paie.periode <= sortie.periode)
                    .order_by(Paie.periode.desc())
                )
            ).all()
            chantier, equipe = sortie.chantier_id, sortie.equipe_id
            if chantier is None and bulletins:
                chantier, equipe = bulletins[0].chantier_id, bulletins[0].equipe_id
            if chantier is None:
                raise SortieImpossible("Le chantier d'avant la sortie est inconnu : utilisez « Réembaucher ».")
            await self._reactiver_si_cloture(s, chantier, demande=r.reactiver_chantier, permis=peut_reactiver_chantier)
            if sortie.date_embauche is not None:
                x.date_embauche = sortie.date_embauche
            periode_sortie = sortie.periode
            await s.delete(sortie)
            x.statut = EmployeeStatut.ACTIF
            x.chantier_id = chantier
            x.equipe_id = equipe
            await s.flush()
            await propagation.sortie_modifiee(s, i, periode_sortie)
            comptes = await self._comptes.reactiver_comptes_employe(s, i) if self._comptes else []
            return EmployeeSortieResultat(employe=masquer(await reponse(s, x), droits), comptes=comptes)

    @staticmethod
    async def _avant_la_sortie(s: AsyncSession, i: int) -> tuple[EmployeeSortie | None, int | None, int | None]:
        """La dernière sortie, et le chantier et l'équipe d'avant (ceux de la sortie, sinon du dernier bulletin)."""
        sortie = (
            await s.execute(
                select(EmployeeSortie)
                .where(EmployeeSortie.employee_id == i)
                .order_by(EmployeeSortie.periode.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if sortie is not None and sortie.chantier_id is not None:
            return sortie, sortie.chantier_id, sortie.equipe_id
        dernier = (
            await s.execute(
                select(Paie.chantier_id, Paie.equipe_id)
                .where(Paie.employee_id == i)
                .order_by(Paie.periode.desc())
                .limit(1)
            )
        ).one_or_none()
        return sortie, (dernier.chantier_id if dernier else None), (dernier.equipe_id if dernier else None)

    @staticmethod
    async def _dernier_mois_connu(s: AsyncSession, i: int) -> tuple[int | None, bool]:
        """Le dernier mois de la période close : sortie ou bulletin, le plus récent ; `True` s'il vient d'une sortie."""
        depart = (
            await s.execute(select(func.max(EmployeeSortie.periode)).where(EmployeeSortie.employee_id == i))
        ).scalar()
        paye = (await s.execute(select(func.max(Paie.periode)).where(Paie.employee_id == i))).scalar()
        if depart is None and paye is None:
            return None, False
        if paye is None or (depart is not None and depart >= paye):
            return depart, True
        return paye, False

    async def preparer_reembauche(
        self, s: AsyncSession, i: int, droits: DroitsEmploye, *, voit_comptes: bool
    ) -> EmployeeReembauchePreparation:
        """Préremplissage de « Réembaucher » : affectation d'avant la sortie et dernier salaire connu."""
        async with s.begin():
            x = await self._obtenir(s, i)
            if x.statut != EmployeeStatut.INACTIF:
                raise ReembaucheImpossible("L'employé est en poste : il n'y a rien à réembaucher.")
            sortie, chantier, equipe = await self._avant_la_sortie(s, i)
            dernier, _ = await self._dernier_mois_connu(s, i)
            comptes = await self._comptes.comptes_desactives_employe(s, i) if self._comptes and voit_comptes else []
        return EmployeeReembauchePreparation(
            periode_sortie=sortie.periode if sortie else None,
            motif_sortie=sortie.motif if sortie else None,
            date_embauche_minimale=_lendemain_du_mois(dernier) if dernier is not None else None,
            fonction_id=x.fonction_id,
            chantier_id=chantier,
            equipe_id=equipe,
            salaire=x.salaire if droits.lit(Groupe.REMUNERATION) else None,
            comptes=comptes,
        )

    async def reembaucher(
        self,
        s: AsyncSession,
        i: int,
        r: EmployeeReembaucheRequete,
        droits: DroitsEmploye,
        *,
        peut_reactiver_chantier: bool,
        peut_reactiver_comptes: bool,
    ) -> EmployeeSortieResultat:
        """Ouvre une nouvelle période d'emploi : la fiche repasse « En poste » avec la nouvelle date d'embauche et son
        affectation. L'ancienne sortie reste enregistrée (cycles calculés, KAN-339). Le mois d'embauche suit la sortie
        et le dernier mois payé ; même règle d'âge qu'à l'embauche. Comptes réactivés seulement sur demande."""
        action = self._auditeur.auditer(s, "EMPLOYE_REEMBAUCHE", TypeOperation.UPDATE, "Employee", i)
        async with s.begin(), action:
            x = await self._obtenir(s, i)
            verifier_version(r.version, x.version)
            if x.statut != EmployeeStatut.INACTIF:
                raise ReembaucheImpossible("L'employé est déjà en poste.")
            dernier, est_sortie = await self._dernier_mois_connu(s, i)
            if dernier is not None and mois(r.date_embauche) <= dernier:
                quoi = "le mois de sortie" if est_sortie else "le dernier mois payé"
                raise ReembaucheImpossible(
                    f"La nouvelle date d'embauche doit être après {_en_clair(dernier)}, {quoi}."
                    + (" Pour une absence dans le même mois, utilisez « Annuler la sortie »." if est_sortie else "")
                )
            if r.salaire is not None and r.salaire != x.salaire and not droits.ecrit(Groupe.REMUNERATION):
                raise GroupeNonModifiable(message_refus(Groupe.REMUNERATION))
            if r.reactiver_comptes and not peut_reactiver_comptes:
                raise ActionNonAutorisee(COMPTES_INTERDITS)
            if r.date_declaration_cnss is not None:
                if not droits.ecrit(Groupe.CNSS):
                    raise GroupeNonModifiable(message_refus(Groupe.CNSS))
                if dernier is not None and mois(r.date_declaration_cnss) <= dernier:
                    raise ReembaucheImpossible(
                        f"La nouvelle date de déclaration CNSS doit être après {_en_clair(dernier)} ; "
                        "si elle n'est pas encore connue, laissez le champ vide."
                    )
                await archiver_declaration(s, x, r.date_declaration_cnss)
                x.date_declaration_cnss = r.date_declaration_cnss
            await self._verifier_references(s, r.fonction_id, r.chantier_id, r.equipe_id)
            age = age_a_l_embauche(x.date_naissance, r.date_embauche)
            if age < AGE_MINIMUM:
                raise AgeInsuffisant(AGE_INSUFFISANT)
            if age < AGE_MAJORITE and not r.confirmer_mineur:
                raise MineurNonConfirme(age)
            await self._reactiver_si_cloture(
                s, r.chantier_id, demande=r.reactiver_chantier, permis=peut_reactiver_chantier
            )
            x.date_embauche = r.date_embauche
            x.fonction_id = r.fonction_id
            x.statut = EmployeeStatut.ACTIF
            x.chantier_id = r.chantier_id
            x.equipe_id = r.equipe_id
            if r.salaire is not None and r.salaire != x.salaire:
                x.salaire = r.salaire  # le modèle Employee déduit le type du montant
            await s.flush()
            comptes = (
                await self._comptes.reactiver_comptes_employe(s, i) if self._comptes and r.reactiver_comptes else []
            )
            return EmployeeSortieResultat(employe=masquer(await reponse(s, x), droits), comptes=comptes)

    @staticmethod
    async def _compter_historique(s: AsyncSession, i: int) -> tuple[int, int, int]:
        def compter(modele: Any) -> Any:
            return select(func.count()).select_from(modele).where(modele.employee_id == i)

        bulletins = (await s.execute(compter(Paie))).scalar_one()
        heures = (await s.execute(compter(HeureSupp))).scalar_one()
        sorties = (await s.execute(compter(EmployeeSortie))).scalar_one()
        return bulletins, heures, sorties

    async def bilan_suppression(self, s: AsyncSession, i: int) -> EmployeeSuppressionBilan:
        """Ce que porte la fiche, lu avant la confirmation : la fenêtre refuse ou annonce les comptes à détacher."""
        async with s.begin():
            x = await self._obtenir(s, i)
            bulletins, heures, sorties = await self._compter_historique(s, i)
            comptes = await self._comptes.comptes_lies_employe(s, i) if self._comptes else []
        return EmployeeSuppressionBilan(
            statut=x.statut,
            bulletins=bulletins,
            heures_supp=heures,
            sorties=sorties,
            comptes=comptes,
            supprimable=not (bulletins or heures or sorties),
        )

    async def supprimer(self, s: AsyncSession, i: int, *, peut_detacher_comptes: bool) -> None:
        """Seule une fiche créée par erreur se supprime : un historique (bulletins, heures supplémentaires, sorties)
        doit rester. Ses comptes de connexion sont détachés dans la même transaction (ils restent dans Comptes)."""
        action = self._auditeur.auditer(s, "EMPLOYE_SUPPRESSION", TypeOperation.DELETE, "Employee", i)
        async with s.begin(), action as cible:
            x = await self._obtenir(s, i)
            historique = _historique(*await self._compter_historique(s, i))
            if historique is not None:
                raise EmployeeUtilise(historique)
            if self._comptes is not None and await self._comptes.comptes_lies_employe(s, i):
                if not peut_detacher_comptes:
                    raise ActionNonAutorisee(DETACHER_INTERDIT)
                cible.perimetre["comptesDetaches"] = await self._comptes.detacher_comptes_employe(s, i)
            try:
                await s.delete(x)
                await s.flush()
            except IntegrityError as e:
                raise EmployeeUtilise from e

    async def analytique(
        self, s: AsyncSession, c: EmployeeRecherche | None, droits: DroitsEmploye
    ) -> EmployeeAnalytiqueReponse:
        """Les statistiques d'âge suivent la lecture des Données personnelles : vides sans elle."""
        async with s.begin():
            rows, _ = await repository.rechercher(
                s, criteres_autorises(c, droits), Pagination(0, 100000, (("id", True),))
            )
        voit_ages = droits.lit(Groupe.PERSONNEL)
        today = date.today()
        ages = [_annees_revolues(x.date_naissance, today) for x in rows]
        anciennetes = [max(0, _annees_revolues(x.date_embauche, today)) for x in rows]
        il_y_a_un_an = _moins_un_an(today)

        def tranches(valeurs: list[int], bornes: list[int]) -> list[TrancheReponse]:
            return [
                TrancheReponse(
                    min=b,
                    max=bornes[i + 1] if i + 1 < len(bornes) else None,
                    effectif=sum(v >= b and (i + 1 == len(bornes) or v < bornes[i + 1]) for v in valeurs),
                )
                for i, b in enumerate(bornes)
            ]

        n = len(rows)
        return EmployeeAnalytiqueReponse(
            effectif=n,
            actifs=sum(str(x.statut) == "ACTIF" for x in rows),
            inactifs=sum(str(x.statut) == "INACTIF" for x in rows),
            age_moyen=_annees_moyennes(sum((today - x.date_naissance).days for x in rows), n) if voit_ages else None,
            anciennete_moyenne=_annees_moyennes(sum(max(0, (today - x.date_embauche).days) for x in rows), n),
            embauches_douze_mois=sum(il_y_a_un_an < x.date_embauche <= today for x in rows),
            par_age=tranches(ages, [0, 25, 35, 45, 55]) if voit_ages else [],
            par_anciennete=tranches(anciennetes, [0, 1, 3, 5, 10]),
        )

    async def regrouper(
        self, s: AsyncSession, c: EmployeeRecherche | None, dimension: DimensionEmployes, droits: DroitsEmploye
    ) -> list[EmployeeRegroupementReponse]:
        """Libellés lus en base, plus grand groupe d'abord."""
        if dimension is DimensionEmployes.BANQUE and not droits.lit(Groupe.BANQUE):
            raise ActionNonAutorisee(BANQUE_ILLISIBLE)
        async with s.begin():
            lignes = await repository.regrouper(s, criteres_autorises(c, droits), dimension)
        sans = {
            DimensionEmployes.CHANTIER: "Sans chantier",
            DimensionEmployes.BANQUE: "Sans banque",
        }.get(dimension, "Sans équipe")
        return [
            EmployeeRegroupementReponse(
                id=0 if i is None else i,
                code=None if i is None else code,
                libelle=sans if i is None else libelle or "",
                effectif=effectif,
                actifs=actifs,
            )
            for i, code, libelle, effectif, actifs in lignes
        ]

    async def regrouper_trie(
        self,
        s: AsyncSession,
        c: EmployeeRecherche | None,
        dimension: DimensionEmployes,
        tri: TriRegroupement,
        croissant: bool,
        droits: DroitsEmploye,
    ) -> list[EmployeeRegroupementReponse]:
        """Les groupes classés selon `tri` puis par code (absents en dernier) et identifiant, pour un ordre stable."""
        groupes = await self.regrouper(s, c, dimension, droits)
        cle: dict[TriRegroupement, Callable[[EmployeeRegroupementReponse], Any]] = {
            TriRegroupement.EFFECTIF: lambda g: g.effectif,
            TriRegroupement.EN_POSTE: lambda g: g.actifs,
            TriRegroupement.LIBELLE: lambda g: _valeur_texte(g.libelle),
            TriRegroupement.CODE: lambda g: _valeur_texte(g.code),
        }
        stable = sorted(groupes, key=lambda g: (g.code is None, (g.code or "").lower(), g.id))
        return sorted(stable, key=cle[tri], reverse=not croissant)

    async def sorties_mois(
        self,
        s: AsyncSession,
        periode: int,
        *,
        avec_montants: bool = False,
        filtres: EmployeeSortiesRecherche | None = None,
    ) -> EmployeeSortiesMoisReponse:
        """Départs du mois avec l'affectation du dernier bulletin ; salaire et montant ne sont rendus qu'avec
        `avec_montants` (lecture de la Rémunération) ; jours et observation sont visibles de tous. Les filtres portent
        sur ce que l'écran affiche."""
        async with s.begin():
            rows = (
                await s.execute(
                    select(EmployeeSortie.motif, Employee, Fonction.abreviation, EmployeeSortie.date_embauche)
                    .join(Employee, Employee.id == EmployeeSortie.employee_id)
                    .join(Fonction, Fonction.id == Employee.fonction_id)
                    .where(EmployeeSortie.periode == periode)
                    .order_by(Employee.nom_prenom, EmployeeSortie.employee_id)
                )
            ).all()
            derniers = await derniers_bulletins(s, [employe.id for _, employe, _, _ in rows], periode)
            carte = await chantiers_sur_carte(s) if filtres is not None and filtres.sur_carte is not None else None
        motifs: dict[str, int] = {}
        sorties: list[EmployeeSortieReponse] = []
        for brut, employe, fonction_fiche, embauche_close in rows:
            motif = brut.strip() or "NON_PRECISE"
            dernier = derniers.get(employe.id)
            if filtres is not None and not correspond(
                filtres,
                nom_prenom=employe.nom_prenom,
                cin=employe.cin,
                fonction_id=dernier.fonction_id if dernier else employe.fonction_id,
                chantier_id=dernier.chantier_id if dernier else None,
                equipe_id=dernier.equipe_id if dernier else None,
                carte=carte,
            ):
                continue
            # Motifs proposés : le périmètre sans le filtre de motif (STC choisi, les autres restent).
            motifs[motif] = motifs.get(motif, 0) + 1
            if filtres is not None and filtres.motifs and motif not in filtres.motifs:
                continue
            # L'embauche de la période close ; une réembauche ultérieure ne change pas l'ancienneté du départ.
            embauche = embauche_close or (employe.date_embauche if mois(employe.date_embauche) <= periode else None)
            sorties.append(
                EmployeeSortieReponse(
                    employe_id=employe.id,
                    nom_prenom=employe.nom_prenom,
                    cin=employe.cin,
                    periode=periode,
                    motif=motif,
                    date_embauche=embauche,
                    anciennete_mois=None if embauche is None else anciennete_mois(embauche, periode),
                    statut_actuel=employe.statut,
                    salaire=employe.salaire if avec_montants else None,
                    type_salaire=employe.type_salaire if avec_montants else None,
                    fonction_id=dernier.fonction_id if dernier else employe.fonction_id,
                    fonction=dernier.fonction if dernier else fonction_fiche,
                    chantier_id=dernier.chantier_id if dernier else None,
                    chantier=dernier.chantier if dernier else None,
                    chantier_designation=dernier.chantier_designation if dernier else None,
                    equipe_id=dernier.equipe_id if dernier else None,
                    equipe=dernier.equipe if dernier else None,
                    derniere_paie=dernier.periode if dernier else None,
                    jours_travailles=dernier.jours if dernier else None,
                    montant_dernier_bulletin=dernier.montant if dernier and avec_montants else None,
                    observation=dernier.observation if dernier else None,
                )
            )
        return EmployeeSortiesMoisReponse(
            periode=periode, nombre=len(sorties), par_motif=dict(sorted(motifs.items())), sorties=sorties
        )

    async def entrants_mois(
        self,
        s: AsyncSession,
        periode: int,
        *,
        avec_montants: bool = False,
        filtres: EmployeeEntrantsRecherche | None = None,
    ) -> EmployeeEntrantsMoisReponse:
        """Entrants du mois : payés ce mois-ci, pas le mois civil précédent (voir `mouvements.py`)."""
        return await entrants_mois(s, periode, filtres, avec_montants=avec_montants)

    @staticmethod
    async def modele_import(s: AsyncSession, droits: DroitsEmploye) -> BytesIO:
        """Classeur à remplir, avec les fonctions et les chantiers ouverts en listes déroulantes ; les colonnes de
        salaire n'y sont que pour qui peut modifier la rémunération."""
        fonctions = list(await s.scalars(select(Fonction.abreviation).order_by(Fonction.abreviation)))
        chantiers = list(await s.scalars(select(Chantier.code).where(Chantier.actif).order_by(Chantier.code)))
        return generer_modele(fonctions, chantiers, avec_remuneration=droits.ecrit(Groupe.REMUNERATION))

    @staticmethod
    def _lire_import(contenu: bytes, droits: DroitsEmploye) -> list[tuple[Any, ...]]:
        """Les lignes de la feuille de saisie, en-têtes vérifiés ; les colonnes de salaire suivent le droit."""
        try:
            classeur = load_workbook(BytesIO(contenu), read_only=True, data_only=True)
            # Le modèle porte aussi des feuilles d'aide : seule la feuille de saisie est lue.
            saisie = FEUILLE_SAISIE if FEUILLE_SAISIE in classeur.sheetnames else classeur.sheetnames[0]
            lignes = list(classeur[saisie].iter_rows(values_only=True))
        except Exception as exc:
            raise ErreurImportEmployee(
                "Fichier Excel illisible : le fichier n'est pas un classeur Excel (.xlsx) valide."
            ) from exc
        if not lignes:
            raise ErreurImportEmployee("Fichier vide.")
        # Le salaire est facultatif : un fichier sans cette colonne est accepté de tous.
        attendus = entetes_import(droits.ecrit(Groupe.REMUNERATION))
        sans_salaire = entetes_import(False)
        if all(texte_affiche(v) is None for v in lignes[0][len(sans_salaire) :]):
            attendus = sans_salaire
        verifier_entetes(sans_colonne_retiree(lignes[0]), attendus)
        # Une valeur posée sous une colonne sans en-tête n'est pas lue.
        return [ligne[: len(attendus)] for ligne in lignes]

    async def _planifier(
        self,
        s: AsyncSession,
        lignes: list[tuple[Any, ...]],
        droits: DroitsEmploye,
        permis: PermisImport,
        confirmer_mineurs: bool | None,
        references: tuple[set[str], set[str]] | None,
        doublons_confirmes: set[str] | None,
    ) -> _PlanImport:
        """Classe chaque ligne sans rien écrire : nouvelle fiche, retour d'un ancien employé (réembauche), mise à jour
        d'un employé en poste, ou ligne ignorée avec sa raison. `confirmer_mineurs` à `None` (vérification) garde les
        mineurs en les signalant ; `False` les ignore ; `True` les accepte. `references` : les fonctions et les
        chantiers inconnus dont la création est confirmée (clés) ; à `None` (vérification), tous sont listés.
        `doublons_confirmes` : les CIN nouveaux confirmés malgré un CIN presque
        identique ; à `None` (vérification), tous sont signalés."""
        avec_remuneration = droits.ecrit(Groupe.REMUNERATION)
        libelles = dict((await s.execute(select(Fonction.id, Fonction.abreviation))).all())
        plan = _PlanImport(
            fonctions={cle(libelle): identifiant for identifiant, libelle in libelles.items()},
            chantiers={cle(x.code): x for x in await s.scalars(select(Chantier))},
        )
        codes = {x.id: x.code for x in plan.chantiers.values()}
        employes = {cin_canonique(x.cin): x for x in await s.scalars(select(Employee))}
        # Les CIN sans fiche du fichier : deux lignes à un caractère près se comparent aussi entre elles.
        inconnus = {
            c: (numero, texte_affiche(valeurs[1]))
            for numero, valeurs in enumerate(lignes[1:], 2)
            if len(valeurs) > 2 and (c := cin_canonique(valeurs[2])) and c not in employes
        }
        vus: set[str] = set()

        def ignorer(numero: int, cin: str | None, nom: str | None, raison: str, code: CodeLigneImport | None = None):
            plan.erreurs.append(
                EmployeeLigneIgnoree(numero_ligne=numero, cin=cin, nom_prenom=nom, raison=raison, code=code)
            )

        for numero, valeurs in enumerate(lignes[1:], 2):
            # `estLigneVide` : une ligne sans valeur n'est pas comptée
            if all(texte_affiche(v) is None for v in valeurs):
                continue
            plan.total += 1
            embauche, nom, cin, fonction, chantier, naissance, salaire_saisi = [*valeurs, *[None] * 7][:7]
            if not avec_remuneration:
                salaire_saisi = None
            salaire = salaire_cellule(salaire_saisi)
            embauche, naissance = date_cellule(embauche), date_cellule(naissance)
            nom, fonction, chantier = texte_affiche(nom), texte_affiche(fonction), texte_affiche(chantier)
            cin = cin_canonique(cin) or None
            existant = employes.get(cin or "")
            en_poste = existant is not None and existant.statut == EmployeeStatut.ACTIF
            raison = _raison_ligne(nom, cin, naissance, embauche, fonction, chantier) or _raison_reference(
                cin or "", vus, salaire, salaire_saisi, fonction or "", chantier or "", plan, permis, en_poste=en_poste
            )
            if raison is None and existant is not None and existant.statut == EmployeeStatut.INACTIF:
                if not permis.reembaucher:
                    raison = "Ancien employé (sorti) : le réembaucher demande le droit « Réembaucher »"
                else:
                    dernier, est_sortie = await self._dernier_mois_connu(s, existant.id)
                    if dernier is not None and mois(cast(date, embauche)) <= dernier:
                        quoi = "le mois de sortie" if est_sortie else "le dernier mois payé"
                        raison = f"Ancien employé : la date d'embauche doit être après {_en_clair(dernier)}, {quoi}"
            if raison is not None:
                ignorer(numero, cin, nom, raison)
                continue
            ligne = _LigneImport(
                numero=numero,
                nom=(nom or "").strip(),
                cin=cast(str, cin),
                naissance=cast(date, naissance),
                embauche=cast(date, embauche),
                fonction=(fonction or "").strip(),
                chantier=(chantier or "").strip(),
                salaire=salaire,
            )
            # Un retour garde la date de naissance de sa fiche : c'est elle qui fait l'âge.
            retour = existant is not None and existant.statut == EmployeeStatut.INACTIF
            ne_le = existant.date_naissance if existant is not None and retour else ligne.naissance
            if age_a_l_embauche(ne_le, ligne.embauche) < AGE_MINIMUM:
                ignorer(numero, ligne.cin, ligne.nom, AGE_INSUFFISANT)
                continue
            changements: list[EmployeeImportChangement] = []
            conserves: list[EmployeeImportChangement] = []
            if existant is not None and en_poste:
                changements = _changements(existant, ligne, libelles, codes)
                conserves = _conserves(existant, ligne, libelles)
                if not changements:
                    if conserves:
                        plan.conserves.append(_vue(ligne, existant, changements=conserves))
                    vus.add(ligne.cin)
                    plan.inchanges += 1
                    continue
                if not permis.modifier:
                    refus = "Employé en poste : mettre sa fiche à jour demande le droit « Modifier »"
                    ignorer(numero, ligne.cin, ligne.nom, refus)
                    continue
                if ligne.embauche != existant.date_embauche:
                    try:
                        await self._verifier_nouvelle_embauche(s, existant, ligne.embauche)
                    except DateEmbaucheIncoherente as erreur:
                        ignorer(numero, ligne.cin, ligne.nom, erreur.message)
                        continue
            age = age_a_l_embauche(ne_le, ligne.embauche)
            ages_changes = (
                existant is None
                or existant.statut == EmployeeStatut.INACTIF
                or ((ligne.naissance, ligne.embauche) != (existant.date_naissance, existant.date_embauche))
            )
            if ages_changes and age < AGE_MAJORITE:
                if confirmer_mineurs is False:
                    ignorer(
                        numero,
                        ligne.cin,
                        ligne.nom,
                        f"Moins de 18 ans à l'embauche ({age} ans)",
                        CodeLigneImport.MINEUR,
                    )
                    continue
                if confirmer_mineurs is None:
                    plan.mineurs.append(_vue(ligne, existant, age=age))
            if existant is None and (proches := fiches_proches(ligne.cin, employes.values(), inconnus)):
                if doublons_confirmes is None:
                    plan.doublons.append(_vue(ligne, None, proches=proches))
                elif ligne.cin not in doublons_confirmes:
                    ignorer(
                        numero, ligne.cin, ligne.nom, DoublonProbable(ligne.cin, proches).message,
                        CodeLigneImport.DOUBLON,
                    )  # fmt: skip
                    continue
            cle_fonction, cle_chantier = cle(ligne.fonction), cle(ligne.chantier)
            fonction_inconnue = not en_poste and cle_fonction not in plan.fonctions
            site = plan.chantiers.get(cle_chantier)
            if references is not None:
                # Une création non confirmée ignore la ligne entière : rien n'est créé pour elle.
                refusees = [
                    f"{quoi} « {valeur} »"
                    for quoi, valeur, refusee in (
                        ("fonction", ligne.fonction, fonction_inconnue and cle_fonction not in references[0]),
                        ("chantier", ligne.chantier, site is None and cle_chantier not in references[1]),
                    )
                    if refusee
                ]
                if refusees:
                    raison = "Création non confirmée : " + ", ".join(refusees)
                    ignorer(numero, ligne.cin, ligne.nom, raison, CodeLigneImport.REFERENCE)
                    continue
            vus.add(ligne.cin)
            if conserves:
                plan.conserves.append(_vue(ligne, existant, changements=conserves))
            if fonction_inconnue:
                ligne.fonction_a_creer = plan.fonctions_a_creer.setdefault(cle_fonction, ligne.fonction)
            if site is None:
                ligne.chantier_a_creer = plan.chantiers_a_creer.setdefault(cle_chantier, ligne.chantier)
            elif (
                not site.actif
                and site not in plan.a_reactiver
                and not (
                    existant is not None and existant.statut == EmployeeStatut.ACTIF and site.id == existant.chantier_id
                )
            ):
                # Un employé en poste qui reste sur son chantier clôturé ne le rouvre pas.
                plan.a_reactiver.append(site)
            if existant is None:
                plan.nouveaux.append(ligne)
            elif existant.statut == EmployeeStatut.INACTIF:
                plan.retours.append((ligne, existant))
            else:
                plan.mises_a_jour.append((ligne, existant, changements))
        return plan

    async def analyser_statuts(self, s: AsyncSession, contenu: bytes) -> EmployeeStatutsAnalyse:
        """Import des statuts de sortie : ce que la confirmation fera, sans rien écrire (`import_statuts`)."""
        return await analyser_statuts(s, contenu)

    async def importer_statuts(self, s: AsyncSession, r: EmployeeStatutsImportRequete) -> EmployeeStatutsImportReponse:
        """Enregistre les sorties et corrections confirmées, avec les effets d'une sortie unitaire."""
        return await importer_statuts(self._auditeur, self._comptes, s, r)

    async def analyser_import(
        self, s: AsyncSession, contenu: bytes, droits: DroitsEmploye, permis: PermisImport
    ) -> EmployeeImportAnalyse:
        """Vérification de l'assistant : ce que l'import fera, sans rien écrire."""
        lignes = self._lire_import(contenu, droits)
        async with s.begin():
            plan = await self._planifier(s, lignes, droits, permis, None, None, None)
            sorties = {
                x.id: (
                    await s.execute(select(func.max(EmployeeSortie.periode)).where(EmployeeSortie.employee_id == x.id))
                ).scalar()
                for _, x in plan.retours
            }
        return EmployeeImportAnalyse(
            total_lignes=plan.total,
            nouveaux=[_vue(ligne, None) for ligne in plan.nouveaux],
            retours=[_vue(ligne, x, periode_sortie=sorties[x.id]) for ligne, x in plan.retours],
            mises_a_jour=[_vue(ligne, x, changements=c) for ligne, x, c in plan.mises_a_jour],
            conserves=plan.conserves,
            inchanges=plan.inchanges,
            mineurs=plan.mineurs,
            doublons=plan.doublons,
            fonctions_a_creer=sorted(plan.fonctions_a_creer.values(), key=str.casefold),
            chantiers_a_creer=sorted(plan.chantiers_a_creer.values(), key=str.casefold),
            chantiers_a_reactiver=sorted((x.code for x in plan.a_reactiver), key=str.casefold),
            lignes_ignorees=plan.erreurs,
        )

    async def importer(
        self,
        s: AsyncSession,
        contenu: bytes,
        droits: DroitsEmploye,
        permis: PermisImport,
        *,
        nom_fichier: str | None = None,
        confirmer_mineurs: bool = False,
        creer_fonctions: Sequence[str] = (),
        creer_chantiers: Sequence[str] = (),
        confirmer_doublons: Sequence[str] = (),
    ) -> EmployeeImportReponse:
        """Enregistre en une transaction les lignes valides : fonctions et chantiers inconnus créés s'ils sont
        confirmés (KAN-352), chantiers clôturés réactivés, nouvelles fiches, anciens employés
        réembauchés, fiches en poste mises à jour. Les autres lignes sont ignorées avec leur raison, sans bloquer le
        reste (KAN-331). Inscrit au journal des opérations."""
        lignes = self._lire_import(contenu, droits)
        action = self._auditeur.auditer(s, "EMPLOYE_IMPORT", TypeOperation.CREATE, "Employee")
        async with s.begin(), action as cible:
            cible.perimetre.update(decrire_fichier(nom_fichier, contenu))
            references = ({cle(x) for x in creer_fonctions}, {cle(x) for x in creer_chantiers})
            confirmes = {cin_canonique(x) for x in confirmer_doublons}
            plan = await self._planifier(s, lignes, droits, permis, confirmer_mineurs, references, confirmes)
            fonctions_creees = [Fonction(abreviation=libelle) for libelle in plan.fonctions_a_creer.values()]
            chantiers_crees = [Chantier(code=code, designation=code) for code in plan.chantiers_a_creer.values()]
            s.add_all([*fonctions_creees, *chantiers_crees])
            await s.flush()
            plan.fonctions |= {cle(x.abreviation): x.id for x in fonctions_creees}
            plan.chantiers |= {cle(x.code): x for x in chantiers_crees}
            for site in plan.a_reactiver:
                site.actif = True
            nouveaux = [
                Employee(
                    nom_prenom=ligne.nom,
                    cin=ligne.cin,
                    date_naissance=ligne.naissance,
                    date_embauche=ligne.embauche,
                    fonction_id=plan.fonctions[cle(ligne.fonction)],
                    chantier_id=plan.chantiers[cle(ligne.chantier)].id,
                    salaire=ligne.salaire,
                )
                for ligne in plan.nouveaux
            ]
            s.add_all(nouveaux)
            for ligne, x in plan.retours:
                _, chantier_avant, equipe_avant = await self._avant_la_sortie(s, x.id)
                chantier_id = plan.chantiers[cle(ligne.chantier)].id
                x.date_embauche = ligne.embauche
                x.fonction_id = plan.fonctions[cle(ligne.fonction)]
                x.chantier_id = chantier_id
                x.equipe_id = equipe_avant if chantier_avant == chantier_id else None
                x.statut = EmployeeStatut.ACTIF
                if ligne.salaire is not None:
                    x.salaire = ligne.salaire  # le modèle en déduit le type
            for ligne, x, _ in plan.mises_a_jour:
                x.nom_prenom = ligne.nom
                x.date_naissance = ligne.naissance
                x.date_embauche = ligne.embauche
                x.chantier_id = plan.chantiers[cle(ligne.chantier)].id
                if not x.salaire and ligne.salaire is not None:
                    x.salaire = ligne.salaire
            await s.flush()
            reactives = [x.code for x in plan.a_reactiver]
            cible.perimetre.update(
                {
                    "totalLignes": plan.total,
                    "crees": len(nouveaux),
                    "reembauches": [x.id for _, x in plan.retours],
                    "misAJour": [x.id for _, x, _ in plan.mises_a_jour],
                    "fonctionsCreees": [x.abreviation for x in fonctions_creees],
                    "chantiersCrees": [x.code for x in chantiers_crees],
                    "chantiersReactives": reactives,
                    "lignesIgnorees": len(plan.erreurs),
                }
            )
            cible.nombre_elements = len(nouveaux) + len(plan.retours) + len(plan.mises_a_jour)
        return EmployeeImportReponse(
            total_lignes=plan.total,
            crees=len(nouveaux),
            reembauches=len(plan.retours),
            mis_a_jour=len(plan.mises_a_jour),
            inchanges=plan.inchanges,
            fonctions_creees=[x.abreviation for x in fonctions_creees],
            chantiers_crees=[x.code for x in chantiers_crees],
            chantiers_reactives=reactives,
            ignores=len(plan.erreurs),
            lignes_ignorees=plan.erreurs,
        )

    async def _obtenir(self, s: AsyncSession, i: int) -> Employee:
        x = await repository.par_id(s, i)
        if x is None:
            raise EmployeeIntrouvable(i)
        return x
