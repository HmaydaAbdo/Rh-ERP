import type { MockedObject } from 'vitest';
import { registerLocaleData } from '@angular/common';
import localeFr from '@angular/common/locales/fr';
import { ChangeDetectionStrategy, Component, LOCALE_ID } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { of, Subject, throwError } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { ChantierReferenceService } from '../../../shared/reference-data/chantier-reference.service';
import { EquipeReferenceService } from '../../../shared/reference-data/equipe-reference.service';
import { FunctionReferenceService } from '../../../shared/reference-data/function-reference.service';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { EmployeeService } from '../../employee/services/employee.service';
import { Employee } from '../../employee/models/employee.model';
import { PaieAnalytique } from '../../paie/models/paie.model';
import { PaieService } from '../../paie/services/paie.service';
import { moduleHeuresSupp } from '../../heures-supp/heures-supp-module';
import { HeuresSuppService } from '../../heures-supp/services/heures-supp.service';
import { critereEmployesDe, criterePaieDe } from '../perimetre';
import { ModulePerimetre } from '../perimetre-module';
import { CartesPerimetreComponent } from './cartes-perimetre.component';

registerLocaleData(localeFr);

const ITEMS = [
  { id: 1, code: 'C168', libelle: 'Nador', detail: 'Route de Nador', statut: { libelle: 'En cours', severite: 'success' as const } },
  { id: 2, code: 'C196', libelle: 'Marrakech', detail: null, statut: { libelle: 'Clôturé', severite: 'neutral' as const } }
];

const fiche = (id: number): Employee => ({
  id, version: 0, nomPrenom: `Employé ${id}`, cin: `TEST${id}`, dateNaissance: '1990-01-01', dateEmbauche: '2020-01-01',
  fonction: { id: 7, abreviation: 'MACON' }, chantier: { id: 1, code: 'C168' }, equipe: null,
  salaire: null, typeSalaire: null, statut: 'ACTIF', matriculeCnss: null, dateDeclarationCnss: null, civilite: null
});
const pageEmployes = (content: Employee[], total = 48) => ({ content, page: { size: 24, number: 0, totalElements: total, totalPages: 2 } });

function analyse(parChantier: PaieAnalytique['parChantier'], parEquipe: PaieAnalytique['parEquipe'] = [], parFonction: PaieAnalytique['parFonction'] = []): PaieAnalytique {
  return {
    periode: '2026-08',
    kpis: { masse: 0, effectif: 0, coutMoyen: null, nombreChantiers: 0, stc: 0, stcMontant: 0 },
    moisPrecedent: null, parChantier, parEquipe, parFonction, tranches: [], evolution: [], qualite: { sansEquipe: 0, sansObservation: 0 }
  };
}

function module(avecCatalogue = true): ModulePerimetre {
  return {
    cle: 'chantier',
    libellePluriel: 'chantiers',
    libelleRacine: 'Tous les chantiers',
    dimension: avecCatalogue ? 'CHANTIER' : null,
    ordre: ['CHANTIER', 'EQUIPE', 'FONCTION'],
    route: '/chantiers',
    permission: 'CHANTIER_READ',
    critereEmployes: (_params, portee) => critereEmployesDe(portee),
    criterePaie: (_params, portee, periode) => criterePaieDe(portee, periode),
    catalogue: avecCatalogue
      ? {
          filtreActif: (params) => params.get('code') !== null,
          charger: vi.fn().mockImplementation((params) => of(params.get('code') ? ITEMS.slice(0, 1) : ITEMS)),
          lien: (id) => ['/chantiers', id]
        }
      : undefined
  };
}

@Component({
  selector: 'app-hote',
  imports: [CartesPerimetreComponent],
  template: '<app-cartes-perimetre [module]="module" />',
  changeDetection: ChangeDetectionStrategy.OnPush
})
class HoteComponent {
  module = module();
}

@Component({
  selector: 'app-hote-heures-supp',
  imports: [CartesPerimetreComponent],
  template: '<app-cartes-perimetre [module]="module" />',
  changeDetection: ChangeDetectionStrategy.OnPush
})
class HoteHeuresSuppComponent {
  module = moduleHeuresSupp();
}

