from datetime import date
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BeforeValidator, Field, model_validator

from staport.domains.banque.models import GenreDirecteur
from staport.domains.common.cles import Cin
from staport.domains.common.schemas import ModeleApi, Montant, Nombre, NonVide, Page, regle_metier
from staport.domains.paie.periode import PeriodePaie

from .models import Civilite, EmployeeStatut, TypeSalaire
from .rib import RIB_REGLE, rib_canonique, rib_valide

MATRICULE_MAX = 20
CNSS_REGLE = "Le matricule CNSS ne contient que des chiffres, 20 au plus (ex. 123456789)."


def matricule_cnss_canonique(valeur: object) -> str:
    """Le matricule tel qu'enregistré : sans aucun espace ; un nombre lu d'Excel (123456789.0) redevient entier."""
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)
    return "".join(str(valeur or "").split())


def _matricule_schema(valeur: object) -> object:
    return matricule_cnss_canonique(valeur) or None if isinstance(valeur, str | int | float) else valeur


def _matricule_controle(valeur: str | None) -> str | None:
    if valeur is not None and not (valeur.isascii() and valeur.isdigit() and len(valeur) <= MATRICULE_MAX):
        raise regle_metier("matriculeCnss", CNSS_REGLE)
    return valeur


MatriculeCnss = Annotated[str | None, BeforeValidator(_matricule_schema), AfterValidator(_matricule_controle)]
"""Matricule CNSS facultatif : espaces retirés, vide = absent, chiffres seulement."""


def _rib_schema(valeur: object) -> object:
    return rib_canonique(valeur) or None if isinstance(valeur, str | int | float) else valeur


def _rib_controle(valeur: str | None) -> str | None:
    if valeur is not None and not rib_valide(valeur):
        raise regle_metier("rib", RIB_REGLE)
    return valeur


Rib = Annotated[str | None, BeforeValidator(_rib_schema), AfterValidator(_rib_controle)]
"""RIB facultatif : espaces retirés, vide = absent, 24 chiffres et clé juste."""

BANQUE_ET_RIB_ENSEMBLE = "La banque et le RIB vont ensemble : renseignez les deux, ou aucun."


def verifier_banque_et_rib(banque_id: int | None, rib: str | None) -> None:
    if (banque_id is None) != (rib is None):
        raise regle_metier("rib", BANQUE_ET_RIB_ENSEMBLE)


AGE_MINIMUM = 15
AGE_MAJORITE = 18
EMBAUCHE_FUTURE = "La date d'embauche ne peut pas être future."
AGE_INSUFFISANT = f"L'employé doit avoir au moins {AGE_MINIMUM} ans à la date d'embauche."


def age_a_l_embauche(naissance: date, embauche: date) -> int:
    """Années entières révolues à la date d'embauche."""
    return embauche.year - naissance.year - ((embauche.month, embauche.day) < (naissance.month, naissance.day))


DECLARATION_AVANT_EMBAUCHE = "la date de déclaration CNSS ne peut pas précéder la date d'embauche"


def _coherence_des_dates(naissance: date | None, declaration_cnss: date | None, embauche: date | None = None) -> None:
    """`embauche` donnée : on recrute d'abord, on déclare ensuite (KAN-351)."""
    if naissance is not None and naissance >= date.today():
        raise regle_metier("dateNaissance", "la date de naissance doit être passée")
    if declaration_cnss is not None and declaration_cnss > date.today():
        raise regle_metier("dateDeclarationCnss", "la date de déclaration CNSS ne peut pas être future")
    if declaration_cnss is not None and embauche is not None and declaration_cnss < embauche:
        raise regle_metier("dateDeclarationCnss", DECLARATION_AVANT_EMBAUCHE)


