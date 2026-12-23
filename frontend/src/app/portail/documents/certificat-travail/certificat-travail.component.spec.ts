import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { fournirPermissions } from '../../../shared/testing/ecrans';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { PeriodeEmploi } from '../../cycle/cycle.model';
import { Employee } from '../../employee/models/employee.model';
import { EmployeeService } from '../../employee/services/employee.service';
import { CertificatTravailComponent, raisonsCertificatImpossible } from './certificat-travail.component';

const SORTI: Employee = {
  id: 9, version: 0, nomPrenom: 'SALMI NADIA', cin: 'CT123456', dateNaissance: '1990-03-07', dateEmbauche: '2024-09-02',
  fonction: { id: 1, abreviation: 'AGENT' }, chantier: null, equipe: null, salaire: null, typeSalaire: null,
  statut: 'INACTIF', matriculeCnss: '123456789', dateDeclarationCnss: '2024-09-10', civilite: 'MADAME'
};
const ANCIENNE: PeriodeEmploi = {
  numero: 1, dateEmbauche: '2024-02-01', sortie: '2024-06', motif: 'STC', enCours: false, dureeMois: 5, chantier: 'C1',
  dateDeclarationCnss: '2024-02-05', dateFinDeclarationCnss: '2024-06-30'
};
const DERNIERE: PeriodeEmploi = { ...ANCIENNE, numero: 2, dateEmbauche: '2024-09-02', sortie: '2025-03', dateDeclarationCnss: '2024-09-10', dateFinDeclarationCnss: null };
const CNSS = ['DOCUMENT_TRAVAIL_EDITER', 'EMPLOYEE_CNSS_READ', 'EMPLOYEE_CNSS_WRITE', 'EMPLOYEE_UPDATE'];

describe('raisonsCertificatImpossible', () => {
  it('accepte une période terminée et complète, et nomme chaque manque', () => {
    expect(raisonsCertificatImpossible(SORTI, ANCIENNE)).toEqual([]);
    expect(raisonsCertificatImpossible({ ...SORTI, matriculeCnss: null }, { ...ANCIENNE, dateDeclarationCnss: null, dateFinDeclarationCnss: null })).toEqual([
      'le matricule CNSS n’est pas renseigné',
      'la date de début de déclaration CNSS n’est pas renseignée',
      'la date de fin de déclaration CNSS n’est pas renseignée'
    ]);
  });

  it('refuse un employé en poste, ou sans mois de sortie', () => {
    expect(raisonsCertificatImpossible({ ...SORTI, statut: 'ACTIF' }, ANCIENNE)).toEqual(['cet employé est encore en poste']);
    expect(raisonsCertificatImpossible(SORTI, null)).toEqual(['aucun mois de sortie n’est enregistré']);
  });
});

