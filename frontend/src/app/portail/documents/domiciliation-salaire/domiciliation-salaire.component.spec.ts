import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { fournirPermissions } from '../../../shared/testing/ecrans';
import { EmployeeReferenceService } from '../../../shared/reference-data/employee-reference.service';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { Employee } from '../../employee/models/employee.model';
import { ribLisible } from '../../employee/models/rib';
import { EmployeeService } from '../../employee/services/employee.service';
import { DomiciliationSalaireComponent, raisonsDomiciliationImpossible } from './domiciliation-salaire.component';

const DOMICILIE: Employee = {
  id: 9, version: 0, nomPrenom: 'ALAMI YOUSSEF', cin: 'AB123456', dateNaissance: null, dateEmbauche: '2024-06-01',
  fonction: { id: 1, abreviation: 'MACON' }, chantier: { id: 2, code: 'C196' }, equipe: null, salaire: null,
  typeSalaire: null, statut: 'ACTIF', matriculeCnss: null, dateDeclarationCnss: null, civilite: 'MONSIEUR',
  banque: { id: 3, nom: 'Banque de test', sigle: 'BT' }, rib: '111111111111111111111189'
};

describe('raisonsDomiciliationImpossible', () => {
  it('n’a rien à objecter pour un employé en poste, domicilié', () => {
    expect(raisonsDomiciliationImpossible(DOMICILIE)).toEqual([]);
  });

  it('nomme chaque manque', () => {
    expect(raisonsDomiciliationImpossible({ ...DOMICILIE, statut: 'INACTIF', banque: null, rib: null })).toEqual([
      'l’employé n’est plus en poste',
      'la banque n’est pas renseignée',
      'le RIB n’est pas renseigné'
    ]);
  });

  it('groupe le RIB par quatre chiffres', () => {
    expect(ribLisible('111111111111111111111189')).toBe('1111 1111 1111 1111 1111 1189');
  });
});

describe('DomiciliationSalaireComponent', () => {
  const service = { getById: vi.fn(), domiciliationSalaire: vi.fn() };
  const references = { fetchPage: vi.fn(), fetchById: vi.fn() };

  function afficher(employe: Employee) {
    service.getById.mockReset().mockReturnValue(of(employe));
    references.fetchPage.mockReturnValue(of({ items: [], totalRecords: 0 }));
    references.fetchById.mockReturnValue(of({ ...employe, displayLabel: employe.nomPrenom }));
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        fournirPermissions(['DOCUMENT_ADMIN_EDITER', 'EMPLOYEE_READ']).providers,
        { provide: EmployeeService, useValue: service },
        { provide: EmployeeReferenceService, useValue: references },
        { provide: NotificationService, useValue: { add: vi.fn() } }
      ]
    });
    const fixture = TestBed.createComponent(DomiciliationSalaireComponent);
    fixture.detectChanges();
    const composant = fixture.componentInstance as unknown as { form: { employeeId: () => { value: { set(v: number): void } } } };
    composant.form.employeeId().value.set(employe.id);
    fixture.detectChanges();
    return { fixture, page: fixture.nativeElement as HTMLElement };
  }

  it('montre banque et RIB et laisse imprimer un employé en poste', async () => {
    const { fixture, page } = afficher(DOMICILIE);
    await fixture.whenStable();
    fixture.detectChanges();

    expect(page.querySelector('.app-facts')?.textContent).toContain('Banque de test');
    expect((page.querySelector('button[type="submit"]') as HTMLButtonElement).disabled).toBe(false);
  });

  it('pré-remplit le destinataire par la banque et l’envoie avec la lettre', async () => {
    const { fixture, page } = afficher({ ...DOMICILIE, banque: { ...DOMICILIE.banque!, genreDirecteur: 'MADAME' } });
    await fixture.whenStable();
    fixture.detectChanges();
    service.domiciliationSalaire.mockReturnValue(of(new Blob()));

    expect(page.textContent).not.toContain('Votre choix sera retenu');
    (page.querySelector('form') as HTMLFormElement).dispatchEvent(new Event('submit'));
    await fixture.whenStable();

    expect(service.domiciliationSalaire).toHaveBeenCalledWith(9, 'MONSIEUR', 'MADAME');
  });

  it('propose de choisir le destinataire sur place quand la banque ne le connaît pas', async () => {
    const { fixture, page } = afficher(DOMICILIE);
    await fixture.whenStable();
    fixture.detectChanges();

    expect(page.textContent).toContain('Votre choix sera retenu pour Banque de test.');
    expect(page.querySelector('#domiciliation-destinataire, [inputid="domiciliation-destinataire"]')).not.toBeNull();
  });

  it('avertit pour un employé sorti et grise le bouton', async () => {
    const { fixture, page } = afficher({ ...DOMICILIE, statut: 'INACTIF' });
    await fixture.whenStable();
    fixture.detectChanges();

    expect(page.textContent).toContain('Lettre impossible : l’employé n’est plus en poste');
    expect((page.querySelector('button[type="submit"]') as HTMLButtonElement).disabled).toBe(true);
  });
});
