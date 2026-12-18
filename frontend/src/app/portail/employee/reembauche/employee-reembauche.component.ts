import { ChangeDetectionStrategy, Component, computed, effect, inject, input, model, output, signal, untracked } from '@angular/core';
import { finalize } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { ChantierReferenceService } from '../../../shared/reference-data/chantier-reference.service';
import { EquipeReferenceService } from '../../../shared/reference-data/equipe-reference.service';
import { FunctionReferenceService } from '../../../shared/reference-data/function-reference.service';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DateInputComponent } from '../../../shared/ui/date-input/date-input.component';
import { DialogComponent } from '../../../shared/ui/dialog/dialog.component';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { LazySelectComponent } from '../../../shared/ui/lazy-select/lazy-select.component';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { NumberInputComponent } from '../../../shared/ui/number-input/number-input.component';
import { EmployeeDroits } from '../models/employee-droits';
import { Employee, EmployeeReembauchePreparation } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';

const AGE_MAJORITE = 18;

function toIsoDate(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

function fromIsoDate(iso: string): Date {
  const [annee, mois, jour] = iso.split('-').map(Number);
  return new Date(annee, mois - 1, jour);
}

function ageALEmbauche(naissance: Date, embauche: Date): number {
  const passe =
    embauche.getMonth() > naissance.getMonth() || (embauche.getMonth() === naissance.getMonth() && embauche.getDate() >= naissance.getDate());
  return embauche.getFullYear() - naissance.getFullYear() - (passe ? 0 : 1);
}

/**
 * Réembaucher un employé sorti (KAN-329), partagée par la fiche, la liste, le formulaire « Créer » (CIN d'un ancien employé)
 * et l'écran Paie (bulletin d'un mois postérieur à la sortie) : l'action se termine là où elle commence
 * (conventions/frontend.md). Nouvelle date d'embauche (après la sortie, jamais future), affectation d'avant la sortie et
 * dernier salaire préremplis ; le salaire ne se change qu'avec l'écriture de la Rémunération. Les confirmations (mineur,
 * chantier clôturé, compte de connexion) sont des cases dans la fenêtre, décochées par défaut.
 */
@Component({
  selector: 'app-employee-reembauche',
  imports: [DialogComponent, ButtonComponent, DateInputComponent, LazySelectComponent, NumberInputComponent, MessageComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <stp-dialog header="Réembaucher" width="520px" [(open)]="open">
      @if (employee(); as employe) {
        <p>
          Nouvelle période d’emploi pour <strong>{{ employe.nomPrenom }}</strong>@if (preparation()?.periodeSortie; as sortie) {, sorti(e) en {{ sortie }}@if (preparation()?.motifSortie; as motif) { ({{ motif }})}}.
          L’ancienne sortie reste dans son historique.
        </p>
        @if (erreurPreparation()) {
          <stp-message severity="error" text="Impossible de préparer la réembauche. Fermez la fenêtre et réessayez." />
        } @else {
          <div class="field">
            <label for="reembaucheDate">Nouvelle date d’embauche <span class="field__req" aria-hidden="true">*</span></label>
            <stp-date-input inputId="reembaucheDate" [(value)]="dateEmbauche" />
            @if (erreurDate(); as erreur) {
              <small role="alert" class="field__error">{{ erreur }}</small>
            }
          </div>
          <div class="field">
            <label for="reembaucheFonction">Fonction <span class="field__req" aria-hidden="true">*</span></label>
            <app-lazy-select ariaLabel="Fonction" inputId="reembaucheFonction" [(value)]="fonctionId" [source]="fonctions" optionLabel="abreviation" placeholder="Sélectionner une fonction" />
          </div>
          <div class="field">
            <label for="reembaucheChantier">Chantier <span class="field__req" aria-hidden="true">*</span></label>
            <app-lazy-select ariaLabel="Chantier" inputId="reembaucheChantier" [value]="chantierId()" (valueChange)="choisirChantier($event)" [source]="sourceChantiers()" optionLabel="code" placeholder="Sélectionner un chantier" />
          </div>
          <div class="field">
            <label for="reembaucheEquipe">Équipe</label>
            <app-lazy-select ariaLabel="Équipe" inputId="reembaucheEquipe" [(value)]="equipeId" [source]="equipes" optionLabel="libelle" placeholder="Sans équipe" />
          </div>
          @if (droits.voitRemuneration()) {
            <div class="field">
              <label for="reembaucheSalaire">Salaire</label>
              <stp-number-input inputId="reembaucheSalaire" [(value)]="salaire" [disabled]="!droits.ecrit('REMUNERATION')" />
              <small class="app-form__hint">Prérempli avec le dernier salaire connu.</small>
            </div>
          }
          @if (droits.ecrit('CNSS')) {
            <div class="field">
              <label for="reembaucheCnss">Nouvelle déclaration CNSS (facultative)</label>
              <stp-date-input inputId="reembaucheCnss" [(value)]="declarationCnss" />
              @if (erreurDeclaration(); as erreur) {
                <small role="alert" class="field__error">{{ erreur }}</small>
              } @else {
                <small class="app-form__hint">Si elle n’est pas encore connue, laissez vide : seule l’attestation de travail attendra.</small>
              }
            </div>
          }
          @if (chantierCloture(); as code) {
            <label class="app-check">
              <input type="checkbox" class="stp-checkbox" [checked]="reactiverChantier()" [disabled]="!peutReactiverChantier()" (change)="reactiverChantier.set(coche($event))" />
              Le chantier {{ code }} est clôturé : le réactiver
            </label>
            @if (!peutReactiverChantier()) {
              <small class="field__error">Réactiver un chantier demande le droit de modifier les chantiers : choisissez un chantier ouvert.</small>
            }
          }
          @if (ageMineur(); as age) {
            <label class="app-check">
              <input type="checkbox" class="stp-checkbox" [checked]="confirmerMineur()" (change)="confirmerMineur.set(coche($event))" />
              {{ employe.nomPrenom }} a {{ age }} ans à cette date : je confirme l’embauche d’un mineur
            </label>
          }
          @if (preparation()?.comptes?.length) {
            <label class="app-check">
              <input type="checkbox" class="stp-checkbox" [checked]="reactiverComptes()" (change)="reactiverComptes.set(coche($event))" />
              Réactiver le compte de connexion « {{ preparation()!.comptes.join(', ') }} »
            </label>
          }
        }
        <div class="flex justify-end gap-2 mt-4">
          <button stp-button type="button" variant="secondary" (click)="open.set(false)">Annuler</button>
          <button stp-button type="button" [disabled]="!valide()" [loading]="enCours()" (click)="enregistrer(employe)">Réembaucher</button>
        </div>
      }
    </stp-dialog>
  `
})
export class EmployeeReembaucheComponent {
  readonly open = model(false);
  readonly employee = input<Employee | null>(null);
  /** Date proposée (par exemple le 1er du mois du bulletin saisi dans l'écran Paie) ; sinon le 1er du mois qui suit la sortie. */
  readonly dateProposee = input<string | null>(null);
  /** La fiche après la réembauche. */
  readonly reembauche = output<Employee>();

  protected readonly droits = inject(EmployeeDroits);
  private readonly service = inject(EmployeeService);
  private readonly notifications = inject(NotificationService);
  private readonly auth = inject(AuthService);
  private readonly chantiers = inject(ChantierReferenceService);
  protected readonly fonctions = inject(FunctionReferenceService);
  protected readonly equipes = inject(EquipeReferenceService);

  protected readonly preparation = signal<EmployeeReembauchePreparation | null>(null);
  protected readonly erreurPreparation = signal(false);
  protected readonly dateEmbauche = signal<Date | null>(null);
  protected readonly fonctionId = signal<unknown>(null);
  protected readonly chantierId = signal<unknown>(null);
  protected readonly equipeId = signal<unknown>(null);
  protected readonly salaire = signal<number | null>(null);
  protected readonly declarationCnss = signal<Date | null>(null);
  protected readonly chantierCloture = signal<string | null>(null);
  protected readonly reactiverChantier = signal(false);
  protected readonly confirmerMineur = signal(false);
  protected readonly reactiverComptes = signal(false);
  protected readonly enCours = signal(false);

  protected readonly peutReactiverChantier = computed(() => this.auth.hasPermission('CHANTIER_WRITE'));
  /** Qui peut modifier les chantiers voit aussi les clôturés, comme dans le formulaire. */
  protected readonly sourceChantiers = computed(() => (this.peutReactiverChantier() ? this.chantiers.avecClotures : this.chantiers));

  protected readonly erreurDate = computed(() => {
    const date = this.dateEmbauche();
    if (date === null) {
      return null;
    }
    const iso = toIsoDate(date);
    if (iso > toIsoDate(new Date())) {
      return 'La date d’embauche ne peut pas être future.';
    }
    const minimale = this.preparation()?.dateEmbaucheMinimale;
    return minimale && iso < minimale ? `La nouvelle date d’embauche doit être au plus tôt le ${fromIsoDate(minimale).toLocaleDateString('fr-FR')}.` : null;
  });

  protected readonly erreurDeclaration = computed(() => {
    const date = this.declarationCnss();
    if (date === null) {
      return null;
    }
    const iso = toIsoDate(date);
    if (iso > toIsoDate(new Date())) {
      return 'La date de déclaration CNSS ne peut pas être future.';
    }
    const minimale = this.preparation()?.dateEmbaucheMinimale;
    if (minimale && iso < minimale) {
      return 'Cette date est d’avant le départ : saisissez la nouvelle ou laissez vide.';
    }
    const embauche = this.dateEmbauche();
    return embauche !== null && iso < toIsoDate(embauche) ? 'La déclaration CNSS ne peut pas précéder la nouvelle date d’embauche.' : null;
  });

  protected readonly ageMineur = computed(() => {
    const naissance = this.employee()?.dateNaissance;
    const embauche = this.dateEmbauche();
    if (!naissance || !embauche) {
      return null;
    }
    const age = ageALEmbauche(fromIsoDate(naissance), embauche);
    return age < AGE_MAJORITE ? age : null;
  });

  protected readonly valide = computed(
    () =>
      this.preparation() !== null &&
      this.dateEmbauche() !== null &&
      this.erreurDate() === null &&
      this.erreurDeclaration() === null &&
      this.fonctionId() !== null &&
      this.chantierId() !== null &&
      (this.chantierCloture() === null || this.reactiverChantier()) &&
      (this.ageMineur() === null || this.confirmerMineur())
  );

  constructor() {
    effect(() => {
      const employe = this.employee();
      if (this.open() && employe) {
        untracked(() => this.preparer(employe));
      }
    });
  }

  protected coche(evenement: Event): boolean {
    return (evenement.target as HTMLInputElement).checked;
  }

  protected choisirChantier(valeur: unknown): void {
    this.chantierId.set(valeur);
    this.reactiverChantier.set(false);
    this.verifierChantier(valeur);
  }

  private preparer(employe: Employee): void {
    this.preparation.set(null);
    this.erreurPreparation.set(false);
    this.reactiverChantier.set(false);
    this.confirmerMineur.set(false);
    this.reactiverComptes.set(false);
    this.declarationCnss.set(null);
    this.service.preparerReembauche(employe.id).subscribe({
      next: (p) => {
        this.preparation.set(p);
        const proposee = this.dateProposee() ?? p.dateEmbaucheMinimale;
        this.dateEmbauche.set(proposee ? fromIsoDate(proposee) : null);
        this.fonctionId.set(p.fonctionId);
        this.chantierId.set(p.chantierId);
        this.equipeId.set(p.equipeId);
        this.salaire.set(p.salaire);
        this.verifierChantier(p.chantierId);
      },
      error: () => this.erreurPreparation.set(true)
    });
  }

  private verifierChantier(id: unknown): void {
    this.chantierCloture.set(null);
    if (typeof id !== 'number') {
      return;
    }
    this.chantiers.fetchById(id).subscribe((chantier) => this.chantierCloture.set(chantier.actif === false ? chantier.code : null));
  }

  protected enregistrer(employe: Employee): void {
    const date = this.dateEmbauche();
    if (!this.valide() || date === null) {
      return;
    }
    const equipe = this.equipeId();
    const salaire = this.salaire();
    const declaration = this.declarationCnss();
    const changeSalaire = this.droits.ecrit('REMUNERATION') && salaire !== null && salaire !== this.preparation()?.salaire;
    this.enCours.set(true);
    this.service
      .reembaucher(employe.id, {
        version: employe.version,
        dateEmbauche: toIsoDate(date),
        fonctionId: this.fonctionId() as number,
        chantierId: this.chantierId() as number,
        equipeId: typeof equipe === 'number' && equipe !== 0 ? equipe : null,
        ...(changeSalaire ? { salaire } : {}),
        ...(this.reactiverChantier() ? { reactiverChantier: true } : {}),
        ...(this.ageMineur() !== null ? { confirmerMineur: true } : {}),
        ...(this.reactiverComptes() ? { reactiverComptes: true } : {}),
        ...(declaration ? { dateDeclarationCnss: toIsoDate(declaration) } : {})
      })
      .pipe(finalize(() => this.enCours.set(false)))
      .subscribe((resultat) => {
        this.notifications.add({
          severity: 'success',
          summary: 'Employé réembauché',
          detail: resultat.comptes.length ? `Compte réactivé : ${resultat.comptes.join(', ')}` : undefined,
          life: 6000
        });
        this.open.set(false);
        this.reembauche.emit(resultat.employe);
      });
  }
}
