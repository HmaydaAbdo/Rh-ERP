import { ParamMap, Params } from '@angular/router';

import { BanqueSearchCriteria } from '../models/banque.model';

/** `recherche` : texte cherché dans le nom ou le sigle. */
export interface BanqueFiltres {
  recherche: string;
}

export const AUCUN_FILTRE_BANQUE: BanqueFiltres = { recherche: '' };

export function memesFiltresBanque(a: BanqueFiltres, b: BanqueFiltres): boolean {
  return a.recherche === b.recherche;
}

export function lireFiltresBanque(params: ParamMap): BanqueFiltres {
  return { recherche: params.get('recherche') ?? '' };
}

export function versParametresBanque(filtres: BanqueFiltres): Params {
  return { recherche: filtres.recherche.trim() || null };
}

export function versCriteresBanque(filtres: BanqueFiltres): BanqueSearchCriteria {
  return { recherche: filtres.recherche.trim() || undefined };
}

/** Vrai si un filtre restreint le référentiel. */
export function filtreBanqueActif(filtres: BanqueFiltres): boolean {
  return filtres.recherche.trim() !== '';
}
