import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { fournirPermissions } from '../../../shared/testing/ecrans';
import { EmployeeService } from '../services/employee.service';
import { EmployeeActionsComponent } from './employee-actions.component';

/** Ce que la création et l'import de fiches demandent : Identité, Emploi et Données personnelles modifiables (KAN-338). */
const EMBAUCHE = ['EMPLOYEE_READ', 'EMPLOYEE_IDENTITE_WRITE', 'EMPLOYEE_EMPLOI_WRITE', 'EMPLOYEE_PERSONNEL_READ', 'EMPLOYEE_PERSONNEL_WRITE'];

describe('EmployeeActionsComponent', () => {
  let fixture: ComponentFixture<EmployeeActionsComponent>;
  let service: { exporterMouvementsPdf: ReturnType<typeof vi.fn>; exporterListe: ReturnType<typeof vi.fn> };
  const racine = () => fixture.nativeElement as HTMLElement;

  function afficher(permissions: string[]): void {
    service = { exporterMouvementsPdf: vi.fn().mockReturnValue(of(new Blob(['pdf']))), exporterListe: vi.fn().mockReturnValue(of(new Blob(['xlsx']))) };
    TestBed.configureTestingModule({
      providers: [provideRouter([]), fournirPermissions(permissions).providers, { provide: EmployeeService, useValue: service }]
    });
    fixture = TestBed.createComponent(EmployeeActionsComponent);
    fixture.detectChanges();
  }

  const boutonImporter = () => [...racine().querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Importer');

  it('propose un seul bouton « Importer » et la création à qui en a les droits', () => {
    afficher([...EMBAUCHE, 'EMPLOYEE_CREATE', 'EMPLOYEE_IMPORT']);

    expect(boutonImporter()).toBeDefined();
    expect(racine().textContent).not.toContain('Importer les déclarations CNSS');
    expect(racine().textContent).toContain('Nouvel employé');
  });

  it('propose « Importer » à qui peut seulement importer les déclarations CNSS', () => {
    afficher(['EMPLOYEE_READ', 'EMPLOYEE_CNSS_IMPORT', 'EMPLOYEE_CNSS_READ', 'EMPLOYEE_CNSS_WRITE']);

    expect(boutonImporter()).toBeDefined();
  });

  it('propose « Importer » à qui peut seulement sortir un employé (statuts de sortie)', () => {
    afficher(['EMPLOYEE_READ', 'EMPLOYEE_SORTIE']);

    expect(boutonImporter()).toBeDefined();
  });

  it('regroupe les exports dans un seul bouton « Exporter »', () => {
    afficher(['EMPLOYEE_EXPORT']);
    const exports = (fixture.componentInstance as unknown as { exports(): { label: string }[] }).exports;

    expect(racine().textContent).toContain('Exporter');
    expect(racine().textContent).not.toContain('Mouvements du mois (PDF)');
    expect(exports().map((e) => e.label)).toEqual(['Mouvements du mois (PDF)']);
  });

  it('exporte la liste avec les filtres de la page', () => {
    afficher(['EMPLOYEE_READ', 'EMPLOYEE_EXPORT']);
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:x');
    vi.spyOn(URL, 'revokeObjectURL').mockReturnValue();
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockReturnValue();
    fixture.componentRef.setInput('filtres', { nomPrenom: 'ali', cin: '', fonctionIds: [], chantierIds: [3], equipeIds: [], statut: 'ACTIF', banqueIds: [], ribManquant: false });
    const { exports } = fixture.componentInstance as unknown as { exports(): { label: string; command: () => void }[] };

    exports().find((e) => e.label === 'Liste des employés (Excel)')?.command();

    expect(service.exporterListe.mock.calls[0][0]).toMatchObject({ nomPrenom: 'ali', chantierIds: [3], statut: 'ACTIF' });
  });

  it('ne propose rien à qui peut seulement lire', () => {
    afficher(['EMPLOYEE_READ']);

    expect(boutonImporter()).toBeUndefined();
    expect(racine().textContent).not.toContain('Nouvel employé');
  });

  it('propose le PDF des mouvements avec EMPLOYEE_EXPORT seulement', () => {
    afficher(['EMPLOYEE_READ']);
    expect(racine().textContent).not.toContain('Exporter');
  });

  it('télécharge le PDF des mouvements du mois choisi avec les filtres de la page', () => {
    afficher(['EMPLOYEE_EXPORT']);
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:x');
    vi.spyOn(URL, 'revokeObjectURL').mockReturnValue();
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockReturnValue();
    fixture.componentRef.setInput('filtres', { nomPrenom: 'ali', cin: '', fonctionIds: [], chantierIds: [3], equipeIds: [], statut: 'ACTIF', banqueIds: [], ribManquant: false });
    const composant = fixture.componentInstance as unknown as { moisMouvements: { set(m: string): void }; telechargerMouvements(): void };
    composant.moisMouvements.set('2026-09');

    composant.telechargerMouvements();

    const requete = service.exporterMouvementsPdf.mock.calls[0][0];
    expect(requete).toMatchObject({ periode: '2026-09', nomPrenom: 'ali', chantierIds: [3] });
    expect(requete.statut).toBeUndefined();
  });
});