def verifier_embauche(naissance: date, embauche: date) -> None:
    """Les dates d'une embauche, quel que soit l'écran : naissance passée, embauche non future, 15 ans au moins."""
    _coherence_des_dates(naissance, None)
    if embauche > date.today():
        raise regle_metier("dateEmbauche", EMBAUCHE_FUTURE)
    if age_a_l_embauche(naissance, embauche) < AGE_MINIMUM:
        raise regle_metier("dateNaissance", AGE_INSUFFISANT)


class EmployeeCreationRequete(ModeleApi):
    """Une embauche : date d'embauche non future, 15 ans au moins à l'embauche.

    Salaire : facultatif pour tous (sans lui, la fiche naît « Salaire à compléter ») et refusé à qui ne modifie pas la
    rémunération. Le type n'est pas demandé : déduit du montant, sauf choix explicite. La déclaration CNSS demande le
    droit de la modifier. Ces règles de droits sont dans le service."""

    nom_prenom: Annotated[NonVide, Field(max_length=150)]
    cin: Annotated[Cin, Field(max_length=30)]
    date_naissance: date
    date_embauche: date
    fonction_id: int
    chantier_id: int
    equipe_id: int | None = None
    # Déclaration CNSS et civilité (KAN-320) : facultatives.
    matricule_cnss: MatriculeCnss = None
    date_declaration_cnss: date | None = None
    civilite: Civilite | None = None
    # Domiciliation du salaire : la banque et le RIB vont ensemble ; la modifier demande son droit propre.
    banque_id: int | None = None
    rib: Rib = None
    salaire: Montant | None = Field(default=None, gt=0, max_digits=10, decimal_places=0)
    type_salaire: TypeSalaire | None = None
    # Confirmations explicites, exigées par le serveur et pas seulement par l'écran.
    confirmer_mineur: bool = False
    confirmer_doublon: bool = False
    reactiver_chantier: bool = False

    @model_validator(mode="after")
    def embauche(self):
        verifier_embauche(self.date_naissance, self.date_embauche)
        _coherence_des_dates(None, self.date_declaration_cnss, self.date_embauche)
        verifier_banque_et_rib(self.banque_id, self.rib)
        if self.salaire is None and self.type_salaire is not None:
            raise regle_metier("typeSansSalaire", "un type de salaire exige un salaire")
        return self


class MotifSortie(StrEnum):
    """Les deux seuls motifs de sortie : STC, ou Abandon (la « sortie » de l'ancienne version, posée par l'observation
    « sortie » du fichier de paie ou par l'absence d'un employé payé le mois précédent)."""

    STC = "STC"
    ABANDON = "Abandon"


class EmployeeSortieRequete(ModeleApi):
    """Sortie d'un employé en poste, au mois `AAAA-MM`, avec son motif (STC ou Abandon, obligatoire)."""

    version: int
    periode: PeriodePaie
    motif: MotifSortie
    # Fin de déclaration CNSS de la période, si elle est déjà connue (écriture de la CNSS) ; se complète plus tard.
    date_fin_declaration_cnss: date | None = None

    def libelle(self) -> str:
        return self.motif.value


class DeclarationPeriodeRequete(ModeleApi):
    """Déclaration CNSS d'une période close, désignée par son mois de sortie, ou par son numéro pour qui ne lit pas la
    sortie. Une date absente reste inchangée ; `null` l'efface (KAN-366)."""

    sortie: PeriodePaie | None = None
    numero: int | None = Field(default=None, gt=0)
    date_declaration_cnss: date | None = None
    date_fin_declaration_cnss: date | None = None


class EmployeeSortieAnnulationRequete(ModeleApi):
    version: int
    # Le chantier d'avant la sortie a été clôturé depuis : le réactiver, comme à l'embauche.
    reactiver_chantier: bool = False


