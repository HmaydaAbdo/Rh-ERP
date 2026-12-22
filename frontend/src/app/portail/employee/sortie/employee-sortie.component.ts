import { ChangeDetectionStrategy, Component, computed, inject, input, model, output, signal } from '@angular/core';
import { finalize } from 'rxjs';

import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DateInputComponent } from '../../../shared/ui/date-input/date-input.component';
import { DialogComponent } from '../../../shared/ui/dialog/dialog.component';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { MonthPickerComponent } from '../../../shared/ui/month-picker/month-picker.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { moisCourant } from '../../mouvement/mouvement-filtres';
import { toIsoDate } from '../cnss/dates-cnss';
import { EmployeeDroits } from '../models/employee-droits';
import { Employee, MOTIFS_SORTIE, MotifSortie } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';

/**
 * Sortie d'un employé en poste (KAN-328) : le mois (jamais futur, le serveur refuse aussi un mois avant l'embauche ou avant
 * la dernière paie) et le motif, obligatoire (STC ou Abandon). La fiche passe « Sorti » et ses comptes de connexion sont
 * désactivés : la fenêtre l'annonce avant la confirmation.
 */
@Component({
  selector: 'app-employee-sortie',
  imports: [DateInputComponent, DialogComponent, ButtonComponent, IconComponent, MonthPickerComponent, SelectComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <stp-dialog header="Sortie de l’employé" width="460px" [(open)]="open">
      @if (employee(); as employe) {
        <p>Sortie de <strong>{{ employe.nomPrenom }}</strong>. Voici ce qui va changer :</p>
        <dl class="app-changements">
          <div>
            <dt>Statut</dt>
            <dd>En poste <stp-icon name="arrow-right" /> <span class="app-lecteur">devient</span> <strong>Sorti</strong></dd>
          </div>
          <div>
            <dt>Chantier</dt>
            <dd>{{ employe.chantier?.code ?? 'Sans chantier' }} <stp-icon name="arrow-right" /> <span class="app-lecteur">devient</span> <strong>Sans chantier</strong></dd>
          </div>
          <div>
            <dt>Équipe</dt>
            <dd>{{ employe.equipe?.libelle ?? 'Sans équipe' }} <stp-icon name="arrow-right" /> <span class="app-lecteur">devient</span> <strong>Sans équipe</strong></dd>
          </div>
          <div>
            <dt>Compte</dt>
            <dd>Désactivé, si l’employé en a un</dd>
          </div>
        </dl>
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
        @if (droits.ecrit('CNSS')) {
          <div class="field">
            <label for="sortieFinCnss">Fin de déclaration CNSS <small>(facultatif, à compléter plus tard sur la fiche ou par import)</small></label>
            <stp-date-input inputId="sortieFinCnss" [(value)]="finCnss" />
            @if (finCnssFuture()) {
              <small role="alert" class="field__error">La fin de déclaration CNSS ne peut pas être future.</small>
            }
          </div>
        }
        <div class="app-form__actions">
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

  protected readonly droits = inject(EmployeeDroits);
  private readonly service = inject(EmployeeService);
  private readonly notifications = inject(NotificationService);

  protected readonly motifs = MOTIFS_SORTIE.map((m) => ({ label: m, value: m }));
  protected readonly periode = signal(moisCourant());
  protected readonly motif = signal<MotifSortie | null>(null);
  protected readonly finCnss = signal<Date | null>(null);
  protected readonly finCnssFuture = computed(() => (this.finCnss()?.getTime() ?? 0) > Date.now());
  protected readonly enCours = signal(false);
  protected readonly periodeFuture = computed(() => this.periode() > moisCourant());
  protected readonly valide = computed(() => !this.periodeFuture() && !this.finCnssFuture() && this.motif() !== null);

  protected choisirMotif(valeur: unknown): void {
    this.motif.set((valeur as MotifSortie | null) ?? null);
  }

  protected enregistrer(employe: Employee): void {
    const motif = this.motif();
    if (!this.valide() || motif === null) {
      return;
    }
    const finCnss = this.finCnss();
    this.enCours.set(true);
    this.service
      .sortir(employe.id, {
        version: employe.version,
        periode: this.periode(),
        motif,
        ...(finCnss ? { dateFinDeclarationCnss: toIsoDate(finCnss) } : {})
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
        this.finCnss.set(null);
        this.sorti.emit(resultat.employe);
      });
  }
}