describe('CertificatTravailComponent', () => {
  const service = { dossierTravail: vi.fn(), search: vi.fn(), certificatTravail: vi.fn(), declarerPeriode: vi.fn() };

  afterEach(() => vi.restoreAllMocks());

  async function afficher(periodes: PeriodeEmploi[], permissions: string[] = CNSS) {
    service.dossierTravail.mockReset().mockReturnValue(of({ employe: SORTI, periodes }));
    service.search.mockReset().mockReturnValue(of({ content: [SORTI], page: { totalElements: 1, number: 0, size: 20, totalPages: 1 } }));
    service.certificatTravail.mockReset().mockReturnValue(of(new Blob(['PK'])));
    // La réponse suit les droits de la fiche (mois de sortie masqué) : la page relit son dossier.
    service.declarerPeriode.mockReset().mockImplementation(() => {
      service.dossierTravail.mockReturnValue(of({ employe: SORTI, periodes: periodes.map((p) => ({ ...p, dateFinDeclarationCnss: '2025-03-31' })) }));
      return of(periodes.map((p) => ({ ...p, sortie: null })));
    });
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        fournirPermissions(['DOCUMENT_ADMIN_EDITER', 'EMPLOYEE_READ', ...permissions]).providers,
        { provide: EmployeeService, useValue: service },
        { provide: NotificationService, useValue: { add: vi.fn() } }
      ]
    });
    const fixture = TestBed.createComponent(CertificatTravailComponent);
    const stabiliser = async (): Promise<void> => {
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
    };
    await stabiliser();
    const composant = fixture.componentInstance as unknown as {
      form: { employeeId: () => { value: { set(v: number): void } }; sortie: () => { value: { (): string | null; set(v: string): void } }; civilite: () => { value: { (): string | null; set(v: string): void } } };
    };
    if (permissions.includes('DOCUMENT_TRAVAIL_EDITER')) {
      composant.form.employeeId().value.set(9);
      await stabiliser();
    }
    const page = fixture.nativeElement as HTMLElement;
    return { page, composant, stabiliser, envoyer: () => page.querySelector<HTMLButtonElement>('button[type="submit"]')! };
  }

  it('propose la dernière période, bloque tant que sa fin manque, et laisse choisir l’ancienne', async () => {
    const { page, composant, stabiliser, envoyer } = await afficher([ANCIENNE, DERNIERE]);

    expect(composant.form.sortie().value()).toBe('2025-03');
    expect(page.textContent).toContain('Certificat impossible : la date de fin de déclaration CNSS n’est pas renseignée.');
    expect(envoyer().disabled).toBe(true);

    composant.form.sortie().value.set('2024-06');
    await stabiliser();
    expect(page.textContent).toContain('30/06/2024');
    expect(envoyer().disabled).toBe(false);

    vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:certificat');
    vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => undefined);
    const telecharger = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    envoyer().click();
    await stabiliser();
    expect(service.certificatTravail).toHaveBeenCalledWith(9, { sortie: '2024-06', civilite: 'MADAME' });
    expect(telecharger).toHaveBeenCalled();
  });

  it('se débloque sur place quand la fin est saisie', async () => {
    const { page, composant, stabiliser, envoyer } = await afficher([DERNIERE]);
    composant.form.civilite().value.set('MONSIEUR');
    const bouton = (texte: string) => Array.from(document.querySelectorAll('button')).find((b) => b.textContent?.trim() === texte)!;

    page.querySelector<HTMLButtonElement>('app-employee-declaration-periode button')!.click();
    await stabiliser();
    const fin = document.querySelector<HTMLInputElement>('#declarationFin')!;
    fin.value = '2025-04-02';
    fin.dispatchEvent(new Event('input'));
    await stabiliser();
    expect(document.body.textContent).toContain('n’est pas dans le mois de sortie');
    bouton('Enregistrer').click();
    await stabiliser();

    expect(service.declarerPeriode).toHaveBeenCalledWith(9, { numero: 2, dateDeclarationCnss: '2024-09-10', dateFinDeclarationCnss: '2025-04-02' });
    expect(composant.form.civilite().value()).toBe('MONSIEUR');
    expect(envoyer().disabled).toBe(false);
  });

  it('sans le droit des documents dit lequel demander ; avec lui seul, sans la CNSS, délivre mais ne propose pas la saisie', async () => {
    const { page } = await afficher([DERNIERE], []);
    expect(page.textContent).toContain('Demandez le droit « Éditer l’attestation et le certificat de travail »');
    expect(page.querySelector('form')).toBeNull();

    TestBed.resetTestingModule();
    const lecture = await afficher([ANCIENNE, DERNIERE], ['DOCUMENT_TRAVAIL_EDITER']);
    expect(lecture.page.textContent).toContain('Demandez au chargé RH de compléter les dates CNSS.');
    expect(lecture.page.querySelector('app-employee-declaration-periode button')).toBeNull();
    lecture.composant.form.sortie().value.set('2024-06');
    await lecture.stabiliser();
    expect(lecture.envoyer().disabled).toBe(false);
  });
});
