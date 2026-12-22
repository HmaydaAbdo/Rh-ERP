import type { MockedObject } from "vitest";
import { signal } from '@angular/core';
import { provideHttpClient, withXhr } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { firstValueFrom, of } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { EquipeReferenceService } from '../../../shared/reference-data/equipe-reference.service';
import { PaieService } from '../services/paie.service';
import { AUCUN_FILTRE, PaieFiltres } from './paie-filtres';
import { PaieFiltresComponent } from './paie-filtres.component';

describe('PaieFiltresComponent', () => {
  afterEach(() => vi.useRealTimers());

    let fixture: ComponentFixture<PaieFiltresComponent>;
    let composant: PaieFiltresComponent;
    let service: MockedObject<PaieService>;
    let emis: PaieFiltres[];
    const permissions = signal<string[]>([]);

    function afficher(filtres: PaieFiltres): void {
        fixture.componentRef.setInput('value', filtres);
        fixture.detectChanges();
        fixture.detectChanges();
    }

    beforeEach(() => {
        permissions.set(['CHANTIER_READ', 'EQUIPE_READ', 'FUNCTION_READ']);
        service = {
            rechercherOptionsChantiers: vi.fn().mockName("PaieService.rechercherOptionsChantiers"),
            rechercherOptionsEquipes: vi.fn().mockName("PaieService.rechercherOptionsEquipes")
        } as unknown as MockedObject<PaieService>;
        service.rechercherOptionsChantiers.mockReturnValue(of({ content: [
            { id: 5, code: 'C057', designation: 'Depot', actif: true },
            { id: 3, code: 'C168', designation: 'Nador', actif: true },
            { id: 4, code: 'C196', designation: '', actif: true }
        ], page: { size: 10, number: 0, totalElements: 3, totalPages: 1 } }));
        service.rechercherOptionsEquipes.mockReturnValue(of({ content: [
            { id: 1, code: 'CH', libelle: 'Chauffeurs' },
            { id: 2, code: 'OP', libelle: 'Opérateurs' }
        ], page: { size: 10, number: 0, totalElements: 2, totalPages: 1 } }));
        TestBed.configureTestingModule({
            imports: [PaieFiltresComponent],
            providers: [
                provideHttpClient(withXhr()),
                provideHttpClientTesting(),
                { provide: PaieService, useValue: service },
                { provide: EquipeReferenceService, useValue: {
                    fetchPage: () => of({ items: [{ id: 1, code: 'CH', libelle: 'Chauffeurs' }], totalRecords: 1 }),
                    fetchById: () => of({ id: 1, code: 'CH', libelle: 'Chauffeurs' })
                } },
                { provide: AuthService, useValue: { hasPermission: (code: string) => permissions().includes(code) } }
            ]
        });
        fixture = TestBed.createComponent(PaieFiltresComponent);
        composant = fixture.componentInstance;
        fixture.componentRef.setInput('periodes', ['2026-09', '2026-08', '2026-06']);
        fixture.detectChanges();
        fixture.componentRef.setInput('value', { ...AUCUN_FILTRE, periode: '2026-08', chantierIds: [3] });
        fixture.detectChanges();
        emis = [];
        composant.valueChange.subscribe((filtres) => emis.push(filtres));
        fixture.detectChanges();
    });

    describe('mois', () => {
        it('propose le mois contigu dans la liste des mois qui ont de la paie', () => {
            expect(composant['plusAncien']()).toBe('2026-06');
            expect(composant['plusRecent']()).toBe('2026-09');
        });

        it('n\'a pas de mois voisin aux extrémités, ni sans mois choisi', () => {
            afficher({ ...AUCUN_FILTRE, periode: '2026-09' });
            expect(composant['plusRecent']()).toBeNull();

            afficher({ ...AUCUN_FILTRE, periode: '2026-06' });
            expect(composant['plusAncien']()).toBeNull();

            afficher(AUCUN_FILTRE);
            expect(composant['plusAncien']()).toBeNull();
            expect(composant['plusRecent']()).toBeNull();
        });

        it('affiche « Tous les mois », ou « Choisir un mois » quand le mois est indispensable', () => {
            afficher(AUCUN_FILTRE);
            expect(composant['libelle']()).toBe('Tous les mois');

            fixture.componentRef.setInput('moisRequis', true);
            fixture.detectChanges();
            expect(composant['libelle']()).toBe('Choisir un mois');
        });

        it('émet aussitôt le nouveau mois avec les filtres en cours', () => {
            composant['choisir']('2026-09');
            TestBed.tick();

            expect(emis).toEqual([{ ...AUCUN_FILTRE, periode: '2026-09', chantierIds: [3] }]);
        });

        it('revient à tous les mois en conservant les autres filtres', () => {
            composant['choisir'](null);
            TestBed.tick();

            expect(emis).toEqual([{ ...AUCUN_FILTRE, periode: null, chantierIds: [3] }]);
        });

        it('ne propose pas d\'effacer le mois quand il est indispensable (analytique)', () => {
            fixture.componentRef.setInput('moisRequis', true);
            fixture.detectChanges();
            fixture.detectChanges();

            expect(fixture.nativeElement.querySelector('button[aria-label="Tous les mois"]')).toBeNull();

            fixture.componentRef.setInput('moisRequis', false);
            fixture.detectChanges();
            fixture.detectChanges();
            expect(fixture.nativeElement.querySelector('button[aria-label="Tous les mois"]')).not.toBeNull();
        });
    });

    describe('saisies et effacement', () => {
        it('émet une seule fois pour une rafale de modifications', () => {
            composant['formulaire'].recherche().value.set('a');
            composant['formulaire'].recherche().value.set('al');
            composant['formulaire'].recherche().value.set('al AB1');
            TestBed.tick();

            expect(emis).toEqual([{ ...AUCUN_FILTRE, periode: '2026-08', nomPrenom: 'al', cin: 'AB1', chantierIds: [3] }]);
        });

        it('retarde la frappe dans un champ texte jusqu’à la fin de la saisie', async () => {
            vi.useFakeTimers();
            const champ = fixture.nativeElement.querySelector('input[aria-label="Nom ou CIN"]') as HTMLInputElement;

            champ.value = 'ali';
            champ.dispatchEvent(new Event('input'));
            TestBed.tick();
            expect(emis).toEqual([]);

            await vi.advanceTimersByTimeAsync(300);
            TestBed.tick();
            expect(emis).toEqual([{ ...AUCUN_FILTRE, periode: '2026-08', nomPrenom: 'ali', chantierIds: [3] }]);
        });

        it('émet aussitôt le choix d’un sélecteur', () => {
            composant['formulaire'].fonctionIds().value.set([7]);
            TestBed.tick();

            expect(emis).toEqual([{ ...AUCUN_FILTRE, periode: '2026-08', chantierIds: [3], fonctionIds: [7] }]);
        });

        it('ne ré-émet pas des filtres que la page vient de lui donner', () => {
            afficher({ ...AUCUN_FILTRE, periode: '2026-09', nomPrenom: 'ali' });
            TestBed.tick();

            expect(emis).toEqual([]);
        });

        it('réinitialise tout, mois compris, sauf quand le mois est indispensable', () => {
            composant['reinitialiser']();
            TestBed.tick();
            expect(emis.at(-1)).toEqual(AUCUN_FILTRE);

            afficher({ ...AUCUN_FILTRE, periode: '2026-08', chantierIds: [3] });
            fixture.componentRef.setInput('moisRequis', true);
            fixture.detectChanges();
            composant['reinitialiser']();
            TestBed.tick();
            expect(emis.at(-1)).toEqual({ ...AUCUN_FILTRE, periode: '2026-08' });
        });

        it('ne propose « Réinitialiser » que s’il y a quelque chose à retirer', () => {
            const bouton = () => fixture.nativeElement.querySelector('.app-toolbar__clear');
            expect(bouton()).not.toBeNull();

            // En analytique, le mois reste : seul, il n'est pas un filtre à retirer.
            fixture.componentRef.setInput('moisRequis', true);
            afficher({ ...AUCUN_FILTRE, periode: '2026-08' });
            expect(bouton()).toBeNull();
        });

        it('considère un texte d\'espaces comme aucun filtre', () => {
            afficher(AUCUN_FILTRE);
            composant['formulaire'].recherche().value.set('   ');

            expect(composant['filtre']()).toBe(false);
        });
    });

    describe('cascade', () => {
        it('demande au serveur une page des chantiers du mois choisi', async () => {
            const [source] = composant['sourcesChantiers']();

            const page = await firstValueFrom(source.fetchPage(0, 10, ''));

            expect(page.items.map((c) => c.code)).toEqual(['C057', 'C168', 'C196']);
            expect(page.totalRecords).toBe(3);
            expect(service.rechercherOptionsChantiers).toHaveBeenCalledWith('2026-08', 0, 10, '');
        });

        it('demande au serveur les équipes des chantiers choisis pour le mois, avec la recherche saisie', async () => {
            afficher({ ...AUCUN_FILTRE, periode: '2026-08', chantierIds: [3, 4] });
            const [source] = composant['sourcesEquipes']();

            const page = await firstValueFrom(source.fetchPage(2, 30, 'chauff'));

            expect(page.items.map((e) => e.code)).toEqual(['CH', 'OP']);
            expect(service.rechercherOptionsEquipes).toHaveBeenCalledWith('2026-08', [3, 4], 2, 30, 'chauff');
        });

        it('propose les listes complètes du référentiel avec « Orphelins » sans mois', async () => {
            afficher({ ...AUCUN_FILTRE, chantierIds: [3] });

            expect(composant['sourcesChantiers']()[0]).toBe(composant['chantierReferenceService']);
            const source = composant['sourcesEquipes']()[0];
            expect(source).not.toBe(composant['equipeReferenceService']);
            const page = await firstValueFrom(source.fetchPage(0, 30, ''));
            expect(page.items.map((e) => e.libelle)).toContain('Orphelins (sans équipe)');
        });

        it('propose toutes les équipes et « Orphelins » tant qu\'aucun chantier n\'est choisi', async () => {
            afficher({ ...AUCUN_FILTRE, periode: '2026-08' });

            const source = composant['sourcesEquipes']()[0];
            expect(source).not.toBe(composant['equipeReferenceService']);
            const page = await firstValueFrom(source.fetchPage(0, 30, ''));
            expect(page.items.map((e) => e.libelle)).toContain('Orphelins (sans équipe)');
        });

    });

    describe('sélecteurs, selon les permissions', () => {
        function colonnes(): string[] {
            fixture.detectChanges();
            return Array.from(fixture.nativeElement.querySelectorAll('app-lazy-select')).map((e: unknown) => (e as HTMLElement).getAttribute('arialabel') ?? '');
        }

        it('montre les chantiers et les équipes, et replie la fonction et la carte derrière « Plus de filtres »', () => {
            const plus = fixture.nativeElement.querySelector('#paie-plus') as HTMLElement;
            expect(fixture.nativeElement.querySelectorAll('#paie-filtres app-lazy-select').length).toBe(2);
            expect(plus.hidden).toBe(true);

            (fixture.nativeElement.querySelector('.app-toolbar__bureau') as HTMLButtonElement).click();
            fixture.detectChanges();
            expect(plus.hidden).toBe(false);
            expect(plus.querySelectorAll(':scope > app-lazy-select, :scope > stp-select').length).toBe(2);
        });

        it('propose les trois sélecteurs à qui peut lire les trois référentiels', () => {
            expect(colonnes()).toEqual(['Chantiers', 'Équipes', 'Fonctions']);
        });

        it('ne propose pas un sélecteur dont la route de recherche refuserait l’accès (403)', () => {
            permissions.set(['EQUIPE_READ']);

            expect(colonnes()).toEqual(['Équipes']);
        });

        it('ne propose aucun sélecteur sans aucune de ces permissions', () => {
            permissions.set([]);

            expect(colonnes()).toEqual([]);
            expect(fixture.nativeElement.querySelector('.app-toolbar__bureau')).toBeNull();
        });
    });

    it('compte les filtres repliés, sans le mois ni la recherche qui restent visibles', () => {
        afficher({ ...AUCUN_FILTRE, periode: '2026-08', nomPrenom: 'ali', cin: 'AB1', chantierIds: [3, 4], fonctionIds: [5] });
        expect(composant['nombreReplies']()).toBe(1);
        expect(composant['nombreRepliesTelephone']()).toBe(2);

        afficher({ ...AUCUN_FILTRE, periode: '2026-08', nomPrenom: 'ali' });
        expect(composant['nombreRepliesTelephone']()).toBe(0);
    });
});