class EmployeeReembaucheRequete(ModeleApi):
    """Réembaucher un employé sorti : nouvelle date d'embauche (après le mois de sortie, jamais future) et affectation.
    Le salaire est facultatif : absent, le dernier connu est gardé ; le changer exige l'écriture de la Rémunération.
    Les comptes de connexion liés ne sont réactivés que sur demande (`reactiver_comptes`)."""

    version: int
    date_embauche: date
    fonction_id: int
    chantier_id: int
    equipe_id: int | None = None
    salaire: Montant | None = Field(default=None, gt=0, max_digits=10, decimal_places=0)
    confirmer_mineur: bool = False
    reactiver_chantier: bool = False
    reactiver_comptes: bool = False
    # Nouvelle déclaration CNSS, si elle est déjà connue (écriture de la CNSS) ; sinon elle reste à redéclarer.
    date_declaration_cnss: date | None = None

    @model_validator(mode="after")
    def embauche(self):
        if self.date_embauche > date.today():
            raise regle_metier("dateEmbauche", EMBAUCHE_FUTURE)
        _coherence_des_dates(None, self.date_declaration_cnss, self.date_embauche)
        return self


class EmployeeReembauchePreparation(ModeleApi):
    """Ce que la boîte « Réembaucher » préremplit : la sortie, l'affectation d'avant la sortie, le dernier salaire
    (vide sans la lecture de la Rémunération) et les comptes de connexion désactivés."""

    periode_sortie: PeriodePaie | None
    motif_sortie: str | None
    date_embauche_minimale: date | None
    fonction_id: int
    chantier_id: int | None
    equipe_id: int | None
    salaire: Montant | None
    comptes: list[str]


class EmployeeModificationRequete(ModeleApi):
    """Modifier une fiche : un champ absent reste inchangé (un utilisateur qui ne voit pas un groupe ne peut pas en
    renvoyer la valeur). Chaque champ envoyé et changé exige l'écriture de son groupe (`droits.py`). Le statut ne
    change plus ici : un statut renvoyé à l'identique est accepté, un changement est refusé (actions Sortie, Annuler la
    sortie, Réembaucher)."""

    version: int
    # Exigée quand une date changée donne moins de 18 ans à l'embauche, comme à la création.
    confirmer_mineur: bool = False
    # Affecter à un chantier clôturé le réactive : demandé explicitement, comme à la création.
    reactiver_chantier: bool = False
    # Les imports reconnaissent l'employé par son CIN : le remplacer se confirme.
    confirmer_cin: bool = False
    # Le nouveau CIN est à un caractère près de celui d'une autre fiche : deux personnes différentes, à confirmer.
    confirmer_doublon: bool = False
    # L'attestation de travail dépend du matricule : le changer ou l'effacer se confirme.
    confirmer_matricule_cnss: bool = False
    nom_prenom: Annotated[NonVide | None, Field(max_length=150)] = None
    cin: Annotated[Cin | None, Field(max_length=30)] = None
    civilite: Civilite | None = None
    date_embauche: date | None = None
    fonction_id: int | None = None
    chantier_id: int | None = None
    equipe_id: int | None = None
    statut: EmployeeStatut | None = None
    date_naissance: date | None = None
    salaire: Montant | None = Field(default=None, ge=0, max_digits=10, decimal_places=0)
    # Facultatif : absent, le type se déduit du salaire ; présent, c'est le choix explicite de l'utilisateur.
    type_salaire: TypeSalaire | None = None
    matricule_cnss: MatriculeCnss = None
    date_declaration_cnss: date | None = None
    banque_id: int | None = None
    rib: Rib = None

    @model_validator(mode="after")
    def coherence(self):
        _coherence_des_dates(self.date_naissance, self.date_declaration_cnss)
        if ("banque_id" in self.model_fields_set) != ("rib" in self.model_fields_set):
            raise regle_metier("rib", BANQUE_ET_RIB_ENSEMBLE)
        verifier_banque_et_rib(self.banque_id, self.rib)
        for obligatoire in ("nom_prenom", "cin", "date_embauche", "fonction_id", "statut", "date_naissance"):
            if obligatoire in self.model_fields_set and getattr(self, obligatoire) is None:
                raise regle_metier(obligatoire, "ce champ ne peut pas être vidé")
        if self.salaire is None and self.type_salaire is not None:
            raise regle_metier("typeSansSalaire", "un type de salaire exige un salaire")
        return self


