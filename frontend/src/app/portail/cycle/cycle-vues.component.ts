import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { registerFrontendTool } from '@copilotkit/angular';

import { AuthService } from '../../core/auth/services/auth.service';
import { ButtonComponent } from '../../shared/ui/button/button.directive';
import { CollectionShellComponent, CollectionShellConfig } from '../../shared/ui/collection-shell/collection-shell.component';
import { MessageComponent } from '../../shared/ui/message/message.component';
import { SelectComponent } from '../../shared/ui/select/select.component';
import { EmployeeFiltres } from '../employee/filtres/employee-filtres';
import { EmployeeDroits } from '../employee/models/employee-droits';
import { EmployeeFiltresComponent } from '../employee/filtres/employee-filtres.component';
import { CycleEtat } from './cycle-etat';
import { outilFiltresCycles } from './cycle-outils-assistant';
import { SITUATIONS, SituationPeriode } from './cycle.model';

const CONFIGURATION_CYCLES: CollectionShellConfig = {
  titre: 'Cycles d’emploi',
  libelleVue: 'Vues des cycles d’emploi',
  vues: [
    { libelle: 'Tabulaire', icone: 'table', lien: '/cycles' },
    { libelle: 'Cartes', icone: 'layout-grid', lien: '/cycles/cartes' },
    { libelle: 'Analytique', icone: 'chart-column', lien: '/cycles/analytique' }
  ]
};

/**
 * Écran Cycles d'emploi (KAN-339) : coque des trois vues. Titre, onglets, filtres (dans l'URL) et export Excel, une seule fois pour
 * toutes les vues ; les périodes sont calculées par le serveur et chargées par `CycleEtat`. Aucun montant.
 */
@Component({
  selector: 'app-cycle-vues',
  imports: [ButtonComponent, CollectionShellComponent, EmployeeFiltresComponent, MessageComponent, SelectComponent],
  providers: [CycleEtat],
  template: `
    <app-collection-shell [configuration]="configuration">
      <div collection-actions>
        @if (peutExporter) {
          <button stp-button variant="secondary" icon="download" type="button" [loading]="etat.exportEnCours()" (click)="etat.exporter()">Exporter en Excel</button>
        }
      </div>
      <div collection-filters>
        <div class="app-toolbar" role="group" aria-label="Filtres des périodes">
          <stp-select [value]="etat.filtres().situation" (valueChange)="changerSituation($event)" [options]="situations" ariaLabel="Situation" placeholder="Situation"></stp-select>
          <label class="app-check">
            <input type="checkbox" class="stp-checkbox" [checked]="etat.filtres().reembauches" (change)="changerReembauches($event)" />
            <span>Réembauchés seulement</span>
          </label>
          @if (voitCnss()) {
            <label class="app-check">
              <input type="checkbox" class="stp-checkbox" [checked]="etat.filtres().datesCnssACompleter" (change)="changerDatesCnss($event)" />
              <span>Dates CNSS à compléter</span>
            </label>
          }
        </div>
        <app-employee-filtres [value]="etat.filtres().employes" [avecStatut]="false" (valueChange)="changerEmployes($event)"></app-employee-filtres>
        @if (etat.resultat.error()) {
          <stp-message severity="error" text="Impossible de charger les cycles d’emploi.">
            <button stp-button variant="text" type="button" (click)="etat.resultat.reload()">Réessayer</button>
          </stp-message>
        }
      </div>
    </app-collection-shell>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class CycleVuesComponent {
  protected readonly configuration = CONFIGURATION_CYCLES;
  protected readonly etat = inject(CycleEtat);
  protected readonly voitCnss = inject(EmployeeDroits).voitCnss;
  private readonly auth = inject(AuthService);
  protected readonly peutExporter = this.auth.hasPermission('CYCLE_EXPORT');
  protected readonly situations = Object.entries(SITUATIONS).map(([value, { libelle }]) => ({ value: value as SituationPeriode, label: libelle }));

  constructor() {
    // L'agent peut régler les filtres de cette page (outil côté navigateur, retiré avec la page) ; réservé au droit IA.
    if (this.auth.hasPermission('IA_UTILISER')) {
      registerFrontendTool(outilFiltresCycles(() => this.etat.filtres(), (filtres) => this.etat.appliquer(filtres)));
    }
  }

  protected changerSituation(valeur: unknown): void {
    this.etat.appliquer({ ...this.etat.filtres(), situation: typeof valeur === 'string' && valeur in SITUATIONS ? (valeur as SituationPeriode) : null });
  }

  protected changerReembauches(evenement: Event): void {
    this.etat.appliquer({ ...this.etat.filtres(), reembauches: (evenement.target as HTMLInputElement).checked });
  }

  protected changerDatesCnss(evenement: Event): void {
    this.etat.appliquer({ ...this.etat.filtres(), datesCnssACompleter: (evenement.target as HTMLInputElement).checked });
  }

  protected changerEmployes(employes: EmployeeFiltres): void {
    this.etat.appliquer({ ...this.etat.filtres(), employes });
  }
}
