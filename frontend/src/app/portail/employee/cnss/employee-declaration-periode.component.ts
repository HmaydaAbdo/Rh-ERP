import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, input, output, signal } from '@angular/core';
import { finalize } from 'rxjs';

import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DateInputComponent } from '../../../shared/ui/date-input/date-input.component';
import { DialogComponent } from '../../../shared/ui/dialog/dialog.component';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { PeriodeEmploi } from '../../cycle/cycle.model';
import { libellePeriode } from '../../paie/paie-format';
import { EmployeeDroits } from '../models/employee-droits';
import { EmployeeService } from '../services/employee.service';
import { depuisIso, toIsoDate } from './dates-cnss';

/**
 * Début et fin de déclaration CNSS d'une période d'emploi terminée (KAN-366), saisis là où ils manquent : la fiche et la
 * page du certificat de travail. Les deux sont facultatifs ; un champ vidé efface la date. N'affiche rien pour une période en
 * cours, sans mois de sortie, ou sans le droit de modifier la CNSS. Le serveur contrôle les dates et dit pourquoi il refuse.
 */
@Component({
  selector: 'app-employee-declaration-periode',
  imports: [ButtonComponent, DateInputComponent, DatePipe, DialogComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (modifiable()) {
      <button stp-button type="button" variant="secondary" (click)="ouvrir()">{{ complete() ? 'Modifier les dates CNSS' : 'Compléter les dates CNSS' }}</button>
      <stp-dialog header="Déclaration CNSS de la période" width="440px" [(open)]="ouvert">
        <p>
          Période
          @if (periode().dateEmbauche) {
            du {{ periode().dateEmbauche | date: 'dd/MM/yyyy' }}{{ periode().sortie ? ' à ' + mois() : ', terminée' }}.
          } @else {
            terminée{{ periode().sortie ? ' en ' + mois() : '' }}.
          }
          Vous pouvez remplir une seule date et revenir plus tard pour l’autre.
        </p>
        <div class="field">
          <label for="declarationDebut">Début de déclaration</label>
          <stp-date-input inputId="declarationDebut" [(value)]="debut" />
        </div>
        <div class="field">
          <label for="declarationFin">Fin de déclaration</label>
          <stp-date-input inputId="declarationFin" [(value)]="fin" />
          @if (erreur(); as message) {
            <small role="alert" class="field__error">{{ message }}</small>
          } @else if (autreMois()) {
            <small role="status">Cette date n’est pas dans le mois de sortie ({{ mois() }}) : vérifiez-la.</small>
          }
        </div>
        <div class="app-form__actions">
          <button stp-button type="button" variant="secondary" (click)="ouvert.set(false)">Annuler</button>
          <button stp-button type="button" [disabled]="erreur() !== null" [loading]="enCours()" (click)="enregistrer()">Enregistrer</button>
        </div>
      </stp-dialog>
    }
  `
})
export class EmployeeDeclarationPeriodeComponent {
  readonly employeId = input.required<number>();
  readonly periode = input.required<PeriodeEmploi>();
  /** Toutes les périodes de l'employé après l'enregistrement. */
  readonly modifiee = output<PeriodeEmploi[]>();

  private readonly droits = inject(EmployeeDroits);
  private readonly service = inject(EmployeeService);
  private readonly notifications = inject(NotificationService);

  protected readonly ouvert = signal(false);
  protected readonly enCours = signal(false);
  protected readonly debut = signal<Date | null>(null);
  protected readonly fin = signal<Date | null>(null);

  protected readonly modifiable = computed(
    () => !this.periode().enCours && (this.periode().sortie !== null || !this.droits.voitSortie()) && this.droits.peutModifier() && this.droits.ecrit('CNSS')
  );
  protected readonly complete = computed(() => !!this.periode().dateDeclarationCnss && !!this.periode().dateFinDeclarationCnss);
  protected readonly mois = computed(() => libellePeriode(this.periode().sortie));
  protected readonly autreMois = computed(() => {
    const fin = this.fin();
    return fin !== null && !toIsoDate(fin).startsWith(this.periode().sortie ?? '');
  });
  protected readonly erreur = computed(() => {
    const [debut, fin] = [this.debut(), this.fin()];
    const aujourdHui = new Date();
    if ((debut !== null && debut > aujourdHui) || (fin !== null && fin > aujourdHui)) {
      return 'Une date de déclaration CNSS ne peut pas être future.';
    }
    return debut !== null && fin !== null && fin < debut ? 'La fin de déclaration ne peut pas précéder son début.' : null;
  });

  protected ouvrir(): void {
    this.debut.set(depuisIso(this.periode().dateDeclarationCnss));
    this.fin.set(depuisIso(this.periode().dateFinDeclarationCnss));
    this.ouvert.set(true);
  }

  protected enregistrer(): void {
    if (this.erreur() !== null) {
      return;
    }
    const [debut, fin] = [this.debut(), this.fin()];
    this.enCours.set(true);
    this.service
      .declarerPeriode(this.employeId(), {
        numero: this.periode().numero,
        dateDeclarationCnss: debut && toIsoDate(debut),
        dateFinDeclarationCnss: fin && toIsoDate(fin)
      })
      .pipe(finalize(() => this.enCours.set(false)))
      .subscribe((periodes) => {
        this.notifications.add({ severity: 'success', summary: 'Dates CNSS enregistrées', life: 4000 });
        this.ouvert.set(false);
        this.modifiee.emit(periodes);
      });
  }
}