class EmployeeRecherche(ModeleApi):
    nom_prenom: Annotated[str | None, Field(max_length=150)] = None
    cin: Annotated[str | None, Field(max_length=30)] = None
    # Zone unique : chaque mot se retrouve dans le nom, le prénom ou le CIN, dans n'importe quel ordre.
    recherche: Annotated[str | None, Field(max_length=150)] = None
    fonction_ids: list[int] | None = None
    chantier_ids: list[int] | None = None
    # Chantier affiché sur la carte (oui / non, sans chantier compris dans « non ») ; absent = tous.
    sur_carte: bool | None = None
    equipe_ids: list[int] | None = None
    statut: EmployeeStatut | None = None
    # Fiches sans salaire, à compléter par la paie : filtre réservé à la lecture de la Rémunération.
    salaire_a_completer: bool | None = None
    # Titulaire exact d'un matricule : filtre réservé à la lecture de la CNSS.
    matricule_cnss: MatriculeCnss = None
    # En poste jamais déclarés, ou revenus après une sortie sans nouvelle déclaration (`cnss.a_declarer`) : filtre
    # réservé à la lecture de la CNSS.
    cnss_a_declarer: bool | None = None
    # Banque de domiciliation et RIB manquant : filtres réservés à la lecture de la banque et du RIB.
    banque_ids: Annotated[list[int] | None, Field(max_length=50)] = None
    rib_manquant: bool | None = None


class FonctionResume(ModeleApi):
    id: int
    abreviation: str
    libelle: str | None = None


class BanqueResume(ModeleApi):
    id: int
    nom: str
    sigle: str
    genre_directeur: GenreDirecteur | None = None
    """Pré-remplit le destinataire de la lettre de domiciliation."""


class ChantierResume(ModeleApi):
    id: int
    code: str
    designation: str | None


class EquipeResume(ModeleApi):
    id: int
    code: str
    libelle: str


class EmployeeReponse(ModeleApi):
    id: int
    version: int
    nom_prenom: str
    cin: str
    # Vides quand l'appelant ne lit pas le groupe du champ (`droits.py`).
    date_naissance: date | None
    date_embauche: date
    # Mois entiers depuis l'embauche, jusqu'au mois de sortie pour un employé sorti : lisible sans ce mois (KAN-368).
    anciennete_mois: int = 0
    fonction: FonctionResume
    chantier: ChantierResume | None
    equipe: EquipeResume | None
    salaire: Nombre | None
    type_salaire: TypeSalaire | None
    statut: EmployeeStatut
    matricule_cnss: str | None
    date_declaration_cnss: date | None
    # Revenu après une sortie sans nouvelle déclaration : l'attestation de travail attend la nouvelle date.
    cnss_a_redeclarer: bool = False
    # À déclarer à la CNSS (`cnss.a_declarer`) : jamais déclaré, ou revenu et à redéclarer. Porte le badge de la fiche.
    cnss_a_declarer: bool = False
    civilite: Civilite | None
    # Vides quand l'appelant ne lit pas le groupe « banque et RIB » (`droits.py`).
    banque: BanqueResume | None = None
    rib: str | None = None
    # Dernière sortie d'un employé sorti (KAN-368) ; vides pour qui est en poste, même s'il est revenu, et pour
    # l'appelant qui ne lit pas la Sortie (mois, motif) ou la CNSS (fin de déclaration).
    periode_sortie: PeriodePaie | None = None
    motif_sortie: str | None = None
    date_fin_declaration_cnss: date | None = None


EmployeesPage = Page[EmployeeReponse]


class DimensionEmployes(StrEnum):
    CHANTIER = "CHANTIER"
    EQUIPE = "EQUIPE"
    FONCTION = "FONCTION"
    BANQUE = "BANQUE"


