import { Menu, MenuContent, MenuItem, MenuTrigger } from '@angular/aria/menu';
import { CdkConnectedOverlay, CdkOverlayOrigin, ConnectedPosition } from '@angular/cdk/overlay';
import { booleanAttribute, ChangeDetectionStrategy, Component, input, viewChild } from '@angular/core';

import { ButtonComponent, ButtonVariant } from '../button/button.directive';
import { IconComponent } from '../icon/icon.component';

/** Une action d'un menu : le libellé est le nom accessible, l'icône est décorative. */
export interface MenuAction {
  label: string;
  icon?: string;
  disabled?: boolean;
  /** Action destructrice : en rouge, à placer en dernier. */
  danger?: boolean;
  command: () => void;
}

const POSITIONS: ConnectedPosition[] = [
  { originX: 'end', originY: 'bottom', overlayX: 'end', overlayY: 'top', offsetY: 4 },
  { originX: 'end', originY: 'top', overlayX: 'end', overlayY: 'bottom', offsetY: -4 },
  { originX: 'start', originY: 'bottom', overlayX: 'start', overlayY: 'top', offsetY: 4 }
];

/**
 * Bouton qui ouvre un menu d'actions (`role="menu"`, navigation aux flèches, Échap, recherche à la frappe) — Angular Aria.
 * Sans `label`, c'est un bouton icône dont `ariaLabel` est le nom accessible.
 *
 *   <stp-menu-button label="Actions" icon="ellipsis" [items]="actions" />
 */
@Component({
  selector: 'stp-menu-button',
  imports: [Menu, MenuContent, MenuItem, MenuTrigger, CdkConnectedOverlay, CdkOverlayOrigin, ButtonComponent, IconComponent],
  templateUrl: './menu-button.component.html',
  styleUrl: './menu-button.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '(keydown)': 'isoler($event)' }
})
export class MenuButtonComponent {
  readonly items = input.required<MenuAction[]>();
  readonly label = input<string | null>(null);
  readonly ariaLabel = input<string | null>(null);
  readonly icon = input<string | null>(null);
  readonly variant = input<ButtonVariant>('secondary');
  readonly disabled = input(false, { transform: booleanAttribute });
  /** Colle le bouton au précédent (bouton scindé) : pas d'arrondi ni de bordure du côté de la jonction. */
  readonly joinPrevious = input(false, { transform: booleanAttribute });

  protected readonly positions = POSITIONS;
  protected readonly menu = viewChild<Menu<MenuAction>>(Menu);
  private readonly declencheur = viewChild(MenuTrigger);

  /** Dans une cellule de tableau, la grille ne doit pas prendre les touches du menu ouvert, ni celles qui l'ouvrent. */
  protected isoler(evenement: KeyboardEvent): void {
    if (this.declencheur()?.expanded() || ['Enter', ' '].includes(evenement.key)) {
      evenement.stopPropagation();
    }
  }

  protected select(action: MenuAction | undefined): void {
    if (action && !action.disabled) {
      action.command();
    }
  }
}
