"""Contrats HTTP des heures supplémentaires, avec les noms JSON historiques du frontend."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, model_validator

from staport.domains.common.cles import Cin
from staport.domains.common.montant import arrondir_si_nombre
from staport.domains.common.schemas import ModeleApi, Nombre
from staport.domains.employee.models import TypeSalaire
from staport.domains.employee.schemas import FicheProche, verifier_embauche
from staport.domains.paie.periode import PeriodePaie

Heures = Annotated[Decimal, BeforeValidator(arrondir_si_nombre), Field(ge=0, max_digits=8, decimal_places=0)]
Forfait = Annotated[Decimal, BeforeValidator(arrondir_si_nombre), Field(ge=0, max_digits=14, decimal_places=0)]
Salaire = Annotated[Decimal, BeforeValidator(arrondir_si_nombre), Field(gt=0, max_digits=10, decimal_places=0)]


class HeuresSuppCreationRequete(ModeleApi):
    employee_id: int
    periode: PeriodePaie
    chantier_id: int
    heures_supplementaires: Heures | None = None
    forfait_dh: Forfait | None = None
    # Salaire manquant de la fiche, complété sur place ; sinon le montant nul des heures est à confirmer (KAN-355).
    salaire_dh: Salaire | None = None
    confirmer_montant_nul: bool = False
    # L'employé a déjà des heures sup. ce mois-là sur un autre chantier : l'ajout se confirme (KAN-364).
    confirmer_autre_chantier: bool = False


class HeuresSuppModificationRequete(ModeleApi):
    version: int
    heures_supplementaires: Heures | None = None
    forfait_dh: Forfait | None = None
    salaire_dh: Salaire | None = None
    confirmer_montant_nul: bool = False


class HeuresSuppRecherche(ModeleApi):
    periode: PeriodePaie | None = None
    chantier_ids: Annotated[list[int], Field(max_length=500)] | None = None
    # Chantier affiché sur la carte (oui / non, sans chantier compris dans « non ») ; absent = tous.
    sur_carte: bool | None = None
    equipe_ids: Annotated[list[int], Field(max_length=500)] | None = None
    fonction_ids: Annotated[list[int], Field(max_length=500)] | None = None
    cin: Annotated[str, Field(max_length=30)] | None = None
    nom_prenom: Annotated[str, Field(max_length=150)] | None = None
    periodes: Annotated[list[PeriodePaie], Field(max_length=60)] | None = None


class HeuresSuppSuppressionMois(ModeleApi):
    periode: PeriodePaie
    nombre_attendu: Annotated[int, Field(ge=0)]


class HeuresSuppSuppressionGroupe(ModeleApi):
    periode: PeriodePaie
    chantier_ids: Annotated[list[int], Field(max_length=500)] | None = None
    # Chantier affiché sur la carte (oui / non, sans chantier compris dans « non ») ; absent = tous.
    sur_carte: bool | None = None
    equipe_ids: Annotated[list[int], Field(max_length=500)] | None = None
    fonction_ids: Annotated[list[int], Field(max_length=500)] | None = None
    cin: Annotated[str, Field(max_length=30)] | None = None
    nom_prenom: Annotated[str, Field(max_length=150)] | None = None
    nombre_attendu: Annotated[int, Field(ge=1)]


class HeureSuppReponse(ModeleApi):
    id: int
    version: int
    employee_id: int
    nom_prenom: str
    cin: str
    fonction_id: int
    fonction: str
    chantier_id: int
    code_chantier: str
    chantier: str | None
    periode: PeriodePaie
    salaire_reference_dh: Nombre | None
    type_salaire_reference: TypeSalaire | None
    salaire_horaire_dh: Nombre | None
    heures_supplementaires: Nombre | None
    montant_dh: Nombre
    stc_ou_sortie: bool
    stc_dh: Nombre
    forfait_dh: Nombre | None
    net_a_payer_dh: Nombre


class Indicateurs(ModeleApi):
    employes: int
    lignes_heures: int
    heures: Nombre
    montant_dh: Nombre
    stc_dh: Nombre
    forfait_dh: Nombre
    net_a_payer_dh: Nombre


class Groupe(ModeleApi):
    id: int
    code: str | None
    libelle: str | None
    nombre_lignes: int
    lignes_heures: int
    effectif: int
    heures: Nombre
    montant_dh: Nombre
    stc_dh: Nombre
    forfait_dh: Nombre
    net_a_payer_dh: Nombre


class Definitions(ModeleApi):
    heures: str
    montant_dh: str
    stc_dh: str
    forfait_dh: str
    net_a_payer_dh: str


class HeuresSuppAnalytique(ModeleApi):
    periode: PeriodePaie | None
    indicateurs: Indicateurs
    par_periode: list[Groupe]
    par_chantier: list[Groupe]
    par_fonction: list[Groupe]
    par_equipe: list[Groupe]
    definitions: Definitions


class ImportPrerequis(ModeleApi):
    periode: PeriodePaie
    chantier_id: int
    bulletins_disponibles: int
    pret: bool
    message: str | None


class ForfaitPrecedent(ModeleApi):
    """Forfait du dernier mois qui en comptait pour le chantier : proposé, modifiable, à l'étape Forfaits."""

    cin: str
    nom_prenom: str
    montant_dh: Nombre
    periode: PeriodePaie