class TriRegroupement(StrEnum):
    """Critère de tri des groupes d'effectif."""

    EFFECTIF = "EFFECTIF"
    EN_POSTE = "EN_POSTE"
    LIBELLE = "LIBELLE"
    CODE = "CODE"


class TrancheReponse(ModeleApi):
    min: int
    max: int | None
    effectif: int


class EmployeeAnalytiqueReponse(ModeleApi):
    effectif: int
    actifs: int
    inactifs: int
    age_moyen: Nombre | None
    anciennete_moyenne: Nombre | None
    embauches_douze_mois: int
    par_age: list[TrancheReponse]
    par_anciennete: list[TrancheReponse]


class EmployeeRegroupementReponse(ModeleApi):
    id: int
    code: str | None
    libelle: str
    effectif: int
    actifs: int


class EmployeeAffectationRecherche(ModeleApi):
    """Nom, CIN, fonctions, chantiers et équipes : les filtres communs des écrans qui listent des employés."""

    nom_prenom: Annotated[str | None, Field(max_length=150)] = None
    cin: Annotated[str | None, Field(max_length=30)] = None
    fonction_ids: Annotated[list[int] | None, Field(max_length=50)] = None
    chantier_ids: Annotated[list[int] | None, Field(max_length=50)] = None
    # Chantier affiché sur la carte (oui / non, sans chantier compris dans « non ») ; absent = tous.
    sur_carte: bool | None = None
    # `0` désigne les mouvements sans équipe, comme dans les autres recherches.
    equipe_ids: Annotated[list[int] | None, Field(max_length=50)] = None


class SituationPeriode(StrEnum):
    EN_COURS = "EN_COURS"
    TERMINEE = "TERMINEE"
    A_VERIFIER = "A_VERIFIER"


class EmployeeCyclesRecherche(EmployeeAffectationRecherche):
    """Filtres des trois vues de l'écran Cycles d'emploi, repris par son export."""

    reembauches: bool = Field(default=False, description="Seulement les employés à plusieurs périodes.")
    situation: SituationPeriode | None = None
    dates_cnss_a_completer: bool = Field(
        default=False,
        description="Périodes closes sans début ou sans fin de déclaration CNSS ; sans effet sans la lecture CNSS.",
    )


class EmployeeMouvementsRecherche(EmployeeAffectationRecherche):
    """Mois et filtres communs aux sorties, aux entrants et aux PDF de mouvements (mêmes critères que l'écran)."""

    periode: PeriodePaie


class EmployeeDernierMoisReponse(ModeleApi):
    """Le mois sur lequel les écrans de mouvements s'ouvrent : le dernier qui a une paie, `None` sans aucune paie."""

    periode: PeriodePaie | None


class EmployeeSortiesRecherche(EmployeeMouvementsRecherche):
    motifs: Annotated[list[str] | None, Field(max_length=50)] = None


class TypeEntree(StrEnum):
    """Nouvelle embauche : aucun bulletin avant ce mois. Retour : déjà payé auparavant, absent le mois d'avant."""

    NOUVELLE_EMBAUCHE = "NOUVELLE_EMBAUCHE"
    RETOUR = "RETOUR"


class EmployeeEntrantsRecherche(EmployeeMouvementsRecherche):
    types: Annotated[list[TypeEntree] | None, Field(max_length=2)] = None


class EmployeeSortieReponse(ModeleApi):
    """Un départ du mois, avec l'affectation et le montant du dernier bulletin à ce mois ou avant."""

    employe_id: int
    nom_prenom: str
    cin: str
    periode: PeriodePaie
    motif: str
    date_embauche: date | None = None
    anciennete_mois: int | None = None
    statut_actuel: EmployeeStatut | None = None
    salaire: Nombre | None = None
    type_salaire: TypeSalaire | None = None
    fonction_id: int | None = None
    fonction: str | None = None
    chantier_id: int | None = None
    chantier: str | None = None
    chantier_designation: str | None = None
    equipe_id: int | None = None
    equipe: str | None = None
    derniere_paie: PeriodePaie | None = None
    jours_travailles: Nombre | None = None
    montant_dernier_bulletin: Nombre | None = None
    observation: str | None = None


