import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';

import { AppShellComponent, ShellNavGroupe, ShellNavItem } from './app-shell.component';

const ITEMS: readonly ShellNavItem[] = [
  { label: 'Paie', icon: 'wallet', route: '/paie' },
  { label: 'Carte', icon: 'map-pinned', route: '/carte' },
  { label: 'Utilisateurs', icon: 'user-cog', route: '/admin/users', groupe: 'admin' },
  { label: 'Journal', icon: 'history', route: '/audit', groupe: 'admin' }
];
const GROUPES: readonly ShellNavGroupe[] = [{ id: 'admin', label: 'Administration système' }];

@Component({
  imports: [AppShellComponent],
  template: `
    <stp-app-shell
      [items]="items()"
      [groupes]="groupes"
      utilisateur="hmayda"
      [theme]="theme()"
      [navigationVisible]="visible()"
      [modeCarte]="carte()"
      (basculerTheme)="themes = themes + 1"
      (deconnecter)="deconnexions = deconnexions + 1"
    >
      <p id="ecran">Écran courant</p>
    </stp-app-shell>
  `
})
class HoteComponent {
  items = signal(ITEMS);
  groupes = GROUPES;
  theme = signal<'light' | 'dark'>('light');
  visible = signal(true);
  carte = signal(false);
  themes = 0;
  deconnexions = 0;
}

