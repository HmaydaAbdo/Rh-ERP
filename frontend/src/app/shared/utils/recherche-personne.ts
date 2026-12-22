/** Un champ « Nom ou CIN » : ce que l'utilisateur tape, et les deux critères que l'API attend. */
export interface CriteresPersonne {
  nomPrenom: string;
  cin: string;
}

export function versRecherche({ nomPrenom, cin }: CriteresPersonne): string {
  return [nomPrenom, cin].filter(Boolean).join(' ');
}

/** Un mot qui contient un chiffre est un CIN, les autres forment le nom : « alami AB12 » cherche les deux. */
export function lireRecherche(recherche: string): CriteresPersonne {
  const mots = recherche.split(/\s+/).filter(Boolean);
  const estCin = (mot: string): boolean => /\d/.test(mot);
  return { nomPrenom: mots.filter((mot) => !estCin(mot)).join(' '), cin: mots.filter(estCin).join('') };
}
