/** Les règles de dates d'une embauche, les mêmes que l'API : fiche Employé et assistants d'import (KAN-335). */
export const AGE_MINIMUM = 15;
export const AGE_MAJORITE = 18;

/** Le 1er janvier vaut « date inconnue » (décision du propriétaire, 2026-12-18) : la même règle que l'API. */
export function naissanceInconnue(naissance: string | null | undefined): boolean {
  return !!naissance && naissance.slice(5, 10) === '01-01';
}

export function ageALEmbauche(naissance: Date, embauche: Date): number {
  const anniversairePasse =
    embauche.getMonth() > naissance.getMonth() ||
    (embauche.getMonth() === naissance.getMonth() && embauche.getDate() >= naissance.getDate());
  return embauche.getFullYear() - naissance.getFullYear() - (anniversairePasse ? 0 : 1);
}

/** Mois entiers écoulés depuis une date ISO : l'âge et l'ancienneté de la fiche et de la liste. */
export function moisRevolus(depuis: string, aujourdhui = new Date()): number {
  const [annee, mois, jour] = depuis.split('-').map(Number);
  const total = (aujourdhui.getFullYear() - annee) * 12 + (aujourdhui.getMonth() + 1 - mois);
  return Math.max(0, aujourdhui.getDate() < jour ? total - 1 : total);
}

/** Ancienneté en mois : jusqu'à aujourd'hui, ou jusqu'au mois de sortie, comme les Cycles d'emploi. */
export function moisAnciennete(embauche: string, periodeSortie?: string | null): number {
  if (!periodeSortie) {
    return moisRevolus(embauche);
  }
  const [annee, mois] = embauche.split('-').map(Number);
  const [anneeSortie, moisSortie] = periodeSortie.split('-').map(Number);
  return Math.max(0, (anneeSortie - annee) * 12 + moisSortie - mois);
}

/** Ce qui empêche d'embaucher à ces dates, ou `null`. Un mineur de 15 à 17 ans n'est pas refusé : il se confirme. */
export function refusEmbauche(naissance: Date, embauche: Date, aujourdhui = new Date()): string | null {
  const jour = new Date(aujourdhui.getFullYear(), aujourdhui.getMonth(), aujourdhui.getDate());
  if (naissance >= jour) return 'La date de naissance doit être passée.';
  if (embauche > jour) return 'La date d’embauche ne peut pas être future.';
  if (ageALEmbauche(naissance, embauche) < AGE_MINIMUM) return `L’employé doit avoir au moins ${AGE_MINIMUM} ans à la date d’embauche.`;
  return null;
}
