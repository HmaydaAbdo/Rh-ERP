import { ParamMap, Params } from '@angular/router';

import { TABLE_ROWS_PER_PAGE } from './table-columns';

/** Page (à partir de 0), taille et tri d'une liste ; le tri est au format de l'API (`chantier.code,desc`). */
export interface AffichageListe {
  page: number;
  taille: number;
  tri: string;
}

const TAILLE_PAR_DEFAUT = 20;

/** Page, taille et tri de l'URL (`?page=2&taille=50&tri=chantier.code,desc`) ; une valeur invalide reprend le défaut. */
export function lireAffichage(params: ParamMap, triParDefaut: string): AffichageListe {
  const page = Number(params.get('page') ?? 1);
  const taille = Number(params.get('taille'));
  const tri = params.get('tri') ?? '';
  return {
    page: Number.isInteger(page) && page > 0 ? page - 1 : 0,
    taille: TABLE_ROWS_PER_PAGE.includes(taille) ? taille : TAILLE_PAR_DEFAUT,
    tri: /^[a-zA-Z.]+,(asc|desc)$/.test(tri) ? tri : triParDefaut
  };
}

/** Les paramètres d'URL à changer pour cet affichage, ou `null` s'ils y sont déjà. Une valeur par défaut n'encombre pas l'URL. */
export function parametresAffichage(affichage: AffichageListe, triParDefaut: string, actuels: ParamMap): Params | null {
  const voulus: Record<string, string | null> = {
    page: affichage.page > 0 ? String(affichage.page + 1) : null,
    taille: affichage.taille !== TAILLE_PAR_DEFAUT ? String(affichage.taille) : null,
    tri: affichage.tri !== triParDefaut ? affichage.tri : null
  };
  return Object.entries(voulus).some(([cle, valeur]) => actuels.get(cle) !== valeur) ? voulus : null;
}