class HeuresChantier(ModeleApi):
    chantier_id: int
    code_chantier: str
    heures: Nombre
    net_a_payer_dh: Nombre


class CumulMois(ModeleApi):
    """Heures sup. d'un employé sur plusieurs chantiers le même mois : chaque chantier, puis le total du mois."""

    deja: list[HeuresChantier]
    a_ajouter: HeuresChantier
    heures: Nombre
    net_a_payer_dh: Nombre


class ImportLigne(ModeleApi):
    numero_ligne: int
    cin: str
    nom_prenom: str | None
    fonction: str | None
    employe_id: int | None
    nom_fichier: str | None
    fonction_fichier: str | None
    identite_ecart: bool
    fonction_ecart: bool
    forfait_seul: bool
    heures_supplementaires: Nombre | None
    salaire_horaire_dh: Nombre | None
    montant_dh: Nombre
    stc_ou_sortie: bool
    stc_dh: Nombre
    forfait_dh: Nombre | None
    net_a_payer_dh: Nombre
    # Des heures sans taux, donc à 0 DH : avertissement, à compléter ou à confirmer avant l'import.
    salaire_a_completer: bool
    # Déjà des heures sup. ce mois-là sur un autre chantier : ajouter ou écarter la ligne avant l'import.
    cumul_mois: CumulMois | None
    # CIN sans fiche, à un caractère près d'un CIN connu : doublon probable, à corriger ou à confirmer.
    fiches_proches: list[FicheProche] = Field(default_factory=list[FicheProche])
    erreurs: list[str]


class ImportAnalyse(ModeleApi):
    periode: PeriodePaie
    chantier_id: int
    total_lignes: int
    lignes_zero: int
    lignes: list[ImportLigne]
    salaires_a_completer: int
    autres_chantiers: int
    erreurs: list[str]
    pret: bool


class ImportResultat(ModeleApi):
    periode: PeriodePaie
    chantier_id: int
    lignes_heures: int
    lignes_zero: int
    forfaits_seuls: int
    lignes_ecartees: int
    heures_totales: Nombre
    montant_total_dh: Nombre
    stc_total_dh: Nombre
    forfait_total_dh: Nombre
    net_total_dh: Nombre


class ImportForfait(ModeleApi):
    cin: Annotated[Cin, Field(max_length=30)]
    montant_dh: Forfait


class ImportForfaits(ModeleApi):
    """Forfaits saisis séparément des lignes P/H, identifiés par le CIN."""

    forfaits: Annotated[list[ImportForfait], Field(max_length=500)] = Field(default_factory=list[ImportForfait])


class ImportAutresChantiers(ModeleApi):
    """Réponse, par CIN, à « déjà des heures sup. sur un autre chantier » : ajouter la ligne, ou ne pas l'importer."""

    ajouter: Annotated[list[Cin], Field(max_length=5000)] = Field(default_factory=list[Cin])
    ecarter: Annotated[list[Cin], Field(max_length=5000)] = Field(default_factory=list[Cin])


class ImportAlignement(ModeleApi):
    employe_id: int


class ImportCreation(ModeleApi):
    numero_ligne: int
    date_naissance: date
    date_embauche: date
    fonction_id: int
    salaire: Salaire
    confirmer_mineur: bool = False
    confirmer_doublon: bool = False

    @model_validator(mode="after")
    def embauche(self):
        verifier_embauche(self.date_naissance, self.date_embauche)
        return self


class ImportSalaire(ModeleApi):
    employe_id: int
    salaire_dh: Salaire


class ImportCorrections(ModeleApi):
    aligner: Annotated[list[ImportAlignement], Field(max_length=500)] = Field(default_factory=list[ImportAlignement])
    creer: Annotated[list[ImportCreation], Field(max_length=500)] = Field(default_factory=list[ImportCreation])
    salaires: Annotated[list[ImportSalaire], Field(max_length=500)] = Field(default_factory=list[ImportSalaire])


class HeuresSuppExportRequete(HeuresSuppRecherche):
    """Filtres, recherche et tri de la vue Tabulaire : l'export couvre toutes les lignes du périmètre."""

    tri: Annotated[str, Field(max_length=60)] | None = None
    # « signature » : émargement étroit (direction) ; « signature_empreinte » : colonne large avec une zone d'empreinte.
    mode: Literal["signature", "signature_empreinte"] = "signature"

    def mois_demandes(self) -> list[int]:
        """La liste `periodes` si elle est fournie, sinon le mois unique."""
        if self.periodes:
            return sorted(set(self.periodes))
        return [] if self.periode is None else [self.periode]

    def criteres(self) -> HeuresSuppRecherche:
        return HeuresSuppRecherche.model_validate(self.model_dump(exclude={"tri", "mode"}))


DimensionRepartition = Literal["CHANTIER", "EQUIPE", "FONCTION"]


class HeuresSuppRepartitionExportRequete(HeuresSuppRecherche):
    """Filtres de la vue Analytique et dimension du tableau « Répartition par … » affiché (chantier par défaut)."""

    dimension: DimensionRepartition = "CHANTIER"

    def criteres(self) -> HeuresSuppRecherche:
        return HeuresSuppRecherche.model_validate(self.model_dump(exclude={"dimension"}))