class EmployeeSortiesMoisReponse(ModeleApi):
    periode: PeriodePaie
    nombre: int
    par_motif: dict[str, int]
    sorties: list[EmployeeSortieReponse]


class EmployeePeriodeReponse(ModeleApi):
    """Une période d'emploi, calculée (KAN-339). `date_embauche` vide : la date n'est pas connue, à vérifier."""

    numero: int
    date_embauche: date | None = None
    sortie: PeriodePaie | None = None
    motif: str | None = None
    en_cours: bool
    duree_mois: int | None = None
    chantier: str | None = None
    # Déclaration CNSS de la période (KAN-351) ; vide : à déclarer, ou non lisible sans le droit de la CNSS.
    date_declaration_cnss: date | None = None
    # Fin de déclaration (KAN-366) : seulement pour une période close.
    date_fin_declaration_cnss: date | None = None


class DossierTravailReponse(ModeleApi):
    """Ce que les pages Attestation et Certificat de travail montrent avant d'imprimer."""

    employe: EmployeeReponse
    periodes: list[EmployeePeriodeReponse]


class EmployeeCycleReponse(EmployeePeriodeReponse):
    """Une ligne de l'écran Cycles d'emploi : la période et son employé."""

    employe_id: int
    nom_prenom: str
    cin: str
    nombre_periodes: int
    chantier_id: int | None = None
    equipe_id: int | None = None
    equipe: str | None = None
    fonction_id: int | None = None
    fonction: str | None = None


class EmployeeEntrantReponse(ModeleApi):
    """Un entrant du mois : payé ce mois-ci, pas le mois civil précédent. Salaire et montant exigent la lecture de la
    Rémunération."""

    employe_id: int
    nom_prenom: str
    cin: str
    periode: PeriodePaie
    type: TypeEntree
    date_embauche: date | None = None
    statut_actuel: EmployeeStatut | None = None
    fonction_id: int
    fonction: str
    chantier_id: int
    chantier: str
    chantier_designation: str | None = None
    equipe_id: int | None = None
    equipe: str | None = None
    # Dernier chantier payé avant ce mois, pour un retour ; vide pour une nouvelle embauche.
    chantier_precedent: str | None = None
    derniere_paie_precedente: PeriodePaie | None = None
    salaire: Nombre | None = None
    type_salaire: TypeSalaire | None = None
    jours_travailles: Nombre | None = None
    montant_bulletin: Nombre | None = None
    observation: str | None = None


class EmployeeEntrantsMoisReponse(ModeleApi):
    periode: PeriodePaie
    # Faux quand le mois ou le mois civil précédent n'a aucun bulletin : on ne peut pas dire qui entre.
    comparable: bool
    nombre: int
    nouvelles_embauches: int
    retours: int
    entrants: list[EmployeeEntrantReponse]


class FicheProche(ModeleApi):
    """Une fiche, ou une autre ligne du même fichier (`numero_ligne`), dont le CIN est à un caractère près."""

    employe_id: int | None = None
    numero_ligne: int | None = None
    nom_prenom: str | None
    cin: str


class DoublonDetails(ModeleApi):
    """Ce que l'écran montre avec le refus d'un doublon probable."""

    fiches_proches: list[FicheProche]


class CodeLigneImport(StrEnum):
    """Ligne ignorée faute d'une confirmation que l'assistant demande (KAN-331)."""

    MINEUR = "MINEUR"
    REFERENCE = "REFERENCE"  # fonction ou chantier inconnu, dont la création n'est pas confirmée (KAN-352)
    DOUBLON = "DOUBLON"  # CIN nouveau à un caractère près d'un CIN connu (KAN-372)


