import { ChangeDetectionStrategy, Component, computed, effect, inject, input, linkedSignal, output, signal, untracked } from '@angular/core';
import { debounce, form, FormField, FormRoot } from '@angular/forms/signals';

import { LazySelectComponent } from '../../../shared/ui/lazy-select/lazy-select.component';
import { ChantierReferenceService } from '../../../shared/reference-data/chantier-reference.service';
import { EquipeReferenceService } from '../../../shared/reference-data/equipe-reference.service';
import { BanqueReferenceService } from '../../../shared/reference-data/banque-reference.service';
import { FunctionReferenceService } from '../../../shared/reference-data/function-reference.service';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { OPTIONS_SUR_CARTE } from '../../chantier/sur-carte';
import { EmployeeDroits } from '../models/employee-droits';
import { STATUT_EMPLOYE_OPTIONS } from '../models/employee-statut';
import { AUCUN_FILTRE, depuisSaisie, EmployeeFiltres, memesFiltres, SaisieFiltres, versSaisie } from './employee-filtres';

const DEBOUNCE_RECHERCHE_MS = 300;

/**
 * Barre de filtres commune aux vues des employés : un champ « Nom ou CIN », les chantiers, fonctions, équipes et le statut ; la
 * présence sur la carte et la banque, moins utilisées, sont derrière « Plus de filtres » (sur téléphone, tout est derrière
 * « Filtres »). Le composant n'a pas d'état propre au-delà de ce qu'il affiche : la valeur vient de la page (`value`, l'URL),
 * chaque changement est émis (`valueChange`, la saisie de texte après un court délai) et c'est la page qui le met dans l'URL.
 */
