import { NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, contentChild, inject, input, model, output } from '@angular/core';

import { DensiteService } from '../../../core/densite/densite.service';
import { ColumnChooserComponent } from '../column-chooser/column-chooser.component';
import { ColumnState } from '../../table/table-columns';
import { TableCellDirective, TableCompactRowDirective, TableComponent, TableFooterDirective, TableLazyLoadEvent, TableRowActionsDirective } from '../table/table.component';
import { ButtonComponent } from '../button/button.directive';
import { MessageComponent } from '../message/message.component';

/** Configuration d'affichage du compteur et des états vides; les données et les colonnes restent fournies par le domaine. */
export interface CollectionTableConfig {
  countLabel: (total: number) => string;
  accessibleLabel: string;
  emptyMessage: string;
}

/** Barre de liste et tableau communs. Les cellules et les actions de ligne sont projetées depuis le domaine. */
@Component({
  selector: 'app-collection-table',
  imports: [ColumnChooserComponent, TableComponent, NgTemplateOutlet, TableCellDirective, TableRowActionsDirective, TableCompactRowDirective, TableFooterDirective, ButtonComponent, MessageComponent],
  template: `
      <div class="app-page app-collection-table__surface" [attr.aria-busy]="loading()">
      @if (erreur(); as message) {
        <stp-message severity="error" [text]="message" />
        <div class="app-page__actions">
          <button stp-button variant="secondary" icon="refresh-cw" type="button" [loading]="loading()" (click)="reessayer.emit()">Réessayer</button>
        </div>
      }
      <div [hidden]="!!erreur()">
      <div class="app-table-bar">
        <div class="app-table-bar__summary">
        <p class="app-table-bar__total" role="status">
          @if (!loading()) { {{ configuration().countLabel(totalRecords()) }} }
        </p>
        <ng-content select="[table-summary]"></ng-content>
        </div>
        <div class="app-table-bar__tools">
          <button
            stp-button
            class="app-table-bar__densite"
            variant="text"
            iconOnly
            type="button"
            [icon]="densite.densite() === 'compacte' ? 'rows-3' : 'rows-4'"
            [attr.aria-label]="densite.densite() === 'compacte' ? 'Aérer les lignes' : 'Resserrer les lignes'"
            [attr.title]="densite.densite() === 'compacte' ? 'Aérer les lignes' : 'Resserrer les lignes'"
            (click)="densite.basculer()"
          ></button>
          <app-column-chooser class="en-ligne" [state]="columnState()"></app-column-chooser>
        </div>
      </div>
      <stp-table
        [label]="configuration().accessibleLabel"
        [emptyMessage]="configuration().emptyMessage"
        [lazy]="true"
        [value]="value()"
        [totalRecords]="totalRecords()"
        [loading]="loading()"
        [columns]="columnState().visible"
        [rowActionsVisible]="rowActionsVisible()"
        [rowActionsWidth]="rowActionsWidth()"
        [(first)]="first"
        [(rows)]="rows"
        [(sortField)]="sortField"
        [(sortOrder)]="sortOrder"
        (lazyLoad)="lazyLoad.emit($event)"
        (columnsReorder)="columnState().onReorder($event)"
      >
        @if (cell(); as cellule) {
          <ng-template stpCell let-row let-col="col">
            <ng-container [ngTemplateOutlet]="cellule.template" [ngTemplateOutletContext]="{ $implicit: row, col: col }"></ng-container>
          </ng-template>
        }
        @if (rowActions(); as actions) {
          <ng-template stpRowActions let-row>
            <ng-container [ngTemplateOutlet]="actions.template" [ngTemplateOutletContext]="{ $implicit: row }"></ng-container>
          </ng-template>
        }
        @if (compactRow(); as ligne) {
          <ng-template stpCompactRow let-row>
            <ng-container [ngTemplateOutlet]="ligne.template" [ngTemplateOutletContext]="{ $implicit: row }"></ng-container>
          </ng-template>
        }
        @if (footer(); as pied) {
          <ng-template stpFooter let-col="col">
            <ng-container [ngTemplateOutlet]="pied.template" [ngTemplateOutletContext]="{ col: col }"></ng-container>
          </ng-template>
        }
      </stp-table>
      </div>
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class CollectionTableComponent<T extends object> {
  readonly configuration = input.required<CollectionTableConfig>();
  readonly columnState = input.required<ColumnState>();
  readonly value = input<T[]>([]);
  readonly totalRecords = input(0);
  readonly loading = input(false);
  readonly erreur = input<string | null>(null);
  /** Faux : la colonne des actions de ligne n'est pas affichée (vue intégrée dans la conversation, en lecture). */
  readonly rowActionsVisible = input(true);
  readonly reessayer = output<void>();
  readonly rowActionsWidth = input(140);
  /** Page, taille et tri : liables en double sens pour garder l'état de la liste dans l'URL. */
  readonly first = model(0);
  readonly rows = model(10);
  readonly sortField = model<string | null>(null);
  readonly sortOrder = model<1 | -1>(1);
  readonly lazyLoad = output<TableLazyLoadEvent>();

  protected readonly densite = inject(DensiteService);
  private readonly cell = contentChild(TableCellDirective);
  private readonly rowActions = contentChild(TableRowActionsDirective);
  private readonly compactRow = contentChild(TableCompactRowDirective);
  private readonly footer = contentChild(TableFooterDirective);
}
