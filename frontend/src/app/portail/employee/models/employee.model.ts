import { FunctionReference } from '../../../shared/reference-data/function-reference.model';
import { ChantierReference } from '../../../shared/reference-data/chantier-reference.model';
import { EquipeReference } from '../../../shared/reference-data/equipe-reference.model';
import { GenreDirecteur } from '../../banque/models/banque.model';

export type EmployeeStatut = 'ACTIF' | 'INACTIF';

/** Civilité imprimée sur les documents administratifs (attestation de travail) : Monsieur ou Madame. */
export type Civilite = 'MONSIEUR' | 'MADAME';

export const CIVILITE_OPTIONS: { label: string; value: Civilite }[] = [
  { label: 'Monsieur', value: 'MONSIEUR' },
  { label: 'Madame', value: 'MADAME' }
];

/** Un salaire mensuel, ou le tarif d'une journée. */
export type TypeSalaire = 'MENSUEL' | 'JOURNALIER';

export interface Employee {
  id: number;
  nomPrenom: string;
  cin: string;
  /** Vide pour qui ne voit pas les données personnelles (`EmployeeDroits`). */
  dateNaissance: string | null;
  dateEmbauche: string;
  /** Mois entiers depuis l'embauche, arrêtés au mois de sortie : calculés par le serveur, lisibles sans ce mois. */
  ancienneteMois?: number;
  fonction: Pick<FunctionReference, 'id' | 'abreviation'> & { libelle?: string | null };
  chantier: Pick<ChantierReference, 'id' | 'code'> | null;
  /** État du dernier mois de paie : vides tant qu'aucune paie ne les a renseignés. Le salaire et son type ne sont envoyés
   * qu'à qui voit la rémunération (null sinon) ; pour lui, un salaire null signifie « à compléter ». */
  equipe: Pick<EquipeReference, 'id' | 'code' | 'libelle'> | null;
  salaire: number | null;
  typeSalaire: TypeSalaire | null;
  statut: EmployeeStatut;
  version: number;
  /** Déclaration CNSS (matricule, date) et civilité : facultatives, utilisées par les documents administratifs. La
   * déclaration n'est envoyée qu'à qui la voit. */
  matriculeCnss: string | null;
  dateDeclarationCnss: string | null;
  /** Revenu après une sortie sans nouvelle déclaration CNSS : l'attestation de travail attend la nouvelle date. */
  cnssARedeclarer?: boolean;
  /** À déclarer à la CNSS : jamais déclaré, ou revenu et à redéclarer (badge de la fiche). */
  cnssADeclarer?: boolean;
  civilite: Civilite | null;
  /** Domiciliation du salaire : banque et RIB vont ensemble ; absents (undefined) pour qui n'a pas le droit de les lire. */
  banque?: { id: number; nom: string; sigle: string; genreDirecteur?: GenreDirecteur | null } | null;
  rib?: string | null;
  /** Dernière sortie (`AAAA-MM`) d'un employé sorti ; vides en poste, ou sans le droit de voir la sortie. La fin de déclaration demande la lecture de la CNSS. */
  periodeSortie?: string | null;
  motifSortie?: string | null;
  dateFinDeclarationCnss?: string | null;
}

/** Sans le droit de modifier la rémunération, salaire et type restent absents : la fiche naît « Salaire à compléter ».
 * La déclaration CNSS n'est envoyée qu'avec le droit de la modifier. */
export interface EmployeeCreateRequest {
  nomPrenom: string;
  cin: string;
  dateNaissance: string;
  dateEmbauche: string;
  fonctionId: number;
  chantierId: number;
  equipeId: number | null;
  salaire?: number | null;
  typeSalaire?: TypeSalaire | null;
  matriculeCnss?: string | null;
  dateDeclarationCnss?: string | null;
  banqueId?: number | null;
  rib?: string | null;
  civilite: Civilite | null;
  /** Confirmations de l'embauche : moins de 18 ans, chantier clôturé à réactiver. */
  confirmerMineur?: boolean;
  reactiverChantier?: boolean;
  /** Le CIN est à un caractère près d'un CIN connu : ce sont bien deux personnes différentes. */
  confirmerDoublon?: boolean;
}

