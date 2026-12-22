import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, DestroyRef, effect, inject, input, output, signal, untracked } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { finalize, Subscription } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { EtatVue } from '../../../shared/etat-vue/etat-vue';
import { CollectionTableComponent, CollectionTableConfig } from '../../../shared/ui/collection-table/collection-table.component';
import { ConfirmDialogService, NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { lireAffichage, parametresAffichage } from '../../../shared/table/affichage-liste';
import { ColumnState } from '../../../shared/table/table-columns';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { MenuAction, MenuButtonComponent } from '../../../shared/ui/menu/menu-button.component';
import { TableCellDirective, TableCompactRowDirective, TableLazyLoadEvent, TableRowActionsDirective } from '../../../shared/ui/table/table.component';
import { lireFiltres, memesFiltres, PaieFiltres, versCriteres } from '../filtres/paie-filtres';
import { Paie } from '../models/paie.model';
import { estPayeHorsPaie, LIBELLE_HORS_PAIE, libellePeriode } from '../paie-format';
import { PaieService } from '../services/paie.service';

const CONFIGURATION_TABLE_PAIE: CollectionTableConfig = {
  countLabel: (total) => `${total} bulletin${total > 1 ? 's' : ''}`,
  accessibleLabel: 'Liste des bulletins de paie',
  emptyMessage: 'Aucun bulletin ne correspond à ces critères.'
};

const TRI_PAR_DEFAUT = 'periode,desc';

/** Vue Tabulaire de la paie : le tableau standard, filtré par la barre commune de la coque (voir `PaieVuesComponent`). */
@Component({
  selector: 'app-paie-list',
  imports: [
    CollectionTableComponent,
    DecimalPipe,
    ButtonComponent,
    MenuButtonComponent,
    RouterLink,
    TableCellDirective,
    TableCompactRowDirective,
    TableRowActionsDirective
  ],
  templateUrl: './paie-list.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class PaieListComponent {
  protected readonly tableConfiguration = CONFIGURATION_TABLE_PAIE;
  protected readonly libellePeriode = libellePeriode;
  protected readonly estPayeHorsPaie = estPayeHorsPaie;
  protected readonly libelleHorsPaie = LIBELLE_HORS_PAIE;
  /** Vrai dans la conversation de l'assistant : seul « Modifier » reste (en fenêtre de dialogue) ; voir et supprimer quittent la conversation. */
  readonly lectureSeule = input(false);
  /** Dans la conversation, « Modifier » ne navigue pas : il demande l'ouverture du formulaire en fenêtre de dialogue (KAN-310). */
  readonly modifier = output<number>();
  /** Qui, quand, combien, puis ce qui compose le montant, puis l'affectation : l'essentiel se lit sans défiler. */
  protected readonly columns = new ColumnState([
    { field: 'nomPrenom', header: 'Nom & prénom', sortField: 'employee.nomPrenom', minWidth: 200 },
    { field: 'periode', header: 'Période', minWidth: 120 },
    { field: 'salaireTotal', header: 'Salaire total', shortHeader: 'Total', align: 'text-end', cellClass: 'font-bold' },
    { field: 'nombreJoursTravailles', header: 'Nombre de jours travaillés', shortHeader: 'Jours trav.', align: 'text-end', minWidth: 112 },
    { field: 'salaireMensuel', header: 'Salaire mensuel', shortHeader: 'Salaire', align: 'text-end', minWidth: 124 },
    { field: 'chantier', header: 'Chantier', sortField: 'chantier.code' },
    { field: 'equipe', header: 'Équipe', sortField: 'equipe.libelle' },
    { field: 'fonction', header: 'Fonction', sortField: 'fonction.abreviation', minWidth: 170 },
    { field: 'primeRoulageOrdinaire', header: 'Prime de roulage ordinaire', shortHeader: 'Prime RO', align: 'text-end', minWidth: 110 },
    { field: 'primeRoulageDimanche', header: 'Prime de roulage du dimanche', shortHeader: 'Prime RD', align: 'text-end', minWidth: 110 },
    { field: 'joursRecuperationOuvrable', header: 'Jours de récupération ouvrables', shortHeader: 'J.R.O', align: 'text-end' },
    { field: 'joursRecuperationDimanche', header: 'Jours de récupération du dimanche', shortHeader: 'J.R.D', align: 'text-end' },
    { field: 'observation', header: 'Observation', shortHeader: 'Obs', minWidth: 160 },
    { field: 'cin', header: 'CIN', sortField: 'employee.cin' },
    { field: 'chantierDesignation', header: 'Désignation du chantier', shortHeader: 'Désign. chantier', sortField: 'chantier.designation', minWidth: 170 },
    { field: 'equipeLibelle', header: 'Libellé de l’équipe', shortHeader: 'Libellé équipe', sortField: 'equipe.libelle', minWidth: 150 }
  ]);

  private readonly paieService = inject(PaieService);
  private readonly confirmationService = inject(ConfirmDialogService);
  private readonly messageService = inject(NotificationService);
  private readonly router = inject(Router);
  private readonly etat = inject(EtatVue);
  private readonly authService = inject(AuthService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly canWrite = computed(() => this.authService.hasPermission('PAIE_WRITE') && this.authService.hasPermission('EMPLOYEE_UPDATE'));

  protected readonly canDelete = computed(() => this.authService.hasPermission('PAIE_DELETE'));

  protected readonly paies = signal<Paie[]>([]);
  protected readonly totalRecords = signal(0);
  protected readonly loading = signal(false);
  protected readonly erreur = signal<string | null>(null);

  /** Filtres de la barre commune, lus dans l'URL (voir `filtres/paie-filtres.ts`). */
  private filtres: PaieFiltres = lireFiltres(this.etat.params());

  private readonly affichage = lireAffichage(this.etat.params(), TRI_PAR_DEFAUT);

  /** Page, taille et tri, liés au tableau et tenus dans l'état de la vue (l'URL) : revenir d'un bulletin rouvre la même page. */
  protected readonly rows = signal(this.affichage.taille);
  protected readonly first = signal(this.affichage.page * this.affichage.taille);
  protected readonly sortField = signal<string | null>(this.affichage.tri.split(',')[0]);
  protected readonly sortOrder = signal<1 | -1>(this.affichage.tri.endsWith('desc') ? -1 : 1);

  private rechercheEnCours?: Subscription;

  constructor() {
    // Le premier chargement vient du tableau (`onLazyLoad`) : les filtres déjà lus ci-dessus ne relancent pas la recherche.
    effect(() => {
      const filtres = lireFiltres(this.etat.params());
      untracked(() => {
        if (memesFiltres(filtres, this.filtres)) {
          return;
        }
        this.filtres = filtres;
        this.onSearch();
      });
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

  /** Les actions d'une ligne, selon les droits ; la suppression, destructrice, est la dernière. */
  protected actions(paie: Paie): MenuAction[] {
    return [
      { label: 'Voir le bulletin', icon: 'eye', command: () => this.onView(paie) },
      ...(this.canWrite() ? [{ label: 'Modifier', icon: 'pencil', command: () => this.onEdit(paie) }] : []),
      ...(this.canDelete() ? [{ label: 'Supprimer', icon: 'trash-2', danger: true, command: () => this.onDelete(paie) }] : [])
    ];
  }

  protected onView(paie: Paie): void {
    this.router.navigate(['/paie', paie.id]);
  }

  protected onEdit(paie: Paie): void {
    if (this.lectureSeule()) {
      this.modifier.emit(paie.id);
      return;
    }
    this.router.navigate(['/paie', paie.id, 'edit']);
  }

  protected onDelete(paie: Paie): void {
    this.confirmationService.confirm({
      header: 'Supprimer ce bulletin',
      message: `Confirmez-vous la suppression du bulletin de ${paie.employee.nomPrenom} (${libellePeriode(paie.periode)}) ?`,
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      accept: () => this.deletePaie(paie)
    });
  }

  private deletePaie(paie: Paie): void {
    this.paieService.delete(paie.id).subscribe(() => {
      this.messageService.add({ severity: 'success', summary: 'Bulletin supprimé', life: 4000 });
      this.fetchPage();
    });
  }

  protected fetchPage(): void {
    this.rechercheEnCours?.unsubscribe();
    this.loading.set(true);
    this.erreur.set(null);

    this.rechercheEnCours = this.paieService
      .search(versCriteres(this.filtres), { page: Math.floor(this.first() / this.rows()), size: this.rows(), sort: this.tri() })
      .pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading.set(false)))
      .subscribe({
        next: (result) => {
          this.paies.set(result.content);
          this.totalRecords.set(result.page.totalElements);
        },
        error: () => this.erreur.set('Impossible de charger les bulletins. Vérifiez la connexion puis réessayez.')
      });
  }

  private tri(): string {
    const champ = this.sortField();
    return champ ? `${champ},${this.sortOrder() === -1 ? 'desc' : 'asc'}` : TRI_PAR_DEFAUT;
  }

  private ecrireAffichage(): void {
    const affichage = { page: Math.floor(this.first() / this.rows()), taille: this.rows(), tri: this.tri() };
    const parametres = parametresAffichage(affichage, TRI_PAR_DEFAUT, this.etat.params());
    if (parametres) {
      this.etat.modifier(parametres, { remplacer: true });
    }
  }
}
