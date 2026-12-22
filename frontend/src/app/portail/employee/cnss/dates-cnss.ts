/** Une date choisie à l'écran, au format `AAAA-MM-JJ` de l'API. */
export function toIsoDate(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

/** La date de l'API (`AAAA-MM-JJ`) à minuit, heure locale. */
export function depuisIso(iso: string | null | undefined): Date | null {
  if (!iso) {
    return null;
  }
  const [annee, mois, jour] = iso.split('-').map(Number);
  return new Date(annee, mois - 1, jour);
}