/** Une fiche, ou une autre ligne du même fichier, dont le CIN est à un caractère près (KAN-372). */
export interface FicheProche {
  employeId: number | null;
  numeroLigne: number | null;
  nomPrenom: string | null;
  cin: string;
}

/** Un champ absent reste inchangé : l'écran n'envoie que les groupes que l'utilisateur peut modifier. */
export interface EmployeeUpdateRequest {
  version: number;
  /** Une date changée donne moins de 18 ans à l'embauche. */
  confirmerMineur?: boolean;
  /** Le CIN est remplacé : les imports reconnaissent l'employé par lui. */
  confirmerCin?: boolean;
  /** Le nouveau CIN est à un caractère près de celui d'une autre fiche. */
  confirmerDoublon?: boolean;
  /** Le matricule CNSS enregistré est changé ou effacé. */
  confirmerMatriculeCnss?: boolean;
  /** Le nouveau chantier est clôturé : le réactiver. */
  reactiverChantier?: boolean;
  nomPrenom?: string;
  cin?: string;
  civilite?: Civilite | null;
  dateEmbauche?: string;
  fonctionId?: number;
  chantierId?: number | null;
  equipeId?: number | null;
  statut?: EmployeeStatut;
  dateNaissance?: string;
  salaire?: number | null;
  typeSalaire?: TypeSalaire | null;
  matriculeCnss?: string | null;
  dateDeclarationCnss?: string | null;
  banqueId?: number | null;
  rib?: string | null;
}

export interface EmployeeSearchCriteria {
  /** Nom, prénom ou CIN, dans n'importe quel ordre : chaque mot est cherché dans les deux. */
  recherche?: string;
  banqueIds?: number[];
  ribManquant?: boolean;
  nomPrenom?: string;
  cin?: string;
  fonctionIds?: number[];
  chantierIds?: number[];
  /** Chantier affiché sur la carte (`true`) ou non, sans chantier compris (`false`). */
  surCarte?: boolean;
  equipeIds?: number[];
  statut?: EmployeeStatut;
  /** Titulaire exact d'un matricule (réservé à qui voit la CNSS). */
  matriculeCnss?: string;
  /** Fiches sans salaire (réservé à qui voit la rémunération). */
  salaireACompleter?: boolean;
  /** En poste à déclarer à la CNSS : jamais déclarés, ou revenus après une sortie (réservé à qui voit la CNSS). */
  cnssADeclarer?: boolean;
}

export interface EmployeeImportLigneIgnoree {
  numeroLigne: number;
  cin: string | null;
  nomPrenom: string | null;
  raison: string;
  /** Ligne ignorée faute de confirmation : un mineur, un doublon probable, ou la création d'une fonction ou d'un chantier inconnu. */
  code?: 'MINEUR' | 'REFERENCE' | 'DOUBLON' | null;
}

/** Une valeur de la fiche que la ligne du fichier remplace. */
export interface EmployeeImportChangement {
  champ: string;
  avant: string | null;
  apres: string | null;
}

/** Une ligne acceptée par la vérification ; `employeId` désigne la fiche existante (retour ou mise à jour). */
export interface EmployeeImportLigne {
  numeroLigne: number;
  cin: string;
  nomPrenom: string;
  employeId?: number | null;
  dateEmbauche?: string | null;
  /** Dernière sortie d'un ancien employé, AAAAMM. */
  periodeSortie?: number | null;
  /** Âge d'un mineur à l'embauche. */
  age?: number | null;
  /** Références inconnues dont la ligne dépend : sans leur confirmation, elle est ignorée. */
  fonctionACreer?: string | null;
  chantierACreer?: string | null;
  fichesProches?: FicheProche[];
  changements: EmployeeImportChangement[];
}

