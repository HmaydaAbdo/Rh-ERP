import type { MockedObject } from 'vitest';
import { ChangeDetectionStrategy, Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { of, throwError } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { ThemeService } from '../../../core/theme/theme.service';
import { attendreGrille } from '../../../shared/testing/grille';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { ChantierReferenceService } from '../../../shared/reference-data/chantier-reference.service';
import { EquipeReferenceService } from '../../../shared/reference-data/equipe-reference.service';
import { FunctionReferenceService } from '../../../shared/reference-data/function-reference.service';
import { EmployeeService } from '../../employee/services/employee.service';
import { moduleHeuresSupp } from '../../heures-supp/heures-supp-module';
import { HeuresSuppAnalytique, HeuresSuppGroupe } from '../../heures-supp/models/heures-supp.model';
import { HeuresSuppService } from '../../heures-supp/services/heures-supp.service';
import { PaieService } from '../../paie/services/paie.service';
import { AnalytiquePerimetreComponent } from './analytique-perimetre.component';

const groupe = (id: number, code: string, libelle: string, netAPayerDh: number): HeuresSuppGroupe => ({
  id, code, libelle, nombreLignes: 1, lignesHeures: 1, effectif: 1, heures: 10, montantDh: netAPayerDh, stcDh: 0, forfaitDh: 0, netAPayerDh
});

const ANALYSE: HeuresSuppAnalytique = {
  periode: '2026-08',
  indicateurs: { employes: 2, lignesHeures: 2, heures: 20, montantDh: 300, stcDh: 0, forfaitDh: 0, netAPayerDh: 300 },
  parPeriode: [],
  parChantier: [groupe(1, 'C168', 'Nador', 200), groupe(2, 'C196', 'Marrakech', 100)],
  parEquipe: [groupe(5, 'CH', 'Chauffeurs', 300)],
  parFonction: [groupe(7, 'MACON', 'MACON', 300)],
  definitions: { heures: 'h', montantDh: 'm', stcDh: 's', forfaitDh: 'f', netAPayerDh: 'n' }
} as HeuresSuppAnalytique;

@Component({
  selector: 'app-hote-heures-supp',
  imports: [AnalytiquePerimetreComponent],
  template: '<app-analytique-perimetre [module]="module" />',
  changeDetection: ChangeDetectionStrategy.OnPush
})
class HoteHeuresSuppComponent {
  readonly module = moduleHeuresSupp();
}

describe('AnalytiquePerimetreComponent · tableau Répartition par chantier des heures supplémentaires', () => {
  let heuresSupp: MockedObject<HeuresSuppService>;
  let notifications: { add: ReturnType<typeof vi.fn> };
  let harness: RouterTestingHarness;

  async function ouvrir(url = '/heures-supp/analytique?periode=2026-08'): Promise<HTMLElement> {
    await harness.navigateByUrl(url, HoteHeuresSuppComponent);
    await harness.fixture.whenStable();
    harness.fixture.detectChanges();
    await attendreGrille(harness.fixture);
    return harness.routeNativeElement as HTMLElement;
  }

  const bouton = (page: HTMLElement, texte: string): HTMLButtonElement =>
    Array.from(page.querySelectorAll<HTMLButtonElement>('button')).find((b) => b.textContent?.trim() === texte)!;

  beforeEach(async () => {
    heuresSupp = {
      periodes: vi.fn().mockReturnValue(of(['2026-08'])),
      analyser: vi.fn().mockReturnValue(of(ANALYSE)),
      exporterRepartition: vi.fn().mockReturnValue(of(new Blob(['x'])))
    } as unknown as MockedObject<HeuresSuppService>;
    notifications = { add: vi.fn() };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'heures-supp/analytique', component: HoteHeuresSuppComponent }]),
        { provide: HeuresSuppService, useValue: heuresSupp },
        { provide: NotificationService, useValue: notifications },
        { provide: PaieService, useValue: { listerPeriodes: () => of([]), analyser: () => of(null), effectifs: () => of([]) } },
        { provide: EmployeeService, useValue: { analyser: () => of(null), regrouper: () => of([]) } },
        { provide: AuthService, useValue: { hasPermission: (code: string) => ['HEURES_SUP_READ', 'PAIE_READ', 'CHANTIER_READ'].includes(code) } },
        { provide: ThemeService, useValue: { theme: signal('light') } },
        { provide: ChantierReferenceService, useValue: { fetchById: () => of({ id: 1, code: 'C168', designation: 'Nador', actif: true }) } },
        { provide: EquipeReferenceService, useValue: { fetchById: () => of({ id: 5, code: 'CH' }) } },
        { provide: FunctionReferenceService, useValue: { fetchById: () => of({ id: 7, libelle: 'MACON' }) } }
      ]
    });
    harness = await RouterTestingHarness.create();
    vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:essai');
    vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => undefined);
  });

  it('nomme le tableau d’après la dimension répartie : « Répartition par chantier » à la racine', async () => {
    const page = await ouvrir();

    expect(page.querySelector('#hs-repartition-titre')?.textContent?.trim()).toBe('Répartition par chantier');
    expect(page.textContent).not.toContain('Répartition par équipe');
  });

  it('exporte le tableau en Excel puis en PDF avec les filtres et la dimension de l’écran', async () => {
    const page = await ouvrir();

    bouton(page, 'Exporter en Excel').click();
    bouton(page, 'Exporter en PDF').click();

    const criteres = heuresSupp.analyser.mock.calls.at(-1)![0];
    expect(heuresSupp.exporterRepartition).toHaveBeenNthCalledWith(1, criteres, 'CHANTIER', 'xlsx');
    expect(heuresSupp.exporterRepartition).toHaveBeenNthCalledWith(2, criteres, 'CHANTIER', 'pdf');
    expect(criteres).toEqual(expect.objectContaining({ periode: '2026-08' }));
  });

  it('dans un chantier, le tableau devient « Répartition par équipe » et l’export suit', async () => {
    const page = await ouvrir('/heures-supp/analytique?periode=2026-08&chantierIds=1');

    expect(page.querySelector('#hs-repartition-titre')?.textContent?.trim()).toBe('Répartition par équipe');
    bouton(page, 'Exporter en Excel').click();
    expect(heuresSupp.exporterRepartition).toHaveBeenCalledWith(expect.objectContaining({ chantierIds: [1] }), 'EQUIPE', 'xlsx');
  });

  it('signale un export en échec sans bloquer les boutons', async () => {
    heuresSupp.exporterRepartition.mockReturnValue(throwError(() => new Error('panne')));
    const page = await ouvrir();

    bouton(page, 'Exporter en PDF').click();
    harness.fixture.detectChanges();

    expect(notifications.add).toHaveBeenCalledWith({ severity: 'error', summary: 'Impossible de générer l’export PDF.' });
    expect(bouton(page, 'Exporter en PDF').disabled).toBe(false);
  });

  it('désactive les exports quand le tableau est vide', async () => {
    heuresSupp.analyser.mockReturnValue(of({ ...ANALYSE, parChantier: [] }));
    const page = await ouvrir();

    expect(bouton(page, 'Exporter en Excel').disabled).toBe(true);
    expect(bouton(page, 'Exporter en PDF').disabled).toBe(true);
  });
});
