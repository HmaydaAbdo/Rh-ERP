import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { of, throwError } from 'rxjs';

import { ChantierService } from '../../portail/chantier/services/chantier.service';
import { EmployeeService } from '../../portail/employee/services/employee.service';
import { fournirPermissions } from '../../shared/testing/ecrans';
import { RechercheApplicationComponent } from './recherche-application.component';

const EMPLOYE = { id: 7, nomPrenom: 'EXEMPLE Karim', cin: 'ZZ900001', fonction: { abreviation: 'MACON' }, chantier: { code: 'C901' } };

describe('RechercheApplicationComponent', () => {
  const employes = { search: vi.fn() };
  const chantiers = { search: vi.fn() };

  async function chercher(permissions: string[], terme: string) {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        fournirPermissions(permissions).providers,
        { provide: EmployeeService, useValue: employes },
        { provide: ChantierService, useValue: chantiers }
      ]
    });
    const fixture = TestBed.createComponent(RechercheApplicationComponent);
    document.body.append(fixture.nativeElement);
    fixture.detectChanges();
    const champ = (fixture.nativeElement as HTMLElement).querySelector('input') as HTMLInputElement;
    champ.focus();
    champ.value = terme;
    champ.dispatchEvent(new Event('input', { bubbles: true }));
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture;
  }

  beforeEach(() => {
    employes.search.mockReset().mockReturnValue(of({ content: [EMPLOYE] }));
    chantiers.search.mockReset().mockReturnValue(of({ content: [] }));
  });
  afterEach(() => document.querySelectorAll('app-recherche, .cdk-overlay-container > *').forEach((e) => e.remove()));

  it('trouve un employé par son nom, sans montrer son CIN, et ouvre sa fiche', async () => {
    const fixture = await chercher(['EMPLOYEE_READ'], 'exemple');
    const navigation = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);

    const option = document.querySelector<HTMLElement>('[role="option"]')!;
    expect(option.textContent).toContain('EXEMPLE Karim');
    expect(option.textContent).not.toContain('ZZ900001');
    expect(employes.search.mock.lastCall![0]).toEqual({ nomPrenom: 'exemple' });
    option.click();
    fixture.detectChanges();

    expect(navigation).toHaveBeenCalledWith('/employees/7');
  });

  it('cherche par CIN quand le terme contient un chiffre', async () => {
    await chercher(['EMPLOYEE_READ'], 'ZZ9');
    expect(employes.search.mock.lastCall![0]).toEqual({ cin: 'ZZ9' });
  });

  it('n’appelle pas un domaine que l’utilisateur ne peut pas consulter', async () => {
    await chercher(['CHANTIER_READ'], 'exemple');
    expect(employes.search).not.toHaveBeenCalled();
    expect(chantiers.search).toHaveBeenCalled();
  });

  it('dit que la recherche a échoué au lieu d’annoncer « aucun résultat »', async () => {
    employes.search.mockReturnValue(throwError(() => new Error('indisponible')));
    await chercher(['EMPLOYEE_READ'], 'exemple');
    expect(document.body.textContent).toContain('Recherche indisponible');
  });
});
