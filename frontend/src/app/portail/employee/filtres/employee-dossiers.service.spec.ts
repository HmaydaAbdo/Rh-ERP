import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';

import { fournirPermissions } from '../../../shared/testing/ecrans';
import { EmployeeService } from '../services/employee.service';
import { EmployeeDossiers } from './employee-dossiers.service';
import { AUCUN_FILTRE } from './employee-filtres';

const TOUTES = ['EMPLOYEE_READ', 'EMPLOYEE_REMUNERATION_READ', 'EMPLOYEE_CNSS_READ', 'EMPLOYEE_BANQUE_READ'];

describe('EmployeeDossiers', () => {
  const search = vi.fn();

  async function creer(permissions: string[]): Promise<EmployeeDossiers> {
    TestBed.configureTestingModule({
      providers: [EmployeeDossiers, fournirPermissions(permissions).providers, { provide: EmployeeService, useValue: { search } }]
    });
    const dossiers = TestBed.inject(EmployeeDossiers);
    dossiers.filtres.set({ ...AUCUN_FILTRE, chantierIds: [3], cnssADeclarer: true });
    TestBed.tick();
    await vi.waitFor(() => expect(search).toHaveBeenCalled());
    return dossiers;
  }

  beforeEach(() => {
    search.mockReset().mockImplementation((criteres) => of({ content: [], page: { totalElements: criteres.salaireACompleter ? 2 : 9 } }));
  });

  it('compte chaque dossier pour les autres filtres posés, sans lire de fiche', async () => {
    const dossiers = await creer(TOUTES);

    await vi.waitFor(() => expect(dossiers.liste().map((d) => d.total)).toEqual([9, 2, 9, 9, 9]));
    expect(search.mock.calls.every(([criteres, page]) => criteres.chantierIds[0] === 3 && page.size === 1)).toBe(true);
  });

  it('ne propose que les dossiers dont l’utilisateur voit les données', async () => {
    const dossiers = await creer(['EMPLOYEE_READ']);

    expect(dossiers.liste().map((d) => d.libelle)).toEqual(['Tous', 'Sortis']);
  });

  it('ne propose « CNSS à déclarer » dans aucune vue sans la lecture de la CNSS', async () => {
    const dossiers = await creer(TOUTES.filter((droit) => droit !== 'EMPLOYEE_CNSS_READ'));

    expect(dossiers.liste().map((d) => d.libelle)).toEqual(['Tous', 'Salaire à compléter', 'RIB manquant', 'Sortis']);
  });

  it('remplace le dossier ouvert et garde les autres filtres', async () => {
    const dossiers = await creer(TOUTES);

    expect(dossiers.actif()).toBe('cnss');
    expect(dossiers.ouvrir('salaire')).toEqual({ ...AUCUN_FILTRE, chantierIds: [3], salaireACompleter: true });
    expect(dossiers.ouvrir('tous')).toEqual({ ...AUCUN_FILTRE, chantierIds: [3] });
  });

  it('garde un dossier utilisable quand son nombre n’a pas pu être lu', async () => {
    search.mockImplementation((criteres) => (criteres.statut ? throwError(() => new Error('indisponible')) : of({ content: [], page: { totalElements: 9 } })));
    const dossiers = await creer(['EMPLOYEE_READ']);

    await vi.waitFor(() => expect(dossiers.liste()).toEqual([{ id: 'tous', libelle: 'Tous', total: 9 }, { id: 'sortis', libelle: 'Sortis', total: null }]));
  });
});
