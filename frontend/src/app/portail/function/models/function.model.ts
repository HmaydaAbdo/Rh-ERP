/** Une fonction : l'abréviation (forme courte, unique, affichée partout) et le libellé complet, facultatif. */
export interface Function {
  id: number;
  abreviation: string;
  libelle: string | null;
  version: number;
}

export interface FunctionCreateRequest {
  abreviation: string;
  libelle: string | null;
}

export interface FunctionUpdateRequest extends FunctionCreateRequest {
  version: number;
}

export interface FunctionSearchCriteria {
  /** Texte cherché dans l'abréviation ou le libellé. */
  recherche?: string;
}

export interface FunctionImportLigneIgnoree {
  numeroLigne: number;
  abreviation: string;
  raison: string;
}

export interface FunctionImportResult {
  totalLignes: number;
  crees: number;
  /** Fonctions existantes dont le libellé a été rempli ou changé par le fichier. */
  modifies: number;
  ignores: number;
  lignesIgnorees: FunctionImportLigneIgnoree[];
}