class EmployeeLigneIgnoree(ModeleApi):
    numero_ligne: int
    cin: str | None
    nom_prenom: str | None
    raison: str
    code: CodeLigneImport | None = None


class EmployeeImportChangement(ModeleApi):
    """Une valeur de la fiche que la ligne du fichier remplace : « Fonction », de « Maçon » à « Chef d'équipe »."""

    champ: str
    avant: str | None
    apres: str | None


class EmployeeImportLigne(ModeleApi):
    """Une ligne acceptée par la vérification. `employe_id` désigne la fiche existante (retour ou mise à jour) ;
    `periode_sortie` est la dernière sortie d'un ancien employé ; `age` celui d'un mineur à l'embauche ;
    `fiches_proches` : les fiches qu'une nouvelle fiche doublerait probablement ;
    `fonction_a_creer` et `chantier_a_creer` : les références inconnues dont la ligne dépend. Sans leur confirmation,
    elle est ignorée."""

    numero_ligne: int
    cin: str
    nom_prenom: str
    employe_id: int | None = None
    date_embauche: date | None = None
    periode_sortie: int | None = None
    age: int | None = None
    fonction_a_creer: str | None = None
    chantier_a_creer: str | None = None
    fiches_proches: list[FicheProche] = Field(default_factory=list[FicheProche])
    changements: list[EmployeeImportChangement] = Field(default_factory=list[EmployeeImportChangement])


class EmployeeImportAnalyse(ModeleApi):
    """Ce que l'import fera, lu avant toute écriture (KAN-331) : fiches créées, anciens employés réembauchés, fiches
    mises à jour, chantiers clôturés réactivés, lignes ignorées, et ce qui demande une confirmation : mineurs, doublons
    probables, fonctions et chantiers inconnus. `conserves` : les employés en poste dont le fichier
    porte une autre fonction ou un autre salaire, laissés tels quels parce que la paie les tient (KAN-352)."""

    total_lignes: int
    nouveaux: list[EmployeeImportLigne]
    retours: list[EmployeeImportLigne]
    mises_a_jour: list[EmployeeImportLigne]
    conserves: list[EmployeeImportLigne]
    inchanges: int
    mineurs: list[EmployeeImportLigne]
    doublons: list[EmployeeImportLigne]
    fonctions_a_creer: list[str]
    chantiers_a_creer: list[str]
    chantiers_a_reactiver: list[str]
    lignes_ignorees: list[EmployeeLigneIgnoree]


class EmployeeImportReponse(ModeleApi):
    """Résultat de l'import : les lignes valides sont enregistrées, les autres ignorées avec leur raison."""

    total_lignes: int
    crees: int
    reembauches: int
    mis_a_jour: int
    inchanges: int
    fonctions_creees: list[str]
    chantiers_crees: list[str]
    chantiers_reactives: list[str]
    ignores: int
    lignes_ignorees: list[EmployeeLigneIgnoree]


class AttestationTravailRequete(ModeleApi):
    civilite: Civilite


class CertificatTravailRequete(ModeleApi):
    """La période d'emploi quittée, désignée par son mois de sortie, et la civilité imprimée."""

    sortie: PeriodePaie
    civilite: Civilite


class DomiciliationSalaireRequete(ModeleApi):
    civilite: Civilite
    # Destinataire de la lettre (« Monsieur le Directeur » ou « Madame la Directrice ») : choisi à l'impression comme la
    # civilité, il reste sur la banque ; absent, celui de la banque.
    genre_directeur: GenreDirecteur | None = None


