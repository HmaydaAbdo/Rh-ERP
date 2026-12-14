/** Une fonction vue par les sélecteurs : l'abréviation s'affiche, le libellé complet est facultatif. */
export interface FunctionReference {
  id: number;
  abreviation: string;
  libelle: string | null;
}
