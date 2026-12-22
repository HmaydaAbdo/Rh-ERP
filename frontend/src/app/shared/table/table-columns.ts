/** Colonne de données d'un tableau (`ui/table`) — `field` identifie la colonne (rendu du corps, choix des
 * colonnes visibles), `sortField` est le chemin de propriété transmis au tri (par défaut `field`, ex.
 * `chantier.code` pour une relation, voir `conventions/frontend.md`, section Tableaux). */
export interface TableColumn {
  field: string;
  /** Libellé complet destiné au sélecteur de colonnes et aux technologies d'assistance. */
  header: string;
  /** Libellé compact affiché dans l'en-tête quand l'espace est limité (ex. « J.R.O »). */
  shortHeader?: string;
  sortField?: string;
  /** `false` : colonne qui ne se trie pas (valeur calculée que le serveur ne sait pas trier) ; vrai par défaut. */
  sortable?: boolean;
  /** Classes appliquées à l'en-tête ET aux cellules de la colonne (ex. `text-center`, `text-end`). */
  align?: string;
  /** Largeur minimale en pixels (90 par défaut) : à donner aux colonnes de texte, pour que le nom ne soit pas coupé. */
  minWidth?: number;
  /** Classes appliquées aux seules cellules de la colonne (ex. troncature d'un texte long). */
  cellClass?: string;
  /** Thème de la colonne (« Identité », « CNSS »…) : un en-tête commun la réunit à ses voisines du même thème, au-dessus du
   * tableau comme dans le choix des colonnes. */
  theme?: string;
  /** Reste en vue à gauche pendant le défilement horizontal ; à défaut, la première colonne seulement. */
  pinned?: boolean;
}

/** Les colonnes d'un même thème côte à côte, les thèmes dans l'ordre de leur première colonne. */
function parTheme(columns: TableColumn[]): TableColumn[] {
  const themes = [...new Set(columns.map((column) => column.theme))];
  return themes.length < 2 ? columns : themes.flatMap((theme) => columns.filter((column) => column.theme === theme));
}

/** Choix du nombre de lignes par page, commun à tous les tableaux paginés. */
export const TABLE_ROWS_PER_PAGE = [10, 20, 50, 100];

/**
 * État des colonnes d'un tableau : ordre (réordonnancement par glisser-déposer) et visibilité
 * (sélecteur de colonnes). `visible` est le tableau à lier à `[columns]` de `stp-table` (qui le parcourt pour l'en-tête et le
 * corps) ; `onReorder` (branché sur `columnsReorder`) reporte le nouvel ordre dans l'ordre complet pour qu'il survive à un
 * masquage/affichage de colonne.
 */
export class ColumnState {
  readonly all: TableColumn[];
  visible: TableColumn[];
  selectedFields: string[];

  private order: TableColumn[];

  /** Avec une `cle` de stockage, le choix et l'ordre des colonnes sont retenus sur ce navigateur. */
  constructor(
    columns: TableColumn[],
    private readonly cle: string | null = null
  ) {
    this.all = columns;
    const memoire = lireMemoire(cle);
    const rang = (column: TableColumn): number => memoire.ordre.indexOf(column.field);
    const connues = columns.filter((column) => rang(column) >= 0).sort((a, b) => rang(a) - rang(b));
    // Une colonne ajoutée depuis (nouvelle version, nouveau droit) prend sa place d'origine et reste visible.
    this.order = parTheme(columns.map((column) => (rang(column) >= 0 ? connues.shift()! : column)));
    const visible = this.order.filter((column) => !memoire.masquees.includes(column.field));
    this.visible = visible.length > 0 ? visible : [...this.order];
    this.selectedFields = this.visible.map((column) => column.field);
  }

  /** Au moins une colonne reste visible : une sélection vide est ignorée (le sélecteur est resynchronisé). */
  setSelected(fields: string[]): void {
    if (fields.length === 0) {
      this.selectedFields = [...this.selectedFields];
      return;
    }
    this.selectedFields = this.order.map((column) => column.field).filter((field) => fields.includes(field));
    this.visible = this.order.filter((column) => this.selectedFields.includes(column.field));
    this.retenir();
  }

  /** Reporte l'ordre des colonnes visibles dans l'ordre complet, sans déplacer les colonnes masquées. */
  onReorder(reordered: TableColumn[] | undefined): void {
    if (!reordered) {
      return;
    }
    const slots = this.order
      .map((column, index) => (this.selectedFields.includes(column.field) ? index : -1))
      .filter((index) => index >= 0);
    const next = [...this.order];
    slots.forEach((slot, rank) => (next[slot] = reordered[rank]));
    this.order = next;
    this.visible = [...reordered];
    this.retenir();
  }

  private retenir(): void {
    if (!this.cle) {
      return;
    }
    const ordre = this.order.map((column) => column.field);
    const masquees = ordre.filter((field) => !this.selectedFields.includes(field));
    try {
      localStorage.setItem(this.cle, JSON.stringify({ ordre, masquees } satisfies MemoireColonnes));
    } catch {
      // Stockage indisponible (navigation privée) : le choix vaut pour la page ouverte.
    }
  }
}

interface MemoireColonnes {
  ordre: string[];
  masquees: string[];
}

/** Le choix retenu ; vide s'il n'y en a pas ou s'il est illisible. */
function lireMemoire(cle: string | null): MemoireColonnes {
  const champs = (valeur: unknown): string[] => (Array.isArray(valeur) ? valeur.filter((v) => typeof v === 'string') : []);
  try {
    const memoire = cle ? (JSON.parse(localStorage.getItem(cle) ?? 'null') as Partial<MemoireColonnes> | null) : null;
    return { ordre: champs(memoire?.ordre), masquees: champs(memoire?.masquees) };
  } catch {
    return { ordre: [], masquees: [] };
  }
}
