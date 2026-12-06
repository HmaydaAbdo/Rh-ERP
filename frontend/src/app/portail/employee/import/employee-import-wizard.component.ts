import { ChangeDetectionStrategy, Component, computed, effect, inject, model, output, signal, untracked } from '@angular/core';
import { Observable, finalize } from 'rxjs';

import { TableColumn } from '../../../shared/table/table-columns';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DialogComponent } from '../../../shared/ui/dialog/dialog.component';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { StepperComponent } from '../../../shared/ui/stepper/stepper.component';
import { TableComponent } from '../../../shared/ui/table/table.component';
import { WizardStateComponent } from '../../../shared/ui/wizard-state/wizard-state.component';
import { telechargerFichier } from '../../../shared/utils/telecharger-fichier';
import { EmployeeDroits } from '../models/employee-droits';
import { CnssImportResult, EmployeeImportAnalyse, EmployeeImportResult } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';

export type TypeImport = 'employes' | 'cnss';
type Etape = 'type' | 'modele' | 'fichier' | 'verification';

const LIBELLES: Record<Etape, string> = { type: 'Type', modele: 'Modèle', fichier: 'Fichier', verification: 'Vérification' };
const TYPES: Record<TypeImport, { libelle: string; detail: string; modele: string }> = {
  employes: {
    libelle: 'Employés',
    detail: 'Nouvelles fiches, retours d’anciens employés et mises à jour des employés en poste.',
    modele: 'Modele_Import_Employes.xlsx'
  },
  cnss: {
    libelle: 'Déclarations CNSS',
    detail: 'Matricule et date de déclaration CNSS de chaque employé, retrouvé par son CIN.',
    modele: 'Modele_Import_CNSS.xlsx'
  }
};

/**
 * Le seul point d'entrée des imports de la page Employés (KAN-331) : un assistant qui mène de bout en bout. Type d'import
 * (Employés ou Déclarations CNSS, selon les droits ; l'étape disparaît s'il n'y en a qu'un), modèle Excel, fichier, puis
 * pour les Employés une vérification qui montre tout ce que l'import fera — fiches créées, anciens employés réembauchés,
 * fiches mises à jour, fonctions et chantiers créés, chantiers réactivés, mineurs à confirmer — avant d'enregistrer. Les
 * lignes en erreur sont ignorées avec leur raison, sans bloquer le reste.
 */
