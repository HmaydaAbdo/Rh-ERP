import { ChangeDetectionStrategy, Component, DestroyRef, ElementRef, computed, effect, inject, input, output, signal } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';

import { ButtonComponent } from '../button/button.directive';
import { IconComponent } from '../icon/icon.component';
import { MenuAction, MenuButtonComponent } from '../menu/menu-button.component';

/** Destination du menu : l'icône est le nom d'une icône de `stp-icon`. `groupe` rattache l'entrée à un groupe du menu. */
export interface ShellNavItem {
  readonly label: string;
  readonly icon: string;
  readonly route: string;
  readonly groupe?: string;
}

/** Groupe du menu : un titre écrit au-dessus de ses entrées, dans l'ordre de la liste fournie. */
export interface ShellNavGroupe {
  readonly id: string;
  readonly label: string;
}

interface SectionMenu {
  readonly id: string;
  readonly label: string | null;
  readonly items: readonly ShellNavItem[];
}

/**
 * Coque de l'application : menu toujours ouvert et groupé par domaine, barre du haut (recherche, outils, thème, compte), tiroir
 * sur téléphone et tablette, mode carte (le menu cède la largeur à la carte, un bouton ouvre le volet), lien d'évitement
 * et zone de contenu. La recherche (`shell-recherche`) et les outils (`shell-outils`) sont projetés. Le contenu de l'écran courant est projeté ; la navigation, le thème et la déconnexion sont pilotés
 * par l'application (entrées et sorties), jamais codés ici.
 *
 *   <stp-app-shell [items]="…" [groupes]="…" [utilisateur]="…" [theme]="…" (basculerTheme)="…" (deconnecter)="…">
 *     <router-outlet />
 *   </stp-app-shell>
 */
@Component({
  selector: 'stp-app-shell',
  imports: [RouterLink, RouterLinkActive, ButtonComponent, IconComponent, MenuButtonComponent],
  templateUrl: './app-shell.component.html',
  styleUrl: './app-shell.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class AppShellComponent {
  private readonly hote = inject<ElementRef<HTMLElement>>(ElementRef);

  readonly items = input<readonly ShellNavItem[]>([]);
  readonly groupes = input<readonly ShellNavGroupe[]>([]);
  readonly utilisateur = input<string | null>(null);
  readonly theme = input<'light' | 'dark'>('light');
  /** Faux sur les écrans publics (connexion…) : seul le contenu est affiché, sans navigation. */
  readonly navigationVisible = input(true);
  /** Vrai sur l'écran carte : le rail se replie derrière un bouton. */
  readonly modeCarte = input(false);

  readonly basculerTheme = output<void>();
  readonly deconnecter = output<void>();

  /** Menu en tiroir (téléphone, tablette) : ouvert par le bouton de la barre du haut, fermé par le fond, Échap ou un choix. */
  protected readonly menuOuvert = signal(false);
  protected readonly menuCarteOuvert = signal(false);
  private fermetureMenuCarte?: number;

  protected readonly libelleTheme = computed(() => (this.theme() === 'dark' ? 'Passer au thème clair' : 'Passer au thème sombre'));
  protected readonly actionsCompte = computed<MenuAction[]>(() => [{ label: 'Se déconnecter', icon: 'log-out', command: () => this.deconnecter.emit() }]);

  /** Les entrées sans groupe d'abord, puis chaque groupe qui a au moins une entrée : un groupe sans droit n'apparaît pas. */
  protected readonly sections = computed<readonly SectionMenu[]>(() => {
    const groupes = this.groupes();
    const connus = new Set(groupes.map((g) => g.id));
    return [
      { id: 'sans-groupe', label: null, items: this.items().filter((i) => !i.groupe || !connus.has(i.groupe)) },
      ...groupes.map((g) => ({ id: g.id, label: g.label, items: this.items().filter((i) => i.groupe === g.id) }))
    ].filter((section) => section.items.length > 0);
  });

  constructor() {
    effect(() => {
      if (!this.modeCarte()) {
        this.menuCarteOuvert.set(false);
        this.annulerFermetureMenuCarte();
      }
    });
    inject(DestroyRef).onDestroy(() => this.annulerFermetureMenuCarte());
  }

  protected basculerMenu(): void {
    this.menuOuvert.update((ouvert) => !ouvert);
  }

  protected fermerMenu(): void {
    this.menuOuvert.set(false);
    this.menuCarteOuvert.set(false);
  }

  /** Lien d'évitement : le focus passe au contenu (un `href="#…"` suivrait la balise `<base>` et rechargerait l'accueil). */
  protected allerAuContenu(evenement: Event): void {
    evenement.preventDefault();
    const lien = evenement.currentTarget as HTMLElement | null;
    lien?.closest('.app-shell')?.querySelector<HTMLElement>('main#contenu')?.focus();
  }

  protected ouvrirMenuCarteAuSurvol(evenement: PointerEvent): void {
    if (evenement.pointerType === 'mouse') this.ouvrirMenuCarte();
  }

  protected cliquerMenuCarte(): void {
    const fenetre = this.hote.nativeElement.ownerDocument.defaultView;
    if (fenetre?.matchMedia('(hover: hover)').matches) this.ouvrirMenuCarte();
    else this.menuCarteOuvert.update((ouvert) => !ouvert);
  }

  protected reporterFermetureMenuCarteAuPointeur(evenement: PointerEvent): void {
    if (evenement.pointerType === 'mouse') this.reporterFermetureMenuCarte();
  }

  protected ouvrirMenuCarte(): void {
    if (!this.modeCarte()) return;
    this.annulerFermetureMenuCarte();
    this.menuCarteOuvert.set(true);
  }

  protected reporterFermetureMenuCarte(): void {
    if (!this.modeCarte()) return;
    const fenetre = this.hote.nativeElement.ownerDocument.defaultView;
    if (!fenetre) return;
    this.annulerFermetureMenuCarte();
    this.fermetureMenuCarte = fenetre.setTimeout(() => {
      const racine = this.hote.nativeElement;
      const bouton = racine.querySelector('.app-carte-menu');
      const rail = racine.querySelector('.app-sidebar');
      const pointeurDansZone = bouton?.matches(':hover') || rail?.matches(':hover');
      const focusDansZone = bouton?.matches(':focus-visible') || rail?.matches(':focus-within');
      if (!pointeurDansZone && !focusDansZone) this.menuCarteOuvert.set(false);
      this.fermetureMenuCarte = undefined;
    }, 140);
  }

  private annulerFermetureMenuCarte(): void {
    if (this.fermetureMenuCarte === undefined) return;
    this.hote.nativeElement.ownerDocument.defaultView?.clearTimeout(this.fermetureMenuCarte);
    this.fermetureMenuCarte = undefined;
  }
}
