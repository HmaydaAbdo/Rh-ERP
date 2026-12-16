import { ChangeDetectionStrategy, Component, effect, input, linkedSignal, output, untracked } from '@angular/core';
import { debounce, form, FormField, FormRoot } from '@angular/forms/signals';

import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { AUCUN_FILTRE_BANQUE, BanqueFiltres, memesFiltresBanque } from './banque-filtres';

@Component({
  selector: 'app-banque-filtres',
  imports: [FormField, FormRoot, ButtonComponent],
  template: `
    <form [formRoot]="formulaire" class="app-toolbar">
      <input class="stp-input" type="search" [formField]="formulaire.recherche" aria-label="Nom ou sigle de la banque" autocomplete="off" placeholder="Nom ou sigle" />
      <button stp-button variant="text" icon="x" class="app-toolbar__clear" type="button" (click)="reinitialiser()">Réinitialiser</button>
    </form>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class BanqueFiltresComponent {
  readonly value = input<BanqueFiltres>(AUCUN_FILTRE_BANQUE);
  readonly valueChange = output<BanqueFiltres>();

  private readonly courant = linkedSignal(() => this.value());
  protected readonly formulaire = form(this.courant, (chemin) => {
    debounce(chemin.recherche, 300);
  });

  constructor() {
    effect(() => {
      const filtres = this.courant();
      untracked(() => {
        if (!memesFiltresBanque(filtres, this.value())) this.valueChange.emit(filtres);
      });
    });
  }

  protected reinitialiser(): void {
    this.formulaire().reset({ ...AUCUN_FILTRE_BANQUE });
  }
}