@Component({
  selector: 'app-hote-equipe',
  imports: [CartesPerimetreComponent],
  template: '<app-cartes-perimetre [module]="module" />',
  changeDetection: ChangeDetectionStrategy.OnPush
})
class HoteEquipeComponent {
  module: ModulePerimetre = {
    ...module(), cle: 'equipe', libellePluriel: 'équipes', libelleRacine: 'Toutes les équipes', dimension: 'EQUIPE',
    ordre: ['EQUIPE', 'CHANTIER', 'FONCTION'], route: '/equipes', periodePaieRecenteFixe: true,
    sansLienEmployes: true, lienEmployesPresDuNiveau: true, sansEffectifFichesDansCartes: true,
    resumeCartesPresDuNiveau: true, sansOrphelinsDansCartes: true
  };
}

@Component({
  selector: 'app-hote-equipe-paie',
  imports: [CartesPerimetreComponent],
  template: '<app-cartes-perimetre [module]="module" />',
  changeDetection: ChangeDetectionStrategy.OnPush
})
class HoteEquipePaieComponent {
  module: ModulePerimetre = {
    ...module(), cle: 'equipe', libellePluriel: 'équipes', libelleRacine: 'Toutes les équipes', dimension: 'EQUIPE',
    ordre: ['EQUIPE', 'CHANTIER', 'FONCTION'], route: '/equipes', periodePaieRecenteFixe: true,
    sansLienEmployes: true, sansEffectifFichesDansCartes: true,
    resumeCartesPresDuNiveau: true, sansOrphelinsDansCartes: true,
    catalogue: {
      filtreActif: (params) => params.get('code') !== null,
      charger: () => of([{ id: 5, code: 'CH', libelle: 'Chauffeurs', detail: null, statut: null }]),
      lien: (id) => ['/equipes', id]
    }
  };
}

@Component({
  selector: 'app-hote-fonction',
  imports: [CartesPerimetreComponent],
  template: '<app-cartes-perimetre [module]="module" />',
  changeDetection: ChangeDetectionStrategy.OnPush
})
class HoteFonctionComponent {
  module: ModulePerimetre = {
    ...module(), cle: 'function', libellePluriel: 'fonctions', libelleRacine: 'Toutes les fonctions', dimension: 'FONCTION',
    ordre: ['FONCTION', 'CHANTIER', 'EQUIPE'], route: '/functions', periodePaieRecenteFixe: true,
    sansLienEmployes: true, lienEmployesPresDuNiveau: true, sansEffectifFichesDansCartes: true,
    resumeCartesPresDuNiveau: true, sansOrphelinsDansCartes: true, triCartesPaie: ['masse', 'effectif'],
    sourcesAnalytique: ['PAIE'],
    catalogue: {
      filtreActif: () => false,
      charger: () => of([
        { id: 7, code: null, libelle: 'MACON', detail: null, statut: null },
        { id: 8, code: null, libelle: 'OPERATEUR', detail: null, statut: null },
        { id: 9, code: null, libelle: 'GRUTIER', detail: null, statut: null }
      ]),
      lien: (id) => ['/functions', id]
    }
  };
}

