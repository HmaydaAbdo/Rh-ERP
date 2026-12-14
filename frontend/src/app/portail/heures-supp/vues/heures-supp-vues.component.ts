import { ChangeDetectionStrategy, Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { registerFrontendTool } from '@copilotkit/angular';
import { debounceTime, finalize, Subject } from 'rxjs';

import { CollectionShellComponent, CollectionShellConfig } from '../../../shared/ui/collection-shell/collection-shell.component';
import { MenuAction } from '../../../shared/ui/menu/menu-button.component';
import { SplitButtonComponent } from '../../../shared/ui/menu/split-button.component';
import { MonthInputComponent } from '../../../shared/ui/month-input/month-input.component';
import { LazySelectComponent } from '../../../shared/ui/lazy-select/lazy-select.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DialogComponent } from '../../../shared/ui/dialog/dialog.component';
import { AuthService } from '../../../core/auth/services/auth.service';
import { ChantierReferenceService } from '../../../shared/reference-data/chantier-reference.service';
import { EquipeReferenceService } from '../../../shared/reference-data/equipe-reference.service';
import { FunctionReferenceService } from '../../../shared/reference-data/function-reference.service';
import { choixSurCarte, lireSurCarte, OPTIONS_SUR_CARTE, parametreSurCarte } from '../../chantier/sur-carte';
import { libellePeriode } from '../../paie/paie-format';
import { HeuresSuppExportMode, HeuresSuppSearchCriteria } from '../models/heures-supp.model';
import { HeuresSuppService } from '../services/heures-supp.service';
import { HeuresSuppExportEtat } from '../services/heures-supp-export-etat.service';
import { outilFiltresHeuresSupp } from './heures-supp-outils-assistant';

/** Tri affiché par défaut dans le tableau (mois décroissant) : sans le changer, le PDF reste classé par employé. */
const TRI_PAR_DEFAUT = 'periode,desc';

const CONFIG: CollectionShellConfig = {
  titre: 'Heures sup.',
  libelleVue: 'Vues des heures supplémentaires',
  vues: [
    { libelle: 'Tabulaire', icone: 'table', lien: '/heures-supp' },
    { libelle: 'Cartes', icone: 'layout-grid', lien: '/heures-supp/cartes' },
    { libelle: 'Analytique', icone: 'chart-column', lien: '/heures-supp/analytique' }
  ]
};

@Component({
  selector: 'app-heures-supp-vues',
  imports: [CollectionShellComponent, SplitButtonComponent, MonthInputComponent, LazySelectComponent, SelectComponent, ButtonComponent, DialogComponent, RouterLink],
  template: `
    <app-collection-shell [configuration]="configuration">
      <stp-split-button collection-actions label="Importer" icon="upload" moreLabel="Autres actions d’import" [items]="menuImport" [disabled]="telechargementModele()" (clicked)="ouvrirImport()" />
      <button collection-actions stp-button variant="secondary" icon="download" type="button" [disabled]="!exportPossible()" [attr.title]="exportPossible() ? null : 'Filtrez un mois pour exporter le PDF.'" (click)="ouvrirExport()">Exporter</button>
      @if (peutAjouter()) { <a collection-actions stp-button variant="primary" icon="plus" routerLink="/heures-supp/new">Ajouter une ligne</a> }
      <form collection-filters class="app-toolbar" aria-label="Filtres des heures supplémentaires" (submit)="$event.preventDefault()">
        <stp-month-input ariaLabel="Période des heures supplémentaires" [value]="mois()" (valueChange)="choisirMois($event)" />
        <input class="stp-input" type="search" placeholder="Nom &amp; prénom" aria-label="Nom et prénom" autocomplete="off" [value]="nomPrenom()" (input)="saisirTexte('nom', $event)" />
        <input class="stp-input app-toolbar__compact" type="search" placeholder="CIN" aria-label="CIN" autocomplete="off" spellcheck="false" [value]="cin()" (input)="saisirTexte('cin', $event)" />
        @if (peutLireChantier()) { <app-lazy-select ariaLabel="Chantiers" [source]="chantiers" [multiple]="true" [bulkFilterActions]="true" optionLabel="code" placeholder="Chantiers" summaryLabel="{0} chantiers" [value]="chantierIds()" (valueChange)="choisirIds('chantierIds', $event)" /> }
        @if (peutLireChantier()) { <stp-select class="app-toolbar__compact" ariaLabel="Chantier sur la carte" placeholder="Carte" [options]="optionsSurCarte" [value]="surCarte()" (valueChange)="choisirSurCarte($event)" /> }
        @if (peutLireEquipe()) { <app-lazy-select ariaLabel="Équipes" [source]="equipes" [multiple]="true" [bulkFilterActions]="true" optionLabel="libelle" placeholder="Équipes" summaryLabel="{0} équipes" [value]="equipeIds()" (valueChange)="choisirIds('equipeIds', $event)" /> }
        @if (peutLireFonction()) { <app-lazy-select ariaLabel="Fonctions" [source]="fonctions" [multiple]="true" [bulkFilterActions]="true" optionLabel="abreviation" placeholder="Fonctions" summaryLabel="{0} fonctions" [value]="fonctionIds()" (valueChange)="choisirIds('fonctionIds', $event)" /> }
        <button stp-button variant="text" icon="x" iconOnly class="app-toolbar__clear" type="button" aria-label="Effacer les filtres" title="Effacer les filtres" [disabled]="!aDesFiltres()" (click)="effacerFiltres()"></button>
      </form>
    </app-collection-shell>
    <stp-dialog header="Exporter les heures supplémentaires" width="34rem" [(open)]="exportOuvert">
      <p class="app-wizard__legende">{{ libelleExport() }}</p>
      <fieldset class="app-wizard__modes">
        <legend class="app-wizard__etiquette">Mode du PDF</legend>
        <label class="app-wizard__case"><input type="radio" name="hs-export-mode" value="signature" [checked]="modeExport() === 'signature'" (change)="modeExport.set('signature')" /><span><strong>Signature</strong> <small>Une colonne étroite, pour la direction.</small></span></label>
        <label class="app-wizard__case"><input type="radio" name="hs-export-mode" value="signature_empreinte" [checked]="modeExport() === 'signature_empreinte'" (change)="modeExport.set('signature_empreinte')" /><span><strong>Signature et empreinte</strong> <small>Une colonne plus large, avec une zone pour l’empreinte.</small></span></label>
      </fieldset>
      <p class="app-wizard__legende">Le PDF porte sur un seul mois et sur les chantiers filtrés (tous si aucun), classé par employé de A à Z, regroupé par chantier quand il y en a plusieurs.</p>
      <div stpDialogFooter>
        <button stp-button variant="secondary" type="button" (click)="exportOuvert.set(false)">Annuler</button>
        <button stp-button variant="primary" icon="download" type="button" [loading]="exportEtat.enCours()" (click)="exporterPdf()">Exporter en PDF</button>
      </div>
    </stp-dialog>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class HeuresSuppVuesComponent {
  protected readonly configuration = CONFIG;
  protected readonly mois = signal<Date | null>(null);
  protected readonly nomPrenom = signal('');
  protected readonly cin = signal('');
  protected readonly chantierIds = signal<number[]>([]);
  protected readonly surCarte = signal<boolean | null>(null);
  protected readonly optionsSurCarte = OPTIONS_SUR_CARTE;
  protected readonly equipeIds = signal<number[]>([]);
  protected readonly fonctionIds = signal<number[]>([]);
  protected readonly chantiers = inject(ChantierReferenceService);
  protected readonly equipes = inject(EquipeReferenceService);
  protected readonly fonctions = inject(FunctionReferenceService);
  protected readonly exportEtat = inject(HeuresSuppExportEtat);
  protected readonly telechargementModele = signal(false);
  protected readonly exportOuvert = signal(false);
  protected readonly modeExport = signal<HeuresSuppExportMode>('signature');
  protected readonly libelleExport = signal('');
  protected readonly menuImport: MenuAction[] = [{
    label: 'Télécharger le modèle Excel', icon: 'file-spreadsheet', command: () => this.telechargerModele()
  }];
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly service = inject(HeuresSuppService);
  private readonly auth = inject(AuthService);
  private readonly changementTexte = new Subject<void>();

  constructor() {
    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((params) => {
      const valeur = params.get('periode');
      this.mois.set(valeur && /^\d{4}-(0[1-9]|1[0-2])$/.test(valeur) ? new Date(Number(valeur.slice(0, 4)), Number(valeur.slice(5, 7)) - 1, 1) : null);
      this.nomPrenom.set(params.get('nom') ?? '');
      this.cin.set(params.get('cin') ?? '');
      this.chantierIds.set(this.lireIds(params.get('chantierIds')));
      this.surCarte.set(lireSurCarte(params.get('carte')));
      this.equipeIds.set(this.lireIds(params.get('equipeIds')));
      this.fonctionIds.set(this.lireIds(params.get('fonctionIds')));
    });
    // L'agent peut régler les filtres de cette page (outil côté navigateur, retiré avec la page) ; réservé au droit IA.
    if (this.auth.hasPermission('IA_UTILISER')) {
      registerFrontendTool(
        outilFiltresHeuresSupp((queryParams) => void this.router.navigate([], { relativeTo: this.route, queryParams, queryParamsHandling: 'merge', replaceUrl: true }))
      );
    }
    this.changementTexte.pipe(debounceTime(300), takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      void this.router.navigate([], { relativeTo: this.route, queryParams: { nom: this.nomPrenom() || null, cin: this.cin() || null, page: null }, queryParamsHandling: 'merge', replaceUrl: true });
    });
  }

  protected choisirMois(value: Date | null): void {
    const periode = value ? `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}` : null;
    void this.router.navigate([], { relativeTo: this.route, queryParams: { periode, page: null }, queryParamsHandling: 'merge', replaceUrl: true });
  }

  protected peutAjouter(): boolean { return this.auth.hasPermission('HEURES_SUP_IMPORT') && this.auth.hasPermission('PAIE_READ') && this.auth.hasPermission('EMPLOYEE_READ') && this.auth.hasPermission('CHANTIER_READ'); }
  protected peutLireChantier(): boolean { return this.auth.hasPermission('CHANTIER_READ'); }
  protected peutLireEquipe(): boolean { return this.auth.hasPermission('EQUIPE_READ'); }
  protected peutLireFonction(): boolean { return this.auth.hasPermission('FUNCTION_READ'); }
  protected aDesFiltres(): boolean { return !!(this.mois() || this.nomPrenom() || this.cin() || this.chantierIds().length || this.surCarte() !== null || this.equipeIds().length || this.fonctionIds().length); }
  protected saisirTexte(cle: 'nom' | 'cin', event: Event): void {
    const valeur = (event.target as HTMLInputElement).value.trim();
    (cle === 'nom' ? this.nomPrenom : this.cin).set(valeur);
    this.changementTexte.next();
  }
  protected choisirIds(cle: 'chantierIds' | 'equipeIds' | 'fonctionIds', value: unknown): void {
    const ids = Array.isArray(value) ? value.map(Number).filter((id) => Number.isInteger(id) && id >= 0) : [];
    (cle === 'chantierIds' ? this.chantierIds : cle === 'equipeIds' ? this.equipeIds : this.fonctionIds).set(ids);
    void this.router.navigate([], { relativeTo: this.route, queryParams: { [cle]: ids.length ? ids.join(',') : null, page: null }, queryParamsHandling: 'merge', replaceUrl: true });
  }
  protected choisirSurCarte(value: unknown): void {
    const surCarte = choixSurCarte(value);
    this.surCarte.set(surCarte);
    void this.router.navigate([], { relativeTo: this.route, queryParams: { carte: parametreSurCarte(surCarte), page: null }, queryParamsHandling: 'merge', replaceUrl: true });
  }
  protected effacerFiltres(): void {
    this.nomPrenom.set(''); this.cin.set(''); this.chantierIds.set([]); this.surCarte.set(null); this.equipeIds.set([]); this.fonctionIds.set([]); this.mois.set(null);
    void this.router.navigate([], { relativeTo: this.route, queryParams: { periode: null, nom: null, cin: null, chantierIds: null, carte: null, equipeIds: null, fonctionIds: null, page: null }, queryParamsHandling: 'merge', replaceUrl: true });
  }
  private lireIds(value: string | null): number[] { return value?.split(',').map(Number).filter((id) => Number.isInteger(id) && id >= 0) ?? []; }

  /** L'export PDF porte sur un seul mois ; le chantier est facultatif (aucun = tous les chantiers du périmètre). */
  protected exportPossible(): boolean { return this.mois() !== null; }

  /** Ouvre l'étape « mode » : rappelle le mois et les chantiers filtrés (tous, un seul par son code, ou leur nombre). */
  protected ouvrirExport(): void {
    const mois = this.mois();
    if (this.exportEtat.enCours() || !mois || !this.exportPossible()) return;
    const periode = libellePeriode(this.periodeDe(mois));
    const chantierIds = this.chantierIds();
    this.libelleExport.set(`${periode} · ${chantierIds.length === 0 ? 'tous les chantiers' : chantierIds.length === 1 ? '1 chantier' : `${chantierIds.length} chantiers`}`);
    this.exportOuvert.set(true);
    if (chantierIds.length === 1 && chantierIds[0] > 0) {
      this.chantiers.fetchById(chantierIds[0]).subscribe((chantier) => this.libelleExport.set(`${periode} · ${chantier.code}`));
    }
  }

  private periodeDe(mois: Date): string { return `${mois.getFullYear()}-${String(mois.getMonth() + 1).padStart(2, '0')}`; }

  /** Exporte en PDF le mois et les chantiers filtrés (tous si aucun) ; le tri est celui du tableau s'il a été changé, sinon l'employé de A à Z. */
  protected exporterPdf(): void {
    const mois = this.mois();
    if (this.exportEtat.enCours() || !mois || !this.exportPossible()) return;
    const periode = this.periodeDe(mois);
    const criteres: HeuresSuppSearchCriteria = {
      periode, chantierIds: this.chantierIds().length ? this.chantierIds() : undefined, equipeIds: this.equipeIds().length ? this.equipeIds() : undefined,
      fonctionIds: this.fonctionIds().length ? this.fonctionIds() : undefined, nomPrenom: this.nomPrenom() || undefined, cin: this.cin() || undefined
    };
    const tri = this.exportEtat.tri();
    this.exportEtat.enCours.set(true);
    this.service.exporterPdf(criteres, tri === TRI_PAR_DEFAUT ? undefined : tri, this.modeExport()).pipe(finalize(() => this.exportEtat.enCours.set(false))).subscribe((blob) => {
      this.exportOuvert.set(false);
      const url = window.URL.createObjectURL(blob);
      const lien = document.createElement('a');
      lien.href = url;
      lien.download = `Heures_supplementaires_${periode}.pdf`;
      lien.click();
      window.URL.revokeObjectURL(url);
    });
  }

  protected ouvrirImport(): void {
    void this.router.navigate(['/heures-supp/import']);
  }

  private telechargerModele(): void {
    if (this.telechargementModele()) return;
    this.telechargementModele.set(true);
    this.service.telechargerModele().pipe(finalize(() => this.telechargementModele.set(false))).subscribe((blob) => {
      const url = window.URL.createObjectURL(blob);
      const lien = document.createElement('a');
      lien.href = url;
      lien.download = 'Modele_Heures_Supplementaires.xlsx';
      lien.click();
      window.URL.revokeObjectURL(url);
    });
  }
}
