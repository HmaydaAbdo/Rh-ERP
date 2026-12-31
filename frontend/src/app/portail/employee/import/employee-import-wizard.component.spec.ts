import { attendreGrille } from '../../../shared/testing/grille';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

import { fournirPermissions } from '../../../shared/testing/ecrans';
import { CnssImportResult, EmployeeImportAnalyse, EmployeeStatutsAnalyse } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';
import { EmployeeImportWizardComponent } from './employee-import-wizard.component';

const EMBAUCHE = ['EMPLOYEE_READ', 'EMPLOYEE_IDENTITE_WRITE', 'EMPLOYEE_EMPLOI_WRITE', 'EMPLOYEE_PERSONNEL_READ', 'EMPLOYEE_PERSONNEL_WRITE', 'EMPLOYEE_IMPORT'];
const SORTIE = ['EMPLOYEE_READ', 'EMPLOYEE_SORTIE'];
const CNSS = ['EMPLOYEE_READ', 'EMPLOYEE_CNSS_IMPORT', 'EMPLOYEE_CNSS_READ', 'EMPLOYEE_CNSS_WRITE'];

const ANALYSE: EmployeeImportAnalyse = {
  totalLignes: 3,
  nouveaux: [{ numeroLigne: 2, cin: 'AB1', nomPrenom: 'Nouveau', age: 17, fonctionACreer: 'Grutier', changements: [] }],
  retours: [{ numeroLigne: 3, cin: 'AB2', nomPrenom: 'Ancien', employeId: 7, periodeSortie: 202406, dateEmbauche: '2024-08-01', changements: [] }],
  misesAJour: [],
  conserves: [{ numeroLigne: 5, cin: 'AB5', nomPrenom: 'En Poste', employeId: 5, changements: [{ champ: 'Salaire', avant: '4 000', apres: '120' }] }],
  inchanges: 0,
  mineurs: [{ numeroLigne: 2, cin: 'AB1', nomPrenom: 'Nouveau', age: 17, changements: [] }],
  doublons: [],
  fonctionsACreer: ['Grutier'],
  chantiersACreer: [],
  chantiersAReactiver: ['C9'],
  lignesIgnorees: [{ numeroLigne: 4, cin: null, nomPrenom: null, raison: 'Champs obligatoires manquants' }]
};

const CNSS_ANALYSE: CnssImportResult = {
  ecrit: false, totalLignes: 2, misAJour: 1, inchanges: 0, debuts: 0, fins: 1, sansDeclaration: 0, doublons: 0, ignores: 1,
  remplacements: [{ numeroLigne: 2, cin: 'AB1', nomPrenom: 'Déclaré', employeId: 1, changements: [{ champ: 'Matricule CNSS', avant: '111', apres: '222' }] }],
  lignesIgnorees: [{ numeroLigne: 3, cin: 'ZZ9', nomPrenom: null, raison: 'Aucun employé avec ce CIN' }],
  aVerifier: [{ numeroLigne: 2, cin: 'AB1', nomPrenom: 'Déclaré', raison: 'Fin de déclaration le 02/07/2024, sortie en 06/2024' }]
};

const STATUTS: EmployeeStatutsAnalyse = {
  periode: '2026-11',
  totalLignes: 4,
  sorties: [
    { numeroLigne: 2, employeId: 1, cin: 'AB1', nomPrenom: 'Premier', motif: 'Abandon', motifActuel: null },
    { numeroLigne: 3, employeId: 2, cin: 'AB2', nomPrenom: 'Deuxième', motif: 'STC', motifActuel: null }
  ],
  corrections: [{ numeroLigne: 4, employeId: 3, cin: 'AB3', nomPrenom: 'Troisième', motif: 'STC', motifActuel: 'Abandon' }],
  dejaAJour: 0,
  lignesIgnorees: [{ numeroLigne: 5, cin: 'ZZ9', nomPrenom: null, raison: 'Aucun employé avec ce CIN' }]
};

