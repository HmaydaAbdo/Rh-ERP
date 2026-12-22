import { ChangeDetectionStrategy, Component, computed, effect, inject, input, linkedSignal, output, signal, untracked } from '@angular/core';
import { debounce, form, FormField, FormRoot } from '@angular/forms/signals';
import { CdkConnectedOverlay, CdkOverlayOrigin, ConnectedPosition } from '@angular/cdk/overlay';
import { AuthService } from '../../../core/auth/services/auth.service';
import { LazySelectComponent } from '../../../shared/ui/lazy-select/lazy-select.component';
import { LazySelectSource } from '../../../shared/ui/lazy-select/lazy-select.model';
import { MonthPickerComponent } from '../../../shared/ui/month-picker/month-picker.component';
import { ChantierReference } from '../../../shared/reference-data/chantier-reference.model';
import { ChantierReferenceService } from '../../../shared/reference-data/chantier-reference.service';
import { EquipeReference } from '../../../shared/reference-data/equipe-reference.model';
import { EquipeReferenceService } from '../../../shared/reference-data/equipe-reference.service';
import { FunctionReferenceService } from '../../../shared/reference-data/function-reference.service';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { IconComponent } from '../../../shared/ui/icon/icon.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { OPTIONS_SUR_CARTE } from '../../chantier/sur-carte';
import { libellePeriode } from '../paie-format';
import { PaieService } from '../services/paie.service';
import { PaieChantierOptionSource, PaieEquipeOptionSource } from '../services/paie-option.sources';
import { AUCUN_FILTRE, depuisSaisie, memesFiltres, PaieFiltres, SaisieFiltres, versSaisie } from './paie-filtres';

const DEBOUNCE_RECHERCHE_MS = 300;

/**
 * Barre de filtres commune aux trois vues de la paie : le mois (flèches vers le mois précédent ou suivant qui contient de la paie,
 * grille de mois dans un panneau), un champ « Nom ou CIN », les chantiers et les équipes ; la fonction et la présence sur la carte,
 * moins utilisées, sont derrière « Plus de filtres » (sur téléphone, tout sauf le mois et la recherche est derrière « Filtres »).
 * Dans les Cartes, le fil de navigation est celui des vues partagées (voir `portail/perimetre/`).
 *
 * **Cascade** : avec un mois, les chantiers proposés sont ceux qui ont de la paie ce mois-là ; avec des chantiers choisis,
 * les équipes proposées sont celles de ces chantiers ce mois-là. Sans mois, les listes complètes du référentiel.
 *
 * Le composant n'a pas d'état propre au-delà de ce qu'il affiche : la valeur vient de l'extérieur (`value`), chaque
 * changement est émis (`valueChange`, la saisie de texte après un court délai) et c'est la page qui le met dans l'URL.
 */
