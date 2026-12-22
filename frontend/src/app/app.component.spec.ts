import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { ConfirmDialogService, NotificationService } from '@shared/ui/feedback/feedback.service';
import { AppComponent } from './app.component';
import { AuthService } from './core/auth/services/auth.service';
import { FilAssistant } from './core/assistant/fil-assistant.service';
import { CurrentUser } from './core/auth/models/auth.model';

function buildAuthServiceStub(user: CurrentUser | null) {
  const userSignal = signal<CurrentUser | null>(user);
  return {
    user: userSignal.asReadonly(),
    isAuthenticated: () => userSignal() !== null,
    hasPermission: (code: string) => userSignal()?.permissionsEffectives.includes(code) ?? false,
    logout: () => ({ subscribe: (cb: () => void) => cb() })
  };
}

describe('AppComponent', () => {
  describe('utilisateur non authentifié', () => {
    beforeEach(async () => {
      await TestBed.configureTestingModule({
        imports: [AppComponent],
        providers: [
          provideRouter([]),
          NotificationService,
          ConfirmDialogService,
          { provide: AuthService, useValue: buildAuthServiceStub(null) }
        ]
      }).compileComponents();
    });

    it('should create the app', () => {
      const fixture = TestBed.createComponent(AppComponent);
      expect(fixture.componentInstance).toBeTruthy();
    });

    it('should not render the sidebar when not authenticated', () => {
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const compiled = fixture.nativeElement as HTMLElement;
      expect(compiled.querySelector('.app-sidebar')).toBeNull();
    });
  });

  describe('utilisateur authentifié', () => {
    beforeEach(async () => {
      const user: CurrentUser = {
        id: 1,
        version: 0,
        username: 'hmayda',
        email: 'hmayda@staport.ma',
        actif: true,
        employee: null,
        roles: [{ id: 1, nom: 'SYSTEM_ADMIN' }],
        permissionsRefusees: [],
        permissionsEffectives: []
      };

      await TestBed.configureTestingModule({
        imports: [AppComponent],
        providers: [
          provideRouter([]),
          NotificationService,
          ConfirmDialogService,
          { provide: AuthService, useValue: buildAuthServiceStub(user) }
        ]
      }).compileComponents();
    });

    it("offre un lien d'évitement qui met le focus sur le contenu principal", async () => {
      const fixture = TestBed.createComponent(AppComponent);
      const host = fixture.nativeElement as HTMLElement;
      const contenuConcurrent = document.createElement('p');
      contenuConcurrent.id = 'contenu';
      document.body.append(contenuConcurrent);
      document.body.append(host);
      try {
        fixture.detectChanges();
        await fixture.whenStable();
        fixture.detectChanges();
        const lien = host.querySelector<HTMLAnchorElement>('.app-skip');
        expect(lien?.textContent).toContain('Aller au contenu');

        const clic = new MouseEvent('click', { bubbles: true, cancelable: true });
        const nonAnnule = lien?.dispatchEvent(clic);

        // On vérifie l'effet réel (l'élément qui a le focus) plutôt qu'un espion global sur `focus`. Le <main> du
        // composant, et non le <p id="contenu"> concurrent, doit le recevoir. Le diagnostic sert si le test échoue sur
        // une CI où l'échec n'est pas reproductible en local.
        const diagnostic = JSON.stringify({
          actif: document.activeElement?.outerHTML.slice(0, 120),
          lienDansLeDocument: lien?.isConnected,
          shell: lien?.closest('.app-shell')?.className,
          mainDuShell: Boolean(lien?.closest('.app-shell')?.querySelector('main#contenu')),
          document: document.hasFocus(),
          gestionnaireExecute: nonAnnule === false,
          mainAffiche: getComputedStyle(host.querySelector('main#contenu') as Element).display,
          mainTabindex: host.querySelector('main#contenu')?.getAttribute('tabindex')
        });
        expect(document.activeElement, diagnostic).toBe(host.querySelector('main#contenu'));
      } finally {
        fixture.destroy();
        contenuConcurrent.remove();
        host.remove();
      }
    });

    it('names the product once, at the top of the navigation', () => {
      const fixture = TestBed.createComponent(AppComponent);
      fixture.detectChanges();
      const compiled = fixture.nativeElement as HTMLElement;
      expect(compiled.querySelectorAll('.app-sidebar__brand')).toHaveLength(1);
      expect(compiled.querySelector('.app-sidebar__brand')?.textContent?.trim()).toBe('Staport Intelligence');
      expect(compiled.querySelector('.app-sidebar__nav')?.getAttribute('aria-label')).toBe('Navigation principale');
    });
  });

  describe('raccourci de l’assistant', () => {
    const ouvrirEspace = vi.fn();
    const quitter = vi.fn();
    const frappe = (init: KeyboardEventInit) => {
      const evenement = new KeyboardEvent('keydown', { cancelable: true, ...init });
      document.dispatchEvent(evenement);
      return evenement;
    };

    async function creer(permissionsEffectives: string[], url = '/') {
      ouvrirEspace.mockClear();
      quitter.mockClear();
      TestBed.configureTestingModule({
        providers: [
          provideRouter([{ path: '**', children: [] }]),
          { provide: AuthService, useValue: buildAuthServiceStub({ permissionsEffectives, username: 'essai' } as unknown as CurrentUser) },
          { provide: FilAssistant, useValue: { origine: signal<string | null>(null), ouvrirEspace, quitter } }
        ]
      });
      const fixture = TestBed.createComponent(AppComponent);
      await TestBed.inject(Router).navigateByUrl(url);
      return fixture;
    }

    it('Ctrl K ouvre l’espace sans laisser la touche à la page', async () => {
      await creer(['IA_UTILISER']);

      expect(frappe({ key: 'k', ctrlKey: true }).defaultPrevented).toBe(true);

      expect(ouvrirEspace).toHaveBeenCalledTimes(1);
    });

    it('le même raccourci referme l’espace', async () => {
      await creer(['IA_UTILISER'], '/assistant');

      frappe({ key: 'K', metaKey: true });

      expect(quitter).toHaveBeenCalledTimes(1);
      expect(ouvrirEspace).not.toHaveBeenCalled();
    });

    it('ignore les autres touches, et tout utilisateur sans droit sur l’assistant', async () => {
      await creer(['IA_UTILISER']);
      frappe({ key: 'k' });
      frappe({ key: 'j', ctrlKey: true });
      expect(ouvrirEspace).not.toHaveBeenCalled();

      TestBed.resetTestingModule();
      await creer([]);
      expect(frappe({ key: 'k', ctrlKey: true }).defaultPrevented).toBe(false);
      expect(ouvrirEspace).not.toHaveBeenCalled();
    });
  });
});
