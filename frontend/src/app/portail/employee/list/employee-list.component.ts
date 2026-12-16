import { DatePipe, DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { distinctUntilChanged, finalize, map, skip, Subscription } from 'rxjs';

import { CollectionTableComponent, CollectionTableConfig } from '../../../shared/ui/collection-table/collection-table.component';
import { ColumnState } from '../../../shared/table/table-columns';
import { BadgeComponent } from '../../../shared/ui/badge/badge.component';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { TableCellDirective, TableLazyLoadEvent, TableRowActionsDirective } from '../../../shared/ui/table/table.component';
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

/** Vue Tabulaire des employés : le tableau standard, filtré par la barre commune de la coque (voir `EmployeeVuesComponent`). */
@Component({
  selector: 'app-employee-list',
  imports: [CollectionTableComponent, ButtonComponent, BadgeComponent, TableCellDirective, TableRowActionsDirective, DatePipe, DecimalPipe, EmployeeSortieComponent, EmployeeReembaucheComponent, EmployeeSuppressionComponent],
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
    { field: 'cin', header: 'CIN' },
    { field: 'fonction', header: 'Fonction', sortField: 'fonction.abreviation' },
    { field: 'chantier', header: 'Chantier', sortField: 'chantier.code' },
    { field: 'equipe', header: 'Équipe', sortField: 'equipe.libelle' },
    ...(this.droits.voitBanque() ? [{ field: 'banque', header: 'Banque', sortField: 'banque.sigle' }] : []),
    ...(this.droits.voitRemuneration() ? [{ field: 'salaire', header: 'Salaire', align: 'text-end' }] : []),
    { field: 'dateEmbauche', header: "Date d'embauche" },
    { field: 'statut', header: 'Statut' }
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

  /** Première ligne de la page affichée, liée au tableau pour qu'un changement de filtres le ramène à la première page. */
  protected readonly first = signal(0);

  private lastPage = 0;
  private lastSize = 10;
  private lastSort = 'nomPrenom,asc';
  private requete?: Subscription;

  constructor() {
    // La première émission est celle de l'URL déjà lue ci-dessus : le premier chargement vient du tableau (`onLazyLoad`).
    this.route.queryParamMap
      .pipe(map(lireFiltres), skip(1), distinctUntilChanged(memesFiltres), takeUntilDestroyed(this.destroyRef))
      .subscribe((filtres) => {
        this.filtres = filtres;
        this.onSearch();
      });
  }

  protected onLazyLoad(event: TableLazyLoadEvent): void {
    const size = event.rows;
    this.lastPage = size > 0 ? Math.floor(event.first / size) : 0;
    this.lastSize = size;
    this.lastSort = event.sortField ? `${event.sortField},${event.sortOrder === -1 ? 'desc' : 'asc'}` : this.lastSort;

    this.fetchPage();
  }

  protected onSearch(): void {
    this.lastPage = 0;
    this.first.set(0);
    this.fetchPage();
  }

  protected onView(employee: Employee): void {
    this.router.navigate(['/employees', employee.id]);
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
      .search(versCriteres(this.filtres), { page: this.lastPage, size: this.lastSize, sort: this.lastSort })
      .pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading.set(false)))
      .subscribe({
        next: (result) => {
          this.employees.set(result.content);
          this.totalRecords.set(result.page.totalElements);
        },
        error: () => this.erreur.set('Impossible de charger les employés. Vérifiez la connexion puis réessayez.')
      });
  }
}
