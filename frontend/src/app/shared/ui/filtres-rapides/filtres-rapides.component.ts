import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';

/** Un dossier à ouvrir d'un clic : `total` est le nombre de lignes, ou `null` tant qu'il n'est pas connu. */
export interface FiltreRapide {
  readonly id: string;
  readonly libelle: string;
  readonly total: number | null;
}

/**
 * Filtres rapides d'une collection : des pastilles avec leur nombre, une seule active à la fois. Elles disent ce qui reste à
 * traiter avant même d'ouvrir un filtre. Le domaine fournit les dossiers (selon les droits) et applique le choix.
 */
@Component({
  selector: 'stp-filtres-rapides',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="filtres-rapides" role="group" [attr.aria-label]="label()">
      @for (filtre of filtres(); track filtre.id) {
        <button type="button" class="filtres-rapides__pastille" [attr.aria-pressed]="filtre.id === actif()" (click)="choisi.emit(filtre.id)">
          {{ filtre.libelle }}
          @if (filtre.total !== null) {
            <span class="filtres-rapides__total">{{ filtre.total }}</span>
          }
        </button>
      }
    </div>
  `,
  styles: `
    :host {
      display: block;
      min-width: 0;
      margin-bottom: var(--space-sm);
    }

    .filtres-rapides {
      display: flex;
      flex-wrap: wrap;
      gap: var(--space-xs);
    }

    .filtres-rapides__pastille {
      display: inline-flex;
      flex: none;
      align-items: center;
      gap: var(--space-xs);
      min-height: 1.875rem;
      padding: 0 var(--space-sm-md);
      border: 1px solid var(--color-border-strong);
      border-radius: var(--radius-pill);
      background: var(--color-surface);
      color: var(--color-text);
      font: inherit;
      font-size: var(--text-sm);
      cursor: pointer;
      transition: background-color var(--duration-fast), border-color var(--duration-fast);
    }

    .filtres-rapides__pastille:hover {
      background: var(--color-surface-alt);
    }

    .filtres-rapides__pastille[aria-pressed='true'] {
      border-color: var(--color-primary);
      background: var(--color-primary-soft);
      color: var(--color-primary);
      font-weight: 600;
    }

    .filtres-rapides__total {
      font-variant-numeric: tabular-nums;
      font-weight: 600;
    }

    @media (max-width: 767px) {
      /* Une seule ligne qui défile : les dossiers ne repoussent pas la liste sous l'écran. */
      .filtres-rapides {
        flex-wrap: nowrap;
        margin-inline: calc(-1 * var(--space-md));
        padding-inline: var(--space-md);
        overflow-x: auto;
        scrollbar-width: none;
      }

      .filtres-rapides__pastille {
        min-height: 2.75rem;
      }
    }
  `
})
export class FiltresRapidesComponent {
  readonly label = input.required<string>();
  readonly filtres = input.required<readonly FiltreRapide[]>();
  readonly actif = input<string | null>(null);
  readonly choisi = output<string>();
}
