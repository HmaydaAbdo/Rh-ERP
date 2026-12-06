import { ComponentFixture, TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { fournirPermissions } from '../../../shared/testing/ecrans';
import { EmployeeImportAnalyse } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';
import { EmployeeImportWizardComponent } from './employee-import-wizard.component';

const EMBAUCHE = ['EMPLOYEE_READ', 'EMPLOYEE_IDENTITE_WRITE', 'EMPLOYEE_EMPLOI_WRITE', 'EMPLOYEE_PERSONNEL_READ', 'EMPLOYEE_PERSONNEL_WRITE', 'EMPLOYEE_IMPORT'];
const CNSS = ['EMPLOYEE_READ', 'EMPLOYEE_CNSS_IMPORT', 'EMPLOYEE_CNSS_READ', 'EMPLOYEE_CNSS_WRITE'];

const ANALYSE: EmployeeImportAnalyse = {
  totalLignes: 3,
  nouveaux: [{ numeroLigne: 2, cin: 'AB1', nomPrenom: 'Nouveau', age: 17, changements: [] }],
  retours: [{ numeroLigne: 3, cin: 'AB2', nomPrenom: 'Ancien', employeId: 7, periodeSortie: 202406, dateEmbauche: '2024-08-01', changements: [] }],
  misesAJour: [],
  inchanges: 0,
  mineurs: [{ numeroLigne: 2, cin: 'AB1', nomPrenom: 'Nouveau', age: 17, changements: [] }],
  fonctionsACreer: ['Grutier'],
  chantiersACreer: [],
  chantiersAReactiver: ['C9'],
  lignesIgnorees: [{ numeroLigne: 4, cin: null, nomPrenom: null, raison: 'Champs obligatoires manquants' }]
};

describe('EmployeeImportWizardComponent', () => {
  let fixture: ComponentFixture<EmployeeImportWizardComponent>;
  let service: Record<'analyserImport' | 'importer' | 'importerCnss' | 'telechargerModele' | 'telechargerModeleCnss', ReturnType<typeof vi.fn>>;
  const racine = () => document.body;
  const composant = () =>
    fixture.componentInstance as unknown as {
      etape(): string;
      etapes(): string[];
      choisirType(t: string): void;
      suivant(): void;
      surFichier(e: Event): void;
      confirmerMineurs: { set(v: boolean): void };
      importer(): void;
      etat(): string;
    };

  function ouvrir(permissions: string[]): void {
    service = {
      analyserImport: vi.fn().mockReturnValue(of(ANALYSE)),
      importer: vi.fn().mockReturnValue(of({ totalLignes: 3, crees: 1, reembauches: 1, misAJour: 0, inchanges: 0, fonctionsCreees: ['Grutier'], chantiersCrees: [], chantiersReactives: ['C9'], ignores: 1, lignesIgnorees: ANALYSE.lignesIgnorees })),
      importerCnss: vi.fn().mockReturnValue(of({ totalLignes: 2, misAJour: 1, inchanges: 0, sansDeclaration: 0, doublons: 0, ignores: 1, lignesIgnorees: [] })),
      telechargerModele: vi.fn(),
      telechargerModeleCnss: vi.fn()
    };
    TestBed.configureTestingModule({ providers: [fournirPermissions(permissions).providers, { provide: EmployeeService, useValue: service }] });
    fixture = TestBed.createComponent(EmployeeImportWizardComponent);
    fixture.componentRef.setInput('visible', true);
    fixture.detectChanges();
  }

  function deposer(): void {
    const champ = document.createElement('input');
    champ.type = 'file';
    const transfert = new DataTransfer();
    transfert.items.add(new File(['x'], 'fichier.xlsx'));
    champ.files = transfert.files;
    composant().surFichier({ target: champ } as unknown as Event);
    fixture.detectChanges();
  }

  it('commence par le choix du type quand les deux imports sont permis', () => {
    ouvrir([...EMBAUCHE, ...CNSS]);

    expect(composant().etapes()).toEqual(['type', 'modele', 'fichier', 'verification']);
    expect(racine().textContent).toContain('Déclarations CNSS');
  });

  it('passe le choix du type quand un seul import est permis', () => {
    ouvrir(EMBAUCHE);

    expect(composant().etape()).toBe('modele');
    expect(composant().etapes()).toEqual(['modele', 'fichier', 'verification']);
  });

  it('vérifie le fichier, montre ce que l’import fera, puis importe avec la confirmation des mineurs', () => {
    ouvrir(EMBAUCHE);
    const importe = vi.fn();
    fixture.componentInstance.importe.subscribe(importe);
    composant().suivant();
    deposer();

    expect(service.analyserImport).toHaveBeenCalledTimes(1);
    expect(composant().etape()).toBe('verification');
    expect(racine().textContent).toContain('Fonctions créées : Grutier');
    expect(racine().textContent).toContain('Chantiers clôturés réactivés : C9');
    expect(racine().textContent).toContain('sorti(e) en 06/2024');

    composant().confirmerMineurs.set(true);
    composant().importer();
    fixture.detectChanges();

    expect(service.importer).toHaveBeenCalledWith(expect.any(File), true);
    expect(composant().etat()).toBe('termine');
    expect(importe).toHaveBeenCalledTimes(1);
  });

  it('importe les déclarations CNSS sans étape de vérification', () => {
    ouvrir([...EMBAUCHE, ...CNSS]);
    composant().choisirType('cnss');
    fixture.detectChanges();

    expect(composant().etapes()).toEqual(['type', 'modele', 'fichier']);
    composant().suivant();
    composant().suivant();
    deposer();
    composant().importer();
    fixture.detectChanges();

    expect(service.analyserImport).not.toHaveBeenCalled();
    expect(service.importerCnss).toHaveBeenCalledTimes(1);
    expect(composant().etat()).toBe('termine');
  });
});
