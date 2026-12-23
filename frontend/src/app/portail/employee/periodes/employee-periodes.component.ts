import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';

import { BadgeComponent } from '../../../shared/ui/badge/badge.component';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { PeriodeEmploi, situationDe, SITUATIONS } from '../../cycle/cycle.model';
import { libellePeriode } from '../../paie/paie-format';
import { formaterAnciennete, libelleMotif } from '../../sortie/list/sortie-list.component';
import { EmployeeDeclarationPeriodeComponent } from '../cnss/employee-declaration-periode.component';
import { EmployeeDroits } from '../models/employee-droits';
import { EmployeeService } from '../services/employee.service';

/** Section « Périodes d'emploi » de la fiche : de la plus récente à la plus ancienne (cycles calculés, KAN-339). */
@Component({
  selector: 'app-employee-periodes',
  imports: [DatePipe, BadgeComponent, ButtonComponent, EmployeeDeclarationPeriodeComponent, MessageComponent],
  template: `
    <section aria-labelledby="fiche-periodes">
      <h2 id="fiche-periodes" class="app-lecteur">Périodes d’emploi</h2>
      @if (periodes.error()) {
        <stp-message severity="error" text="Impossible de charger les périodes d’emploi.">
          <button stp-button variant="text" type="button" (click)="periodes.reload()">Réessayer</button>
        </stp-message>
      } @else if (periodes.hasValue()) {
        <dl class="app-facts app-facts--grille">
          @for (periode of recentes(); track periode.numero) {
            <div>
              <dt>Période {{ periode.numero }} <stp-badge [severity]="situation(periode).severite" [value]="situation(periode).libelle" /></dt>
              <dd>
                @if (periode.dateEmbauche) {
                  Depuis le {{ periode.dateEmbauche | date: 'dd/MM/yyyy' }}
                } @else {
                  Date d’embauche à vérifier
                }
                @if (periode.dateDeclarationCnss) {
                  <small>Déclaré à la CNSS le {{ periode.dateDeclarationCnss | date: 'dd/MM/yyyy' }}</small>
                }
                @if (periode.dateFinDeclarationCnss) {
                  <small>Fin de déclaration le {{ periode.dateFinDeclarationCnss | date: 'dd/MM/yyyy' }}</small>
                }
                @if (periode.sortie) {
                  <small>Sortie en {{ libellePeriode(periode.sortie) }} : {{ libelleMotif(periode.motif ?? '') }}</small>
                }
                @if (periode.dureeMois !== null) {
                  <small>{{ formaterDuree(periode.dureeMois) }}{{ periode.chantier ? ' · ' + periode.chantier : '' }}</small>
                }
                <app-employee-declaration-periode [employeId]="employeId()" [periode]="periode" (modifiee)="enregistrees($event)" />
              </dd>
            </div>
          }
        </dl>
      } @else {
        <stp-message text="Chargement des périodes d’emploi…" />
      }
    </section>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class EmployeePeriodesComponent {
  private readonly service = inject(EmployeeService);
  private readonly droits = inject(EmployeeDroits);

  readonly employeId = input.required<number>();
  /** Version de la fiche : une sortie ou une réembauche la change, les périodes sont alors relues. */
  readonly version = input.required<number>();
  /** Une date CNSS a changé : la fiche, qui porte celle de la dernière période, est à relire. */
  readonly modifiee = output<void>();

  protected readonly periodes = rxResource({
    params: () => ({ id: this.employeId(), version: this.version() }),
    stream: ({ params }) => this.service.periodes(params.id)
  });
  protected readonly recentes = computed(() => (this.periodes.hasValue() ? [...this.periodes.value()].reverse() : []));

  protected readonly libellePeriode = libellePeriode;
  protected readonly libelleMotif = libelleMotif;
  protected readonly formaterDuree = formaterAnciennete;

  protected enregistrees(periodes: PeriodeEmploi[]): void {
    this.periodes.set(periodes);
    this.modifiee.emit();
  }

  protected situation(periode: PeriodeEmploi) {
    // Sans la lecture de la sortie, le mois est masqué, pas manquant : la période est simplement terminée.
    const masquee = !this.droits.voitSortie() && !periode.enCours && periode.dateEmbauche !== null;
    return SITUATIONS[masquee ? 'TERMINEE' : situationDe(periode)];
  }
}
