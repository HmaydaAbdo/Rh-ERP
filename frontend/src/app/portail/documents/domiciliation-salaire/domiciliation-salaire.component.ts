import { ChangeDetectionStrategy, Component, computed, effect, inject, signal, untracked } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { form, FormField, FormRoot, required } from '@angular/forms/signals';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { focaliserPremiereErreur } from '../../../shared/forms/focus-first-error';
import { EmployeeReferenceService } from '../../../shared/reference-data/employee-reference.service';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { FieldErrorComponent } from '../../../shared/ui/field-error/field-error.component';
import { LazySelectComponent } from '../../../shared/ui/lazy-select/lazy-select.component';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { telechargerFichier } from '../../../shared/utils/telecharger-fichier';
import { Civilite, CIVILITE_OPTIONS, Employee } from '../../employee/models/employee.model';
import { EmployeeService } from '../../employee/services/employee.service';

interface DemandeDomiciliation {
  employeeId: number | null;
  civilite: Civilite | null;
}

/** Ce qui empêche d'imprimer la lettre, dans les mots du serveur : un employé en poste, avec sa banque et son RIB. */
export function raisonsDomiciliationImpossible(employe: Employee): string[] {
  const raisons: string[] = [];
  if (employe.statut !== 'ACTIF') raisons.push('l’employé n’est plus en poste');
  if (!employe.banque) raisons.push('la banque n’est pas renseignée');
  if (!employe.rib) raisons.push('le RIB n’est pas renseigné');
  return raisons;
}

/** RIB lisible : groupes de quatre chiffres. */
export function ribLisible(rib: string): string {
  return rib.replace(/(.{4})/g, '$1 ').trim();
}

/**
 * Lettre de domiciliation irrévocable du salaire : l'employé se cherche par nom ou CIN, la fiche montre ce qui sera
 * imprimé ; un employé sorti, ou sans banque ou RIB, est signalé et le bouton reste grisé. Word, à retoucher puis imprimer.
 */
@Component({
  selector: 'app-domiciliation-salaire',
  imports: [FormField, FormRoot, RouterLink, ButtonComponent, FieldErrorComponent, LazySelectComponent, MessageComponent, SelectComponent],
  templateUrl: './domiciliation-salaire.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class DomiciliationSalaireComponent {
  protected readonly employes = inject(EmployeeReferenceService);
  private readonly employeeService = inject(EmployeeService);
  private readonly notifications = inject(NotificationService);

  protected readonly civiliteOptions = CIVILITE_OPTIONS;
  protected readonly generation = signal(false);
  protected readonly ribLisible = ribLisible;

  private readonly modele = signal<DemandeDomiciliation>({ employeeId: null, civilite: null });
  protected readonly form = form(
    this.modele,
    (chemin) => {
      required(chemin.employeeId, { message: 'Choisissez un employé.' });
      required(chemin.civilite, { message: 'Choisissez la civilité.' });
    },
    { submission: { action: async () => this.imprimer(), onInvalid: (formulaire) => focaliserPremiereErreur(formulaire) } }
  );

  private readonly employeeId = computed(() => this.modele().employeeId);

  protected readonly fiche = rxResource({
    params: () => this.employeeId() ?? undefined,
    stream: ({ params }) => this.employeeService.getById(params)
  });
  protected readonly raisons = computed(() => {
    const employe = this.fiche.value();
    return employe ? raisonsDomiciliationImpossible(employe) : [];
  });

  constructor() {
    effect(() => {
      const employe = this.fiche.value();
      if (employe) {
        untracked(() => this.form.civilite().value.set(employe.civilite));
      }
    });
  }

  private imprimer(): void {
    const { employeeId, civilite } = this.modele();
    const employe = this.fiche.value();
    if (employeeId === null || civilite === null || !employe || this.raisons().length > 0) {
      return;
    }
    this.generation.set(true);
    this.employeeService
      .domiciliationSalaire(employeeId, civilite)
      .pipe(finalize(() => this.generation.set(false)))
      .subscribe({
        next: (document) => {
          telechargerFichier(document, `Domiciliation_de_salaire_${employe.cin}.docx`);
          this.notifications.add({ severity: 'success', summary: 'Lettre de domiciliation prête', detail: employe.nomPrenom, life: 4000 });
        },
        error: () => this.notifications.add({ severity: 'error', summary: 'La lettre n’a pas pu être générée (la banque a-t-elle un directeur ou une directrice renseigné ?).' })
      });
  }
}
