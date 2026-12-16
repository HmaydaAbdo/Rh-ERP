import { ChangeDetectionStrategy, Component, computed, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import { AuthService } from '../../../core/auth/services/auth.service';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { CollectionShellComponent, CollectionShellConfig } from '../../../shared/ui/collection-shell/collection-shell.component';
import { AUCUN_FILTRE_BANQUE, BanqueFiltres, lireFiltresBanque, versParametresBanque } from '../filtres/banque-filtres';
import { BanqueFiltresComponent } from '../filtres/banque-filtres.component';

/** Les trois vues des banques, dans l'ordre des onglets (voir `banque.routes.ts`). */
const CONFIGURATION_BANQUE: CollectionShellConfig = {
  titre: 'Banques',
  libelleVue: 'Vues des banques',
  vues: [
    { libelle: 'Tabulaire', icone: 'table', lien: '/banks' },
    { libelle: 'Cartes', icone: 'layout-grid', lien: '/banks/cartes' },
    { libelle: 'Analytique', icone: 'chart-column', lien: '/banks/analytique' }
  ]
};

/**
 * Coque des trois vues des banques : le titre, les onglets, le bouton Nouvelle banque et la barre de filtres, une seule
 * fois pour toutes les vues. Le filtre est dans l'URL : la barre l'écrit, chaque vue le lit.
 */
@Component({
  selector: 'app-banque-vues',
  imports: [CollectionShellComponent, BanqueFiltresComponent, ButtonComponent, RouterLink],
  template: `
    <app-collection-shell [configuration]="configuration">
      <div collection-actions class="app-page__actions app-page__actions--liste">
        @if (canWrite()) {
          <a stp-button icon="plus" routerLink="/banks/new">Nouvelle banque</a>
        }
      </div>
      <app-banque-filtres collection-filters [value]="filtres()" (valueChange)="appliquer($event)"></app-banque-filtres>
    </app-collection-shell>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class BanqueVuesComponent {
  protected readonly configuration = CONFIGURATION_BANQUE;
  protected readonly filtres = signal<BanqueFiltres>(AUCUN_FILTRE_BANQUE);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly auth = inject(AuthService);
  protected readonly canWrite = computed(() => this.auth.hasPermission('BANQUE_WRITE'));

  constructor() {
    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((params) => this.filtres.set(lireFiltresBanque(params)));
  }

  protected appliquer(filtres: BanqueFiltres): void {
    void this.router.navigate([], { replaceUrl: true, queryParams: { ...versParametresBanque(filtres), page: null }, queryParamsHandling: 'merge' });
  }
}
