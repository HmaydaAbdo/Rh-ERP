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
import { DoublonCinComponent } from '../doublon/doublon-cin.component';
import { EmployeeDroits } from '../models/employee-droits';
import { libellePeriode } from '../../paie/paie-format';
import { CnssImportResult, DomiciliationImportResult, EmployeeImportAnalyse, EmployeeImportLigne, EmployeeImportResult, EmployeeStatutLigne, EmployeeStatutsAnalyse, EmployeeStatutsImportResult, SituationModeleCnss } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';

export type TypeImport = 'employes' | 'cnss' | 'statuts' | 'domiciliations';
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
    detail: 'Matricule, début et fin de déclaration, retrouvés par le CIN. Remplissez ce que vous avez : une case vide ne change rien.',
    modele: 'Modele_Import_CNSS.xlsx'
  },
  domiciliations: {
    libelle: 'Domiciliations (banque et RIB)',
    detail: 'Banque et RIB du salaire de chaque employé, retrouvé par son CIN ; un CIN inconnu est listé et ignoré.',
    modele: 'Modele_Import_Domiciliations.xlsx'
  },
  statuts: {
    libelle: 'Statuts de sortie',
    detail: 'STC ou Abandon par CIN, au dernier mois de paie importé ; chaque sortie se confirme, une par une ou en lot.',
    modele: 'Modele_Import_Statuts.xlsx'
  }
};

/**
 * Le seul point d'entrée des imports de la page Employés (KAN-331) : un assistant qui mène de bout en bout. Type d'import
 * (selon les droits ; l'étape disparaît s'il n'y en a qu'un), modèle Excel, fichier, puis une vérification qui montre tout
 * ce que l'import fera avant d'enregistrer. Pour les Employés, les mineurs, les fonctions et les chantiers inconnus se
 * confirment un par un (KAN-352). Les lignes en erreur sont ignorées avec leur raison, sans bloquer le reste.
 */
