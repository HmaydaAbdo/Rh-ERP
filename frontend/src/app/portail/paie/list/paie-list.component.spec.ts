import type { MockedObject } from "vitest";
import { provideHttpClient, withXhr } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { NotificationService } from '@shared/ui/feedback/feedback.service';
import { of, Subject, throwError } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { Page } from '../../../shared/models/page.model';
import { Paie } from '../models/paie.model';
import { PaieService } from '../services/paie.service';
import { PaieListComponent } from './paie-list.component';

describe('PaieListComponent — filtres de la barre commune', () => {
    let service: MockedObject<PaieService>;
    let harness: RouterTestingHarness;

    beforeEach(async () => {
        service = {
            search: vi.fn().mockName("PaieService.search")
        } as unknown as MockedObject<PaieService>;
        service.search.mockReturnValue(of({ content: [], page: { size: 20, number: 0, totalElements: 0, totalPages: 0 } } as Page<Paie>));

        TestBed.configureTestingModule({
            providers: [
                provideRouter([{ path: 'paie', component: PaieListComponent }]),
                provideHttpClient(withXhr()),
                provideHttpClientTesting(),
                NotificationService,
                { provide: PaieService, useValue: service }
            ]
        });
        harness = await RouterTestingHarness.create();
    });

    it('ne filtre rien quand l\'URL n\'a pas de paramètre', async () => {
        const composant = await harness.navigateByUrl('/paie', PaieListComponent);

        expect(composant['columns'].all.map((column) => column.header)).toEqual([
            'Nom & prénom', 'Période', 'Salaire total', 'Nombre de jours travaillés', 'Salaire mensuel', 'Chantier', 'Équipe', 'Fonction',
            'Prime de roulage ordinaire', 'Prime de roulage du dimanche', 'Jours de récupération ouvrables', 'Jours de récupération du dimanche',
            'Observation', 'CIN', 'Désignation du chantier', 'Libellé de l’équipe'
        ]);
        expect(harness.routeNativeElement?.querySelector('app-collection-table stp-table')).not.toBeNull();

        expect(service.search).toHaveBeenCalledTimes(1);
        expect(vi.mocked(service.search).mock.lastCall![0]).toEqual({
            nomPrenom: undefined,
            cin: undefined,
            periode: undefined,
            fonctionIds: undefined,
            chantierIds: undefined,
            equipeIds: undefined
        });
    });

    it('dans la conversation, « Modifier » demande le formulaire en fenêtre au lieu de naviguer (KAN-310)', async () => {
        const fixture = TestBed.createComponent(PaieListComponent);
        fixture.componentRef.setInput('lectureSeule', true);
        fixture.detectChanges();
        const modifier = vi.fn();
        fixture.componentInstance.modifier.subscribe(modifier);
        const navigation = vi.spyOn(TestBed.inject(Router), 'navigate');

        fixture.componentInstance['onEdit']({ id: 8 } as Paie);

        expect(modifier).toHaveBeenCalledWith(8);
        expect(navigation).not.toHaveBeenCalled();
    });

    it('applique tous les filtres de l\'URL à la première recherche', async () => {
        await harness.navigateByUrl('/paie?periode=2026-08&nom=ali&cin=AB1&chantierIds=3&fonctionIds=5,6&equipeIds=7,8', PaieListComponent);

        expect(service.search).toHaveBeenCalledTimes(1);
        expect(vi.mocked(service.search).mock.lastCall![0]).toEqual({
            nomPrenom: 'ali',
            cin: 'AB1',
            periode: '2026-08',
            fonctionIds: [5, 6],
            chantierIds: [3],
            equipeIds: [7, 8]
        });
    });

    it('ignore les valeurs invalides de l\'URL', async () => {
        await harness.navigateByUrl('/paie?periode=2026-13&chantierIds=abc,-2&equipeIds=', PaieListComponent);

        expect(vi.mocked(service.search).mock.lastCall![0]).toEqual(expect.objectContaining({ periode: undefined, chantierIds: undefined, equipeIds: undefined }));
    });

    it('relance la recherche, première page, quand les filtres de l\'URL changent', async () => {
        const composant = await harness.navigateByUrl('/paie', PaieListComponent);
        composant['first'].set(30);

        await harness.navigateByUrl('/paie?cin=AB1', PaieListComponent);

        expect(service.search).toHaveBeenCalledTimes(2);
        expect(vi.mocked(service.search).mock.lastCall![0]).toEqual(expect.objectContaining({ cin: 'AB1' }));
        expect(vi.mocked(service.search).mock.lastCall![1].page).toBe(0);
        expect(composant['first']()).toBe(0);
    });

    it('ne relance rien quand l\'URL change sans changer les filtres', async () => {
        await harness.navigateByUrl('/paie?cin=AB1', PaieListComponent);

        await harness.navigateByUrl('/paie?cin=AB1#haut', PaieListComponent);

        expect(service.search).toHaveBeenCalledTimes(1);
    });

    it('garde la page, la taille et le tri dans l\'URL, et les reprend au retour', async () => {
        const composant = await harness.navigateByUrl('/paie?periode=2026-08&page=2&taille=50&tri=salaireTotal,desc', PaieListComponent);
        expect(vi.mocked(service.search).mock.lastCall![1]).toEqual({ page: 1, size: 50, sort: 'salaireTotal,desc' });

        composant['onLazyLoad']({ first: 0, rows: 20, sortField: 'periode', sortOrder: -1 });
        await harness.fixture.whenStable();
        expect(TestBed.inject(Router).url).toBe('/paie?periode=2026-08');
    });

    it('réunit les actions d\'une ligne selon les droits, la suppression en dernier', async () => {
        const droits = TestBed.inject(AuthService);
        const composant = await harness.navigateByUrl('/paie', PaieListComponent);
        const libelles = () => composant['actions']({ id: 8 } as Paie).map((action) => action.label);
        expect(libelles()).toEqual(['Voir le bulletin']);

        vi.spyOn(droits, 'hasPermission').mockReturnValue(true);
        const autre = TestBed.createComponent(PaieListComponent).componentInstance;
        expect(autre['actions']({ id: 8 } as Paie).map((action) => action.label)).toEqual(['Voir le bulletin', 'Modifier', 'Supprimer']);
    });

    it('présente une erreur avec reprise puis recharge le même périmètre', async () => {
        service.search.mockReturnValueOnce(throwError(() => new Error('indisponible')));
        const composant = await harness.navigateByUrl('/paie?cin=AB1', PaieListComponent);
        harness.detectChanges();
        expect(composant['erreur']()).toContain('Impossible de charger les bulletins');
        expect(harness.routeNativeElement?.querySelector('[role="alert"]')?.textContent).toContain('Impossible de charger les bulletins');

        (harness.routeNativeElement?.querySelector('.app-page__actions button') as HTMLButtonElement).click();
        harness.detectChanges();
        expect(composant['erreur']()).toBeNull();
        expect(service.search).toHaveBeenLastCalledWith(expect.objectContaining({ cin: 'AB1' }), expect.objectContaining({ page: 0 }));
    });

    it('annule une recherche obsolète et attend la nouvelle réponse', async () => {
        const composant = await harness.navigateByUrl('/paie', PaieListComponent);
        const ancien = new Subject<Page<Paie>>();
        const courant = new Subject<Page<Paie>>();
        service.search.mockReturnValueOnce(ancien).mockReturnValueOnce(courant);
        composant['onSearch']();
        composant['onSearch']();
        ancien.next({ content: [], page: { size: 10, number: 0, totalElements: 99, totalPages: 10 } });
        expect(composant['loading']()).toBe(true);
        expect(composant['totalRecords']()).toBe(0);

        courant.next({ content: [], page: { size: 10, number: 0, totalElements: 3, totalPages: 1 } });
        courant.complete();
        expect(composant['totalRecords']()).toBe(3);
        expect(composant['loading']()).toBe(false);
        expect(ancien.observed).toBe(false);
    });
});
