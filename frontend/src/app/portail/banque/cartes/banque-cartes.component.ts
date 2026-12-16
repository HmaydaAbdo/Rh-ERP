import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

import { CartesPerimetreComponent } from '../../perimetre/cartes/cartes-perimetre.component';
import { moduleBanque } from '../banque-module';
import { BanqueService } from '../services/banque.service';

/** Vue Cartes des banques : la hiérarchie Banque → Chantier → Équipe est configurée par le domaine. */
@Component({
  selector: 'app-banque-cartes',
  imports: [CartesPerimetreComponent],
  template: '<app-cartes-perimetre [module]="module" />',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class BanqueCartesComponent {
  protected readonly module = moduleBanque(inject(BanqueService));
}
