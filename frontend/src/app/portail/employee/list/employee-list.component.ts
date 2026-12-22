import { DatePipe, DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { distinctUntilChanged, finalize, map, skip, Subscription } from 'rxjs';

import { CollectionTableComponent, CollectionTableConfig } from '../../../shared/ui/collection-table/collection-table.component';
import { ColumnState, TABLE_ROWS_PER_PAGE } from '../../../shared/table/table-columns';
import { BadgeComponent } from '../../../shared/ui/badge/badge.component';
import { MenuAction, MenuButtonComponent } from '../../../shared/ui/menu/menu-button.component';
import { TableCellDirective, TableCompactRowDirective, TableLazyLoadEvent, TableRowActionsDirective } from '../../../shared/ui/table/table.component';
import { EmployeeDossiers } from '../filtres/employee-dossiers.service';
import { EmployeeFiltres, lireFiltres, memesFiltres, versCriteres } from '../filtres/employee-filtres';
import { EmployeeDroits } from '../models/employee-droits';
import { Employee } from '../models/employee.model';
import { libelleStatutEmploye } from '../models/employee-statut';
import { EmployeeService } from '../services/employee.service';
import { EmployeeReembaucheComponent } from '../reembauche/employee-reembauche.component';
import { EmployeeSortieComponent } from '../sortie/employee-sortie.component';
import { EmployeeSuppressionComponent } from '../suppression/employee-suppression.component';

const CONFIGURATION_TABLE_EMPLOYE: CollectionTableConfig = {
  countLabel: (total) => `${total} employé${total > 1 ? 's' : ''}`,
  accessibleLabel: 'Liste : Employés',
  emptyMessage: 'Aucun employé ne correspond à ces critères.'
};

const TAILLE_PAR_DEFAUT = 20;
const TRI_PAR_DEFAUT = 'nomPrenom,asc';

/** Page, taille et tri de l'URL (`?page=2&taille=50&tri=chantier.code,desc`) ; une valeur invalide reprend le défaut. */
function lireAffichage(params: ParamMap): { page: number; taille: number; tri: string } {
  const page = Number(params.get('page') ?? 1);
  const taille = Number(params.get('taille'));
  const tri = params.get('tri') ?? '';
  return {
    page: Number.isInteger(page) && page > 0 ? page - 1 : 0,
    taille: TABLE_ROWS_PER_PAGE.includes(taille) ? taille : TAILLE_PAR_DEFAUT,
    tri: /^[a-zA-Z.]+,(asc|desc)$/.test(tri) ? tri : TRI_PAR_DEFAUT
  };
}

/** Vue Tabulaire des employés : le tableau standard, filtré par la barre commune de la coque (voir `EmployeeVuesComponent`). */
@Component({
  selector: 'app-employee-list',
  imports: [CollectionTableComponent, RouterLink, MenuButtonComponent, BadgeComponent, TableCellDirective, TableCompactRowDirective, TableRowActionsDirective, DatePipe, DecimalPipe, EmployeeSortieComponent, EmployeeReembaucheComponent, EmployeeSuppressionComponent],
  templateUrl: './employee-list.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class EmployeeListComponent {
  protected readonly tableConfiguration = CONFIGURATION_TABLE_EMPLOYE;
  protected readonly libelleStatut = libelleStatutEmploye;
  private readonly droits = inject(EmployeeDroits);

  /** Le salaire n'a de colonne que pour qui voit la rémunération (le serveur ne l'envoie qu'à lui) ; vide, il est « À compléter ». */
  protected readonly columns = new ColumnState([
    { field: 'nomPrenom', header: 'Nom & prénom', minWidth: 200 },
    // L'état suit le nom : il reste visible sans défilement, même sur un petit écran.
    { field: 'statut', header: 'Statut' },
    { field: 'cin', header: 'CIN' },
    { field: 'fonction', header: 'Fonction', sortField: 'fonction.abreviation' },
    { field: 'chantier', header: 'Chantier', sortField: 'chantier.code' },
    ...(this.droits.voitRemuneration() ? [{ field: 'salaire', header: 'Salaire', align: 'text-end' }] : []),
    { field: 'equipe', header: 'Équipe', sortField: 'equipe.libelle' },
    { field: 'dateEmbauche', header: "Date d'embauche" },
    ...(this.droits.voitBanque() ? [{ field: 'banque', header: 'Banque', sortField: 'banque.sigle' }] : [])
  ]);

  private readonly employeeService = inject(EmployeeService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly canWrite = this.droits.peutModifier;

  protected readonly canDelete = computed(() => this.droits.peut('supprimer'));
  protected readonly peutSortir = this.droits.peutSortir;
  protected readonly aSortir = signal<Employee | null>(null);
  protected readonly sortieOuverte = signal(false);
  protected readonly peutReembaucher = this.droits.peutReembaucher;
  protected readonly reembaucheOuverte = signal(false);
  protected readonly suppressionOuverte = signal(false);

  protected readonly employees = signal<Employee[]>([]);
  protected readonly totalRecords = signal(0);
  protected readonly loading = signal(false);
  protected readonly erreur = signal<string | null>(null);

  /** Filtres de la barre commune, lus dans l'URL (voir `filtres/employee-filtres.ts`). */
  private filtres: EmployeeFiltres = lireFiltres(this.route.snapshot.queryParamMap);

  private readonly affichage = lireAffichage(this.route.snapshot.queryParamMap);

  /** Page, taille et tri, liés au tableau et tenus dans l'URL : revenir d'une fiche rouvre la même page de la même liste. */
  protected readonly rows = signal(this.affichage.taille);
  protected readonly first = signal(this.affichage.page * this.affichage.taille);
  protected readonly sortField = signal<string | null>(this.affichage.tri.split(',')[0]);
  protected readonly sortOrder = signal<1 | -1>(this.affichage.tri.endsWith('desc') ? -1 : 1);

  private readonly dossiers = inject(EmployeeDossiers, { optional: true });
  private requete?: Subscription;

  constructor() {
    // La première émission est celle de l'URL déjà lue ci-dessus : le premier chargement vient du tableau (`onLazyLoad`).
    this.route.queryParamMap
      .pipe(map(lireFiltres), distinctUntilChanged(memesFiltres), skip(1), takeUntilDestroyed(this.destroyRef))
      .subscribe((filtres) => {
        this.filtres = filtres;
        this.onSearch();
      });
  }

  protected onLazyLoad(event: TableLazyLoadEvent): void {
    this.rows.set(event.rows);
    this.first.set(event.first);
    this.sortField.set(event.sortField);
    this.sortOrder.set(event.sortOrder);
    this.fetchPage();
    this.ecrireAffichage();
  }

  /** Un filtre a changé : la liste repart de la première page. */
  protected onSearch(): void {
    this.first.set(0);
    this.fetchPage();
    this.ecrireAffichage();
  }

  /** Les actions d'une ligne, selon les droits et l'état de la fiche ; la suppression, destructrice, est la dernière. */
  protected actions(employee: Employee): MenuAction[] {
    return [
      { label: 'Voir la fiche', icon: 'eye', command: () => this.onView(employee) },
      ...(this.canWrite() ? [{ label: 'Modifier', icon: 'pencil', command: () => this.onEdit(employee) }] : []),
      ...(this.peutSortir() && employee.statut === 'ACTIF' ? [{ label: 'Enregistrer une sortie', icon: 'log-out', command: () => this.onSortie(employee) }] : []),
      ...(this.peutReembaucher() && employee.statut === 'INACTIF' ? [{ label: 'Réembaucher', icon: 'user-check', command: () => this.onReembauche(employee) }] : []),
      ...(this.canDelete() ? [{ label: 'Supprimer', icon: 'trash-2', danger: true, command: () => this.onDelete(employee) }] : [])
    ];
  }

  protected onView(employee: Employee): void {
    this.router.navigate(['/employees', employee.id]);
  }

  /** Une action a changé une fiche : la page affichée et les nombres des dossiers sont relus. */
  protected apresAction(): void {
    this.fetchPage();
    this.dossiers?.recharger();
  }

  protected onSortie(employee: Employee): void {
    this.aSortir.set(employee);
    this.sortieOuverte.set(true);
  }

  protected onReembauche(employee: Employee): void {
    this.aSortir.set(employee);
    this.reembaucheOuverte.set(true);
  }

  protected onEdit(employee: Employee): void {
    this.router.navigate(['/employees', employee.id, 'edit']);
  }

  /** La fenêtre lit d'abord ce que porte la fiche : elle refuse un historique et propose la sortie sur place (KAN-330). */
  protected onDelete(employee: Employee): void {
    this.aSortir.set(employee);
    this.suppressionOuverte.set(true);
  }

  protected fetchPage(): void {
    this.requete?.unsubscribe();
    this.loading.set(true);
    this.erreur.set(null);

    this.requete = this.employeeService
      .search(versCriteres(this.filtres), { page: Math.floor(this.first() / this.rows()), size: this.rows(), sort: this.tri() })
      .pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading.set(false)))
      .subscribe({
        next: (result) => {
          this.employees.set(result.content);
          this.totalRecords.set(result.page.totalElements);
        },
        error: () => this.erreur.set('Impossible de charger les employés. Vérifiez la connexion puis réessayez.')
      });
  }

  private tri(): string {
    const champ = this.sortField();
    return champ ? `${champ},${this.sortOrder() === -1 ? 'desc' : 'asc'}` : TRI_PAR_DEFAUT;
  }

  /** Une valeur par défaut n'encombre pas l'URL ; la navigation ne crée pas d'entrée d'historique. */
  private ecrireAffichage(): void {
    const page = Math.floor(this.first() / this.rows()) + 1;
    const voulu = {
      page: page > 1 ? String(page) : null,
      taille: this.rows() !== TAILLE_PAR_DEFAUT ? String(this.rows()) : null,
      tri: this.tri() !== TRI_PAR_DEFAUT ? this.tri() : null
    };
    const actuel = this.route.snapshot.queryParamMap;
    if (Object.entries(voulu).some(([cle, valeur]) => actuel.get(cle) !== valeur)) {
      void this.router.navigate([], { relativeTo: this.route, replaceUrl: true, queryParams: voulu, queryParamsHandling: 'merge' });
    }
  }
}
