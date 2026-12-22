import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { fournirPermissions } from '../../../shared/testing/ecrans';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { Employee } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';
import { EmployeeSortieComponent } from './employee-sortie.component';

const EMPLOYE = { id: 9, version: 3, nomPrenom: 'SALMI NADIA', statut: 'ACTIF', chantier: null, equipe: null } as unknown as Employee;

describe('EmployeeSortieComponent', () => {
  function afficher(permissions: string[]) {
    const service = { sortir: vi.fn().mockReturnValue(of({ employe: EMPLOYE, comptes: [] })) };
    TestBed.configureTestingModule({
      providers: [
        fournirPermissions(['EMPLOYEE_READ', 'EMPLOYEE_SORTIE', ...permissions]).providers,
        { provide: EmployeeService, useValue: service },
        { provide: NotificationService, useValue: { add: vi.fn() } }
      ]
    });
    const fixture = TestBed.createComponent(EmployeeSortieComponent);
    fixture.componentRef.setInput('employee', EMPLOYE);
    fixture.componentRef.setInput('open', true);
    fixture.detectChanges();
    const composant = fixture.componentInstance as unknown as { choisirMotif(m: string): void; enregistrer(e: Employee): void };
    const champ = () => document.querySelector<HTMLInputElement>('#sortieFinCnss');
    const saisir = (jour: string) => {
      champ()!.value = jour;
      champ()!.dispatchEvent(new Event('input'));
      fixture.detectChanges();
    };
    return { service, composant, champ, saisir };
  }

  it('envoie la fin de déclaration CNSS seulement quand elle est saisie, et refuse une date future', () => {
    const { service, composant, saisir } = afficher(['EMPLOYEE_CNSS_READ', 'EMPLOYEE_CNSS_WRITE']);
    composant.choisirMotif('STC');

    saisir('2999-01-01');
    composant.enregistrer(EMPLOYE);
    expect(service.sortir).not.toHaveBeenCalled();

    saisir('2025-03-31');
    composant.enregistrer(EMPLOYE);
    expect(service.sortir).toHaveBeenLastCalledWith(9, expect.objectContaining({ motif: 'STC', dateFinDeclarationCnss: '2025-03-31' }));

    composant.choisirMotif('Abandon');
    composant.enregistrer(EMPLOYE);
    expect(service.sortir.mock.lastCall?.[1]).not.toHaveProperty('dateFinDeclarationCnss');
  });

  it('ne montre pas la date sans le droit de modifier la CNSS', () => {
    expect(afficher(['EMPLOYEE_CNSS_READ']).champ()).toBeNull();
  });
});
