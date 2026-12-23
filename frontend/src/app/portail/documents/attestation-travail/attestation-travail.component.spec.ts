import { registerLocaleData } from '@angular/common';
import localeFr from '@angular/common/locales/fr';
import { LOCALE_ID } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';

import { fournirPermissions } from '../../../shared/testing/ecrans';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { Employee } from '../../employee/models/employee.model';
import { EmployeeService } from '../../employee/services/employee.service';
import { AttestationTravailComponent, raisonsAttestationImpossible } from './attestation-travail.component';

registerLocaleData(localeFr);

const DECLARE: Employee = {
  id: 9, version: 0, nomPrenom: 'ALAMI YOUSSEF', cin: 'AB123456', dateNaissance: '1990-03-07', dateEmbauche: '2024-06-01',
  fonction: { id: 1, abreviation: 'CHAUFFEUR CAMION' }, chantier: { id: 2, code: 'C196' }, equipe: null, salaire: null,
  typeSalaire: null, statut: 'ACTIF', matriculeCnss: '123456789', dateDeclarationCnss: '2024-06-01', civilite: 'MONSIEUR'
};

describe('raisonsAttestationImpossible', () => {
  it('n’a rien à objecter pour un employé en poste et déclaré', () => {
    expect(raisonsAttestationImpossible(DECLARE)).toEqual([]);
  });

  it('nomme chaque manque, comme le serveur', () => {
    expect(raisonsAttestationImpossible({ ...DECLARE, matriculeCnss: null, dateDeclarationCnss: null })).toEqual([
      'le matricule CNSS n’est pas renseigné',
      'la date de déclaration CNSS n’est pas renseignée'
    ]);
  });

  it('ne dit que la sortie pour un employé sorti', () => {
    expect(raisonsAttestationImpossible({ ...DECLARE, statut: 'INACTIF', matriculeCnss: null })).toEqual(['cet employé a quitté son poste']);
  });

  it('refuse la date d’avant le retour d’un employé à redéclarer', () => {
    expect(raisonsAttestationImpossible({ ...DECLARE, cnssARedeclarer: true })).toEqual(['la date de déclaration CNSS date d’avant son retour']);
  });
});