@Component({
  selector: 'app-employee-import-wizard',
  imports: [DialogComponent, StepperComponent, WizardStateComponent, ButtonComponent, IconComponent, MessageComponent, TableComponent],
  templateUrl: './employee-import-wizard.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class EmployeeImportWizardComponent {
  readonly visible = model(false);
  /** Des fiches ont changé : la page recharge la vue. */
  readonly importe = output<void>();

  private readonly service = inject(EmployeeService);
  private readonly droits = inject(EmployeeDroits);

  protected readonly colonnesIgnorees: TableColumn[] = [
    { field: 'numeroLigne', header: 'Ligne' },
    { field: 'cin', header: 'CIN' },
    { field: 'nomPrenom', header: 'Nom & prénom' },
    { field: 'raison', header: 'Raison' }
  ];
  protected readonly types = TYPES;

  /** Les types que l'utilisateur a le droit d'importer. */
  protected readonly typesPermis = computed<TypeImport[]>(() => [
    ...(this.droits.peutImporter() ? (['employes'] as const) : []),
    ...(this.droits.peutImporterCnss() ? (['cnss'] as const) : [])
  ]);
  protected readonly etapes = computed<Etape[]>(() => {
    const suite: Etape[] = this.type() === 'cnss' ? ['modele', 'fichier'] : ['modele', 'fichier', 'verification'];
    return this.typesPermis().length > 1 ? ['type', ...suite] : suite;
  });
  protected readonly etapesStepper = computed(() => this.etapes().map((id) => ({ id, libelle: LIBELLES[id] })));

  protected readonly type = signal<TypeImport>('employes');
  protected readonly etape = signal<Etape>('type');
  protected readonly indexEtape = computed(() => this.etapes().indexOf(this.etape()));
  protected readonly etat = signal<'saisie' | 'import' | 'termine'>('saisie');
  protected readonly occupe = signal(false);
  protected readonly erreur = signal<string | null>(null);
  protected readonly fichier = signal<File | null>(null);
  protected readonly analyse = signal<EmployeeImportAnalyse | null>(null);
  protected readonly confirmerMineurs = signal(false);
  protected readonly resultat = signal<EmployeeImportResult | null>(null);
  protected readonly resultatCnss = signal<CnssImportResult | null>(null);

  /** Lignes que l'import enregistrera : sans elles, il n'y a rien à importer. */
  protected readonly aEnregistrer = computed(() => {
    const a = this.analyse();
    return a ? a.nouveaux.length + a.retours.length + a.misesAJour.length : 0;
  });

  constructor() {
    effect(() => {
      if (this.visible()) {
        untracked(() => this.ouvrir());
      }
    });
  }

  private ouvrir(): void {
    this.type.set(this.typesPermis()[0] ?? 'employes');
    this.etape.set(this.etapes()[0]);
    this.etat.set('saisie');
    this.occupe.set(false);
    this.erreur.set(null);
    this.fichier.set(null);
    this.analyse.set(null);
    this.confirmerMineurs.set(false);
    this.resultat.set(null);
    this.resultatCnss.set(null);
  }

  /** Un import en cours ne se ferme pas. */
  protected setVisible(valeur: boolean): void {
    if (!valeur && this.etat() === 'import') {
      return;
    }
    this.visible.set(valeur);
  }

  protected choisirType(type: TypeImport): void {
    if (type !== this.type()) {
      this.type.set(type);
      this.fichier.set(null);
      this.analyse.set(null);
    }
  }

  protected allerA(etape: string): void {
    const index = this.etapes().indexOf(etape as Etape);
    if (index >= 0 && index < this.indexEtape()) {
      this.erreur.set(null);
      this.etape.set(etape as Etape);
    }
  }

  protected precedent(): void {
    this.allerA(this.etapes()[this.indexEtape() - 1]);
  }

  protected suivant(): void {
    this.etape.set(this.etapes()[this.indexEtape() + 1]);
  }

  protected telechargerModele(): void {
    const type = this.type();
    const modele: Observable<Blob> = type === 'cnss' ? this.service.telechargerModeleCnss() : this.service.telechargerModele();
    this.occupe.set(true);
    modele.pipe(finalize(() => this.occupe.set(false))).subscribe((blob) => telechargerFichier(blob, TYPES[type].modele));
  }

  protected surFichier(evenement: Event): void {
    const champ = evenement.target as HTMLInputElement;
    const fichier = champ.files?.[0] ?? null;
    champ.value = '';
    if (!fichier) {
      return;
    }
    this.fichier.set(fichier);
    this.erreur.set(null);
    if (this.type() === 'employes') {
      this.verifier(fichier);
    }
  }

  /** Lit le fichier sans rien écrire ; une erreur de fichier (en-têtes, classeur illisible) reste sur l'étape. */
  private verifier(fichier: File): void {
    this.occupe.set(true);
    this.analyse.set(null);
    this.confirmerMineurs.set(false);
    this.service
      .analyserImport(fichier)
      .pipe(finalize(() => this.occupe.set(false)))
      .subscribe({
        next: (analyse) => {
          this.analyse.set(analyse);
          this.etape.set('verification');
        },
        error: (err: { error?: { message?: string; detail?: string } }) =>
          this.erreur.set(err.error?.message ?? err.error?.detail ?? 'Le fichier n’a pas pu être lu.')
      });
  }

  protected importer(): void {
    const fichier = this.fichier();
    if (!fichier) {
      return;
    }
    this.etat.set('import');
    this.erreur.set(null);
    const fin = (): void => {
      this.etat.set('termine');
      this.importe.emit();
    };
    const echec = (err: { error?: { message?: string; detail?: string } }): void => {
      this.etat.set('saisie');
      this.erreur.set(err.error?.message ?? err.error?.detail ?? 'L’import a échoué. Réessayez.');
    };
    if (this.type() === 'cnss') {
      this.service.importerCnss(fichier).subscribe({ next: (r) => (this.resultatCnss.set(r), fin()), error: echec });
    } else {
      this.service.importer(fichier, this.confirmerMineurs()).subscribe({ next: (r) => (this.resultat.set(r), fin()), error: echec });
    }
  }

  protected libellePeriode(periode: number | null | undefined): string {
    return periode ? `${String(periode % 100).padStart(2, '0')}/${Math.floor(periode / 100)}` : '';
  }

  /** AAAA-MM-JJ → JJ/MM/AAAA. */
  protected jour(iso: string | null | undefined): string {
    return iso ? iso.split('-').reverse().join('/') : '';
  }

  protected coche(evenement: Event): boolean {
    return (evenement.target as HTMLInputElement).checked;
  }
}
