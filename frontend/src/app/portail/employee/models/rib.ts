/** RIB marocain : 24 chiffres, clé (les deux derniers) = 97 - ((22 premiers chiffres x 100) modulo 97). */
export const RIB_REGLE = 'Le RIB compte 24 chiffres, la clé (les deux derniers) doit être juste.';

export function ribCanonique(valeur: string): string {
  return valeur.replace(/\s/g, '');
}

export function ribValide(rib: string): boolean {
  if (!/^\d{24}$/.test(rib)) {
    return false;
  }
  // Le reste se calcule par tranches : 22 chiffres dépassent la précision d'un nombre.
  const reste = [...rib.slice(0, 22)].reduce((acc, chiffre) => (acc * 10 + Number(chiffre)) % 97, 0);
  return 97 - ((reste * 100) % 97) === Number(rib.slice(22));
}

/** Quatre chiffres par groupe, pour la lecture. */
export function ribLisible(rib: string): string {
  return rib.replace(/(.{4})/g, '$1 ').trim();
}
