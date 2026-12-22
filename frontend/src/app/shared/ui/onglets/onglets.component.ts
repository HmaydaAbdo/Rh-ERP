import { NgTemplateOutlet } from '@angular/common';
import { Tab, TabContent, TabList, TabPanel, Tabs } from '@angular/aria/tabs';
import { ChangeDetectionStrategy, Component, computed, contentChildren, Directive, inject, input, model, TemplateRef } from '@angular/core';

/** Un onglet : `<ng-template stpOnglet="paie" libelle="Paie">…</ng-template>`. Son contenu n'est créé qu'à sa première ouverture. */
@Directive({ selector: 'ng-template[stpOnglet]' })
export class OngletDirective {
  readonly id = input.required<string>({ alias: 'stpOnglet' });
  readonly libelle = input.required<string>();
  readonly template = inject(TemplateRef);
}

/**
 * Onglets d'une fiche, bâtis sur Angular Aria (`tablist`, flèches, Début/Fin). `actif` est liable en double sens pour garder
 * l'onglet dans l'URL ; un identifiant inconnu (droit retiré, lien ancien) ouvre le premier onglet.
 */
@Component({
  selector: 'stp-onglets',
  imports: [Tabs, TabList, Tab, TabPanel, TabContent, NgTemplateOutlet],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div ngTabs>
      <div ngTabList class="onglets__liste" [selectedTab]="courant()" (selectedTabChange)="choisir($event)" [attr.aria-label]="label()">
        @for (onglet of onglets(); track onglet.id()) {
          <button type="button" ngTab class="onglets__onglet" [value]="onglet.id()">{{ onglet.libelle() }}</button>
        }
      </div>
      @for (onglet of onglets(); track onglet.id()) {
        <div ngTabPanel class="onglets__panneau" [value]="onglet.id()" [preserveContent]="true" [hidden]="onglet.id() !== courant()">
          <ng-template ngTabContent><ng-container [ngTemplateOutlet]="onglet.template" /></ng-template>
        </div>
      }
    </div>
  `,
  styles: `
    :host {
      display: block;
      min-width: 0;
    }

    .onglets__liste {
      display: flex;
      gap: var(--space-xs);
      overflow-x: auto;
      border-bottom: 1px solid var(--color-border);
      scrollbar-width: none;
    }

    .onglets__onglet {
      flex: none;
      min-height: var(--control-height);
      padding: 0 var(--space-sm-md);
      border: 0;
      border-bottom: 2px solid transparent;
      background: none;
      color: var(--color-text-muted);
      font: inherit;
      font-size: var(--text-base);
      font-weight: 500;
      cursor: pointer;
      transition: color var(--duration-fast), border-color var(--duration-fast);
    }

    .onglets__onglet:hover {
      color: var(--color-text);
    }

    .onglets__onglet[aria-selected='true'] {
      border-bottom-color: var(--color-primary);
      color: var(--color-primary);
      font-weight: 600;
    }

    .onglets__onglet:focus-visible {
      outline-offset: -2px;
    }

    .onglets__panneau {
      padding-top: var(--space-md);
    }

    .onglets__panneau[hidden] {
      display: none;
    }
  `
})
export class OngletsComponent {
  readonly label = input.required<string>();
  readonly actif = model<string | null>(null);

  protected readonly onglets = contentChildren(OngletDirective);
  protected readonly courant = computed(() => {
    const ids = this.onglets().map((o) => o.id());
    const actif = this.actif();
    return actif !== null && ids.includes(actif) ? actif : ids[0];
  });

  protected choisir(id: string | undefined): void {
    if (id !== undefined && id !== this.courant()) {
      this.actif.set(id);
    }
  }
}
