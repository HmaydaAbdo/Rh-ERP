"""Déclaration unique des droits du domaine Employés : actions et groupes de champs (décision du 2026-12-04, KAN-338).

Une permission par action, et une lecture et une écriture par groupe de champs. Le serveur (routes, service, exports,
PDF), l'assistant IA (outils MCP) et l'écran lisent tous cette déclaration :
- un groupe non lisible n'est envoyé nulle part, et le tri ou les filtres sur ses champs sont retirés ;
- un groupe non modifiable est refusé en écriture (403), sauf si la valeur envoyée est inchangée ;
- écrire un groupe exige de pouvoir le lire.

Identité et Emploi n'ont pas de lecture propre : sans nom ni fonction, une liste d'employés n'a pas de sens, ils
viennent avec « Consulter » (`EMPLOYEE_READ`). La Sortie (mois et motif du dernier départ) a sa lecture et s'écrit par
l'action « Enregistrer une sortie ». Aucune règle ne vise un rôle : tout se règle dans l'administration (KAN-368).
L'écran Angular reprend ces codes dans `employee-droits.ts`.
"""

from collections.abc import Collection
from dataclasses import dataclass
from enum import StrEnum


class Action(StrEnum):
    """Une permission par action ; l'attestation de travail reste au domaine Documents."""

    CONSULTER = "EMPLOYEE_READ"
    CREER = "EMPLOYEE_CREATE"
    MODIFIER = "EMPLOYEE_UPDATE"
    SORTIE = "EMPLOYEE_SORTIE"
    REEMBAUCHER = "EMPLOYEE_REEMBAUCHE"
    SUPPRIMER = "EMPLOYEE_DELETE"
    IMPORTER = "EMPLOYEE_IMPORT"
    IMPORTER_CNSS = "EMPLOYEE_CNSS_IMPORT"
    IMPORTER_BANQUE = "EMPLOYEE_BANQUE_IMPORT"
    EXPORTER = "EMPLOYEE_EXPORT"


class Mouvements(StrEnum):
    """Écrans Entrants et STC / Sortie : leur propre lecture et leur propre export (décision du 2026-12-04, KAN-338).
    Leurs montants restent à la lecture de la Rémunération ; le PDF commun « Mouvements du mois » de l'écran Employés
    reste à `EMPLOYEE_EXPORT`."""

    ENTRANTS_CONSULTER = "ENTRANT_READ"
    ENTRANTS_EXPORTER = "ENTRANT_EXPORT"
    SORTIES_CONSULTER = "SORTIE_READ"
    SORTIES_EXPORTER = "SORTIE_EXPORT"


class Cycles(StrEnum):
    """Écran Cycles d'emploi (KAN-339) : sa propre lecture et son propre export ; il n'affiche aucun montant."""

    CONSULTER = "CYCLE_READ"
    EXPORTER = "CYCLE_EXPORT"


# Attestation et certificat de travail : ils impriment la CNSS, avec leur propre droit, pour qui ne la lit pas ailleurs.
DOCUMENTS_TRAVAIL = "DOCUMENT_TRAVAIL_EDITER"


class Groupe(StrEnum):
    IDENTITE = "IDENTITE"
    EMPLOI = "EMPLOI"
    PERSONNEL = "PERSONNEL"
    REMUNERATION = "REMUNERATION"
    CNSS = "CNSS"
    BANQUE = "BANQUE"
    SORTIE = "SORTIE"


@dataclass(frozen=True, slots=True)
class GroupeChamps:
    libelle: str
    lecture: str
    ecriture: str
    # Noms des champs de l'API (attributs Python des schémas) que le groupe couvre.
    champs: frozenset[str]