describe('AppShellComponent', () => {
  async function afficher() {
    TestBed.configureTestingModule({ providers: [provideRouter([{ path: '**', children: [] }])] });
    const fixture = TestBed.createComponent(HoteComponent);
    document.body.append(fixture.nativeElement);
    await fixture.whenStable();
    return { fixture, racine: fixture.nativeElement as HTMLElement, hote: fixture.componentInstance };
  }

  afterEach(() => document.querySelectorAll('app-shell-test, ng-component').forEach((e) => e.remove()));

  it('projette le contenu dans la zone principale et nomme la navigation', async () => {
    const { racine } = await afficher();

    expect(racine.querySelector('main#contenu #ecran')?.textContent).toBe('Écran courant');
    expect(racine.querySelector('nav')?.getAttribute('aria-label')).toBe('Navigation principale');
    expect(Array.from(racine.querySelectorAll('.app-sidebar__link .app-sidebar__label')).map((e) => e.textContent?.trim())).toEqual([
      'Paie', 'Carte', 'Utilisateurs', 'Journal'
    ]);
  });

  it('écrit le titre de chaque groupe au-dessus de ses entrées, sans repli', async () => {
    const { racine } = await afficher();
    const groupe = racine.querySelector('.app-sidebar__nav [role="group"]') as HTMLElement;

    expect(racine.querySelectorAll('.app-sidebar__nav [role="group"]')).toHaveLength(1);
    expect(document.getElementById(groupe.getAttribute('aria-labelledby') as string)?.textContent).toBe('Administration système');
    expect(groupe.querySelectorAll('.app-sidebar__link')).toHaveLength(2);
    expect(racine.querySelector('details')).toBeNull();
  });

  it("n'écrit pas le titre d'un groupe dont l'utilisateur ne voit aucune entrée", async () => {
    const { fixture, racine, hote } = await afficher();
    hote.items.set(ITEMS.slice(0, 2));
    fixture.detectChanges();

    expect(racine.querySelector('.app-sidebar__group-title')).toBeNull();
  });

  it("signale l'écran courant dans le menu", async () => {
    const { fixture, racine } = await afficher();
    await TestBed.inject(Router).navigateByUrl('/admin/users');
    fixture.detectChanges();
    await fixture.whenStable();

    expect(racine.querySelector('[aria-current="page"]')?.textContent?.trim()).toBe('Utilisateurs');
  });

  function menu(racine: HTMLElement) {
    const bouton = racine.querySelector('.app-menu') as HTMLButtonElement;
    return { bouton, volet: racine.querySelector('.app-sidebar') as HTMLElement, ouvert: () => bouton.getAttribute('aria-expanded') === 'true' };
  }
  const survol = (type: string, pointerType = 'mouse') => new PointerEvent(type, { pointerType });

  it('masque le menu, le révèle au survol du bouton et le masque quand la souris part', async () => {
    const { fixture, racine } = await afficher();
    const { bouton, volet, ouvert } = menu(racine);
    expect(ouvert()).toBe(false);
    expect(getComputedStyle(volet).visibility).toBe('hidden');

    bouton.dispatchEvent(survol('pointerenter'));
    fixture.detectChanges();
    expect(ouvert()).toBe(true);

    // Le passage du bouton au menu ne referme pas
    bouton.dispatchEvent(survol('pointerleave'));
    volet.dispatchEvent(survol('pointerenter'));
    await new Promise((r) => setTimeout(r, 200));
    fixture.detectChanges();
    expect(ouvert()).toBe(true);

    volet.dispatchEvent(survol('pointerleave'));
    await new Promise((r) => setTimeout(r, 200));
    fixture.detectChanges();
    expect(ouvert()).toBe(false);
  });

  it('garde le menu ouvert quand la souris clique sur le bouton déjà survolé', async () => {
    const { fixture, racine } = await afficher();
    const { bouton, ouvert } = menu(racine);

    bouton.dispatchEvent(survol('pointerenter'));
    bouton.dispatchEvent(survol('pointerdown'));
    bouton.dispatchEvent(new MouseEvent('click', { detail: 1, bubbles: true }));
    fixture.detectChanges();
    expect(ouvert()).toBe(true);
  });

  it('au doigt, un appui ouvre, un second ferme, un appui dehors ferme aussi', async () => {
    const { fixture, racine } = await afficher();
    const { bouton, ouvert } = menu(racine);
    const appuyer = () => {
      bouton.dispatchEvent(survol('pointerenter', 'touch'));
      bouton.dispatchEvent(new PointerEvent('pointerdown', { pointerType: 'touch', bubbles: true }));
      bouton.dispatchEvent(new MouseEvent('click', { detail: 1, bubbles: true }));
      fixture.detectChanges();
    };

    appuyer();
    expect(ouvert()).toBe(true);
    appuyer();
    expect(ouvert()).toBe(false);
    appuyer();
    racine.querySelector('main')?.dispatchEvent(new PointerEvent('pointerdown', { pointerType: 'touch', bubbles: true }));
    fixture.detectChanges();
    expect(ouvert()).toBe(false);
  });

  it('au clavier, le bouton ouvre et Échap ferme en rendant le focus au bouton', async () => {
    const { fixture, racine } = await afficher();
    const { bouton, volet, ouvert } = menu(racine);

    bouton.focus();
    expect(ouvert()).toBe(false);
    bouton.click();
    fixture.detectChanges();
    expect(ouvert()).toBe(true);

    await expect.poll(() => getComputedStyle(volet).visibility).toBe('visible');
    volet.querySelector<HTMLAnchorElement>('a')?.focus();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    expect(ouvert()).toBe(false);
    expect(document.activeElement).toBe(bouton);
  });

  it('ferme le menu et passe le focus au contenu quand un écran est choisi', async () => {
    const { fixture, racine } = await afficher();
    const { bouton, volet, ouvert } = menu(racine);
    bouton.click();
    fixture.detectChanges();

    volet.querySelector<HTMLAnchorElement>('a')?.click();
    fixture.detectChanges();
    expect(ouvert()).toBe(false);
    expect(document.activeElement).toBe(racine.querySelector('main#contenu'));
  });

  it('émet le changement de thème et la déconnexion', async () => {
    const { fixture, racine, hote } = await afficher();
    const actions = racine.querySelectorAll<HTMLButtonElement>('.app-sidebar__action');

    actions[0]?.click();
    actions[1]?.click();
    fixture.detectChanges();

    expect(hote.themes).toBe(1);
    expect(hote.deconnexions).toBe(1);
    expect(actions[0]?.getAttribute('aria-label')).toBe('Passer au thème sombre');
  });

  it("annonce le thème vers lequel on bascule", async () => {
    const { fixture, racine, hote } = await afficher();
    hote.theme.set('dark');
    fixture.detectChanges();

    expect(racine.querySelector('.app-sidebar__action')?.getAttribute('aria-label')).toBe('Passer au thème clair');
  });

  it("n'affiche ni rail ni barre du haut sur un écran public", async () => {
    const { fixture, racine, hote } = await afficher();
    hote.visible.set(false);
    fixture.detectChanges();

    expect(racine.querySelector('.app-sidebar')).toBeNull();
    expect(racine.querySelector('.app-shell--auth')).not.toBeNull();
    expect(racine.querySelector('main#contenu #ecran')).not.toBeNull();
  });

  it('garde le même bouton de menu en mode carte', async () => {
    const { fixture, racine, hote } = await afficher();
    hote.carte.set(true);
    fixture.detectChanges();

    expect(racine.querySelectorAll('.app-menu')).toHaveLength(1);
    expect(racine.querySelector('.app-shell--carte')).not.toBeNull();
  });
});