describe('EmployeeImportWizardComponent', () => {
  let fixture: ComponentFixture<EmployeeImportWizardComponent>;
  let service: Record<
    'analyserImport' | 'importer' | 'analyserCnss' | 'importerCnss' | 'telechargerModele' | 'telechargerModeleCnss' | 'telechargerModeleCnssPrerempli' | 'analyserStatuts' | 'importerStatuts',
    ReturnType<typeof vi.fn>
  >;
  const racine = () => document.body;
  const composant = () =>
    fixture.componentInstance as unknown as {
      etape(): string;
      etapes(): string[];
      choisirType(t: string): void;
      suivant(): void;
      surFichier(e: Event): void;
      confirmerMineurs: { set(v: boolean): void };
      confirmerFonction(nom: string, valeur: boolean): void;
      importer(): void;
      etat(): string;
      confirmerLot(lignes: unknown[], valeur: boolean): void;
      cocher(id: number, valeur: boolean): void;
      aEnregistrer(): number;
    };

  function ouvrir(permissions: string[]): void {
    service = {
      analyserImport: vi.fn().mockReturnValue(of(ANALYSE)),
      importer: vi.fn().mockReturnValue(of({ totalLignes: 3, crees: 1, reembauches: 1, misAJour: 0, inchanges: 0, fonctionsCreees: ['Grutier'], chantiersCrees: [], chantiersReactives: ['C9'], ignores: 1, lignesIgnorees: ANALYSE.lignesIgnorees })),
      analyserCnss: vi.fn().mockReturnValue(of(CNSS_ANALYSE)),
      importerCnss: vi.fn().mockReturnValue(of({ ...CNSS_ANALYSE, ecrit: true })),
      telechargerModele: vi.fn(),
      telechargerModeleCnss: vi.fn(),
      telechargerModeleCnssPrerempli: vi.fn().mockReturnValue(of(new Blob(['PK']))),
      analyserStatuts: vi.fn().mockReturnValue(of(STATUTS)),
      importerStatuts: vi.fn().mockReturnValue(of({ periode: '2026-11', sorties: 1, corrections: 1, ignores: 0, lignesIgnorees: [] }))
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

  it('vérifie le fichier, montre ce que l’import fera, puis importe avec les confirmations cochées', () => {
    ouvrir(EMBAUCHE);
    const importe = vi.fn();
    fixture.componentInstance.importe.subscribe(importe);
    composant().suivant();
    deposer();

    expect(service.analyserImport).toHaveBeenCalledTimes(1);
    expect(composant().etape()).toBe('verification');
    expect(racine().textContent).toContain('Créer la fonction « Grutier »');
    expect(racine().textContent).toContain('Salaire : 4 000 sur la fiche, 120 dans le fichier');
    // Rien n'est coché d'office : la ligne du mineur, à la fonction inconnue, ne compte pas encore.
    expect(composant().aEnregistrer()).toBe(1);
    expect(racine().textContent).toContain('Chantiers clôturés réactivés : C9');
    expect(racine().textContent).toContain('sorti(e) en 06/2024');

    composant().confirmerMineurs.set(true);
    expect(composant().aEnregistrer()).toBe(1);
    composant().confirmerFonction('Grutier', true);
    expect(composant().aEnregistrer()).toBe(2);
    composant().importer();
    fixture.detectChanges();

    expect(service.importer).toHaveBeenCalledWith(expect.any(File), { mineurs: true, fonctions: ['Grutier'], chantiers: [], doublons: [] });
    expect(composant().etat()).toBe('termine');
    expect(importe).toHaveBeenCalledTimes(1);
  });

  it('montre la fiche au CIN presque identique et n’importe la ligne que confirmée', () => {
    const doublon = { numeroLigne: 2, cin: 'ZD372002', nomPrenom: 'Mal Tapé', changements: [], fichesProches: [{ employeId: 7, numeroLigne: null, nomPrenom: 'Fiche Connue', cin: 'ZD372001' }] };
    ouvrir(EMBAUCHE);
    service.analyserImport.mockReturnValue(of({ ...ANALYSE, nouveaux: [doublon], retours: [], mineurs: [], fonctionsACreer: [], doublons: [doublon] }));
    composant().suivant();
    deposer();

    expect(racine().textContent).toContain('Doublons probables');
    expect(racine().querySelector('app-doublon-cin a')?.textContent).toContain('Fiche Connue');
    expect(composant().aEnregistrer()).toBe(0);

    racine().querySelector<HTMLInputElement>('app-doublon-cin input')!.click();
    fixture.detectChanges();
    expect(composant().aEnregistrer()).toBe(1);
    composant().importer();

    expect(service.importer).toHaveBeenCalledWith(expect.any(File), expect.objectContaining({ doublons: ['ZD372002'] }));
  });

  it('vérifie les déclarations CNSS et n’enregistre qu’après confirmation', () => {
    ouvrir([...EMBAUCHE, ...CNSS]);
    composant().choisirType('cnss');
    fixture.detectChanges();

    expect(composant().etapes()).toEqual(['type', 'modele', 'fichier', 'verification']);
    composant().suivant();
    fixture.detectChanges();
    vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:modele');
    vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => undefined);
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    Array.from(racine().querySelectorAll('button')).find((b) => b.textContent?.trim() === 'Employés sortis, dates manquantes')!.click();
    expect(service.telechargerModeleCnssPrerempli).toHaveBeenCalledWith('SORTIS');
    vi.restoreAllMocks();
    composant().suivant();
    deposer();

    expect(composant().etape()).toBe('verification');
    expect(racine().textContent).toContain('Matricule CNSS : 111 → 222');
    expect(racine().textContent).toContain('Fin de déclaration le 02/07/2024, sortie en 06/2024');
    expect(service.importerCnss).not.toHaveBeenCalled();
    composant().importer();
    fixture.detectChanges();

    expect(service.analyserImport).not.toHaveBeenCalled();
    expect(service.importerCnss).toHaveBeenCalledTimes(1);
    expect(composant().etat()).toBe('termine');
  });

  it('propose les statuts de sortie à qui peut sortir un employé', () => {
    ouvrir([...EMBAUCHE, ...SORTIE]);

    expect(racine().textContent).toContain('Statuts de sortie');
  });

  it('montre les sorties par groupe, cochées d’office, et n’enregistre que les lignes confirmées', async () => {
    ouvrir(SORTIE);
    const importe = vi.fn();
    fixture.componentInstance.importe.subscribe(importe);

    expect(composant().etapes()).toEqual(['modele', 'fichier', 'verification']);
    composant().suivant();
    deposer();

    expect(service.analyserStatuts).toHaveBeenCalledTimes(1);
    expect(composant().etape()).toBe('verification');
    await attendreGrille(fixture);
    const texte = racine().textContent ?? '';
    expect(texte).toContain('novembre 2026');
    expect(texte).toContain('Abandons (1)');
    expect(texte).toContain('Motifs à corriger (1)');
    expect(texte).toContain('Abandon → STC');
    expect(texte).toContain('Aucun employé avec ce CIN');
    expect(composant().aEnregistrer()).toBe(3);

    composant().confirmerLot(STATUTS.corrections, false);
    composant().cocher(1, false);
    expect(composant().aEnregistrer()).toBe(1);
    composant().confirmerLot(STATUTS.corrections, true);
    composant().importer();
    fixture.detectChanges();

    expect(service.importerStatuts).toHaveBeenCalledWith('2026-11', [
      { employeId: 2, motif: 'STC' },
      { employeId: 3, motif: 'STC' }
    ]);
    expect(composant().etat()).toBe('termine');
    expect(racine().textContent).toContain('1 sortie(s) enregistrée(s)');
    expect(importe).toHaveBeenCalledTimes(1);
  });

  it('termine sans bouton grisé quand le fichier des statuts est déjà enregistré', () => {
    ouvrir(SORTIE);
    service.analyserStatuts.mockReturnValue(of({ ...STATUTS, sorties: [], corrections: [], dejaAJour: 34, lignesIgnorees: [] }));
    composant().suivant();
    deposer();

    expect(composant().aEnregistrer()).toBe(0);
    expect(racine().textContent).toContain('Tout est déjà à jour');
    const terminer = [...racine().querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Terminer');
    expect(terminer).toBeDefined();
    expect(terminer?.disabled).toBe(false);
    terminer?.click();
    fixture.detectChanges();

    expect(fixture.componentInstance.visible()).toBe(false);
    expect(service.importerStatuts).not.toHaveBeenCalled();
  });

  it('dit de cocher une sortie quand toutes sont décochées, et permet de terminer', () => {
    ouvrir(SORTIE);
    composant().suivant();
    deposer();
    composant().confirmerLot([...STATUTS.sorties, ...STATUTS.corrections], false);
    fixture.detectChanges();

    expect(racine().textContent).toContain('Aucune sortie cochée');
    expect([...racine().querySelectorAll('button')].some((b) => b.textContent?.trim() === 'Terminer')).toBe(true);
  });
});