/** Ce que l'import fera, lu avant toute écriture (étape « Vérification » de l'assistant, KAN-331). */
export interface EmployeeImportAnalyse {
  totalLignes: number;
  nouveaux: EmployeeImportLigne[];
  retours: EmployeeImportLigne[];
  misesAJour: EmployeeImportLigne[];
  /** Employés en poste dont le fichier porte une autre fonction ou un autre salaire : la paie les tient, rien ne change. */
  conserves: EmployeeImportLigne[];
  inchanges: number;
  mineurs: EmployeeImportLigne[];
  /** Nouvelles fiches dont le CIN est à un caractère près d'un CIN connu : ignorées sans confirmation. */
  doublons: EmployeeImportLigne[];
  fonctionsACreer: string[];
  chantiersACreer: string[];
  chantiersAReactiver: string[];
  lignesIgnorees: EmployeeImportLigneIgnoree[];
}

/** Résultat de l'import : les lignes valides sont enregistrées, les autres ignorées avec leur raison. */
export interface EmployeeImportResult {
  totalLignes: number;
  crees: number;
  reembauches: number;
  misAJour: number;
  inchanges: number;
  fonctionsCreees: string[];
  chantiersCrees: string[];
  chantiersReactives: string[];
  ignores: number;
  lignesIgnorees: EmployeeImportLigneIgnoree[];
}

/** Ce par quoi la vue Cartes regroupe les employés. */
export type DimensionEmployes = 'CHANTIER' | 'EQUIPE' | 'FONCTION' | 'BANQUE';

/** Un groupe de la vue Cartes ; pour l'équipe, `id` 0 = orphelins. */
export interface EmployeeRegroupement {
  id: number;
  code: string | null;
  libelle: string;
  effectif: number;
  actifs: number;
}

/** Une tranche [min, max[ en années ; `max` null pour la dernière (« et plus »). */
export interface EmployeeTranche {
  min: number;
  max: number | null;
  effectif: number;
}

/** Chiffres clés des employés du périmètre (POST /employees/analytique). */
export interface EmployeeAnalytique {
  effectif: number;
  actifs: number;
  inactifs: number;
  ageMoyen: number | null;
  ancienneteMoyenne: number | null;
  embauchesDouzeMois: number;
  parAge: EmployeeTranche[];
  parAnciennete: EmployeeTranche[];
}

/** Import des déclarations CNSS : l'analyse (`ecrit` faux) puis le résultat ; les lignes refusées n'empêchent pas les autres. */
export interface CnssImportResult {
  ecrit: boolean;
  totalLignes: number;
  misAJour: number;
  inchanges: number;
  /** Dates de début et de fin de déclaration ajoutées ou remplacées. */
  debuts: number;
  fins: number;
  sansDeclaration: number;
  doublons: number;
  /** Valeurs déjà enregistrées que le fichier change. */
  remplacements: EmployeeImportLigne[];
  /** Fins de déclaration d'un autre mois que la sortie : enregistrées, à vérifier. */
  aVerifier: EmployeeImportLigneIgnoree[];
  ignores: number;
  lignesIgnorees: EmployeeImportLigneIgnoree[];
}

/** Une domiciliation du fichier qui diffère de celle de la fiche (RIB masqués : quatre derniers chiffres). */
export interface DomiciliationRibDifferent {
  numeroLigne: number;
  cin: string;
  nomPrenom: string;
  banqueActuelle: string;
  ribActuelMasque: string;
  banqueFichier: string;
  ribFichierMasque: string;
}

/** Import des domiciliations : `ecrit` dit si le fichier a été enregistré ou seulement analysé. */
export interface DomiciliationImportResult {
  ecrit: boolean;
  totalLignes: number;
  aRenseigner: number;
  inchanges: number;
  differents: number;
  misAJour: number;
  ignores: number;
  lignesDifferentes: DomiciliationRibDifferent[];
  lignesIgnorees: EmployeeImportLigneIgnoree[];
}

