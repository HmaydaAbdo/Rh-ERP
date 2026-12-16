import { ChangeDetectionStrategy, Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { fournirPermissions } from '../../../shared/testing/ecrans';
import { BanqueVuesComponent } from './banque-vues.component';

@Component({ standalone: true, changeDetection: ChangeDetectionStrategy.Eager, template: 'vue' })
class VueFactice {}

describe('BanqueVuesComponent', () => {
  let harness: RouterTestingHarness;

  beforeEach(async () => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'banks', component: BanqueVuesComponent, children: [{ path: '', component: VueFactice }, { path: 'cartes', component: VueFactice }, { path: 'analytique', component: VueFactice }] }]),
        fournirPermissions(['BANQUE_READ', 'BANQUE_WRITE']).providers
      ]
    });
    harness = await RouterTestingHarness.create();
  });

  it('présente les trois vues et conserve le filtre de l’URL', async () => {
    await harness.navigateByUrl('/banks/cartes?recherche=BT', BanqueVuesComponent);
    const page = harness.routeNativeElement as HTMLElement;

    expect(page.querySelector('.app-vues__header h1')?.textContent).toBe('Banques');
    expect(Array.from(page.querySelectorAll('nav[aria-label="Vues des banques"] a')).map((lien) => lien.getAttribute('href'))).toEqual([
      '/banks?recherche=BT', '/banks/cartes?recherche=BT', '/banks/analytique?recherche=BT'
    ]);
  });

  it('propose la création et applique le filtre à la vue courante', async () => {
    const composant = await harness.navigateByUrl('/banks', BanqueVuesComponent);
    const page = harness.routeNativeElement as HTMLElement;

    expect(page.querySelector('a[href="/banks/new"]')?.textContent).toContain('Nouvelle banque');
    composant['appliquer']({ recherche: 'AWB' });
    await harness.fixture.whenStable();

    expect(TestBed.inject(Router).url).toBe('/banks?recherche=AWB');
  });
});
