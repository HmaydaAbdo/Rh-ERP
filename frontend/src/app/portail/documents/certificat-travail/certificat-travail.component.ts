import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, effect, inject, signal, untracked } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { form, FormField, FormRoot, required } from '@angular/forms/signals';
import { finalize } from 'rxjs';

import { focaliserPremiereErreur } from '../../../shared/forms/focus-first-error';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { FieldErrorComponent } from '../../../shared/ui/field-error/field-error.component';
import { LazySelectComponent } from '../../../shared/ui/lazy-select/lazy-select.component';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { telechargerFichier } from '../../../shared/utils/telecharger-fichier';
import { PeriodeEmploi } from '../../cycle/cycle.model';
import { EmployeeDeclarationPeriodeComponent } from '../../employee/cnss/employee-declaration-periode.component';
import { EmployeeDroits } from '../../employee/models/employee-droits';
import { Civilite, CIVILITE_OPTIONS, Employee } from '../../employee/models/employee.model';
import { EmployeeService } from '../../employee/services/employee.service';
import { libellePeriode } from '../../paie/paie-format';
import { DocumentsNavComponent } from '../documents-nav.component';
import { EMPLOYE_EN_POSTE, employesPourDocument } from '../employes-document.source';

interface DemandeCertificat {
  employeeId: number | null;
  /** Mois de sortie de la période certifiée, `AAAA-MM`. */
  sortie: string | null;
  civilite: Civilite | null;
}

/** Ce que la fiche seule dit déjà, avant de choisir la période. */
export function raisonsFiche(employe: Employee): string[] {
  if (employe.statut === 'ACTIF') return [EMPLOYE_EN_POSTE];
  return employe.matriculeCnss ? [] : ['le matricule CNSS n’est pas renseigné'];
}

/** Ce qui empêche de certifier la période choisie, dans les mots du serveur. */
export function raisonsCertificatImpossible(employe: Employee, periode: PeriodeEmploi | null): string[] {
  if (employe.statut === 'ACTIF') return [EMPLOYE_EN_POSTE];
  if (periode === null) return ['aucun mois de sortie n’est enregistré'];
  const raisons = raisonsFiche(employe);
  if (!periode.dateDeclarationCnss) raisons.push('la date de début de déclaration CNSS n’est pas renseignée');
  if (!periode.dateFinDeclarationCnss) raisons.push('la date de fin de déclaration CNSS n’est pas renseignée');
  return raisons;
}

/**
 * Certificat de travail (KAN-366), réservé aux employés sortis : « depuis … jusqu'au … » reprend le début et la fin de la
 * déclaration CNSS de la période quittée. Quelqu'un parti plusieurs fois a une période par départ, la dernière est proposée. Les
 * dates qui manquent se saisissent sur place, avec le droit CNSS.
 */
@Component({
  selector: 'app-certificat-travail',
  imports: [DatePipe, FormField, FormRoot, ButtonComponent, DocumentsNavComponent, EmployeeDeclarationPeriodeComponent, FieldErrorComponent, LazySelectComponent, MessageComponent, SelectComponent],
  templateUrl: './certificat-travail.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class CertificatTravailComponent {
  private readonly employeeService = inject(EmployeeService);
  private readonly notifications = inject(NotificationService);
  private readonly droits = inject(EmployeeDroits);
  protected readonly autorise = this.droits.delivreDocumentsTravail;
  // La liste suit les droits de la fiche : sans la CNSS, seul « encore en poste » s'y lit.
  protected readonly employes = employesPourDocument(
    this.employeeService,
    (employe) => raisonsFiche(employe).filter((raison) => this.droits.voitCnss() || raison === EMPLOYE_EN_POSTE),
    'INACTIF'
  );
  protected readonly civiliteOptions = CIVILITE_OPTIONS;
  protected readonly generation = signal(false);

  private readonly modele = signal<DemandeCertificat>({ employeeId: null, sortie: null, civilite: null });
  protected readonly form = form(
    this.modele,
    (chemin) => {
      required(chemin.employeeId, { message: 'Choisissez un employé.' });
      required(chemin.civilite, { message: 'Choisissez la civilité.' });
    },
    { submission: { action: async () => this.telecharger(), onInvalid: (formulaire) => focaliserPremiereErreur(formulaire) } }
  );
  private readonly employeeId = computed(() => this.modele().employeeId);

  /** La fiche et ses périodes, avec ce que le certificat imprime ; relues après la saisie des dates. */
  protected readonly dossier = rxResource({
    params: () => this.employeeId() ?? undefined,
    stream: ({ params }) => this.employeeService.dossierTravail(params)
  });
  protected readonly employe = computed(() => (this.dossier.hasValue() ? this.dossier.value().employe : undefined));
  private readonly employeCharge = computed(() => this.employe()?.id);
  /** Les périodes terminées, de la plus récente à la plus ancienne. */
  private readonly terminees = computed(() =>
    this.dossier.hasValue() ? this.dossier.value().periodes.filter((p) => !p.enCours && p.sortie !== null).reverse() : []
  );
  protected readonly choixPeriodes = computed(() =>
    this.terminees().map((p) => ({ value: p.sortie, label: `Sortie en ${libellePeriode(p.sortie)}` }))
  );
  protected readonly periode = computed(() => this.terminees().find((p) => p.sortie === this.modele().sortie) ?? null);
  protected readonly chargement = computed(() => this.dossier.status() === 'loading');
  protected readonly raisons = computed(() => {
    const employe = this.employe();
    return employe ? raisonsCertificatImpossible(employe, this.periode()) : [];
  });
  protected readonly conseil = computed(() => {
    const employe = this.employe();
    if (!employe || employe.statut === 'ACTIF') return '';
    if (!employe.matriculeCnss && !this.droits.ecrit('CNSS')) return 'Demandez au chargé RH de compléter la CNSS.';
    if (!employe.matriculeCnss || this.periode() === null) return 'Complétez la fiche depuis l’écran Employés.';
    return this.droits.peutModifier() && this.droits.ecrit('CNSS')
      ? 'Complétez les dates ci-dessous, ou importez-les depuis l’écran Employés.'
      : 'Demandez au chargé RH de compléter les dates CNSS.';
  });
  protected readonly libellePeriode = libellePeriode;

  constructor() {
    // La civilité de la fiche est proposée au choix de l'employé, pas quand le dossier est relu.
    effect(() => {
      if (this.employeCharge() !== undefined) {
        untracked(() => this.form.civilite().value.set(this.employe()?.civilite ?? null));
      }
    });
    // La dernière période est proposée ; un choix encore valable reste après la saisie de ses dates.
    effect(() => {
      const terminees = this.terminees();
      untracked(() => {
        if (!terminees.some((p) => p.sortie === this.modele().sortie)) {
          this.form.sortie().value.set(terminees[0]?.sortie ?? null);
        }
      });
    });
  }

  private telecharger(): void {
    const { employeeId, sortie, civilite } = this.modele();
    const employe = this.employe();
    if (employeeId === null || sortie === null || civilite === null || !employe || this.raisons().length > 0) {
      return;
    }
    this.generation.set(true);
    this.employeeService
      .certificatTravail(employeeId, { sortie, civilite })
      .pipe(finalize(() => this.generation.set(false)))
      .subscribe({
        next: (document) => {
          telechargerFichier(document, `Certificat_de_travail_${employe.cin}.docx`);
          this.notifications.add({ severity: 'success', summary: 'Certificat de travail prêt', detail: employe.nomPrenom, life: 4000 });
        },
        // L'intercepteur affiche déjà la raison donnée par le serveur.
        error: () => undefined
      });
  }
}
