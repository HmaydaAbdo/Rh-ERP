import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { of } from 'rxjs';

import { fournirSignalForms } from '../../../shared/forms/signal-forms.config';
import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { fournirRoute } from '../../../shared/testing/ecrans';
import { saisir, soumettre } from '../../../shared/testing/formulaire';
import { BanqueService } from '../services/banque.service';
import { BanqueFormComponent } from './banque-form.component';

describe('BanqueFormComponent', () => {
  let fixture: ComponentFixture<BanqueFormComponent>;
  let service: { getById: ReturnType<typeof vi.fn>; create: ReturnType<typeof vi.fn>; update: ReturnType<typeof vi.fn> };
  let navigation: ReturnType<typeof vi.spyOn>;
  const racine = () => fixture.nativeElement as HTMLElement;

  async function afficher(id?: string): Promise<void> {
    service = {
      getById: vi.fn().mockReturnValue(of({ id: 7, nom: 'Banque test', sigle: 'BT', genreDirecteur: 'MONSIEUR', effectif: 0, version: 3 })),
      create: vi.fn().mockReturnValue(of({ id: 12, nom: 'Nouvelle', sigle: 'NV', genreDirecteur: null, effectif: 0, version: 0 })),
      update: vi.fn().mockReturnValue(of({ id: 7, nom: 'Banque test', sigle: 'BT2', genreDirecteur: 'MONSIEUR', effectif: 0, version: 4 }))
    };
    TestBed.configureTestingModule({ providers: [provideRouter([]), fournirSignalForms(), fournirRoute(id ? { id } : {}), { provide: BanqueService, useValue: service }] });
    navigation = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    fixture = TestBed.createComponent(BanqueFormComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  async function envoyer(): Promise<void> {
    soumettre(racine());
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  it('refuse un nom et un sigle vides', async () => {
    await afficher();
    await envoyer();

    expect(service.create).not.toHaveBeenCalled();
    expect(racine().textContent).toContain('Le nom est obligatoire.');
  });

  it('crée la banque et ouvre sa fiche', async () => {
    await afficher();
    saisir(racine(), '#nom', 'Nouvelle');
    saisir(racine(), '#sigle', 'NV');

    await envoyer();

    expect(service.create).toHaveBeenCalledWith({ nom: 'Nouvelle', sigle: 'NV', genreDirecteur: null });
    expect(TestBed.inject(NotificationService).notifications()[0]).toMatchObject({ severity: 'success', summary: 'Banque créée' });
    expect(navigation).toHaveBeenCalledWith(['/banks', 12]);
  });

  it('charge la banque à modifier et envoie sa version', async () => {
    await afficher('7');
    expect((racine().querySelector('#nom') as HTMLInputElement).value).toBe('Banque test');
    saisir(racine(), '#sigle', 'BT2');

    await envoyer();

    expect(service.update).toHaveBeenCalledWith(7, { nom: 'Banque test', sigle: 'BT2', genreDirecteur: 'MONSIEUR', version: 3 });
    expect(navigation).toHaveBeenCalledWith(['/banks', 7]);
  });
});
