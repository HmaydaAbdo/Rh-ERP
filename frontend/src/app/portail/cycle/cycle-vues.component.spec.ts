import { TestBed } from '@angular/core/testing';
import { convertToParamMap, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { of } from 'rxjs';

import { fournirPermissions } from '../../shared/testing/ecrans';
import { AUCUN_FILTRE } from '../employee/filtres/employee-filtres';
import { chiffresCycles } from './cycle-analytique.component';
import { fusionnerFiltresCycles } from './cycle-outils-assistant';
import { CycleEmploi, lireFiltresCycle, requeteCycle, situationDe } from './cycle.model';
import { CYCLE_ROUTES } from './cycle.routes';
import { CycleService } from './cycle.service';

const LIGNE: CycleEmploi = {
  employeId: 4, nomPrenom: 'Adam Alaoui', cin: 'AB1', nombrePeriodes: 2, numero: 1,
  dateEmbauche: '2024-01-02', sortie: '2024-06', motif: 'STC', enCours: false, dureeMois: 5,
  chantierId: 3, chantier: 'C1', equipeId: null, equipe: null, fonctionId: 1, fonction: 'Maçon'
};
const OUVERTE: CycleEmploi = { ...LIGNE, numero: 2, sortie: null, motif: null, enCours: true, dureeMois: 9 };

describe('Cycles d’emploi', () => {
  async function ouvrir(url: string, permissions: string[] = ['CYCLE_READ']) {
    const service = { rechercher: vi.fn().mockReturnValue(of([LIGNE, OUVERTE])), exporter: vi.fn() };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'cycles', children: CYCLE_ROUTES.map((route) => ({ ...route, canActivate: [] })) }]),
        fournirPermissions(permissions).providers,
        { provide: CycleService, useValue: service }
      ]
    });
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl(url);
    await harness.fixture.whenStable();
    return { service, page: harness.routeNativeElement as HTMLElement };
  }

  it('présente les trois vues et conserve les filtres de l’URL', async () => {
    const { page, service } = await ouvrir('/cycles?reembauches=true&situation=EN_COURS');

    expect(Array.from(page.querySelectorAll('nav[aria-label="Vues des cycles d’emploi"] a')).map((lien) => lien.getAttribute('href'))).toEqual([
      '/cycles?reembauches=true&situation=EN_COURS',
      '/cycles/cartes?reembauches=true&situation=EN_COURS',
      '/cycles/analytique?reembauches=true&situation=EN_COURS'
    ]);
    expect(service.rechercher).toHaveBeenCalledWith({ reembauches: true, situation: 'EN_COURS' });
    expect(page.textContent).toContain('2 périodes, 1 employé');
    expect(page.textContent).not.toContain('Exporter en Excel');
  });

  it('filtre les périodes aux dates CNSS à compléter, seulement pour qui voit la CNSS', async () => {
    const { page, service } = await ouvrir('/cycles?datesCnss=true', ['CYCLE_READ', 'EMPLOYEE_READ', 'EMPLOYEE_CNSS_READ']);

    expect(service.rechercher).toHaveBeenCalledWith({ datesCnssACompleter: true });
    expect(page.textContent).toContain('Dates CNSS à compléter');
    expect(page.textContent).toContain('Fin CNSS');

    TestBed.resetTestingModule();
    expect((await ouvrir('/cycles')).page.textContent).not.toContain('Dates CNSS à compléter');
  });

  it('montre l’export avec CYCLE_EXPORT', async () => {
    const { page } = await ouvrir('/cycles', ['CYCLE_READ', 'CYCLE_EXPORT']);

    expect(page.textContent).toContain('Exporter en Excel');
  });

  it('regroupe les périodes en cartes et renvoie vers la liste filtrée', async () => {
    const { page } = await ouvrir('/cycles/cartes');

    expect(page.querySelector('.app-entity__name')?.textContent?.trim()).toBe('C1');
    expect(page.textContent).toContain('2 périodes · 1 groupe');
    expect(page.textContent).not.toContain('du mois');
    expect(page.querySelector('.app-entity__footer a')?.getAttribute('href')).toBe('/cycles?chantierIds=3');
  });

  it('analyse les périodes sans parler de mois', async () => {
    const { page } = await ouvrir('/cycles/analytique');

    expect(page.querySelector('.app-kpis')?.textContent).toContain('Réembauchés');
    expect(page.textContent).not.toContain('du mois');
    expect(page.querySelectorAll('stp-chart').length).toBe(3);
  });

  it('calcule les chiffres : employés, réembauchés et durée moyenne des périodes terminées', () => {
    expect(chiffresCycles([LIGNE, OUVERTE]).map((c) => c.valeur)).toEqual([1, 1, '5 mois']);
    expect(chiffresCycles([]).map((c) => c.valeur)).toEqual([0, 0, '—']);
  });

  it('ignore une situation inconnue et n’envoie que les filtres renseignés', () => {
    expect(requeteCycle(lireFiltresCycle(convertToParamMap({ situation: 'AUTRE' })))).toEqual({});
  });

  it('signale « à vérifier » une date inconnue ou une sortie sans mois', () => {
    expect(situationDe({ ...LIGNE, dateEmbauche: null })).toBe('A_VERIFIER');
    expect(situationDe({ ...LIGNE, sortie: null })).toBe('A_VERIFIER');
    expect(situationDe(LIGNE)).toBe('TERMINEE');
  });

  it('l’agent ne change que les filtres précisés', () => {
    const courants = { employes: { ...AUCUN_FILTRE, cin: 'ab' }, reembauches: false, situation: 'TERMINEE' as const, datesCnssACompleter: false };

    expect(fusionnerFiltresCycles(courants, { reembauches: true })).toEqual({ ...courants, reembauches: true });
    expect(fusionnerFiltresCycles(courants, { reinitialiser: true })).toEqual({ employes: AUCUN_FILTRE, reembauches: false, situation: null, datesCnssACompleter: false });
    expect(fusionnerFiltresCycles(courants, { datesCnssACompleter: true })).toEqual({ ...courants, datesCnssACompleter: true });
  });
});
