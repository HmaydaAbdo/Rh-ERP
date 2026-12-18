import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, input, output, signal } from '@angular/core';
import { finalize } from 'rxjs';

import { BadgeComponent } from '../../../shared/ui/badge/badge.component';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DateInputComponent } from '../../../shared/ui/date-input/date-input.component';
import { DialogComponent } from '../../../shared/ui/dialog/dialog.component';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { EmployeeDroits } from '../models/employee-droits';
import { Employee } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';

function toIsoDate(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

/**
 * « CNSS à déclarer » : le rappel d'un employé jamais déclaré ou revenu après une sortie (KAN-343), et, pour le revenu dont
 * le numéro est gardé, la saisie de la nouvelle date là où le manque se voit (fiche, écran Documents). N'affiche rien
 * quand il n'y a rien à déclarer.
 */
@Component({
  selector: 'app-employee-cnss-redeclaration',
  imports: [BadgeComponent, ButtonComponent, DateInputComponent, DatePipe, DialogComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (employee().cnssADeclarer) {
      <div class="flex flex-wrap items-center gap-2">
        <stp-badge severity="warning" [value]="employee().cnssARedeclarer ? 'CNSS à redéclarer' : 'CNSS à déclarer'" />
        @if (employee().cnssARedeclarer && droits.ecrit('CNSS')) {
          <button stp-button type="button" variant="secondary" (click)="ouvrir()">Saisir la nouvelle date</button>
        }
      </div>
      <stp-dialog header="Nouvelle déclaration CNSS" width="420px" [(open)]="ouvert">
        <p>La déclaration enregistrée date d’avant l’embauche en cours de {{ employee().nomPrenom }}. Le numéro CNSS est gardé.</p>
        <div class="field">
          <label for="redeclarationDate">Date de la nouvelle déclaration</label>
          <stp-date-input inputId="redeclarationDate" [(value)]="date" />
          @if (future()) {
            <small role="alert" class="field__error">La date de déclaration CNSS ne peut pas être future.</small>
          } @else if (avantEmbauche()) {
            <small role="alert" class="field__error">
              La déclaration ne peut pas précéder la date d’embauche ({{ employee().dateEmbauche | date: 'dd/MM/yyyy' }}).
            </small>
          }
        </div>
        <div class="flex justify-end gap-2 mt-4">
          <button stp-button type="button" variant="secondary" (click)="ouvert.set(false)">Annuler</button>
          <button stp-button type="button" [disabled]="date() === null || future() || avantEmbauche()" [loading]="enCours()" (click)="enregistrer()">Enregistrer</button>
        </div>
      </stp-dialog>
    }
  `
})
export class EmployeeCnssRedeclarationComponent {
  readonly employee = input.required<Employee>();
  /** La fiche après l'enregistrement. */
  readonly declaree = output<Employee>();

  protected readonly droits = inject(EmployeeDroits);
  private readonly service = inject(EmployeeService);
  private readonly notifications = inject(NotificationService);

  protected readonly ouvert = signal(false);
  protected readonly date = signal<Date | null>(null);
  protected readonly enCours = signal(false);
  protected readonly future = computed(() => {
    const date = this.date();
    return date !== null && toIsoDate(date) > toIsoDate(new Date());
  });

  protected readonly avantEmbauche = computed(() => {
    const date = this.date();
    return date !== null && toIsoDate(date) < this.employee().dateEmbauche;
  });

  protected ouvrir(): void {
    this.date.set(null);
    this.ouvert.set(true);
  }

  protected enregistrer(): void {
    const date = this.date();
    if (date === null || this.future() || this.avantEmbauche()) {
      return;
    }
    const employe = this.employee();
    this.enCours.set(true);
    this.service
      .update(employe.id, { version: employe.version, dateDeclarationCnss: toIsoDate(date) })
      .pipe(finalize(() => this.enCours.set(false)))
      .subscribe((fiche) => {
        this.notifications.add(
          fiche.cnssARedeclarer
            ? { severity: 'warn', summary: 'Date enregistrée, mais d’avant le départ', detail: 'La déclaration reste à refaire.', life: 8000 }
            : { severity: 'success', summary: 'Déclaration CNSS enregistrée', life: 4000 }
        );
        this.ouvert.set(false);
        this.declaree.emit(fiche);
      });
  }
}