@Component({
  selector: 'app-employee-filtres',
  imports: [FormField, FormRoot, LazySelectComponent, SelectComponent, ButtonComponent, IconComponent],
  template: `
    <form [formRoot]="formulaire" class="app-toolbar">
      <div class="app-toolbar__search">
        <stp-icon name="search" />
        <input class="stp-input" type="text" [formField]="formulaire.recherche" aria-label="Nom ou CIN" autocomplete="off" spellcheck="false" placeholder="Nom ou CIN" />
      </div>

      <button
        stp-button
        class="app-toolbar__toggle"
        variant="secondary"
        icon="sliders-horizontal"
        type="button"
        aria-controls="employes-filtres employes-plus"
        [attr.aria-expanded]="ouvert()"
        (click)="ouvert.set(!ouvert())"
      >
        Filtres
        @if (nombreRepliesTelephone() > 0) {
          <span class="app-toolbar__badge">{{ nombreRepliesTelephone() }}</span>
        }
      </button>

      <div id="employes-filtres" class="app-toolbar__secondary" [class.app-toolbar__secondary--open]="ouvert()">
        <app-lazy-select
          [formField]="formulaire.chantierIds"
          [multiple]="true"
          [bulkFilterActions]="true"
          [source]="chantierReferenceService"
          optionLabel="code"
          ariaLabel="Chantier"
          placeholder="Chantier"
        ></app-lazy-select>

        <app-lazy-select
          [formField]="formulaire.fonctionIds"
          [multiple]="true"
          [bulkFilterActions]="true"
          [source]="functionReferenceService"
          optionLabel="abreviation"
          ariaLabel="Fonction"
          placeholder="Fonction"
        ></app-lazy-select>

        <app-lazy-select
          [formField]="formulaire.equipeIds"
          [multiple]="true"
          [bulkFilterActions]="true"
          [source]="equipeReferenceService"
          optionLabel="libelle"
          ariaLabel="Équipe"
          placeholder="Équipe"
        ></app-lazy-select>

        @if (avecStatut()) {
          <stp-select [formField]="formulaire.statut" [options]="statutOptions" ariaLabel="Statut" placeholder="Statut"></stp-select>
        }
      </div>

      <button
        stp-button
        class="app-toolbar__bureau"
        variant="text"
        icon="sliders-horizontal"
        type="button"
        aria-controls="employes-plus"
        [attr.aria-expanded]="ouvert()"
        (click)="ouvert.set(!ouvert())"
      >
        <span class="app-toolbar__bureau-texte">Plus de filtres</span>
        @if (nombreReplies() > 0) {
          <span class="app-toolbar__badge">{{ nombreReplies() }}</span>
        }
      </button>
      @if (filtre()) {
        <button stp-button variant="text" icon="x" class="app-toolbar__clear" type="button" (click)="reinitialiser()">Réinitialiser</button>
      }

      <div id="employes-plus" class="app-toolbar__more" [hidden]="!ouvert()">
        <stp-select [formField]="formulaire.surCarte" [options]="optionsSurCarte" ariaLabel="Chantier sur la carte" placeholder="Carte"></stp-select>
        @if (voitBanque()) {
          <app-lazy-select
            [formField]="formulaire.banqueIds"
            [multiple]="true"
            [bulkFilterActions]="true"
            [source]="banqueReferenceService"
            optionLabel="sigle"
            ariaLabel="Banque"
            placeholder="Banque"
          ></app-lazy-select>
        }
      </div>
    </form>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class EmployeeFiltresComponent {
  protected readonly functionReferenceService = inject(FunctionReferenceService);
  protected readonly chantierReferenceService = inject(ChantierReferenceService);
  protected readonly equipeReferenceService = inject(EquipeReferenceService);
  protected readonly banqueReferenceService = inject(BanqueReferenceService);

  /** Les filtres affichés : ils viennent de la page (l'URL), le composant les émet à chaque changement (`valueChange`). */
  readonly value = input<EmployeeFiltres>(AUCUN_FILTRE);
  readonly valueChange = output<EmployeeFiltres>();
  /** Faux pour les écrans de mouvements du mois (sorties, entrants) : le statut courant n'y filtre rien. */
  readonly avecStatut = input(true);

  protected readonly statutOptions = STATUT_EMPLOYE_OPTIONS;
  protected readonly optionsSurCarte = OPTIONS_SUR_CARTE;
  protected readonly voitBanque = inject(EmployeeDroits).voitBanque;

  /** Filtres repliés, montrés : « Plus de filtres » sur grand écran, tous les filtres sur téléphone. */
  protected readonly ouvert = signal(false);

  /**
   * La saisie courante : celle de la page, tant que l'utilisateur n'a rien changé. Quand la page renvoie les mêmes filtres (écho de
   * l'URL), le texte tapé est gardé tel quel : une espace en fin de mot n'est pas retirée pendant la frappe.
   */
  private readonly courant = linkedSignal<EmployeeFiltres, SaisieFiltres>({
    source: this.value,
    computation: (filtres, precedent) => (precedent && memesFiltres(depuisSaisie(precedent.value), filtres) ? precedent.value : versSaisie(filtres))
  });

  protected readonly nombreReplies = computed(() => (this.courant().surCarte !== null ? 1 : 0) + (this.courant().banqueIds.length > 0 ? 1 : 0));
  protected readonly nombreRepliesTelephone = computed(() => {
    const { chantierIds, fonctionIds, equipeIds, statut } = this.courant();
    return this.nombreReplies() + [chantierIds, fonctionIds, equipeIds].filter((ids) => ids.length > 0).length + (this.avecStatut() && statut !== null ? 1 : 0);
  });
  protected readonly filtre = computed(() => !memesFiltres(depuisSaisie(this.courant()), AUCUN_FILTRE));

  /** Le formulaire édite directement la saisie courante : le texte n'y arrive qu'après un court délai. */
  protected readonly formulaire = form(this.courant, (chemin) => {
    debounce(chemin.recherche, DEBOUNCE_RECHERCHE_MS);
  });

  constructor() {
    // Un champ modifié par l'utilisateur change la saisie courante : la page en est prévenue (pas l'écho de sa propre valeur).
    effect(() => {
      const filtres = depuisSaisie(this.courant());
      untracked(() => {
        if (!memesFiltres(filtres, this.value())) {
          this.valueChange.emit(filtres);
        }
      });
    });
  }

  protected reinitialiser(): void {
    this.formulaire().reset(versSaisie(AUCUN_FILTRE));
  }
}