GROUPES: dict[Groupe, GroupeChamps] = {
    Groupe.IDENTITE: GroupeChamps(
        "l'identité", Action.CONSULTER, "EMPLOYEE_IDENTITE_WRITE", frozenset({"nom_prenom", "cin", "civilite"})
    ),
    Groupe.EMPLOI: GroupeChamps(
        "l'emploi",
        Action.CONSULTER,
        "EMPLOYEE_EMPLOI_WRITE",
        frozenset({"date_embauche", "fonction_id", "chantier_id", "equipe_id", "statut"}),
    ),
    Groupe.PERSONNEL: GroupeChamps(
        "les données personnelles",
        "EMPLOYEE_PERSONNEL_READ",
        "EMPLOYEE_PERSONNEL_WRITE",
        frozenset({"date_naissance"}),
    ),
    Groupe.REMUNERATION: GroupeChamps(
        "la rémunération",
        "EMPLOYEE_REMUNERATION_READ",
        "EMPLOYEE_REMUNERATION_WRITE",
        frozenset({"salaire", "type_salaire"}),
    ),
    Groupe.CNSS: GroupeChamps(
        "la déclaration CNSS",
        "EMPLOYEE_CNSS_READ",
        "EMPLOYEE_CNSS_WRITE",
        frozenset({"matricule_cnss", "date_declaration_cnss"}),
    ),
    Groupe.BANQUE: GroupeChamps(
        "la banque et le RIB",
        "EMPLOYEE_BANQUE_READ",
        "EMPLOYEE_BANQUE_WRITE",
        frozenset({"banque_id", "rib"}),
    ),
    # Aucun champ de la fiche ne s'écrit ici : une sortie s'enregistre et s'annule par ses propres routes.
    Groupe.SORTIE: GroupeChamps("la sortie", "EMPLOYEE_SORTIE_READ", Action.SORTIE, frozenset()),
}

# Tris de la liste réservés à la lecture d'un groupe : noms publics (JSON) et internes (appels des outils MCP).
TRIS_PAR_GROUPE: dict[Groupe, frozenset[str]] = {
    Groupe.PERSONNEL: frozenset({"dateNaissance", "date_naissance"}),
    Groupe.REMUNERATION: frozenset({"salaire", "typeSalaire", "type_salaire"}),
    Groupe.CNSS: frozenset({"matriculeCnss", "dateDeclarationCnss", "dateFinDeclarationCnss"}),
    Groupe.BANQUE: frozenset({"banque.sigle", "banque.nom", "rib"}),
    Groupe.SORTIE: frozenset({"periodeSortie", "motifSortie"}),
}

# Création et import de fiches : ces groupes doivent tous être modifiables (la Rémunération est facultative :
# sans elle, la fiche naît « Salaire à compléter » et le gestionnaire de paie la complète).
GROUPES_EMBAUCHE = (Groupe.IDENTITE, Groupe.EMPLOI, Groupe.PERSONNEL)


@dataclass(frozen=True, slots=True)
class DroitsEmploye:
    """Ce que l'appelant peut faire et voir dans Employés, d'après les autorités de son jeton (REST ou MCP)."""

    autorites: frozenset[str]

    @classmethod
    def de(cls, autorites: Collection[str]) -> DroitsEmploye:
        return cls(frozenset(autorites))

    def peut(self, action: Action) -> bool:
        return action in self.autorites

    def lit(self, groupe: Groupe) -> bool:
        return Action.CONSULTER in self.autorites and GROUPES[groupe].lecture in self.autorites

    def ecrit(self, groupe: Groupe) -> bool:
        return self.lit(groupe) and GROUPES[groupe].ecriture in self.autorites

    def tris_interdits(self) -> frozenset[str]:
        return frozenset(tri for groupe, tris in TRIS_PAR_GROUPE.items() if not self.lit(groupe) for tri in tris)

    def pour_documents(self) -> DroitsEmploye:
        """Les mêmes droits, avec la lecture de ce qu'impriment l'attestation et le certificat de travail."""
        lectures = {GROUPES[Groupe.CNSS].lecture, GROUPES[Groupe.SORTIE].lecture}
        return DroitsEmploye(self.autorites | lectures)

    def embauche(self) -> bool:
        """Créer ou importer des fiches : Identité, Emploi et Données personnelles modifiables."""
        return all(self.ecrit(g) for g in GROUPES_EMBAUCHE)


def message_refus(groupe: Groupe) -> str:
    return f"Modifier {GROUPES[groupe].libelle} demande le droit correspondant."
