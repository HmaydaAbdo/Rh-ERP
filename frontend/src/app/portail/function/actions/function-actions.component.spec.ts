import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';

import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { fournirPermissions } from '../../../shared/testing/ecrans';
import { FunctionService } from '../services/function.service';
import { FunctionActionsComponent } from './function-actions.component';

describe('FunctionActionsComponent', () => {
  let fixture: ComponentFixture<FunctionActionsComponent>;
  let service: { importer: ReturnType<typeof vi.fn>; telechargerModele: ReturnType<typeof vi.fn>; exporter: ReturnType<typeof vi.fn> };
  const racine = () => fixture.nativeElement as HTMLElement;

  function afficher(permissions: string[]): void {
    service = { importer: vi.fn(), telechargerModele: vi.fn(), exporter: vi.fn() };
    TestBed.configureTestingModule({
      providers: [provideRouter([]), fournirPermissions(permissions).providers, { provide: FunctionService, useValue: service }]
    });
    fixture = TestBed.createComponent(FunctionActionsComponent);
    fixture.detectChanges();
  }

  it('propose l’import et la création à qui en a les droits', () => {
    afficher(['FUNCTION_READ', 'FUNCTION_WRITE', 'FUNCTION_IMPORT']);

    expect(racine().querySelector('stp-split-button')).not.toBeNull();
    expect(racine().querySelector('a[href="/functions/new"]')?.textContent).toContain('Nouvelle fonction');
  });

  it('exporte toutes les fonctions sous « Fonctions.xlsx », même pour qui peut seulement lire', () => {
    afficher(['FUNCTION_READ']);
    service.exporter.mockReturnValue(of(new Blob(['xlsx'])));
    const creer = vi.spyOn(window.URL, 'createObjectURL').mockReturnValue('blob:essai');
    vi.spyOn(window.URL, 'revokeObjectURL').mockImplementation(() => undefined);
    const clic = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);

    const bouton = [...racine().querySelectorAll('button')].find((b) => b.textContent?.includes('Exporter'))!;
    bouton.click();

    expect(service.exporter).toHaveBeenCalledTimes(1);
    expect(creer).toHaveBeenCalledTimes(1);
    expect(clic).toHaveBeenCalledTimes(1);
  });

  it('ne propose ni import ni création à qui peut seulement lire', () => {
    afficher(['FUNCTION_READ']);

    expect(racine().querySelector('stp-split-button')).toBeNull();
    expect(racine().textContent).not.toContain('Nouvelle fonction');
  });

  it('importe le fichier choisi, annonce le bilan et prévient la page', async () => {
    afficher(['FUNCTION_IMPORT']);
    const importe = vi.fn();
    fixture.componentInstance.importe.subscribe(importe);
    service.importer.mockReturnValue(of({ totalLignes: 5, crees: 4, modifies: 0, ignores: 1, lignesIgnorees: [{ numeroLigne: 5, abreviation: 'CHEF', raison: 'Abréviation en double dans le fichier' }] }));
    const champ = racine().querySelector('input[type="file"]') as HTMLInputElement;
    const transfert = new DataTransfer();
    transfert.items.add(new File(['x'], 'fonctions.xlsx'));
    champ.files = transfert.files;

    champ.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    await fixture.whenStable();

    expect(service.importer).toHaveBeenCalledTimes(1);
    expect(TestBed.inject(NotificationService).notifications()[0]).toMatchObject({ summary: 'Import terminé', detail: '4 créée(s), 0 libellé(s) complété(s) sur 5 ligne(s)' });
    expect(importe).toHaveBeenCalledTimes(1);
  });

  it('montre le détail des lignes refusées quand le serveur rejette tout le fichier', async () => {
    afficher(['FUNCTION_IMPORT']);
    const importe = vi.fn();
    fixture.componentInstance.importe.subscribe(importe);
    const refus = new HttpErrorResponse({ status: 400, error: { totalLignes: 1, crees: 0, modifies: 0, ignores: 1, lignesIgnorees: [{ numeroLigne: 2, abreviation: '', raison: 'Abréviation manquante' }] } });
    service.importer.mockReturnValue(throwError(() => refus));
    const champ = racine().querySelector('input[type="file"]') as HTMLInputElement;
    const transfert = new DataTransfer();
    transfert.items.add(new File(['x'], 'fonctions.xlsx'));
    champ.files = transfert.files;

    champ.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    await vi.waitFor(() => {
      fixture.detectChanges();
      expect(document.querySelector('[role="dialog"] .ag-row')?.textContent).toContain('Abréviation manquante');
    }, { timeout: 5000 });
    expect(TestBed.inject(NotificationService).notifications()).toEqual([]);
    expect(importe).not.toHaveBeenCalled();
  });

  it('ne fait rien quand aucun fichier n’est choisi', () => {
    afficher(['FUNCTION_IMPORT']);

    (racine().querySelector('input[type="file"]') as HTMLInputElement).dispatchEvent(new Event('change'));

    expect(service.importer).not.toHaveBeenCalled();
  });
});
