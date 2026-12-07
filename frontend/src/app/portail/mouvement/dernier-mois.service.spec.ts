import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { DernierMoisService } from './dernier-mois.service';
import { moisCourant } from './mouvement-filtres';

describe('DernierMoisService', () => {
  const URL = 'employees/mouvements-mois/dernier';

  function demander(): { recu: string[]; http: HttpTestingController } {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    const recu: string[] = [];
    TestBed.inject(DernierMoisService)
      .dernierMois()
      .subscribe((mois) => recu.push(mois));
    return { recu, http: TestBed.inject(HttpTestingController) };
  }

  it('donne le dernier mois payé', () => {
    const { recu, http } = demander();

    http.expectOne(URL).flush({ periode: '2026-11' });

    expect(recu).toEqual(['2026-11']);
  });

  it('retombe sur le mois en cours sans aucune paie', () => {
    const { recu, http } = demander();

    http.expectOne(URL).flush({ periode: null });

    expect(recu).toEqual([moisCourant()]);
  });

  it('retombe sur le mois en cours quand la demande échoue', () => {
    const { recu, http } = demander();

    http.expectOne(URL).flush('', { status: 503, statusText: 'indisponible' });

    expect(recu).toEqual([moisCourant()]);
  });
});