@Component({
  selector: 'app-paie-filtres',
  imports: [FormField, FormRoot, CdkConnectedOverlay, CdkOverlayOrigin, MonthPickerComponent, LazySelectComponent, SelectComponent, IconComponent, ButtonComponent],
  templateUrl: './paie-filtres.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class PaieFiltresComponent {
  private readonly paieService = inject(PaieService);
  private readonly authService = inject(AuthService);

  protected readonly chantierReferenceService = inject(ChantierReferenceService);
  protected readonly functionReferenceService = inject(FunctionReferenceService);
  protected readonly equipeReferenceService = inject(EquipeReferenceService);

  /** Un sélecteur appelle la route de recherche de son référentiel : sans la permission de lecture correspondante, il
   * recevrait un refus (403) à chaque ouverture — il n'est donc pas proposé (conventions/security.md, « Journal de sécurité »). */
  protected readonly optionsSurCarte = OPTIONS_SUR_CARTE;
  protected readonly peutChoisirChantiers = computed(() => this.authService.hasPermission('CHANTIER_READ'));
  protected readonly peutChoisirEquipes = computed(() => this.authService.hasPermission('EQUIPE_READ'));
  protected readonly peutChoisirFonctions = computed(() => this.authService.hasPermission('FUNCTION_READ'));

  /** Mois qui contiennent de la paie, du plus récent au plus ancien. */
  readonly periodes = input<string[]>([]);
  /** Vrai en analytique : un mois est indispensable, on ne propose donc pas de l'effacer. */
  readonly moisRequis = input(false);
  /** Les filtres affichés : ils viennent de la page (l'URL), le composant les émet à chaque changement (`valueChange`). */
  readonly value = input<PaieFiltres>(AUCUN_FILTRE);
  readonly valueChange = output<PaieFiltres>();

  protected readonly disponibles = computed(() => this.periodes());
  protected readonly moisObligatoire = computed(() => this.moisRequis());
  /**
   * La saisie courante : celle de la page, tant que l'utilisateur n'a rien changé. Quand la page renvoie les mêmes filtres (écho de
   * l'URL), le texte tapé est gardé tel quel : une espace en fin de mot n'est pas retirée pendant la frappe.
   */
  protected readonly courant = linkedSignal<PaieFiltres, SaisieFiltres>({
    source: this.value,
    computation: (filtres, precedent) => (precedent && memesFiltres(depuisSaisie(precedent.value), filtres) ? precedent.value : versSaisie(filtres))
  });
  protected readonly panneauMoisOuvert = signal(false);
  protected readonly positions: ConnectedPosition[] = [
    { originX: 'start', originY: 'bottom', overlayX: 'start', overlayY: 'top', offsetY: 4 },
    { originX: 'start', originY: 'top', overlayX: 'start', overlayY: 'bottom', offsetY: -4 }
  ];
  /** Filtres repliés, montrés : « Plus de filtres » sur grand écran, tous les filtres sur téléphone. */
  protected readonly ouvert = signal(false);
  protected readonly aDesFiltresReplies = computed(() => this.peutChoisirFonctions() || this.peutChoisirChantiers());

  /** Le formulaire édite directement la saisie courante : le texte n'y arrive qu'après un court délai. */
  protected readonly formulaire = form(this.courant, (chemin) => {
    debounce(chemin.recherche, DEBOUNCE_RECHERCHE_MS);
  });

  protected readonly periode = computed(() => this.courant().periode);
  protected readonly libelle = computed(() => libellePeriode(this.periode()) || (this.moisObligatoire() ? 'Choisir un mois' : 'Tous les mois'));
  protected readonly plusRecent = computed(() => this.voisin(-1));
  protected readonly plusAncien = computed(() => this.voisin(1));

  /** Il y a quelque chose à réinitialiser : le mois ne compte pas quand il est indispensable, puisqu'il reste. */
  protected readonly filtre = computed(() => !memesFiltres(depuisSaisie(this.courant()), this.sansFiltre()));

  protected readonly nombreReplies = computed(() => (this.courant().surCarte !== null ? 1 : 0) + (this.courant().fonctionIds.length > 0 ? 1 : 0));
  protected readonly nombreRepliesTelephone = computed(
    () => this.nombreReplies() + (this.courant().chantierIds.length > 0 ? 1 : 0) + (this.courant().equipeIds.length > 0 ? 1 : 0)
  );

  /** Les sources sont dans un tableau d'un élément pour que `@for … track` recrée le sélecteur quand la source change. */
  protected readonly sourcesChantiers = computed<LazySelectSource<ChantierReference>[]>(() => {
    const periode = this.periode();
    if (!periode) {
      return [this.chantierReferenceService];
    }
    return [new PaieChantierOptionSource(this.paieService, this.chantierReferenceService, periode)];
  });

  protected readonly sourcesEquipes = computed<LazySelectSource<EquipeReference>[]>(() => {
    const { periode, chantierIds } = this.courant();
    return [new PaieEquipeOptionSource(this.paieService, this.equipeReferenceService, periode, [...chantierIds])];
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

  /** Choisit un mois ; `null` revient à « tous les mois ». Les choix qui dépendaient de l'ancien mois restent : on les voit. */
  protected choisir(periode: string | null): void {
    this.courant.update((saisie) => ({ ...saisie, periode }));
  }

  protected reinitialiser(): void {
    this.formulaire().reset(versSaisie(this.sansFiltre()));
  }

  protected surToucheMois(event: KeyboardEvent): void {
    if (event.key === 'Escape') {
      this.panneauMoisOuvert.set(false);
    }
  }

  private sansFiltre(): PaieFiltres {
    return { ...AUCUN_FILTRE, periode: this.moisObligatoire() ? this.periode() : null };
  }

  /** Le mois contigu dans la liste des mois disponibles (`decalage` 1 : plus ancien, -1 : plus récent), ou `null`. */
  private voisin(decalage: number): string | null {
    const periodes = this.disponibles();
    const indice = periodes.indexOf(this.periode() ?? '');
    return indice < 0 ? null : (periodes[indice + decalage] ?? null);
  }
}
