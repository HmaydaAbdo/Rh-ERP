/** Genre du directeur de la banque : sert à adresser la lettre de domiciliation (Monsieur le Directeur, Madame la Directrice). */
export type GenreDirecteur = 'MONSIEUR' | 'MADAME';

export const GENRE_DIRECTEUR_OPTIONS: { label: string; value: GenreDirecteur }[] = [
  { label: 'Monsieur (un directeur)', value: 'MONSIEUR' },
  { label: 'Madame (une directrice)', value: 'MADAME' }
];

/** Une banque : son nom complet (imprimé dans la lettre), son sigle court (affiché partout) et le genre de son directeur. */
export interface Banque {
  id: number;
  nom: string;
  sigle: string;
  genreDirecteur: GenreDirecteur | null;
  /** Employés domiciliés dans cette banque. */
  effectif: number;
  version: number;
}

export interface BanqueCreateRequest {
  nom: string;
  sigle: string;
  genreDirecteur: GenreDirecteur | null;
}

export interface BanqueUpdateRequest extends BanqueCreateRequest {
  version: number;
}

export interface BanqueSearchCriteria {
  /** Texte cherché dans le nom ou le sigle. */
  recherche?: string;
}
