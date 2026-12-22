import { ChangeDetectionStrategy, Component, computed, effect, inject, signal, untracked } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { form, FormField, FormRoot, required } from '@angular/forms/signals';
import { finalize } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { focaliserPremiereErreur } from '../../../shared/forms/focus-first-error';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { FieldErrorComponent } from '../../../shared/ui/field-error/field-error.component';
import { LazySelectComponent } from '../../../shared/ui/lazy-select/lazy-select.component';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { telechargerFichier } from '../../../shared/utils/telecharger-fichier';
import { GenreDirecteur } from '../../banque/models/banque.model';
import { Civilite, CIVILITE_OPTIONS, Employee } from '../../employee/models/employee.model';
import { ribLisible } from '../../employee/models/rib';
import { EmployeeDroits } from '../../employee/models/employee-droits';
import { EmployeeService } from '../../employee/services/employee.service';
import { DocumentsNavComponent } from '../documents-nav.component';
import { EMPLOYE_SORTI, employesPourDocument } from '../employes-document.source';

interface DemandeDomiciliation {
  employeeId: number | null;
  civilite: Civilite | null;
  genreDirecteur: GenreDirecteur | null;
}

/** Le destinataire de la lettre, tel qu'il s'imprime ; le choix reste sur la banque pour qui peut la modifier. */
export const DESTINATAIRE_OPTIONS: { label: string; value: GenreDirecteur }[] = [
  { label: 'Monsieur le Directeur', value: 'MONSIEUR' },
  { label: 'Madame la Directrice', value: 'MADAME' }
];

/** Ce qui empêche d'imprimer la lettre, dans les mots du serveur : un employé en poste, avec sa banque et son RIB. */
export function raisonsDomiciliationImpossible(employe: Employee): string[] {
  if (employe.statut !== 'ACTIF') return [EMPLOYE_SORTI];
  const raisons: string[] = [];
  if (!employe.banque) raisons.push('la banque n’est pas renseignée');
  if (!employe.rib) raisons.push('le RIB n’est pas renseigné');
  return raisons;
}

/**
 * Lettre de domiciliation irrévocable du salaire : l'employé se cherche par nom ou CIN, la fiche montre ce qui sera
 * imprimé ; un employé sorti, ou sans banque ou RIB, est signalé et le bouton reste grisé. Le destinataire (directeur ou
 * directrice de la banque) se choisit sur place, pré-rempli par la banque. Word, à retoucher puis imprimer. Sans la lecture
 * de la banque et du RIB, qu'elle imprime, elle n'est pas délivrée (KAN-358).
 */
@Component({
  selector: 'app-domiciliation-salaire',
  imports: [FormField, FormRoot, DocumentsNavComponent, ButtonComponent, FieldErrorComponent, LazySelectComponent, MessageComponent, SelectComponent],
  templateUrl: './domiciliation-salaire.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class DomiciliationSalaireComponent {
  private readonly authService = inject(AuthService);
  private readonly employeeService = inject(EmployeeService);
  protected readonly voitBanque = inject(EmployeeDroits).voitBanque;
  /** Sans « modifier les banques », le destinataire choisi ne sert qu'à cette lettre (décision du 2026-12-22, KAN-358). */
  protected readonly retientDestinataire = computed(() => this.authService.hasPermission('BANQUE_WRITE'));
  protected readonly employes = employesPourDocument(this.employeeService, raisonsDomiciliationImpossible);
  private readonly notifications = inject(NotificationService);

  protected readonly civiliteOptions = CIVILITE_OPTIONS;
  protected readonly destinataireOptions = DESTINATAIRE_OPTIONS;
  protected readonly generation = signal(false);
  protected readonly ribLisible = ribLisible;

  private readonly modele = signal<DemandeDomiciliation>({ employeeId: null, civilite: null, genreDirecteur: null });
  protected readonly form = form(
    this.modele,
    (chemin) => {
      required(chemin.employeeId, { message: 'Choisissez un employé.' });
      required(chemin.civilite, { message: 'Choisissez la civilité.' });
      required(chemin.genreDirecteur, { message: 'Choisissez le destinataire de la lettre.' });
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
        untracked(() => {
          this.form.civilite().value.set(employe.civilite);
          this.form.genreDirecteur().value.set(employe.banque?.genreDirecteur ?? null);
        });
      }
    });
  }

  private imprimer(): void {
    const { employeeId, civilite, genreDirecteur } = this.modele();
    const employe = this.fiche.value();
    if (employeeId === null || civilite === null || genreDirecteur === null || !employe || this.raisons().length > 0) {
      return;
    }
    this.generation.set(true);
    this.employeeService
      .domiciliationSalaire(employeeId, civilite, genreDirecteur)
      .pipe(finalize(() => this.generation.set(false)))
      .subscribe({
        next: (document) => {
          telechargerFichier(document, `Domiciliation_de_salaire_${employe.cin}.docx`);
          this.notifications.add({ severity: 'success', summary: 'Lettre de domiciliation prête', detail: employe.nomPrenom, life: 4000 });
          this.fiche.reload();
        },
        // L'intercepteur (`core/interceptors`) affiche déjà la raison donnée par le serveur : un seul message.
        error: () => undefined
      });
  }
}
