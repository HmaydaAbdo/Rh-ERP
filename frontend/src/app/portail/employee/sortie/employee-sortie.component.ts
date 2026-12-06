import { ChangeDetectionStrategy, Component, computed, inject, input, model, output, signal } from '@angular/core';
import { finalize } from 'rxjs';

import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DialogComponent } from '../../../shared/ui/dialog/dialog.component';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { MonthPickerComponent } from '../../../shared/ui/month-picker/month-picker.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { moisCourant } from '../../mouvement/mouvement-filtres';
import { Employee, MOTIFS_SORTIE, MotifSortie } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';

/**
 * Sortie d'un employé en poste (KAN-328) : le mois (jamais futur, le serveur refuse aussi un mois avant l'embauche ou avant
 * la dernière paie) et le motif ; « Autre » demande une précision. La fiche passe « Sorti » et ses comptes de connexion sont
 * désactivés : la fenêtre l'annonce avant la confirmation.
 */
@Component({
  selector: 'app-employee-sortie',
  imports: [DialogComponent, ButtonComponent, MonthPickerComponent, SelectComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <stp-dialog header="Sortie de l’employé" width="460px" [(open)]="open">
      @if (employee(); as employe) {
        <p>Sortie de <strong>{{ employe.nomPrenom }}</strong> : sa fiche passera « Sorti », sans chantier ni équipe, et son compte de connexion, s’il en a un, sera désactivé.</p>
        <div class="field">
          <span class="field__label">Mois de sortie</span>
          <app-month-picker [value]="periode()" (valueChange)="periode.set($event)"></app-month-picker>
          @if (periodeFuture()) {
            <small role="alert" class="field__error">Le mois de sortie ne peut pas être futur.</small>
          }
        </div>
        <div class="field">
          <label for="motifSortie">Motif</label>
          <stp-select ariaLabel="Motif de la sortie" inputId="motifSortie" placeholder="Choisir un motif" [options]="motifs" [value]="motif()" (valueChange)="choisirMotif($event)" />
        </div>
        @if (motif() === 'Autre') {
          <div class="field">
            <label for="precisionSortie">Précision</label>
            <input class="stp-input" id="precisionSortie" type="text" maxlength="200" [value]="precision()" (input)="precision.set(texte($event))" />
          </div>
        }
        <div class="flex justify-end gap-2 mt-4">
          <button stp-button type="button" variant="secondary" (click)="open.set(false)">Annuler</button>
          <button stp-button type="button" variant="danger" [disabled]="!valide()" [loading]="enCours()" (click)="enregistrer(employe)">Enregistrer la sortie</button>
        </div>
      }
    </stp-dialog>
  `
})
export class EmployeeSortieComponent {
  readonly open = model(false);
  readonly employee = input<Employee | null>(null);
  /** La fiche après la sortie. */
  readonly sorti = output<Employee>();

  private readonly service = inject(EmployeeService);
  private readonly notifications = inject(NotificationService);

  protected readonly motifs = MOTIFS_SORTIE.map((m) => ({ label: m, value: m }));
  protected readonly periode = signal(moisCourant());
  protected readonly motif = signal<MotifSortie | null>(null);
  protected readonly precision = signal('');
  protected readonly enCours = signal(false);
  protected readonly periodeFuture = computed(() => this.periode() > moisCourant());
  protected readonly valide = computed(
    () => !this.periodeFuture() && this.motif() !== null && (this.motif() !== 'Autre' || this.precision().trim().length > 0)
  );

  protected choisirMotif(valeur: unknown): void {
    this.motif.set((valeur as MotifSortie | null) ?? null);
  }

  protected texte(evenement: Event): string {
    return (evenement.target as HTMLInputElement).value;
  }

  protected enregistrer(employe: Employee): void {
    const motif = this.motif();
    if (!this.valide() || motif === null) {
      return;
    }
    this.enCours.set(true);
    this.service
      .sortir(employe.id, {
        version: employe.version,
        periode: this.periode(),
        motif,
        ...(motif === 'Autre' ? { precision: this.precision().trim() } : {})
      })
      .pipe(finalize(() => this.enCours.set(false)))
      .subscribe((resultat) => {
        this.notifications.add({
          severity: 'success',
          summary: 'Sortie enregistrée',
          detail: resultat.comptes.length ? `Compte désactivé : ${resultat.comptes.join(', ')}` : undefined,
          life: 6000
        });
        this.open.set(false);
        this.motif.set(null);
        this.precision.set('');
        this.sorti.emit(resultat.employe);
      });
  }
}
