import { ParamMap, Params } from '@angular/router';

import { FunctionSearchCriteria } from '../models/function.model';

/** `recherche` : texte cherché dans l'abréviation ou le libellé. */
export interface FunctionFiltres {
  recherche: string;
}

export const AUCUN_FILTRE_FUNCTION: FunctionFiltres = { recherche: '' };

export function memesFiltresFunction(a: FunctionFiltres, b: FunctionFiltres): boolean {
  return a.recherche === b.recherche;
}

export function lireFiltresFunction(params: ParamMap): FunctionFiltres {
  return { recherche: params.get('recherche') ?? '' };
}

export function versParametresFunction(filtres: FunctionFiltres): Params {
  return { recherche: filtres.recherche.trim() || null };
}

/** Les filtres sous forme de critères d'API (`undefined` = pas de filtre). */
export function versCriteresFunction(filtres: FunctionFiltres): FunctionSearchCriteria {
  return { recherche: filtres.recherche.trim() || undefined };
}

/** Vrai si un filtre restreint le référentiel. */
export function filtreFunctionActif(filtres: FunctionFiltres): boolean {
  return filtres.recherche.trim() !== '';
}
