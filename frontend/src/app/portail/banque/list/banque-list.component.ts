import { ChangeDetectionStrategy, Component, computed, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { distinctUntilChanged, finalize, map, skip } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { ColumnState } from '../../../shared/table/table-columns';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { CollectionTableComponent, CollectionTableConfig } from '../../../shared/ui/collection-table/collection-table.component';
import { ConfirmDialogService, NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { TableCellDirective, TableLazyLoadEvent, TableRowActionsDirective } from '../../../shared/ui/table/table.component';
import { BanqueFiltres, lireFiltresBanque, memesFiltresBanque, versCriteresBanque } from '../filtres/banque-filtres';
import { Banque } from '../models/banque.model';
import { BanqueService } from '../services/banque.service';

const CONFIGURATION_TABLE_BANQUE: CollectionTableConfig = {
  countLabel: (total) => `${total} banque${total > 1 ? 's' : ''}`,
  accessibleLabel: 'Liste des banques',
  emptyMessage: 'Aucune banque ne correspond à ces critères.'
};

/** Vue tabulaire des banques. Le filtre vient de l'URL (voir `BanqueVuesComponent`). */
@Component({
  selector: 'app-banque-list',
  imports: [ButtonComponent, CollectionTableComponent, TableCellDirective, TableRowActionsDirective],
  templateUrl: './banque-list.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class BanqueListComponent {
  protected readonly tableConfiguration = CONFIGURATION_TABLE_BANQUE;
  readonly columns = new ColumnState([
    { field: 'sigle', header: 'Sigle' },
    { field: 'nom', header: 'Nom' },
    { field: 'genreDirecteur', header: 'Directeur', sortable: false },
    { field: 'effectif', header: 'Employés domiciliés', align: 'text-end', sortable: false }
  ]);

  private readonly banqueService = inject(BanqueService);
  private readonly confirmationService = inject(ConfirmDialogService);
  private readonly messageService = inject(NotificationService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  private readonly authService = inject(AuthService);

  protected readonly canWrite = computed(() => this.authService.hasPermission('BANQUE_WRITE'));
  protected readonly canDelete = computed(() => this.authService.hasPermission('BANQUE_DELETE'));

  protected readonly banques = signal<Banque[]>([]);
  protected readonly totalRecords = signal(0);
  protected readonly loading = signal(false);
  protected readonly deletingId = signal<number | null>(null);
  protected readonly first = signal(0);

  private filtres: BanqueFiltres = lireFiltresBanque(this.route.snapshot.queryParamMap);
  private lastPage = 0;
  private lastSize = 10;
  private lastSort = 'sigle,asc';

  constructor() {
    this.route.queryParamMap
      .pipe(map(lireFiltresBanque), skip(1), distinctUntilChanged(memesFiltresBanque), takeUntilDestroyed(this.destroyRef))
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

  protected libelleGenre(banque: Banque): string {
    return banque.genreDirecteur === 'MONSIEUR' ? 'Monsieur' : banque.genreDirecteur === 'MADAME' ? 'Madame' : 'Non précisé';
  }

  protected onView(banque: Banque): void {
    this.router.navigate(['/banks', banque.id]);
  }

  protected onEdit(banque: Banque): void {
    this.router.navigate(['/banks', banque.id, 'edit']);
  }

  protected onDelete(banque: Banque): void {
    this.confirmationService.confirm({
      header: 'Supprimer cette banque',
      message: `Confirmez-vous la suppression de ${banque.sigle} ?`,
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      accept: () => this.deleteBanque(banque)
    });
  }

  private deleteBanque(banque: Banque): void {
    this.deletingId.set(banque.id);
    this.banqueService
      .delete(banque.id)
      .pipe(finalize(() => this.deletingId.set(null)))
      .subscribe(() => {
        this.messageService.add({ severity: 'success', summary: 'Banque supprimée', life: 4000 });
        this.fetchPage();
      });
  }

  private fetchPage(): void {
    this.loading.set(true);
    this.banqueService
      .search(versCriteresBanque(this.filtres), { page: this.lastPage, size: this.lastSize, sort: this.lastSort })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe((result) => {
        this.banques.set(result.content);
        this.totalRecords.set(result.page.totalElements);
      });
  }
}
