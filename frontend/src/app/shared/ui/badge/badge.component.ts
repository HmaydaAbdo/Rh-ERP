import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { IconComponent } from '../icon/icon.component';

export type BadgeSeverity = 'success' | 'warning' | 'danger' | 'info' | 'neutral';

/** L'icône d'un état : le statut se lit aussi sans la couleur. Une information ou une valeur neutre n'en a pas d'office. */
const ICONES: Partial<Record<BadgeSeverity, string>> = { success: 'check', warning: 'triangle-alert', danger: 'circle-alert' };

/** Pastille de statut (En poste / Sorti, source, nombre de permissions…) : le sens est dans le texte, l'icône et la couleur le renforcent. */
@Component({
  selector: 'stp-badge',
  imports: [IconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class]': 'classes()' },
  template: `@if (symbole(); as nom) {<stp-icon [name]="nom" size="0.875rem" />}{{ value() }}<ng-content />`
})
export class BadgeComponent {
  readonly value = input('');
  readonly severity = input<BadgeSeverity>('neutral');
  /** Icône propre à l'état (ex. `log-out` pour « Sorti ») ; sinon celle de la sévérité. */
  readonly icon = input<string | null>(null);

  protected readonly symbole = computed(() => this.icon() ?? ICONES[this.severity()] ?? null);
  protected readonly classes = computed(() => `stp-badge stp-badge--${this.severity()}`);
}
