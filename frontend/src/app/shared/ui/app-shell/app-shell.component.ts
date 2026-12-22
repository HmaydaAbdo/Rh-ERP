import { ChangeDetectionStrategy, Component, DestroyRef, ElementRef, computed, inject, input, output, signal } from '@angular/core';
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
 * Coque de l'application : menu masqué, groupé par domaine, que le bouton hamburger révèle au survol par-dessus la page (KAN-367) ;
 * au clavier et au doigt, le même bouton l'ouvre et le ferme. Barre du haut (recherche, outils, thème, compte), mode carte (la carte
 * prend tout l'écran, sans barre du haut), lien d'évitement et zone de contenu. La recherche (`shell-recherche`) et les outils (`shell-outils`) sont projetés. Le contenu de l'écran courant est projeté ; la navigation, le thème et la déconnexion sont pilotés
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
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '(document:keydown.escape)': 'fermerAuClavier()', '(document:pointerdown)': 'fermerSiDehors($event)' }
})
export class AppShellComponent {
  private readonly hote = inject<ElementRef<HTMLElement>>(ElementRef);

  readonly items = input<readonly ShellNavItem[]>([]);
  readonly groupes = input<readonly ShellNavGroupe[]>([]);
  readonly utilisateur = input<string | null>(null);
  readonly theme = input<'light' | 'dark'>('light');
  /** Faux sur les écrans publics (connexion…) : seul le contenu est affiché, sans navigation. */
  readonly navigationVisible = input(true);
  /** Vrai sur l'écran carte : la carte prend tout l'écran, sans barre du haut. */
  readonly modeCarte = input(false);

  readonly basculerTheme = output<void>();
  readonly deconnecter = output<void>();

  protected readonly menuOuvert = signal(false);
  /** Type du dernier pointeur posé sur le bouton : la souris ouvre déjà au survol, son clic ne doit pas refermer. */
  protected pointeur = '';
  private fermeture?: number;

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
    inject(DestroyRef).onDestroy(() => this.annulerFermeture());
  }

  protected ouvrirAuSurvol(evenement: PointerEvent): void {
    if (evenement.pointerType === 'mouse') this.ouvrir();
  }

  /** La souris quitte le bouton ou le menu : court délai, le temps de passer de l'un à l'autre. Un menu parcouru au clavier reste ouvert. */
  protected fermerAuDepart(evenement: PointerEvent): void {
    if (evenement.pointerType !== 'mouse') return;
    this.annulerFermeture();
    this.fermeture = this.hote.nativeElement.ownerDocument.defaultView?.setTimeout(() => {
      const zones = this.zones();
      if (!zones.some((zone) => zone.matches(':hover, :focus-visible') || zone.querySelector(':focus-visible'))) this.menuOuvert.set(false);
    }, 140);
  }

  /** Clavier (`detail` à 0) et doigt : le bouton ouvre puis ferme. */
  protected cliquerMenu(evenement: MouseEvent): void {
    if (this.menuOuvert() && (evenement.detail === 0 || this.pointeur !== 'mouse')) this.fermer();
    else this.ouvrir();
  }

  protected fermerAuDepartDuFocus(evenement: FocusEvent): void {
    const cible = evenement.relatedTarget as Node | null;
    if (cible && !this.zones().some((zone) => zone.contains(cible))) this.fermer();
  }

  protected fermerSiDehors(evenement: Event): void {
    if (this.menuOuvert() && !this.zones().some((zone) => zone.contains(evenement.target as Node))) this.fermer();
  }

  /** Échap : le focus resté dans le menu revient au bouton, il ne se perd pas dans un volet masqué. */
  protected fermerAuClavier(): void {
    if (!this.menuOuvert()) return;
    const [bouton, menu] = this.zones();
    if (menu?.contains(menu.ownerDocument.activeElement)) bouton?.focus();
    this.fermer();
  }

  /** Un écran est choisi : le menu se referme et le focus passe au contenu. */
  protected choisir(): void {
    this.fermer();
    this.hote.nativeElement.querySelector<HTMLElement>('main#contenu')?.focus({ preventScroll: true });
  }

  protected annulerFermeture(): void {
    this.hote.nativeElement.ownerDocument.defaultView?.clearTimeout(this.fermeture);
  }

  /** Lien d'évitement : le focus passe au contenu (un `href="#…"` suivrait la balise `<base>` et rechargerait l'accueil). */
  protected allerAuContenu(evenement: Event): void {
    evenement.preventDefault();
    const lien = evenement.currentTarget as HTMLElement | null;
    lien?.closest('.app-shell')?.querySelector<HTMLElement>('main#contenu')?.focus();
  }

  private ouvrir(): void {
    this.annulerFermeture();
    this.menuOuvert.set(true);
  }

  private fermer(): void {
    this.annulerFermeture();
    this.menuOuvert.set(false);
  }

  /** Bouton et menu : le pointeur ou le focus passe de l'un à l'autre sans refermer. */
  private zones(): HTMLElement[] {
    return Array.from(this.hote.nativeElement.querySelectorAll<HTMLElement>('.app-menu, .app-sidebar'));
  }
}