describe('AttestationTravailComponent', () => {
  const service = { dossierTravail: vi.fn(), search: vi.fn(), attestationTravail: vi.fn() };
  const notifications = { add: vi.fn() };

  afterEach(() => vi.restoreAllMocks());

  function afficher(employe: Employee, permissions: string[] = ['DOCUMENT_TRAVAIL_EDITER']) {
    service.dossierTravail.mockReset().mockReturnValue(of({ employe, periodes: [] }));
    service.attestationTravail.mockReset().mockReturnValue(of(new Blob(['%PDF'], { type: 'application/pdf' })));
    service.search.mockReturnValue(of({ content: [employe], page: { totalElements: 1, number: 0, size: 20, totalPages: 1 } }));
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: LOCALE_ID, useValue: 'fr-FR' },
        fournirPermissions(['DOCUMENT_ADMIN_EDITER', 'EMPLOYEE_READ', ...permissions]).providers,
        { provide: EmployeeService, useValue: service },
        { provide: NotificationService, useValue: notifications }
      ]
    });
    const fixture = TestBed.createComponent(AttestationTravailComponent);
    fixture.detectChanges();
    const composant = fixture.componentInstance as unknown as { form: { employeeId: () => { value: { set(v: number): void } }; civilite: () => { value: { (): unknown; set(v: string): void } } } };
    composant.form.employeeId().value.set(employe.id);
    fixture.detectChanges();
    return { fixture, page: fixture.nativeElement as HTMLElement, composant };
  }

  it('montre ce qui sera imprimé et propose la civilité de la fiche', async () => {
    const { fixture, page, composant } = afficher(DECLARE);
    await fixture.whenStable();
    fixture.detectChanges();

    const faits = page.querySelector('.app-facts')?.textContent?.replace(/\s+/g, ' ');
    expect(faits).toContain('AB123456');
    expect(faits).toContain('123456789');
    expect(faits).toContain('01/06/2024');
    expect(faits).toContain('CHAUFFEUR CAMION');
    expect(composant.form.civilite().value()).toBe('MONSIEUR');
    const bouton = page.querySelector('button[type="submit"]') as HTMLButtonElement;
    expect(bouton.disabled).toBe(false);
  });

  it('sans le droit des documents de travail, dit pourquoi l’attestation n’est pas délivrée et garde l’accès à la domiciliation', () => {
    const { page } = afficher(DECLARE, []);

    expect(page.textContent).toContain('Demandez le droit « Éditer l’attestation et le certificat de travail »');
    expect(page.querySelector('form')).toBeNull();
    expect(page.querySelector('a[href="/documents/domiciliation"]')).not.toBeNull();
  });

  it('montre le libellé complet de la fonction quand il est renseigné', async () => {
    const { fixture, page } = afficher({ ...DECLARE, fonction: { id: 1, abreviation: 'CHAUFFEUR CAMION', libelle: 'Chauffeur de camion porteur' } });
    await fixture.whenStable();
    fixture.detectChanges();

    const faits = page.querySelector('.app-facts')?.textContent?.replace(/\s+/g, ' ');
    expect(faits).toContain('Chauffeur de camion porteur');
    expect(faits).not.toContain('CHAUFFEUR CAMION');
  });

  it('explique pourquoi l’attestation est impossible et bloque l’impression', async () => {
    const { fixture, page } = afficher({ ...DECLARE, matriculeCnss: null });
    await fixture.whenStable();
    fixture.detectChanges();

    expect(page.textContent).toContain('Attestation impossible : le matricule CNSS n’est pas renseigné');
    const bouton = page.querySelector('button[type="submit"]') as HTMLButtonElement;
    expect(bouton.disabled).toBe(true);
  });

  it.each([
    { permissions: ['DOCUMENT_TRAVAIL_EDITER', 'EMPLOYEE_CNSS_READ', 'EMPLOYEE_CNSS_WRITE'], conseil: 'Saisissez la nouvelle date ci-dessous.' },
    { permissions: ['DOCUMENT_TRAVAIL_EDITER'], conseil: 'Demandez au chargé RH de compléter la déclaration CNSS.' }
  ])('à redéclarer, conseille selon le droit de saisir : $conseil', async ({ permissions, conseil }) => {
    const { fixture, page } = afficher({ ...DECLARE, cnssARedeclarer: true }, permissions);
    await fixture.whenStable();
    fixture.detectChanges();

    expect(page.textContent).toContain(conseil);
  });

  async function imprimer(employe: Employee = DECLARE) {
    const vue = afficher(employe);
    await vue.fixture.whenStable();
    vue.fixture.detectChanges();
    notifications.add.mockReset();
    vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:attestation');
    vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => undefined);
    return vue;
  }

  it('télécharge l’attestation en Word avec la civilité choisie', async () => {
    const { fixture, page, composant } = await imprimer();
    const telecharger = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    composant.form.civilite().value.set('MADAME');

    (page.querySelector('button[type="submit"]') as HTMLButtonElement).click();
    await fixture.whenStable();

    expect(service.attestationTravail).toHaveBeenCalledWith(9, 'MADAME');
    expect(telecharger).toHaveBeenCalled();
    expect(notifications.add).toHaveBeenCalledWith(expect.objectContaining({ severity: 'success', detail: 'ALAMI YOUSSEF' }));
  });

  it('ne recharge pas la fiche quand la civilité change : le choix de l’utilisateur reste', async () => {
    const { fixture, composant } = afficher(DECLARE);
    await fixture.whenStable();
    service.dossierTravail.mockClear();

    composant.form.civilite().value.set('MADAME');
    fixture.detectChanges();
    await fixture.whenStable();

    expect(service.dossierTravail).not.toHaveBeenCalled();
    expect(composant.form.civilite().value()).toBe('MADAME');
  });

  it('laisse l’intercepteur annoncer l’échec, sans second message', async () => {
    const { fixture, page } = await imprimer();
    service.attestationTravail.mockReturnValue(throwError(() => new Error('refus')));
    const telecharger = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);

    (page.querySelector('button[type="submit"]') as HTMLButtonElement).click();
    await fixture.whenStable();

    expect(telecharger).not.toHaveBeenCalled();
    expect(notifications.add).not.toHaveBeenCalledWith(expect.objectContaining({ severity: 'error' }));
    expect((page.querySelector('button[type="submit"]') as HTMLButtonElement).disabled).toBe(false);
  });
});