class CnssImportReponse(ModeleApi):
    """Import des déclarations CNSS : les lignes valides sont enregistrées, les autres ignorées avec leur raison.
    `ecrit` dit si le fichier a été enregistré ou seulement analysé ; `remplacements` : les valeurs déjà enregistrées
    que le fichier change (KAN-353) ; `debuts` et `fins` : les dates enregistrées, ajoutées ou remplacées ;
    `a_verifier` : les fins de déclaration d'un autre mois que la sortie, acceptées (KAN-366)."""

    ecrit: bool
    total_lignes: int
    mis_a_jour: int
    inchanges: int
    debuts: int
    fins: int
    sans_declaration: int
    doublons: int
    remplacements: list[EmployeeImportLigne]
    a_verifier: list[EmployeeLigneIgnoree]
    ignores: int
    lignes_ignorees: list[EmployeeLigneIgnoree]


class DomiciliationRibDifferent(ModeleApi):
    """Un employé qui a déjà une domiciliation différente de celle du fichier : mise à jour seulement si demandée."""

    numero_ligne: int
    cin: str
    nom_prenom: str
    banque_actuelle: str
    rib_actuel_masque: str
    banque_fichier: str
    rib_fichier_masque: str


class DomiciliationImportReponse(ModeleApi):
    """Import des domiciliations (banque et RIB, par CIN). `ecrit` dit si le fichier a été enregistré ou seulement
    analysé : les lignes valides s'enregistrent, les autres sont listées avec leur raison."""

    ecrit: bool
    total_lignes: int
    a_renseigner: int
    """Employés sans domiciliation : renseignés."""
    inchanges: int
    differents: int
    """Employés dont la domiciliation diffère : mis à jour si la mise à jour a été demandée."""
    mis_a_jour: int
    ignores: int
    lignes_differentes: list[DomiciliationRibDifferent]
    lignes_ignorees: list[EmployeeLigneIgnoree]


class EmployeeStatutLigne(ModeleApi):
    """Une sortie que l'import des statuts propose : `motif_actuel` est celui déjà enregistré ce mois-là (correction),
    `None` pour une nouvelle sortie."""

    numero_ligne: int
    employe_id: int
    cin: str
    nom_prenom: str
    motif: MotifSortie
    motif_actuel: MotifSortie | None = None


class EmployeeStatutsAnalyse(ModeleApi):
    """Ce que l'import des statuts fera, lu avant toute écriture : nouvelles sorties et motifs à corriger (à confirmer
    un par un ou en lot), sorties déjà à jour, lignes non traitées avec leur raison. `periode` est le dernier mois de
    paie importé, le mois de toutes les sorties."""

    periode: PeriodePaie
    total_lignes: int
    sorties: list[EmployeeStatutLigne]
    corrections: list[EmployeeStatutLigne]
    deja_a_jour: int
    lignes_ignorees: list[EmployeeLigneIgnoree]


class EmployeeStatutConfirme(ModeleApi):
    employe_id: int
    motif: MotifSortie


class EmployeeStatutsImportRequete(ModeleApi):
    """Les lignes confirmées, pour le mois montré par l'analyse : si une autre paie a été importée depuis, l'analyse
    est à refaire."""

    periode: PeriodePaie
    lignes: list[EmployeeStatutConfirme] = Field(max_length=5000)


class EmployeeStatutsImportReponse(ModeleApi):
    periode: PeriodePaie
    sorties: int
    corrections: int
    ignores: int
    lignes_ignorees: list[EmployeeLigneIgnoree]


class EmployeeSuppressionBilan(ModeleApi):
    """Ce que la fenêtre « Supprimer » montre avant toute confirmation (KAN-330) : l'historique qui interdit la
    suppression, et les comptes de connexion qui seront détachés d'une fiche créée par erreur."""

    statut: EmployeeStatut
    bulletins: int
    heures_supp: int
    sorties: int
    comptes: list[str]
    supprimable: bool


class EmployeeSortieResultat(ModeleApi):
    """La fiche après la sortie, son annulation ou la réembauche, et les comptes de connexion désactivés (ou
    réactivés)."""

    employe: EmployeeReponse
    comptes: list[str]
