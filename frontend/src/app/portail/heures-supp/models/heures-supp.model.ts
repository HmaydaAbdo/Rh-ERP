import { FicheProche } from '../../employee/models/employee.model';

export interface HeuresSupp {
  id: number;
  version: number;
  employeeId: number;
  nomPrenom: string;
  cin: string;
  fonction: string;
  chantierId: number;
  codeChantier: string;
  chantier: string;
  periode: string;
  salaireReferenceDh: number | null;
  typeSalaireReference: 'JOURNALIER' | 'MENSUEL' | null;
  salaireHoraireDh: number | null;
  heuresSupplementaires: number | null;
  montantDh: number;
  stcOuSortie: boolean;
  stcDh: number;
  forfaitDh: number | null;
  netAPayerDh: number;
}

export interface HeuresSuppSearchCriteria {
  periode?: string;
  /** Plusieurs mois (export) : prime sur `periode` côté serveur quand elle est fournie. */
  periodes?: string[];
  chantierIds?: number[];
  /** Chantier affiché sur la carte (`true`) ou non (`false`). */
  surCarte?: boolean;
  equipeIds?: number[];
  fonctionIds?: number[];
  cin?: string;
  nomPrenom?: string;
}

export interface HeuresSuppGroupe {
  id: number;
  code: string | null;
  libelle: string;
  nombreLignes: number;
  lignesHeures: number;
  effectif: number;
  heures: number;
  montantDh: number;
  stcDh: number;
  forfaitDh: number;
  netAPayerDh: number;
}

export interface HeuresSuppAnalytique {
  periode: string;
  indicateurs: {
    employes: number;
    lignesHeures: number;
    heures: number;
    montantDh: number;
    stcDh: number;
    forfaitDh: number;
    netAPayerDh: number;
  };
  parPeriode: HeuresSuppGroupe[];
  parChantier: HeuresSuppGroupe[];
  parEquipe: HeuresSuppGroupe[];
  parFonction: HeuresSuppGroupe[];
}

export interface HeuresSuppImportPrerequis {
  periode: string;
  chantierId: number;
  bulletins: number;
  pret: boolean;
  message: string | null;
}

export interface HeuresSuppChantierDuMois {
  chantierId: number;
  codeChantier: string;
  heures: number;
  netAPayerDh: number;
}
/** L'employé a déjà des heures sup. ce mois-là sur un autre chantier : chaque chantier, puis le total du mois (KAN-364). */
export interface HeuresSuppCumulMois {
  deja: HeuresSuppChantierDuMois[];
  aAjouter: HeuresSuppChantierDuMois;
  heures: number;
  netAPayerDh: number;
}
/** Réponse par CIN à cet avertissement, à l'import : ajouter la ligne, ou ne pas l'importer. */
export interface HeuresSuppImportAutresChantiers { ajouter: string[]; ecarter: string[]; }

export interface HeuresSuppImportLigne {
  numeroLigne: number;
  cin: string;
  nomPrenom: string | null;
  fonction: string | null;
  employeId: number | null;
  nomFichier: string | null;
  fonctionFichier: string | null;
  identiteEcart: boolean;
  fonctionEcart: boolean;
  forfaitSeul: boolean;
  heuresSupplementaires: number | null;
  salaireHoraireDh: number | null;
  montantDh: number;
  stcOuSortie: boolean;
  stcDh: number;
  forfaitDh: number | null;
  netAPayerDh: number;
  /** Des heures sans taux, donc à 0 DH : salaire à compléter, ou import à 0 DH à confirmer. */
  salaireACompleter: boolean;
  cumulMois: HeuresSuppCumulMois | null;
  /** CIN sans fiche, à un caractère près d'un CIN connu : à corriger ou à confirmer avant la création. */
  fichesProches?: FicheProche[];
  erreurs: string[];
}

export interface HeuresSuppImportAnalyse {
  periode: string;
  chantierId: number;
  totalLignes: number;
  lignesZero: number;
  lignes: HeuresSuppImportLigne[];
  salairesACompleter: number;
  autresChantiers: number;
  erreurs: string[];
  pret: boolean;
}

export interface HeuresSuppImportResult {
  periode: string;
  chantierId: number;
  lignesHeures: number;
  lignesZero: number;
  forfaitsSeuls: number;
  lignesEcartees: number;
  heuresTotales: number;
  montantTotalDh: number;
  stcTotalDh: number;
  forfaitTotalDh: number;
  netTotalDh: number;
}

export interface HeuresSuppImportForfait { cin: string; montantDh: number; }
/** Forfait du dernier mois du chantier qui en comptait, proposé à l'étape Forfaits. */
export interface HeuresSuppForfaitPrecedent { cin: string; nomPrenom: string; montantDh: number; periode: string; }
/** Colonne d'émargement du PDF : signature seule (étroite) ou signature et empreinte (large). */
export type HeuresSuppExportMode = 'signature' | 'signature_empreinte';
/** Dimension du tableau « Répartition par … » de la vue Analytique exportée (mêmes valeurs que les étapes du périmètre). */
export type HeuresSuppRepartitionDimension = 'CHANTIER' | 'EQUIPE' | 'FONCTION';
export type HeuresSuppRepartitionFormat = 'xlsx' | 'pdf';
export interface HeuresSuppCreationEmploye {
  numeroLigne: number;
  dateNaissance: string;
  dateEmbauche: string;
  fonctionId: number;
  salaire: number;
  confirmerMineur?: boolean;
  confirmerDoublon?: boolean;
}
export interface HeuresSuppImportCorrections {
  aligner: { employeId: number }[];
  creer: HeuresSuppCreationEmploye[];
  /** Salaires manquants de fiches existantes, complétés depuis l'étape de contrôle. */
  salaires?: { employeId: number; salaireDh: number }[];
}
/**
 * Réponses de l'utilisateur aux avertissements d'une saisie : « net 0 DH, salaire à compléter » (le salaire, ou la
 * confirmation), puis « déjà des heures sup. sur un autre chantier » (la confirmation).
 */
export interface HeuresSuppConfirmations {
  salaireDh?: number;
  confirmerMontantNul?: boolean;
  confirmerAutreChantier?: boolean;
}
