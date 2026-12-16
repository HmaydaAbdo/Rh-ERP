import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { EMPTY, of } from 'rxjs';

import { fournirPermissions } from '../../../shared/testing/ecrans';
import { ConfirmDialogService, NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { Banque } from '../models/banque.model';
import { BanqueService } from '../services/banque.service';
import { BanqueListComponent } from './banque-list.component';

const BANQUE: Banque = { id: 1, nom: 'Banque test', sigle: 'BT', genreDirecteur: 'MONSIEUR', effectif: 3, version: 0 };

describe('BanqueListComponent', () => {
  const service = { search: vi.fn(), delete: vi.fn() };

  function afficher(permissions: string[]) {
    service.search.mockReset().mockReturnValue(of({ content: [BANQUE, { ...BANQUE, id: 2, sigle: 'BM', genreDirecteur: null }], page: { totalElements: 2 } }));
    service.delete.mockReset().mockReturnValue(of(undefined));
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: ActivatedRoute, useValue: { snapshot: { paramMap: convertToParamMap({}), queryParamMap: convertToParamMap({ recherche: 'B' }) }, queryParamMap: EMPTY } }, fournirPermissions(permissions).providers, { provide: BanqueService, useValue: service }]
    });
    const fixture = TestBed.createComponent(BanqueListComponent);
    fixture.detectChanges();
    return fixture;
  }

  it('charge les banques avec le filtre de l’URL et décrit le genre du directeur', () => {
    const fixture = afficher(['BANQUE_READ']);
    const composant = fixture.componentInstance as unknown as { libelleGenre(b: Banque): string; onLazyLoad(e: unknown): void };

    composant.onLazyLoad({ first: 0, rows: 10, sortField: 'sigle', sortOrder: 1 });

    expect(service.search).toHaveBeenCalledWith({ recherche: 'B' }, { page: 0, size: 10, sort: 'sigle,asc' });
    expect(composant.libelleGenre(BANQUE)).toBe('Monsieur');
    expect(composant.libelleGenre({ ...BANQUE, genreDirecteur: 'MADAME' })).toBe('Madame');
    expect(composant.libelleGenre({ ...BANQUE, genreDirecteur: null })).toBe('Non précisé');
  });

  it('ouvre la fiche et le formulaire de la banque', () => {
    const fixture = afficher(['BANQUE_READ', 'BANQUE_WRITE']);
    const navigation = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const composant = fixture.componentInstance as unknown as { onView(b: Banque): void; onEdit(b: Banque): void };

    composant.onView(BANQUE);
    composant.onEdit(BANQUE);

    expect(navigation).toHaveBeenCalledWith(['/banks', 1]);
    expect(navigation).toHaveBeenCalledWith(['/banks', 1, 'edit']);
  });

  it('supprime après confirmation, annonce le succès et recharge', () => {
    const fixture = afficher(['BANQUE_READ', 'BANQUE_DELETE']);
    vi.spyOn(TestBed.inject(ConfirmDialogService), 'confirm').mockImplementation((options) => options.accept?.());
    const composant = fixture.componentInstance as unknown as { onDelete(b: Banque): void };

    composant.onDelete(BANQUE);

    expect(service.delete).toHaveBeenCalledWith(1);
    expect(TestBed.inject(NotificationService).notifications()[0]).toMatchObject({ severity: 'success', summary: 'Banque supprimée' });
  });
});
