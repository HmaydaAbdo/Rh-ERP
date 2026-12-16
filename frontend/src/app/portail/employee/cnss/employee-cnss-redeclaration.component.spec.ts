import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { fournirPermissions } from '../../../shared/testing/ecrans';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { Employee } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';
import { EmployeeCnssRedeclarationComponent } from './employee-cnss-redeclaration.component';

const REVENU: Employee = {
  id: 9, version: 3, nomPrenom: 'ALAMI YOUSSEF', cin: 'AB123456', dateNaissance: '1990-03-07', dateEmbauche: '2024-09-01',
  fonction: { id: 1, abreviation: 'CHAUFFEUR CAMION' }, chantier: null, equipe: null, salaire: null, typeSalaire: null,
  statut: 'ACTIF', matriculeCnss: '123456789', dateDeclarationCnss: '2024-01-05', cnssARedeclarer: true, cnssADeclarer: true, civilite: null
};
const JAMAIS_DECLARE: Employee = { ...REVENU, matriculeCnss: null, dateDeclarationCnss: null, cnssARedeclarer: false };

describe('EmployeeCnssRedeclarationComponent', () => {
  const service = { update: vi.fn() };

  function afficher(employe: Employee, permissions: string[]) {
    service.update.mockReset().mockReturnValue(of({ ...employe, version: 4, cnssARedeclarer: false, cnssADeclarer: false }));
    TestBed.configureTestingModule({
      providers: [
        fournirPermissions(permissions).providers,
        { provide: EmployeeService, useValue: service },
        { provide: NotificationService, useValue: { add: vi.fn() } }
      ]
    });
    const fixture = TestBed.createComponent(EmployeeCnssRedeclarationComponent);
    fixture.componentRef.setInput('employee', employe);
    fixture.detectChanges();
    return fixture;
  }

  it('n’affiche rien quand il n’y a rien à déclarer', () => {
    const fixture = afficher({ ...REVENU, cnssARedeclarer: false, cnssADeclarer: false }, ['EMPLOYEE_CNSS_WRITE']);

    expect((fixture.nativeElement as HTMLElement).textContent?.trim()).toBe('');
  });

  it('rappelle sans proposer la saisie à qui ne modifie pas la CNSS', () => {
    const page = afficher(REVENU, ['EMPLOYEE_CNSS_READ']).nativeElement as HTMLElement;

    expect(page.textContent).toContain('CNSS à redéclarer');
    expect(page.textContent).not.toContain('Saisir la nouvelle date');
  });

  it('signale un employé jamais déclaré, sans proposer de saisir la seule date', () => {
    const page = afficher(JAMAIS_DECLARE, ['EMPLOYEE_CNSS_READ', 'EMPLOYEE_CNSS_WRITE']).nativeElement as HTMLElement;

    expect(page.textContent).toContain('CNSS à déclarer');
    expect(page.textContent).not.toContain('CNSS à redéclarer');
    expect(page.textContent).not.toContain('Saisir la nouvelle date');
  });

  it('enregistre la seule date, avec la version, et rend la fiche', () => {
    const fixture = afficher(REVENU, ['EMPLOYEE_CNSS_READ', 'EMPLOYEE_CNSS_WRITE']);
    const composant = fixture.componentInstance as unknown as { date: { set(d: Date): void }; enregistrer(): void };
    const rendues: Employee[] = [];
    fixture.componentInstance.declaree.subscribe((fiche) => rendues.push(fiche));

    composant.date.set(new Date(2024, 8, 3));
    composant.enregistrer();

    expect(service.update).toHaveBeenCalledWith(9, { version: 3, dateDeclarationCnss: '2024-09-03' });
    expect(rendues.map((x) => x.cnssADeclarer)).toEqual([false]);
  });
});