@Component({
  selector: 'app-employee-import-wizard',
  imports: [DialogComponent, StepperComponent, WizardStateComponent, ButtonComponent, IconComponent, MessageComponent, TableComponent, DoublonCinComponent],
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
    ...(this.droits.peutImporterCnss() ? (['cnss'] as const) : []),
    ...(this.droits.peutImporterBanque() ? (['domiciliations'] as const) : []),
    ...(this.droits.peutSortir() ? (['statuts'] as const) : [])
  ]);
  protected readonly etapes = computed<Etape[]>(() => {
    const suite: Etape[] = ['modele', 'fichier', 'verification'];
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
  /** Fonctions et chantiers inconnus dont la création est confirmée ; décochés d'office : ce peut être une faute de frappe. */
  protected readonly fonctionsConfirmees = signal<readonly string[]>([]);
  protected readonly chantiersConfirmes = signal<readonly string[]>([]);
  /** CIN des doublons probables confirmés comme des personnes différentes ; décochés d'office. */
  protected readonly doublonsConfirmes = signal<readonly string[]>([]);
  protected readonly resultat = signal<EmployeeImportResult | null>(null);
  protected readonly analyseCnss = signal<CnssImportResult | null>(null);
  protected readonly resultatCnss = signal<CnssImportResult | null>(null);
  /** Import des domiciliations : l'analyse, la case « mettre à jour » et le résultat. */
  protected readonly analyseDomiciliations = signal<DomiciliationImportResult | null>(null);
  protected readonly mettreAJour = signal(false);
  protected readonly resultatDomiciliations = signal<DomiciliationImportResult | null>(null);
  /** Import des statuts : l'analyse, la case de chaque employé (cochée d'office) et le résultat. */
  protected readonly analyseStatuts = signal<EmployeeStatutsAnalyse | null>(null);
  protected readonly coches = signal<Record<number, boolean>>({});
  protected readonly resultatStatuts = signal<EmployeeStatutsImportResult | null>(null);
  protected readonly sortiesStc = computed(() => this.analyseStatuts()?.sorties.filter((l) => l.motif === 'STC') ?? []);
  protected readonly sortiesAbandon = computed(() => this.analyseStatuts()?.sorties.filter((l) => l.motif === 'Abandon') ?? []);
  protected readonly corrections = computed(() => this.analyseStatuts()?.corrections ?? []);
  /** Les groupes à confirmer, un par un ou en lot : nouvelles sorties STC, nouveaux abandons, motifs à corriger. */
  protected readonly groupesStatuts = computed(() =>
    [
      { cle: 'stc', titre: 'STC', aide: '« STC » dans le fichier.', lignes: this.sortiesStc() },
      { cle: 'abandon', titre: 'Abandons', aide: '« Abandon » (ou « sortie ») dans le fichier.', lignes: this.sortiesAbandon() },
      {
        cle: 'corrections',
        titre: 'Motifs à corriger',
        aide: 'Une sortie est déjà enregistrée ce mois-là avec l’autre motif : le fichier la corrige.',
        lignes: this.corrections()
      }
    ].filter((groupe) => groupe.lignes.length > 0)
  );
  /** Les lignes confirmées, envoyées à l'enregistrement. */
  protected readonly confirmees = computed(() => {
    const a = this.analyseStatuts();
    const coches = this.coches();
    return a ? [...a.sorties, ...a.corrections].filter((l) => coches[l.employeId]) : [];
  });

  /** Lignes que l'import enregistrera : sans elles, il n'y a rien à importer. */
  protected readonly aEnregistrer = computed(() => {
    if (this.type() === 'statuts') {
      return this.confirmees().length;
    }
    if (this.type() === 'domiciliations') {
      const d = this.analyseDomiciliations();
      return d ? d.aRenseigner + (this.mettreAJour() ? d.differents : 0) : 0;
    }
    if (this.type() === 'cnss') {
      return this.analyseCnss()?.misAJour ?? 0;
    }
    const a = this.analyse();
    return a ? [...a.nouveaux, ...a.retours, ...a.misesAJour].filter((l) => this.referencesConfirmees(l) && !this.mineurEnAttente(l) && !this.doublonEnAttente(l)).length : 0;
  });

  /**
   * Pourquoi la vérification n'a rien à enregistrer. Un fichier déjà enregistré (tout « déjà à jour ») n'est pas une
   * erreur : l'assistant se termine au lieu de laisser un bouton grisé sans issue.
   */
  protected readonly rienAEnregistrer = computed<string>(() => {
    if (this.type() === 'statuts') {
      const a = this.analyseStatuts();
      if (a && a.sorties.length + a.corrections.length > 0) {
        return 'Aucune sortie cochée : cochez celles à enregistrer, ou terminez sans rien changer.';
      }
      if (a && a.dejaAJour > 0) {
        return 'Tout est déjà à jour : ces statuts sont déjà enregistrés, il n’y a rien à confirmer.';
      }
      return 'Aucune sortie à enregistrer : voyez les lignes non traitées, corrigez le fichier et choisissez-le de nouveau.';
    }
    if (this.type() === 'domiciliations') {
      const d = this.analyseDomiciliations();
      if (d && d.differents > 0 && !this.mettreAJour()) {
        return 'Seules des domiciliations différentes sont proposées : cochez « mettre à jour » pour les remplacer.';
      }
      if (d && d.inchanges > 0 && d.ignores === 0) {
        return 'Tout est déjà à jour : ces domiciliations sont déjà enregistrées.';
      }
      return 'Rien à enregistrer : voyez les lignes ignorées, corrigez le fichier (ou créez la banque) et choisissez-le de nouveau.';
    }
    if (this.type() === 'cnss') {
      const c = this.analyseCnss();
      return c && c.ignores === 0
        ? 'Tout est déjà à jour : ces déclarations sont déjà enregistrées, il n’y a rien à importer.'
        : 'Rien à enregistrer : corrigez les lignes ignorées dans le fichier et choisissez-le de nouveau.';
    }
    const a = this.analyse();
    if (a && a.nouveaux.length + a.retours.length + a.misesAJour.length > 0) {
      return 'Rien n’est confirmé : cochez ce que vous acceptez, ou terminez sans rien changer.';
    }
    if (a && a.inchanges > 0 && a.lignesIgnorees.length === 0) {
      return 'Tout est déjà à jour : ce fichier est déjà enregistré, il n’y a rien à importer.';
    }
    return 'Rien à enregistrer : corrigez les lignes ignorées dans le fichier et choisissez-le de nouveau.';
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
    this.oublierConfirmations();
    this.resultat.set(null);
    this.analyseCnss.set(null);
    this.resultatCnss.set(null);
    this.analyseDomiciliations.set(null);
    this.mettreAJour.set(false);
    this.resultatDomiciliations.set(null);
    this.analyseStatuts.set(null);
    this.coches.set({});
    this.resultatStatuts.set(null);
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
      this.analyseCnss.set(null);
      this.analyseStatuts.set(null);
      this.analyseDomiciliations.set(null);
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
    const modele: Observable<Blob> =
      type === 'cnss' ? this.service.telechargerModeleCnss() : type === 'domiciliations' ? this.service.telechargerModeleDomiciliations() : type === 'statuts' ? this.service.telechargerModeleStatuts() : this.service.telechargerModele();
    this.occupe.set(true);
    modele.pipe(finalize(() => this.occupe.set(false))).subscribe((blob) => telechargerFichier(blob, TYPES[type].modele));
  }

  /** Le modèle CNSS déjà rempli avec les employés à compléter. */
  protected telechargerACompleter(situation: SituationModeleCnss): void {
    this.occupe.set(true);
    this.service
      .telechargerModeleCnssPrerempli(situation)
      .pipe(finalize(() => this.occupe.set(false)))
      .subscribe((blob) => telechargerFichier(blob, situation === 'SORTIS' ? 'CNSS_employes_sortis_a_completer.xlsx' : 'CNSS_employes_en_poste_a_declarer.xlsx'));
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
    } else if (this.type() === 'statuts') {
      this.verifierStatuts(fichier);
    } else if (this.type() === 'domiciliations') {
      this.verifierDomiciliations(fichier);
    } else {
      this.verifierCnss(fichier);
    }
  }

  /** Lit le fichier des déclarations CNSS sans rien écrire (KAN-353). */
  private verifierCnss(fichier: File): void {
    this.occupe.set(true);
    this.analyseCnss.set(null);
    this.service
      .analyserCnss(fichier)
      .pipe(finalize(() => this.occupe.set(false)))
      .subscribe({
        next: (analyse) => {
          this.analyseCnss.set(analyse);
          this.etape.set('verification');
        },
        error: (err: { error?: { message?: string; detail?: string } }) =>
          this.erreur.set(err.error?.message ?? err.error?.detail ?? 'Le fichier n’a pas pu être lu.')
      });
  }

  private oublierConfirmations(): void {
    this.confirmerMineurs.set(false);
    this.fonctionsConfirmees.set([]);
    this.chantiersConfirmes.set([]);
    this.doublonsConfirmes.set([]);
  }

  /** Les fonctions et chantiers inconnus de la ligne sont tous confirmés : sinon l'import l'ignore. */
  private referencesConfirmees(ligne: EmployeeImportLigne): boolean {
    return (
      (!ligne.fonctionACreer || this.fonctionsConfirmees().includes(ligne.fonctionACreer)) &&
      (!ligne.chantierACreer || this.chantiersConfirmes().includes(ligne.chantierACreer))
    );
  }

  private mineurEnAttente(ligne: EmployeeImportLigne): boolean {
    return !this.confirmerMineurs() && !!this.analyse()?.mineurs.some((m) => m.numeroLigne === ligne.numeroLigne);
  }

  private doublonEnAttente(ligne: EmployeeImportLigne): boolean {
    return !this.doublonsConfirmes().includes(ligne.cin) && !!this.analyse()?.doublons.some((d) => d.numeroLigne === ligne.numeroLigne);
  }

  protected confirmerDoublon(cin: string, valeur: boolean): void {
    this.doublonsConfirmes.update((cins) => (valeur ? [...cins, cin] : cins.filter((c) => c !== cin)));
  }

  protected confirmerFonction(nom: string, valeur: boolean): void {
    this.fonctionsConfirmees.update((noms) => (valeur ? [...noms, nom] : noms.filter((n) => n !== nom)));
  }

  protected confirmerChantier(code: string, valeur: boolean): void {
    this.chantiersConfirmes.update((codes) => (valeur ? [...codes, code] : codes.filter((c) => c !== code)));
  }

  /** Lit le fichier des domiciliations sans rien écrire. */
  private verifierDomiciliations(fichier: File): void {
    this.occupe.set(true);
    this.analyseDomiciliations.set(null);
    this.service
      .analyserDomiciliations(fichier, false)
      .pipe(finalize(() => this.occupe.set(false)))
      .subscribe({
        next: (analyse) => {
          this.analyseDomiciliations.set(analyse);
          this.etape.set('verification');
        },
        error: (err: { error?: { message?: string; detail?: string } }) =>
          this.erreur.set(err.error?.message ?? err.error?.detail ?? 'Le fichier n’a pas pu être lu.')
      });
  }

  /** Lit le fichier des statuts sans rien écrire ; chaque sortie proposée est cochée d'office, à décocher au besoin. */
  private verifierStatuts(fichier: File): void {
    this.occupe.set(true);
    this.analyseStatuts.set(null);
    this.service
      .analyserStatuts(fichier)
      .pipe(finalize(() => this.occupe.set(false)))
      .subscribe({
        next: (analyse) => {
          this.analyseStatuts.set(analyse);
          this.coches.set(Object.fromEntries([...analyse.sorties, ...analyse.corrections].map((l) => [l.employeId, true])));
          this.etape.set('verification');
        },
        error: (err: { error?: { message?: string; detail?: string } }) =>
          this.erreur.set(err.error?.message ?? err.error?.detail ?? 'Le fichier n’a pas pu être lu.')
      });
  }

  /** Coche ou décoche toutes les lignes d'un groupe (confirmation en lot). */
  protected confirmerLot(lignes: EmployeeStatutLigne[], valeur: boolean): void {
    this.coches.update((coches) => ({ ...coches, ...Object.fromEntries(lignes.map((l) => [l.employeId, valeur])) }));
  }

  protected cocher(employeId: number, valeur: boolean): void {
    this.coches.update((coches) => ({ ...coches, [employeId]: valeur }));
  }

  protected moisDesSorties(): string {
    return libellePeriode(this.analyseStatuts()?.periode ?? null);
  }

  /** Lit le fichier sans rien écrire ; une erreur de fichier (en-têtes, classeur illisible) reste sur l'étape. */
  private verifier(fichier: File): void {
    this.occupe.set(true);
    this.analyse.set(null);
    this.oublierConfirmations();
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
    const statuts = this.analyseStatuts();
    if (this.type() === 'statuts' && statuts) {
      const lignes = this.confirmees().map((l) => ({ employeId: l.employeId, motif: l.motif }));
      this.service.importerStatuts(statuts.periode, lignes).subscribe({ next: (r) => (this.resultatStatuts.set(r), fin()), error: echec });
    } else if (this.type() === 'domiciliations') {
      this.service.importerDomiciliations(fichier, this.mettreAJour()).subscribe({ next: (r) => (this.resultatDomiciliations.set(r), fin()), error: echec });
    } else if (this.type() === 'cnss') {
      this.service.importerCnss(fichier).subscribe({ next: (r) => (this.resultatCnss.set(r), fin()), error: echec });
    } else {
      const confirmations = { mineurs: this.confirmerMineurs(), fonctions: [...this.fonctionsConfirmees()], chantiers: [...this.chantiersConfirmes()], doublons: [...this.doublonsConfirmes()] };
      this.service.importer(fichier, confirmations).subscribe({ next: (r) => (this.resultat.set(r), fin()), error: echec });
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
