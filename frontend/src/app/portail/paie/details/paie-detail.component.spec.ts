import { registerLocaleData } from '@angular/common';
import localeFr from '@angular/common/locales/fr';
import { LOCALE_ID } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { Observable, of, Subject } from 'rxjs';

import { fournirPermissions, fournirRoute } from '../../../shared/testing/ecrans';
import { ConfirmDialogService } from '../../../shared/ui/feedback/feedback.service';
import { ListesVisitees } from '../../../shared/ui/retour/listes-visitees.service';
import { AuditService } from '../../audit/services/audit.service';
import { Paie } from '../models/paie.model';
import { PaieService } from '../services/paie.service';
import { PaieDetailComponent } from './paie-detail.component';

registerLocaleData(localeFr);

const BULLETIN: Paie = {
  id: 8,
  version: 0,
  employee: { id: 9, nomPrenom: 'Ali Alaoui', cin: 'AB123' },
  periode: '2026-08',
  fonction: { id: 1, abreviation: 'MACON' },
  chantier: { id: 2, code: 'C196', designation: 'Marrakech' },
  equipe: { id: 3, code: 'CH', libelle: 'Chauffeurs' },
  nombreJoursTravailles: 26,
  joursRecuperationOuvrable: 1,
  joursRecuperationDimanche: null,
  salaireMensuel: 4000,
  primeRoulageOrdinaire: 120.5,
  primeRoulageDimanche: null,
  salaireTotal: 4350.5,
  observation: null
};

describe('PaieDetailComponent', () => {
  const service = { getById: vi.fn(), delete: vi.fn() };
  const audit = { historique: vi.fn() };

  function afficher(permissions: string[], bulletin: Paie = BULLETIN, chargement: Observable<Paie> = of(bulletin)) {
    service.getById.mockReset().mockReturnValue(chargement);
    service.delete.mockReset().mockReturnValue(of(undefined));
    audit.historique.mockReset().mockReturnValue(of({ content: [], page: { size: 10, number: 0, totalElements: 0, totalPages: 0 } }));
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: LOCALE_ID, useValue: 'fr-FR' },
        fournirRoute({ id: '8' }),
        fournirPermissions(permissions).providers,
        { provide: PaieService, useValue: service },
        { provide: AuditService, useValue: audit }
      ]
    });
    const fixture = TestBed.createComponent(PaieDetailComponent);
    fixture.detectChanges();
    return { fixture, page: fixture.nativeElement as HTMLElement };
  }

  const valeurs = (page: HTMLElement) => Array.from(page.querySelectorAll('dd')).map((d) => d.textContent?.replace(/\s/g, ' ').trim());

  it('charge le bulletin de l’adresse et affiche l’employé, la période, l’affectation et les montants', () => {
    const { page } = afficher(['PAIE_READ']);

    expect(service.getById).toHaveBeenCalledWith(8);
    expect(page.querySelector('h1')?.textContent).toBe('Ali Alaoui, août 2026');
    expect(valeurs(page)).toEqual(['4 351 DH', '4 000 DH', '121 DH', '0 DH', '26', '1', '0', 'MACON', 'C196 Marrakech', 'Chauffeurs (CH)', 'Aucune']);
  });

  it('annonce le chargement et propose une reprise si le bulletin ne peut pas être lu', () => {
    const chargement = new Subject<Paie>();
    const { fixture, page } = afficher(['PAIE_READ'], BULLETIN, chargement);
    expect(page.textContent).toContain('Chargement du bulletin…');
    expect(page.querySelector('dl')).toBeNull();

    chargement.error(new Error('indisponible'));
    fixture.detectChanges();
    expect(page.querySelector('[role="alert"]')?.textContent).toContain('Impossible de charger le bulletin');
    service.getById.mockReturnValue(of(BULLETIN));
    (page.querySelector('stp-message button') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(page.querySelector('h1')?.textContent).toContain('Ali Alaoui');
  });

  it('nomme une équipe absente, et affiche l’observation saisie', () => {
    const { page } = afficher(['PAIE_READ'], { ...BULLETIN, equipe: null, observation: 'Heures de nuit' });
    expect(valeurs(page).slice(-2)).toEqual(['Sans équipe', 'Heures de nuit']);
  });

  it('propose « Modifier » seulement à qui peut écrire', () => {
    expect(afficher(['PAIE_READ', 'PAIE_WRITE', 'EMPLOYEE_UPDATE']).page.querySelector('a[href="/paie/8/edit"]')).not.toBeNull();
    TestBed.resetTestingModule();
    expect(afficher(['PAIE_READ']).page.querySelector('a[href="/paie/8/edit"]')).toBeNull();
  });

  it('ne propose la fiche et la suppression qu’à qui en a le droit', () => {
    expect(afficher(['PAIE_READ']).fixture.componentInstance['autresActions']()).toEqual([]);
    TestBed.resetTestingModule();
    const { fixture } = afficher(['PAIE_READ', 'EMPLOYEE_READ', 'PAIE_DELETE']);
    expect(fixture.componentInstance['autresActions']().map((a) => a.label)).toEqual(['Voir la fiche de l’employé', 'Supprimer le bulletin']);
  });

  it('supprime après confirmation, puis revient à la liste telle qu’on l’a quittée', () => {
    const { fixture } = afficher(['PAIE_READ', 'PAIE_DELETE']);
    TestBed.inject(ListesVisitees).retenir('/paie', '/paie?periode=2026-08&page=2');
    const confirmer = vi.spyOn(TestBed.inject(ConfirmDialogService), 'confirm').mockImplementation(() => undefined);
    const navigation = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);

    fixture.componentInstance['autresActions']()[0].command();
    expect(service.delete).not.toHaveBeenCalled();
    expect(confirmer.mock.calls[0][0].message).toContain('Ali Alaoui (août 2026)');

    confirmer.mock.calls[0][0].accept!();
    expect(service.delete).toHaveBeenCalledWith(8);
    expect(navigation).toHaveBeenCalledWith('/paie?periode=2026-08&page=2');
  });

  it('ne propose l’historique qu’avec la permission d’audit, et ne le charge qu’à l’ouverture', async () => {
    expect(afficher(['PAIE_READ']).page.querySelector('[role="tab"]')).toBeNull();
    TestBed.resetTestingModule();

    const { fixture, page } = afficher(['PAIE_READ', 'AUDIT_READ']);
    expect(audit.historique).not.toHaveBeenCalled();
    fixture.componentInstance['ouvrirOnglet']('historique');
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(page.querySelectorAll('[role="tab"]')).toHaveLength(2);
    expect(audit.historique).toHaveBeenCalledWith('Paie', 8, expect.anything());
  });
});
