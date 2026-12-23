import { ChangeDetectionStrategy, Component, computed, effect, inject, signal, untracked } from '@angular/core';
import { DatePipe } from '@angular/common';
import { rxResource } from '@angular/core/rxjs-interop';
import { form, FormField, FormRoot, required } from '@angular/forms/signals';
import { finalize, map } from 'rxjs';

import { focaliserPremiereErreur } from '../../../shared/forms/focus-first-error';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { FieldErrorComponent } from '../../../shared/ui/field-error/field-error.component';
import { LazySelectComponent } from '../../../shared/ui/lazy-select/lazy-select.component';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { telechargerFichier } from '../../../shared/utils/telecharger-fichier';
import { Civilite, CIVILITE_OPTIONS, Employee } from '../../employee/models/employee.model';
import { EmployeeCnssRedeclarationComponent } from '../../employee/cnss/employee-cnss-redeclaration.component';
import { EmployeeDroits } from '../../employee/models/employee-droits';
import { EmployeeService } from '../../employee/services/employee.service';
import { DocumentsNavComponent } from '../documents-nav.component';
import { EMPLOYE_SORTI, employesPourDocument } from '../employes-document.source';

interface DemandeAttestation {
  employeeId: number | null;
  civilite: Civilite | null;
}

/** Ce qui empêche d'attester, dans les mots du serveur : l'attestation dit « travaille… jusqu'à nos jours ». */
export function raisonsAttestationImpossible(employe: Employee): string[] {
  if (employe.statut !== 'ACTIF') return [EMPLOYE_SORTI];
  const raisons: string[] = [];
  if (!employe.matriculeCnss) raisons.push('le matricule CNSS n’est pas renseigné');
  if (!employe.dateDeclarationCnss) raisons.push('la date de déclaration CNSS n’est pas renseignée');
  else if (employe.cnssARedeclarer) raisons.push('la date de déclaration CNSS date d’avant son retour');
  return raisons;
}

/**
 * Attestation de travail (KAN-320) : l'employé se cherche par nom ou CIN, sa fiche montre ce qui sera imprimé, la civilité
 * se choisit (proposée depuis la fiche, puis conservée par le serveur). L'attestation se télécharge en Word, à retoucher
 * puis imprimer (le PDF a été retiré, décision du propriétaire du 2026-11-27). Elle a son propre droit : on la
 * délivre sans lire la CNSS dans le reste de l'application (KAN-368).
 */
@Component({
  selector: 'app-attestation-travail',
  imports: [DatePipe, FormField, FormRoot, DocumentsNavComponent, ButtonComponent, FieldErrorComponent, LazySelectComponent, MessageComponent, SelectComponent, EmployeeCnssRedeclarationComponent],
  templateUrl: './attestation-travail.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class AttestationTravailComponent {
  private readonly employeeService = inject(EmployeeService);
  private readonly notifications = inject(NotificationService);
  private readonly droits = inject(EmployeeDroits);
  protected readonly autorise = this.droits.delivreDocumentsTravail;
  // La liste suit les droits de la fiche : sans la CNSS, seul le départ s'y lit ; le reste se voit une fois l'employé choisi.
  protected readonly employes = employesPourDocument(this.employeeService, (employe) =>
    raisonsAttestationImpossible(employe).filter((raison) => this.droits.voitCnss() || raison === EMPLOYE_SORTI)
  );

  protected readonly civiliteOptions = CIVILITE_OPTIONS;
  protected readonly generation = signal(false);

  private readonly modele = signal<DemandeAttestation>({ employeeId: null, civilite: null });
  protected readonly form = form(
    this.modele,
    (chemin) => {
      required(chemin.employeeId, { message: 'Choisissez un employé.' });
      required(chemin.civilite, { message: 'Choisissez la civilité.' });
    },
    { submission: { action: async () => this.imprimer(), onInvalid: (formulaire) => focaliserPremiereErreur(formulaire) } }
  );

  /**
   * L'employé choisi, seul : changer la civilité modifie le modèle mais ne doit ni recharger la fiche, ni donc remettre la
   * civilité de la fiche par-dessus le choix de l'utilisateur.
   */
  private readonly employeeId = computed(() => this.modele().employeeId);

  /** La fiche complète de l'employé choisi : ce que l'attestation imprimera. */
  protected readonly fiche = rxResource({
    params: () => this.employeeId() ?? undefined,
    stream: ({ params }) => this.employeeService.dossierTravail(params).pipe(map(({ employe }) => employe))
  });
  protected readonly raisons = computed(() => {
    const employe = this.fiche.value();
    return employe ? raisonsAttestationImpossible(employe) : [];
  });
  /** Quand seule la redéclaration manque et qu'on a le droit de la saisir, elle se fait ici, pas dans Employés. */
  protected readonly conseil = computed(() => {
    if (this.fiche.value()?.statut !== 'ACTIF') return '';
    if (!this.droits.ecrit('CNSS')) return 'Demandez au chargé RH de compléter la déclaration CNSS.';
    return this.fiche.value()?.cnssARedeclarer && this.raisons().length === 1
      ? 'Saisissez la nouvelle date ci-dessous.'
      : 'Complétez la fiche depuis l’écran Employés.';
  });

  constructor() {
    // La civilité déjà connue de la fiche est proposée ; l'utilisateur peut la changer avant d'imprimer.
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
      .attestationTravail(employeeId, civilite)
      .pipe(finalize(() => this.generation.set(false)))
      .subscribe({
        next: (document) => {
          telechargerFichier(document, `Attestation_de_travail_${employe.cin}.docx`);
          this.notifications.add({ severity: 'success', summary: 'Attestation de travail prête', detail: employe.nomPrenom, life: 4000 });
        },
        // L'intercepteur (`core/interceptors`) affiche déjà la raison donnée par le serveur : un seul message.
        error: () => undefined
      });
  }
}
