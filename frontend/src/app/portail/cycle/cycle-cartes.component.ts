import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

import { MouvementCartesComponent } from '../mouvement/cartes/mouvement-cartes.component';
import { CycleEtat, TEXTES_CYCLES } from './cycle-etat';

/** Vue Cartes des cycles d'emploi : les périodes regroupées par chantier, équipe, fonction ou situation. */
@Component({
  selector: 'app-cycle-cartes',
  imports: [MouvementCartesComponent],
  template: `<app-mouvement-cartes
    [lignes]="etat.lignes()"
    [chargement]="etat.resultat.isLoading()"
    [textes]="textes"
    route="/cycles"
    cleCategorie="situation"
    libelleUnite="Périodes"
    libelleCategorie="Situation"
  />`,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class CycleCartesComponent {
  protected readonly etat = inject(CycleEtat);
  protected readonly textes = TEXTES_CYCLES;
}
