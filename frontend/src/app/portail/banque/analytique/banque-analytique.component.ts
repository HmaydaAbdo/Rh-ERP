import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

import { AnalytiquePerimetreComponent } from '../../perimetre/analytique/analytique-perimetre.component';
import { moduleBanque } from '../banque-module';
import { BanqueService } from '../services/banque.service';

/** Vue Analytique des banques : le tableau de bord graphique est partagé par tous les modules (voir `portail/perimetre/`). */
@Component({
  selector: 'app-banque-analytique',
  imports: [AnalytiquePerimetreComponent],
  template: '<app-analytique-perimetre [module]="module" />',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class BanqueAnalytiqueComponent {
  protected readonly module = moduleBanque(inject(BanqueService));
}
