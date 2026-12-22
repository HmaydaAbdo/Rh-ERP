import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { AuthService } from '../../core/auth/services/auth.service';
import { ColumnState } from '../../shared/table/table-columns';
import { BadgeComponent } from '../../shared/ui/badge/badge.component';
import { ColumnChooserComponent } from '../../shared/ui/column-chooser/column-chooser.component';
import { TableCellDirective, TableComponent } from '../../shared/ui/table/table.component';
import { libellePeriode } from '../paie/paie-format';
import { formaterAnciennete, libelleMotif, severiteMotif } from '../sortie/list/sortie-list.component';
import { CycleEtat } from './cycle-etat';
import { situationDe, SITUATIONS } from './cycle.model';

/** Vue Tabulaire des cycles d'emploi : une ligne par période (embauche, sortie, durée, situation). */
@Component({
  selector: 'app-cycle-list',
  imports: [DatePipe, RouterLink, BadgeComponent, ColumnChooserComponent, TableComponent, TableCellDirective],
  template: `
      <div class="app-table-bar">
        <div class="app-table-bar__summary">
          <p class="app-table-bar__total" role="status" aria-live="polite">
            @if (!etat.resultat.isLoading()) {
              {{ etat.periodes().length }} {{ etat.periodes().length > 1 ? 'périodes' : 'période' }}, {{ employes() }} {{ employes() > 1 ? 'employés' : 'employé' }}
            }
          </p>
        </div>
        <div class="app-table-bar__tools">
          <app-column-chooser class="en-ligne" [state]="colonnes" />
        </div>
      </div>
      <stp-table
        label="Périodes d’emploi"
        [value]="etat.periodes()"
        [columns]="colonnes.visible"
        [loading]="etat.resultat.isLoading()"
        [rowActionsVisible]="false"
        [rows]="20"
        [rowsPerPageOptions]="[10, 20, 50, 100]"
        emptyMessage="Aucune période ne correspond à ces critères."
      >
        <ng-template stpCell let-ligne let-col="col">
          @switch (col.field) {
            @case ('nomPrenom') {
              @if (voitFiches) {
                <a class="app-link" [routerLink]="['/employees', ligne.employeId]">{{ ligne.nomPrenom }}</a>
              } @else {
                {{ ligne.nomPrenom }}
              }
            }
            @case ('numero') {
              {{ ligne.numero }} / {{ ligne.nombrePeriodes }}
            }
            @case ('dateEmbauche') {
              {{ ligne.dateEmbauche ? (ligne.dateEmbauche | date: 'dd/MM/yyyy') : '—' }}
            }
            @case ('dateDeclarationCnss') {
              {{ ligne.dateDeclarationCnss ? (ligne.dateDeclarationCnss | date: 'dd/MM/yyyy') : '—' }}
            }
            @case ('dateFinDeclarationCnss') {
              {{ ligne.dateFinDeclarationCnss ? (ligne.dateFinDeclarationCnss | date: 'dd/MM/yyyy') : '—' }}
            }
            @case ('sortie') {
              @if (ligne.sortie) {
                <span class="app-capitalize">{{ libellePeriode(ligne.sortie) }}</span>
              } @else {
                —
              }
            }
            @case ('motif') {
              @if (ligne.motif) {
                <stp-badge [severity]="severiteMotif(ligne.motif)" [value]="libelleMotif(ligne.motif)" />
              } @else {
                —
              }
            }
            @case ('dureeMois') {
              {{ formaterDuree(ligne.dureeMois) }}
            }
            @case ('situation') {
              <stp-badge [severity]="situation(ligne).severite" [value]="situation(ligne).libelle" />
            }
            @default {
              {{ ligne[col.field] ?? '—' }}
            }
          }
        </ng-template>
      </stp-table>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class CycleListComponent {
  protected readonly etat = inject(CycleEtat);
  protected readonly voitFiches = inject(AuthService).hasPermission('EMPLOYEE_READ');
  protected readonly libellePeriode = libellePeriode;
  protected readonly libelleMotif = libelleMotif;
  protected readonly severiteMotif = severiteMotif;
  protected readonly formaterDuree = formaterAnciennete;
  protected readonly employes = computed(() => new Set(this.etat.periodes().map((ligne) => ligne.employeId)).size);

  protected readonly colonnes = new ColumnState([
    { field: 'nomPrenom', header: 'Nom et prénom', minWidth: 220, cellClass: 'font-semibold' },
    { field: 'cin', header: 'CIN', minWidth: 110 },
    { field: 'numero', header: 'Période', minWidth: 90, align: 'text-center' },
    { field: 'situation', header: 'Situation', minWidth: 120 },
    { field: 'dateEmbauche', header: 'Date d’embauche', shortHeader: 'Embauche', minWidth: 120 },
    { field: 'dateDeclarationCnss', header: 'Déclaration CNSS', shortHeader: 'CNSS', minWidth: 130 },
    { field: 'dateFinDeclarationCnss', header: 'Fin de déclaration CNSS', shortHeader: 'Fin CNSS', minWidth: 130 },
    { field: 'sortie', header: 'Mois de sortie', shortHeader: 'Sortie', minWidth: 140 },
    { field: 'motif', header: 'Motif', minWidth: 130 },
    { field: 'dureeMois', header: 'Durée', minWidth: 120 },
    { field: 'chantier', header: 'Chantier', minWidth: 120 }
  ]);

  protected situation(ligne: Parameters<typeof situationDe>[0]) {
    return SITUATIONS[situationDe(ligne)];
  }
}
