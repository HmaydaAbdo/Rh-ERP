import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { fournirPermissions, fournirRoute } from '../../../shared/testing/ecrans';
import { BanqueService } from '../services/banque.service';
import { BanqueDetailComponent } from './banque-detail.component';

describe('BanqueDetailComponent', () => {
  const service = { getById: vi.fn() };

  function afficher(permissions: string[]) {
    service.getById.mockReset().mockReturnValue(of({ id: 4, nom: 'Banque test', sigle: 'BT', genreDirecteur: 'MADAME', effectif: 2, version: 0 }));
    TestBed.configureTestingModule({
      providers: [provideRouter([]), fournirRoute({ id: '4' }), fournirPermissions(permissions).providers, { provide: BanqueService, useValue: service }]
    });
    const fixture = TestBed.createComponent(BanqueDetailComponent);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('affiche la banque de l’adresse', () => {
    const page = afficher(['BANQUE_READ']);

    expect(service.getById).toHaveBeenCalledWith(4);
    expect(page.querySelector('h1')?.textContent).toBe('BT');
    expect(page.textContent).toContain('Banque test');
    expect(page.textContent).toContain('Madame');
    expect(page.querySelector('a[href="/banks/4/edit"]')).toBeNull();
  });

  it('propose « Modifier » et le lien vers les employés à qui en a le droit', () => {
    const page = afficher(['BANQUE_READ', 'BANQUE_WRITE', 'EMPLOYEE_BANQUE_READ']);

    expect(page.querySelector('a[href="/banks/4/edit"]')?.textContent).toContain('Modifier');
    expect(page.textContent).toContain('Voir les employés');
  });
});