describe('CartesPerimetreComponent', () => {
  let employes: MockedObject<EmployeeService>;
  let paie: MockedObject<PaieService>;
  let harness: RouterTestingHarness;
  let permissions: (code: string) => boolean;

  async function ouvrir(url = '/chantiers/cartes'): Promise<HTMLElement> {
    await harness.navigateByUrl(url, HoteComponent);
    await harness.fixture.whenStable();
    harness.fixture.detectChanges();
    return harness.routeNativeElement as HTMLElement;
  }

  async function ouvrirEquipe(url = '/equipes/cartes'): Promise<HTMLElement> {
    await harness.navigateByUrl(url, HoteEquipeComponent);
    await harness.fixture.whenStable();
    harness.fixture.detectChanges();
    return harness.routeNativeElement as HTMLElement;
  }

  async function ouvrirFonction(url = '/functions/cartes'): Promise<HTMLElement> {
    await harness.navigateByUrl(url, HoteFonctionComponent);
    await harness.fixture.whenStable();
    harness.fixture.detectChanges();
    return harness.routeNativeElement as HTMLElement;
  }

  async function choisirValeur(ariaLabel: string, value: unknown): Promise<void> {
    const select = harness.fixture.debugElement.queryAll(By.directive(SelectComponent))
      .find((debug) => (debug.componentInstance as SelectComponent).ariaLabel() === ariaLabel)!
      .componentInstance as SelectComponent;
    select.value.set(value);
    harness.fixture.detectChanges();
    await harness.fixture.whenStable();
  }

  const corps = (page: HTMLElement, titre: string) =>
    [...page.querySelectorAll<HTMLButtonElement>('.app-entity__body')].find((b) => b.textContent?.replace(/\s+/g, ' ').trim().startsWith(`Ouvrir ${titre}`)) ?? null;

  beforeEach(async () => {
    permissions = (code) => ['CHANTIER_READ', 'EMPLOYEE_READ', 'PAIE_READ', 'EMPLOYEE_REMUNERATION_READ'].includes(code);
    employes = {
      regrouper: vi.fn().mockReturnValue(of([{ id: 1, code: 'C168', libelle: 'Nador', effectif: 3, actifs: 2 }])),
      search: vi.fn().mockReturnValue(of({ content: [], page: { size: 24, number: 0, totalElements: 0, totalPages: 0 } }))
    } as unknown as MockedObject<EmployeeService>;
    paie = {
      listerPeriodes: vi.fn().mockReturnValue(of([
        { periode: '2026-08', nombreBulletins: 1, nombreChantiers: 1, masse: 4500, stc: 0, stcMontant: 0 },
        { periode: '2026-07', nombreBulletins: 1, nombreChantiers: 1, masse: 4000, stc: 0, stcMontant: 0 }
      ])),
      analyser: vi.fn().mockImplementation((criteres: { periode: string }) =>
        of(criteres.periode === '2026-08'
          ? analyse([{ id: 1, code: 'C168', libelle: 'Nador', masse: 4500, effectif: 1, stc: 1, stcMontant: 1000 }])
          : analyse([{ id: 1, code: 'C168', libelle: 'Nador', masse: 4000, effectif: 1, stc: 0, stcMontant: 0 }])))
    } as unknown as MockedObject<PaieService>;
    TestBed.configureTestingModule({
      providers: [
        { provide: LOCALE_ID, useValue: 'fr-FR' },
        provideRouter([
          { path: 'chantiers/cartes', component: HoteComponent },
          { path: 'equipes/cartes', component: HoteEquipeComponent },
          { path: 'heures-supp/cartes', component: HoteHeuresSuppComponent },
          { path: 'equipes/paie-cartes', component: HoteEquipePaieComponent },
          { path: 'functions/cartes', component: HoteFonctionComponent }
        ]),
        { provide: EmployeeService, useValue: employes },
        { provide: PaieService, useValue: paie },
        {
          provide: HeuresSuppService,
          useValue: {
            periodes: () => of(['2026-10']),
            analyser: () => of({
              periode: '2026-10',
              indicateurs: { employes: 1, lignesHeures: 1, heures: 2, montantDh: 20, stcDh: 0, forfaitDh: 0, netAPayerDh: 20 },
              parPeriode: [{ id: 202610, code: '2026-10', libelle: '2026-10', nombreLignes: 1, lignesHeures: 1, effectif: 1, heures: 2, montantDh: 20, stcDh: 0, forfaitDh: 0, netAPayerDh: 20 }],
              parChantier: [{ id: 1, code: 'C168', libelle: 'Nador', nombreLignes: 1, lignesHeures: 1, effectif: 1, heures: 2, montantDh: 20, stcDh: 0, forfaitDh: 0, netAPayerDh: 20 }],
              parEquipe: [], parFonction: []
            })
          }
        },
        { provide: AuthService, useValue: { hasPermission: (code: string) => permissions(code) } },
        { provide: ChantierReferenceService, useValue: { fetchById: () => of({ id: 1, code: 'C168' }) } },
        { provide: EquipeReferenceService, useValue: { fetchById: () => of({ id: 5, code: 'CH' }) } },
        { provide: FunctionReferenceService, useValue: { fetchById: () => of({ id: 7, libelle: 'MACON' }) } }
      ]
    });
    harness = await RouterTestingHarness.create();
  });

  it('affiche toutes les entrées du référentiel, avec statut, fiches Employé, paie du mois et variation', async () => {
    const page = await ouvrir();
    const cartes = page.querySelectorAll('.app-entity');

    expect(cartes).toHaveLength(2);
    expect(cartes[0].textContent).toContain('C168');
    expect(cartes[0].textContent).toContain('En cours');
    expect(cartes[0].textContent).toContain('Route de Nador');
    expect(cartes[0].textContent).toContain('Employés sur les fiches récentes');
    expect(cartes[0].querySelector('.app-entity__jauge')).toBeNull();
    expect(cartes[0].textContent).not.toContain('en poste');
    expect(cartes[0].textContent).toContain('Paie · août 2026');
    expect(Array.from(cartes[0].querySelectorAll('.app-entity__indicator dt')).map((dt) => dt.textContent?.trim())).toEqual([
      'Bulletins de paie', 'Montant de la paie (DH)', 'Sortants', 'STC (DH)'
    ]);
    expect(cartes[0].querySelectorAll('.app-entity__indicator')).toHaveLength(4);
    expect(cartes[0].textContent).toContain('Stable · vs juillet 2026');
    expect(cartes[0].textContent).toContain('+1 bulletin · vs juillet 2026');
    expect(cartes[0].textContent?.replace(/\s/g, ' ')).toContain('+1 000 DH · vs juillet 2026');
    expect(cartes[0].textContent).toMatch(/4\s500 DH/);
    expect(cartes[0].textContent).toContain('+12 %');
    expect(cartes[1].textContent).toContain('Clôturé');
    expect(cartes[1].textContent).toContain('0 DH');
    expect(page.textContent).toContain('2 chantiers');
    expect(employes.regrouper).toHaveBeenCalledWith({ chantierIds: undefined, equipeIds: undefined, fonctionIds: undefined }, 'CHANTIER');
    expect(paie.analyser).toHaveBeenCalledWith(expect.objectContaining({ periode: '2026-08' }));
    expect(paie.analyser).toHaveBeenCalledWith(expect.objectContaining({ periode: '2026-07' }));
    expect(page.querySelector('a[href="/chantiers/1"]')).not.toBeNull();
    expect(page.querySelector('a[href^="/chantiers/analytique?chantierIds=1"]')).not.toBeNull();
    expect(page.textContent).not.toContain('Étape 1 sur 4');
    expect(page.textContent).not.toContain('Le parcours suit l’organisation définie');
  });

  it('ouvrir une carte l’ajoute au fil et descend à la dimension suivante dans le périmètre choisi', async () => {
    const page = await ouvrir();
    corps(page, 'C168')!.click();
    await harness.fixture.whenStable();
    harness.fixture.detectChanges();

    expect(TestBed.inject(Router).url).toContain('chantierIds=1');
    expect(page.querySelector('.app-trail__step')?.textContent).toContain('C168');
    expect(employes.regrouper).toHaveBeenLastCalledWith({ chantierIds: [1], equipeIds: undefined, fonctionIds: undefined }, 'EQUIPE');
    expect(paie.analyser).toHaveBeenCalledWith(expect.objectContaining({ periode: '2026-08', chantierIds: [1] }));
    expect(page.querySelector('.app-level h2')?.textContent).toContain('Équipe');
  });

  it('suit la hiérarchie du domaine et ignore le regroupement demandé par une ancienne URL', async () => {
    const page = await ouvrir('/chantiers/cartes?chantierIds=1&par=fonction');

    expect(employes.regrouper).toHaveBeenLastCalledWith({ chantierIds: [1], equipeIds: undefined, fonctionIds: undefined }, 'EQUIPE');
    expect(page.querySelector('.app-level h2')?.textContent).toContain('Équipe');
    expect(page.querySelector('.app-entitys__choix')).toBeNull();
  });

  it('retire une étape du fil sans toucher aux filtres du module', async () => {
    const page = await ouvrir('/chantiers/cartes?code=C1&chantierIds=1&equipeIds=5');
    (page.querySelector('button[aria-label="Retirer l’étape Chantier"]') as HTMLButtonElement).click();
    await harness.fixture.whenStable();

    const url = TestBed.inject(Router).url;
    expect(url).toContain('code=C1');
    expect(url).toContain('equipeIds=5');
    expect(url).not.toContain('chantierIds');
  });

  it('applique le filtre du module au périmètre des niveaux suivants', async () => {
    await ouvrir('/chantiers/cartes?code=C1');

    expect(employes.regrouper).toHaveBeenLastCalledWith({ chantierIds: [1], equipeIds: undefined, fonctionIds: undefined }, 'CHANTIER');
    expect(paie.analyser).toHaveBeenCalledWith(expect.objectContaining({ chantierIds: [1] }));
  });

  it('ne garde que les groupes existants quand une autre dimension restreint le périmètre', async () => {
    employes.regrouper.mockReturnValue(of([{ id: 1, code: 'C168', libelle: 'Nador', effectif: 3, actifs: 3 }]));
    const page = await ouvrir('/chantiers/cartes?equipeIds=5&par=chantier');

    // C196 est dans le référentiel mais n'a ni fiche ni bulletin dans cette équipe : aucune carte à zéro n'est inventée.
    expect(page.querySelectorAll('.app-entity')).toHaveLength(1);
    expect(page.querySelector('.app-entity')?.textContent).toContain('C168');
  });

  it('montre les fiches des employés au dernier niveau et pagine', async () => {
    employes.search.mockReturnValue(of({
      content: [{ id: 9, nomPrenom: 'Zahra Idrissi', cin: 'CD456', fonction: { id: 1, abreviation: 'MACON' }, chantier: { id: 1, code: 'C168' }, equipe: null, statut: 'ACTIF' }],
      page: { size: 24, number: 0, totalElements: 30, totalPages: 2 }
    }) as never);
    const page = await ouvrir('/chantiers/cartes?chantierIds=1&equipeIds=5&fonctionIds=7');

    expect(employes.search).toHaveBeenCalledWith({ chantierIds: [1], equipeIds: [5], fonctionIds: [7] }, { page: 0, size: 24, sort: 'nomPrenom,asc' });
    expect(page.textContent).toContain('Zahra Idrissi');
    expect(page.textContent).toContain('Afficher plus (29 restants)');
  });

  it('annonce un échec du référentiel sans le présenter comme un périmètre vide et permet de reprendre', async () => {
    const page = await ouvrir();
    const hote = harness.routeDebugElement!.componentInstance as HoteComponent;
    vi.mocked(hote.module.catalogue!.charger).mockReturnValueOnce(throwError(() => new Error('indisponible')));
    const cartes = harness.fixture.debugElement.query(By.directive(CartesPerimetreComponent)).componentInstance as CartesPerimetreComponent;
    cartes.recharger();
    harness.detectChanges();
    await harness.fixture.whenStable();
    harness.detectChanges();

    expect(page.querySelector('[role="alert"]')?.textContent).toContain('Impossible de charger ce niveau');
    expect(page.querySelectorAll('.app-entity')).toHaveLength(0);
    expect(page.textContent).not.toContain('Aucun élément');

    (page.querySelector('stp-message button') as HTMLButtonElement).click();
    harness.detectChanges();
    await harness.fixture.whenStable();
    harness.detectChanges();

    expect(page.querySelector('[role="alert"]')).toBeNull();
    expect(page.querySelectorAll('.app-entity')).toHaveLength(2);
  });

  it('signale les fiches indisponibles en conservant les chiffres Paie', async () => {
    employes.regrouper.mockReturnValue(throwError(() => new Error('indisponible')));
    const page = await ouvrir();

    expect(page.querySelector('[role="alert"]')?.textContent).toContain('fiches Employé sont indisponibles');
    expect(page.querySelectorAll('.app-entity')).toHaveLength(2);
    expect(page.querySelector('.app-entity__metrics')?.textContent).toMatch(/4\s500 DH/);
    expect(page.querySelector('.app-muted')?.textContent).not.toContain('sur les fiches');
  });

  it('signale la paie indisponible sans inventer des zéros et conserve les fiches', async () => {
    paie.analyser.mockReturnValue(throwError(() => new Error('indisponible')));
    const page = await ouvrir();

    expect(page.querySelector('[role="alert"]')?.textContent).toContain('paie du mois est indisponible');
    expect(page.querySelector('.app-entity__facts')?.textContent).toContain('3');
    expect(page.querySelectorAll('.app-entity__indicator')).toHaveLength(0);
    expect(page.querySelector('.app-entity__metrics')?.textContent).toContain('Indisponible');
    expect(page.querySelector('.app-muted')?.textContent).not.toContain('payé(s)');

    paie.analyser.mockReturnValue(of(analyse([{ id: 1, code: 'C168', libelle: 'Nador', masse: 4500, effectif: 1, stc: 0, stcMontant: 0 }])));
    (page.querySelector('stp-message button') as HTMLButtonElement).click();
    harness.detectChanges();
    await harness.fixture.whenStable();
    harness.detectChanges();

    expect(page.querySelector('[role="alert"]')).toBeNull();
    expect(page.querySelector('.app-entity__metrics')?.textContent).toMatch(/4\s500 DH/);
  });

  it('distingue l’échec de lecture des périodes d’une absence de paie et réessaie', async () => {
    paie.listerPeriodes.mockReturnValueOnce(throwError(() => new Error('indisponible')));
    const page = await ouvrir();

    expect(page.querySelector('[role="alert"]')?.textContent).toContain('liste des périodes de paie est indisponible');
    expect(page.textContent).not.toContain('Aucun mois disponible');
    (page.querySelector('stp-message button') as HTMLButtonElement).click();
    harness.detectChanges();
    await harness.fixture.whenStable();
    harness.detectChanges();

    expect(paie.listerPeriodes).toHaveBeenCalledTimes(2);
    expect(page.querySelector('[role="alert"]')).toBeNull();
    expect(page.textContent).toContain('Paie · août 2026');
  });

  it('conserve la page et les fiches après un échec puis recharge la même suite une seule fois', async () => {
    const premiere = Array.from({ length: 24 }, (_, i) => fiche(i + 1));
    const suite = new Subject<ReturnType<typeof pageEmployes>>();
    employes.search.mockReturnValueOnce(of(pageEmployes(premiere)))
      .mockReturnValueOnce(throwError(() => new Error('indisponible')))
      .mockReturnValueOnce(suite);
    const page = await ouvrir('/chantiers/cartes?chantierIds=1&equipeIds=5&fonctionIds=7');
    const bouton = () => page.querySelector('.app-more button') as HTMLButtonElement;
    bouton().click();
    harness.detectChanges();

    expect(page.querySelector('[role="alert"]')?.textContent).toContain('Impossible de charger la suite');
    expect(page.querySelectorAll('.app-person')).toHaveLength(24);
    bouton().click();
    bouton().click();
    expect(employes.search).toHaveBeenCalledTimes(3);
    expect(employes.search.mock.calls.slice(1).map((appel) => appel[1]?.page)).toEqual([1, 1]);

    suite.next(pageEmployes(Array.from({ length: 24 }, (_, i) => fiche(i + 25))));
    suite.complete();
    harness.detectChanges();

    expect(page.querySelector('[role="alert"]')).toBeNull();
    expect(page.querySelectorAll('.app-person')).toHaveLength(48);
    expect(page.querySelector('.app-more')).toBeNull();
  });

  it('annule une suite en cours quand le périmètre change pour ne pas mélanger les employés', async () => {
    const suite = new Subject<ReturnType<typeof pageEmployes>>();
    employes.search.mockReturnValueOnce(of(pageEmployes(Array.from({ length: 24 }, (_, i) => fiche(i + 1)))))
      .mockReturnValueOnce(suite)
      .mockReturnValueOnce(of(pageEmployes([fiche(100)], 1)));
    const page = await ouvrir('/chantiers/cartes?chantierIds=1&equipeIds=5&fonctionIds=7');
    (page.querySelector('.app-more button') as HTMLButtonElement).click();

    await ouvrir('/chantiers/cartes?chantierIds=2&equipeIds=5&fonctionIds=7');
    suite.next(pageEmployes([fiche(25)]));
    suite.complete();
    harness.detectChanges();

    expect(Array.from(page.querySelectorAll('.app-person strong')).map((nom) => nom.textContent)).toEqual(['Employé 100']);
  });

  it('masque fiches et paie sans les droits et n’appelle ni Employé ni Paie', async () => {
    permissions = (code) => code === 'CHANTIER_READ';
    const page = await ouvrir();

    expect(page.querySelectorAll('.app-entity')).toHaveLength(2);
    expect(page.textContent).not.toContain('Employés sur les fiches récentes');
    expect(page.textContent).not.toContain('Payés');
    expect(employes.regrouper).not.toHaveBeenCalled();
    expect(paie.listerPeriodes).not.toHaveBeenCalled();
    expect(paie.analyser).not.toHaveBeenCalled();
    expect(page.querySelector('.app-level')).not.toBeNull();
  });

  it('montre les cartes quand les heures supplémentaires sont la seule source autorisée', async () => {
    permissions = (code) => ['HEURES_SUP_READ', 'CHANTIER_READ'].includes(code);
    await harness.navigateByUrl('/heures-supp/cartes', HoteHeuresSuppComponent);
    await harness.fixture.whenStable();
    harness.fixture.detectChanges();
    const page = harness.routeNativeElement as HTMLElement;

    expect(page.textContent).not.toContain('Aucune donnée n’est disponible');
    expect(page.querySelectorAll('.app-entity').length).toBeGreaterThan(0);
  });

  it('signale l’absence de mois de paie sans inventer d’indicateurs', async () => {
    paie.listerPeriodes.mockReturnValue(of([]));
    const page = await ouvrir();

    expect(page.textContent).toContain('Aucun mois disponible');
    expect(paie.analyser).not.toHaveBeenCalled();
  });

  it('ne compare pas au mois contigu lorsqu’aucune paie n’y est enregistrée', async () => {
    paie.listerPeriodes.mockReturnValue(of([
      { periode: '2026-08', nombreBulletins: 1, nombreChantiers: 1, masse: 4500, stc: 0, stcMontant: 0 }
    ]));
    const page = await ouvrir();

    expect(paie.analyser).toHaveBeenCalledTimes(1);
    expect(page.textContent).toContain('Comparaison indisponible');
  });

  it('change le mois de paie dans l’URL', async () => {
    await ouvrir();
    await choisirValeur('Période de paie', '2026-07');

    expect(TestBed.inject(Router).url).toContain('periode=2026-07');
  });

  it('garde le mois Paie le plus récent sur les cartes Équipe', async () => {
    await harness.navigateByUrl('/equipes/cartes?periode=2026-07&code=CH', HoteEquipeComponent);
    await harness.fixture.whenStable();
    harness.fixture.detectChanges();
    const page = harness.routeNativeElement as HTMLElement;

    expect(page.querySelector('stp-select')).toBeNull();
    expect(page.textContent).toContain('Paie · août 2026');
    expect(page.querySelector('.app-level__title .app-tag')?.textContent).toContain('Paie · août 2026');
    expect(page.querySelector('.app-level__summary .app-muted')?.textContent).toContain('Effectif :');
    expect(page.querySelector('.app-results__head')).toBeNull();
    expect(paie.analyser).toHaveBeenCalledWith(expect.objectContaining({ periode: '2026-08' }));
    expect(page.querySelector('a[href="/equipes"]')).toBeNull();
    expect(page.querySelector('.app-actions-row a[href^="/employees"]')).toBeNull();
    expect(page.querySelector('a[aria-label="Voir les employés de ce périmètre"]')).toBeNull();
    expect(page.querySelector('.app-entity__footer a[aria-label="Consulter Nador"].stp-button--text')).not.toBeNull();
    expect(page.querySelector('.app-entity__footer a[aria-label="Analytique : voir l’historique Paie de Nador"].stp-button--text')).not.toBeNull();
  });

  it('centre les cartes Fonction sur la paie récente, retire les raccourcis redondants et trie par masse puis effectif', async () => {
    permissions = (code) => ['FUNCTION_READ', 'PAIE_READ', 'EMPLOYEE_READ', 'EMPLOYEE_REMUNERATION_READ'].includes(code);
    paie.analyser.mockImplementation((_criteres: { periode?: string }) => of(analyse([], [], [
      { id: 7, libelle: 'MACON', masse: 6000, effectif: 2, stc: 0, stcMontant: 0 },
      { id: 8, libelle: 'OPERATEUR', masse: 5000, effectif: 5, stc: 0, stcMontant: 0 },
      { id: 9, libelle: 'GRUTIER', masse: 5000, effectif: 7, stc: 0, stcMontant: 0 }
    ])));
    const page = await ouvrirFonction('/functions/cartes?periode=2026-07');

    expect(page.querySelector('stp-select')).toBeNull();
    expect(page.textContent).toContain('Paie · août 2026');
    expect(page.querySelector('.app-level__title .app-tag')?.textContent).toContain('Paie · août 2026');
    expect(page.querySelector('.app-level__summary .app-muted')?.textContent).toContain('Montant de la paie');
    expect(page.querySelector('.app-results__head')).toBeNull();
    expect(page.querySelector('a[href="/functions"]')).toBeNull();
    expect(page.querySelector('.app-actions-row a[href^="/employees"]')).toBeNull();
    expect(page.querySelector('a[aria-label="Voir les employés de ce périmètre"]')).toBeNull();
    expect(employes.regrouper).not.toHaveBeenCalled();
    expect(employes.search).not.toHaveBeenCalled();
    expect(paie.analyser).toHaveBeenCalledWith(expect.objectContaining({ periode: '2026-08' }));
    expect(Array.from(page.querySelectorAll('.app-entity__name')).map((nom) => nom.textContent?.trim())).toEqual([
      'MACON', 'GRUTIER', 'OPERATEUR'
    ]);
  });

  it('résume Équipe avec la paie et masque les bulletins orphelins dans les Cartes', async () => {
    const resultat = analyse(
      [{ id: 1, code: 'C168', libelle: 'Nador', masse: 50, effectif: 1, stc: 0, stcMontant: 0 }],
      [
        { id: 5, code: 'CH', libelle: 'Chauffeurs', masse: 50, effectif: 1, stc: 0, stcMontant: 0 },
        { id: null, code: null, libelle: null, masse: 50, effectif: 1, stc: 0, stcMontant: 0 }
      ],
      [{ id: 7, libelle: 'MACON', masse: 50, effectif: 1, stc: 0, stcMontant: 0 }]
    );
    paie.analyser.mockReturnValue(of({ ...resultat, kpis: { ...resultat.kpis, effectif: 2, masse: 100 } }));
    await harness.navigateByUrl('/equipes/paie-cartes', HoteEquipePaieComponent);
    await harness.fixture.whenStable();
    harness.fixture.detectChanges();
    const page = harness.routeNativeElement as HTMLElement;

    expect(page.querySelector('.app-muted')?.textContent).toContain('1 équipe');
    expect(page.querySelector('.app-muted')?.textContent).toContain('Effectif : 1 personnes');
    expect(page.querySelector('.app-muted')?.textContent).toMatch(/Montant de la paie : 50 DH/);
    expect(page.querySelector('.app-muted')?.textContent).not.toMatch(/employé|fiche|payé/i);
    expect(corps(page, 'Orphelins')).toBeNull();
    expect(page.textContent).not.toContain('Orphelins');
    expect(employes.regrouper).not.toHaveBeenCalled();
  });

  it('masque le fil racine redondant au départ et le garde pour revenir après une étape', async () => {
    let page = await ouvrirEquipe();
    expect(page.querySelector('.app-trail')).toBeNull();

    page = await ouvrirEquipe('/equipes/cartes?equipeIds=1');
    const racine = page.querySelector('.app-trail__root') as HTMLButtonElement;
    expect(racine.textContent).toContain('Toutes les équipes');
    expect(racine.disabled).toBe(false);
  });

  it('ne propose plus « Voir les employés » : les onglets de vue gardent le contexte des filtres', async () => {
    const page = await ouvrir('/chantiers/cartes?code=C1&equipeIds=5&periode=2026-08');

    expect(page.querySelector('a[href^="/employees"]')).toBeNull();
  });
});
