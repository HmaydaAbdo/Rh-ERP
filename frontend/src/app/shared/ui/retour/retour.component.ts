import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { Router, RouterLink } from '@angular/router';

import { IconComponent } from '../icon/icon.component';
import { ListesVisitees } from './listes-visitees.service';

/** Lien de retour d'une fiche ou d'un formulaire vers sa liste, telle que l'utilisateur l'a quittée (filtres, tri, page). */
@Component({
  selector: 'stp-retour',
  imports: [RouterLink, IconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<a class="app-back" [routerLink]="adresse()"><stp-icon name="arrow-left" /> {{ libelle() }}</a>`
})
export class RetourComponent {
  /** Adresse de base de la liste (ex. `/employees`). */
  readonly liste = input.required<string>();
  readonly libelle = input.required<string>();

  private readonly listes = inject(ListesVisitees);
  private readonly router = inject(Router);
  protected readonly adresse = computed(() => this.router.parseUrl(this.listes.adresse(this.liste())));
}
