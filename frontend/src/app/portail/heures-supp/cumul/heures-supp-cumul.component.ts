import { DecimalPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { TableColumn } from '../../../shared/table/table-columns';
import { TableCellDirective, TableComponent } from '../../../shared/ui/table/table.component';
import { HeuresSuppCumulMois } from '../models/heures-supp.model';

/** Heures sup. d'un employé sur plusieurs chantiers le même mois : chaque chantier, la ligne à ajouter, puis le total (KAN-364). */
@Component({
  selector: 'app-heures-supp-cumul',
  imports: [DecimalPipe, TableComponent, TableCellDirective],
  template: `
    <stp-table [label]="label()" [value]="lignes()" [columns]="colonnes" [paginated]="false" [reorderable]="false" [rowActionsVisible]="false">
      <ng-template stpCell let-ligne let-col="col">
        @switch (col.field) {
          @case ('heures') { {{ ligne.heures | number:'1.0-0' }} h }
          @case ('netAPayerDh') { {{ ligne.netAPayerDh | number:'1.0-0' }} DH }
          @default { @if (ligne.total) { <strong>{{ ligne.chantier }}</strong> } @else { {{ ligne.chantier }} } }
        }
      </ng-template>
    </stp-table>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class HeuresSuppCumulComponent {
  readonly cumul = input.required<HeuresSuppCumulMois>();
  readonly label = input('Heures supplémentaires du mois par chantier');
  protected readonly colonnes: TableColumn[] = [
    { field: 'chantier', header: 'Chantier' },
    { field: 'heures', header: 'Heures', align: 'text-end' },
    { field: 'netAPayerDh', header: 'Net à payer', align: 'text-end' }
  ];
  protected readonly lignes = computed(() => {
    const { deja, aAjouter, heures, netAPayerDh } = this.cumul();
    return [
      ...deja.map((x) => ({ id: x.chantierId, chantier: `${x.codeChantier} (déjà enregistré)`, heures: x.heures, netAPayerDh: x.netAPayerDh, total: false })),
      { id: aAjouter.chantierId, chantier: `${aAjouter.codeChantier} (à ajouter)`, heures: aAjouter.heures, netAPayerDh: aAjouter.netAPayerDh, total: false },
      { id: 0, chantier: 'Total du mois', heures, netAPayerDh, total: true }
    ];
  });
}