/** Les deux seuls motifs de sortie : STC, ou Abandon (aussi posés par la paie). */
export const MOTIFS_SORTIE = ['STC', 'Abandon'] as const;
export type MotifSortie = (typeof MOTIFS_SORTIE)[number];

/** Une sortie proposée par l'import des statuts : `motifActuel` est celui déjà enregistré ce mois-là (correction). */
export interface EmployeeStatutLigne {
  numeroLigne: number;
  employeId: number;
  cin: string;
  nomPrenom: string;
  motif: MotifSortie;
  motifActuel: MotifSortie | null;
}

/** Ce que l'import des statuts fera, au dernier mois de paie importé (`periode`, `AAAA-MM`), avant toute écriture. */
export interface EmployeeStatutsAnalyse {
  periode: string;
  totalLignes: number;
  sorties: EmployeeStatutLigne[];
  corrections: EmployeeStatutLigne[];
  dejaAJour: number;
  lignesIgnorees: EmployeeImportLigneIgnoree[];
}

export interface EmployeeStatutsImportResult {
  periode: string;
  sorties: number;
  corrections: number;
  ignores: number;
  lignesIgnorees: EmployeeImportLigneIgnoree[];
}

export interface EmployeeSortieRequest {
  version: number;
  /** Mois `AAAA-MM`. */
  periode: string;
  motif: MotifSortie;
  /** Fin de déclaration CNSS `AAAA-MM-JJ`, si elle est déjà connue (droit de modifier la CNSS). */
  dateFinDeclarationCnss?: string;
}

/** Déclaration CNSS d'une période terminée, désignée par son numéro (le mois de sortie peut être masqué) ; `null` efface la date (KAN-366). */
export interface DeclarationPeriodeRequest {
  numero: number;
  dateDeclarationCnss: string | null;
  dateFinDeclarationCnss: string | null;
}

/** Qui préremplit le modèle d'import CNSS : les sortis à qui une date manque, ou les employés en poste à déclarer. */
export type SituationModeleCnss = 'SORTIS' | 'EN_POSTE';

/** Réembaucher un employé sorti (KAN-329) : la nouvelle période d'emploi. Le salaire absent garde le dernier connu. */
export interface EmployeeReembaucheRequest {
  version: number;
  /** `AAAA-MM-JJ`, après le mois de sortie, jamais future. */
  dateEmbauche: string;
  fonctionId: number;
  chantierId: number;
  equipeId: number | null;
  salaire?: number | null;
  confirmerMineur?: boolean;
  reactiverChantier?: boolean;
  /** Réactive les comptes de connexion liés (décochée par défaut). */
  reactiverComptes?: boolean;
  /** Nouvelle déclaration CNSS (`AAAA-MM-JJ`), si elle est déjà connue. */
  dateDeclarationCnss?: string;
}

/** Ce que la fenêtre « Réembaucher » préremplit. */
export interface EmployeeReembauchePreparation {
  periodeSortie: string | null;
  motifSortie: string | null;
  /** Le 1er du mois qui suit la sortie (ou le dernier mois payé). */
  dateEmbaucheMinimale: string | null;
  fonctionId: number;
  chantierId: number | null;
  equipeId: number | null;
  /** Vide pour qui ne voit pas la rémunération. */
  salaire: number | null;
  /** Comptes de connexion désactivés (seulement pour qui gère les comptes). */
  comptes: string[];
}

/** Ce que la fenêtre « Supprimer » montre avant la confirmation (KAN-330). */
export interface EmployeeSuppressionBilan {
  statut: EmployeeStatut;
  bulletins: number;
  heuresSupp: number;
  sorties: number;
  /** Comptes de connexion détachés de la fiche à la suppression (ils restent dans Comptes). */
  comptes: string[];
  /** Vrai seulement sans historique (fiche créée par erreur). */
  supprimable: boolean;
}

/** La fiche après la sortie, son annulation ou la réembauche, et les comptes de connexion désactivés (ou réactivés). */
export interface EmployeeSortieResultat {
  employe: Employee;
  comptes: string[];
}
