import { attendreGrille, lignesGrille } from '../../../shared/testing/grille';
import { registerLocaleData } from '@angular/common';
import localeFr from '@angular/common/locales/fr';
import { LOCALE_ID } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { of, Subject, throwError } from 'rxjs';

import { NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { fournirPermissions } from '../../../shared/testing/ecrans';
import { MenuAction } from '../../../shared/ui/menu/menu-button.component';
import { Employee } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';
import { EmployeeListComponent } from './employee-list.component';

registerLocaleData(localeFr);

const EMPLOYES: Employee[] = [
  { id: 1, version: 0, nomPrenom: 'Ali Alaoui', cin: 'AB123', dateNaissance: '1990-03-07', dateEmbauche: '2020-11-02', fonction: { id: 1, abreviation: 'MACON' }, chantier: { id: 2, code: 'C196' }, equipe: { id: 5, code: 'OP', libelle: 'Opérateurs' }, salaire: 4000, typeSalaire: 'MENSUEL', statut: 'ACTIF', matriculeCnss: null, dateDeclarationCnss: null, civilite: null },
  { id: 2, version: 0, nomPrenom: 'Zahra Idrissi', cin: 'CD456', dateNaissance: '1985-01-01', dateEmbauche: '2018-05-14', fonction: { id: 3, abreviation: 'CHAUFFEUR' }, chantier: { id: 4, code: 'C168' }, equipe: null, salaire: 120, typeSalaire: 'JOURNALIER', statut: 'INACTIF', matriculeCnss: null, dateDeclarationCnss: null, civilite: null }
];

const page = (content: Employee[]) => ({ content, page: { size: 10, number: 0, totalElements: content.length, totalPages: 1 } });

const TOUTES = ['EMPLOYEE_READ', 'EMPLOYEE_UPDATE', 'EMPLOYEE_DELETE', 'EMPLOYEE_SORTIE', 'EMPLOYEE_REEMBAUCHE', 'EMPLOYEE_EMPLOI_WRITE'];

describe('EmployeeListComponent', () => {
  let harness: RouterTestingHarness;
  let service: { search: ReturnType<typeof vi.fn>; delete: ReturnType<typeof vi.fn>; bilanSuppression: ReturnType<typeof vi.fn> };
  const racine = () => harness.routeNativeElement as HTMLElement;
  const bouton = (nom: string) => racine().querySelector(`button[aria-label="${nom}"]`) as HTMLButtonElement | null;
  const actionsDe = (nom: string): MenuAction[] =>
    (harness.routeDebugElement!.componentInstance as EmployeeListComponent)['actions'](EMPLOYES.find((e) => e.nomPrenom === nom) as Employee);
  const lancer = (nom: string, action: string): void => actionsDe(nom).find((a) => a.label === action)!.command();
  const criteres = () => service.search.mock.lastCall![0];

  async function afficher(url = '/employees', permissions: string[] = TOUTES, roles: string[] = []): Promise<void> {
    service = {
      search: vi.fn().mockReturnValue(of(page(EMPLOYES))),
      delete: vi.fn().mockReturnValue(of(undefined)),
      bilanSuppression: vi.fn().mockReturnValue(of({ statut: 'ACTIF', bulletins: 0, heuresSupp: 0, sorties: 0, comptes: ['ali'], supprimable: true }))
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'employees', component: EmployeeListComponent }]),
        { provide: LOCALE_ID, useValue: 'fr-FR' },
        fournirPermissions(permissions, roles).providers,
        { provide: EmployeeService, useValue: service }
      ]
    });
    harness = await RouterTestingHarness.create();
    await harness.navigateByUrl(url, EmployeeListComponent);
    await harness.fixture.whenStable();
    await attendreGrille(harness.fixture);
    harness.detectChanges();
  }

  it('charge la première page, triée par nom, et affiche l’identité, l’affectation, la date d’embauche et le statut', async () => {
    await afficher();

    expect(service.search.mock.lastCall![1]).toEqual({ page: 0, size: 20, sort: 'nomPrenom,asc' });
    const ligne = (i: number) => lignesGrille(racine())[i].cells.slice(0, 8).map((td) => td.textContent?.trim());
    expect(ligne(0)).toEqual(['AB123', 'Ali Alaoui', '-', 'C196', 'MACON', 'Opérateurs', 'En poste', '02/11/2020']);
    expect(ligne(1)).toEqual(['CD456', 'Zahra Idrissi', '-', 'C168', 'CHAUFFEUR', '-', 'Sorti', '14/05/2018']);
    expect(racine().querySelector('.app-table-bar__total')?.textContent?.trim()).toBe('2 employés');
    expect(racine().querySelector('app-collection-table stp-table')).not.toBeNull();
  });

  it('montre le salaire et son unité à qui peut lire la rémunération, et seulement à lui', async () => {
    await afficher('/employees', [...TOUTES, 'EMPLOYEE_REMUNERATION_READ']);
    const salaires = () => lignesGrille(racine()).map((tr) => tr.cells[9].textContent?.replace(/\s+/g, ' ').trim());

    expect(Array.from(racine().querySelectorAll('.ag-header-cell')).map((th) => th.textContent?.trim())).toContain('Salaire');
    expect(salaires()).toEqual(['4 000 / mois', '120 / jour']);

    TestBed.resetTestingModule();
    await afficher();
    expect(Array.from(racine().querySelectorAll('.ag-header-cell')).map((th) => th.textContent?.trim())).not.toContain('Salaire');
  });

  describe('colonnes selon le rôle (KAN-368)', () => {
    const LECTURES = ['EMPLOYEE_PERSONNEL_READ', 'EMPLOYEE_CNSS_READ', 'EMPLOYEE_BANQUE_READ'];
    const COMMUNES = ['nomPrenom', 'statut', 'cin', 'fonction', 'chantier', 'equipe', 'dateEmbauche', 'banque', 'rib', 'civilite', 'dateNaissance', 'anciennete', 'periodeSortie', 'motifSortie'];
    const CNSS = ['matriculeCnss', 'dateDeclarationCnss', 'dateFinDeclarationCnss'];
    const colonnes = () => (harness.routeDebugElement!.componentInstance as EmployeeListComponent)['columns'];
    const proposees = () => colonnes().all.map((c) => c.field).sort();

    afterEach(() => localStorage.clear());

    it('donne toutes les colonnes à l’administrateur, même s’il est aussi gestionnaire de paie', async () => {
      await afficher('/employees', [...TOUTES, ...LECTURES, 'EMPLOYEE_REMUNERATION_READ'], ['SYSTEM_ADMIN', 'PAIE_MANAGER']);

      expect(proposees()).toEqual([...COMMUNES, ...CNSS, 'salaire'].sort());
    });

    it('donne au gestionnaire de paie le salaire, sans la banque ni la CNSS qu’il a pourtant le droit de lire', async () => {
      await afficher('/employees', [...TOUTES, 'EMPLOYEE_PERSONNEL_READ', 'EMPLOYEE_CNSS_READ', 'EMPLOYEE_REMUNERATION_READ'], ['PAIE_MANAGER']);

      expect(proposees()).toEqual([...COMMUNES.filter((c) => !['banque', 'rib'].includes(c)), 'salaire'].sort());
    });

    it('donne au Chargé RH la CNSS, sans le salaire ni la sortie', async () => {
      await afficher('/employees', [...TOUTES, ...LECTURES], ['CHARGE_RH']);

      expect(proposees()).toEqual([...COMMUNES.filter((c) => !c.endsWith('Sortie')), ...CNSS].sort());
    });

    it('ne propose pas les colonnes d’un groupe que l’utilisateur ne lit pas', async () => {
      await afficher();

      expect(proposees()).toEqual(COMMUNES.filter((c) => !['banque', 'rib', 'dateNaissance'].includes(c)).sort());
    });

    it('réunit les colonnes par thème, dans l’ordre choisi, sans les thèmes que le rôle ne voit pas', async () => {
      const themes = () => [...new Set(Array.from(racine().querySelectorAll('.ag-header-group-cell')).map((e) => e.textContent?.trim()).filter(Boolean))];
      await afficher('/employees', [...TOUTES, ...LECTURES, 'EMPLOYEE_REMUNERATION_READ'], ['SYSTEM_ADMIN']);
      expect(themes()).toEqual(['Identité', 'Emploi', 'CNSS', 'Paiement', 'Sortie']);
      expect(colonnes().all.map((c) => c.field)).toEqual([
        'cin', 'nomPrenom', 'civilite', 'dateNaissance', 'chantier', 'fonction', 'equipe', 'statut', 'dateEmbauche', 'anciennete',
        ...CNSS, 'salaire', 'banque', 'rib', 'motifSortie', 'periodeSortie'
      ]);

      TestBed.resetTestingModule();
      await afficher('/employees', [...TOUTES, ...LECTURES], ['CHARGE_RH']);
      expect(themes()).toEqual(['Identité', 'Emploi', 'CNSS', 'Paiement']);
    });

    it('retient les colonnes masquées d’une visite à l’autre', async () => {
      await afficher();
      colonnes().setSelected(['nomPrenom', 'cin']);

      TestBed.resetTestingModule();
      await afficher();

      expect(colonnes().visible.map((c) => c.field)).toEqual(['cin', 'nomPrenom']);
    });

    it('affiche la sortie, la déclaration et l’ancienneté arrêtée au mois de sortie', async () => {
      const sorti: Employee = {
        ...EMPLOYES[1], civilite: 'MADAME', matriculeCnss: '123456789', dateDeclarationCnss: '2018-05-20', dateFinDeclarationCnss: '2020-07-31',
        periodeSortie: '2020-07', motifSortie: 'STC'
      };
      localStorage.setItem('staport-colonnes-employes-1', JSON.stringify({ ordre: [], masquees: ['statut', 'cin', 'fonction', 'chantier', 'equipe', 'dateEmbauche', 'banque', 'rib'] }));
      TestBed.configureTestingModule({
        providers: [
          provideRouter([{ path: 'employees', component: EmployeeListComponent }]),
          { provide: LOCALE_ID, useValue: 'fr-FR' },
          fournirPermissions([...TOUTES, ...LECTURES]).providers,
          { provide: EmployeeService, useValue: { search: vi.fn().mockReturnValue(of(page([sorti]))) } }
        ]
      });
      harness = await RouterTestingHarness.create();
      await harness.navigateByUrl('/employees', EmployeeListComponent);
      await harness.fixture.whenStable();
      await attendreGrille(harness.fixture);
      harness.detectChanges();

      const cellules = lignesGrille(racine())[0].cells.map((td) => td.textContent?.replace(/\s+/g, ' ').trim());
      expect(cellules[1]).toBe('Madame');
      expect(cellules[2]).toMatch(/^Inconnue environ \d+ ans$/);
      expect(cellules.slice(3, 9)).toEqual(['2 ans 2 mois', '123456789', '20/05/2018', '31/07/2020', 'STC', 'juillet 2020']);
    });
  });

  it('signale « À compléter » une fiche créée sans salaire', async () => {
    const sansSalaire = [{ ...EMPLOYES[0], salaire: null, typeSalaire: null }];
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'employees', component: EmployeeListComponent }]),
        { provide: LOCALE_ID, useValue: 'fr-FR' },
        fournirPermissions([...TOUTES, 'EMPLOYEE_REMUNERATION_READ']).providers,
        { provide: EmployeeService, useValue: { search: vi.fn().mockReturnValue(of(page(sansSalaire))), delete: vi.fn() } }
      ]
    });
    harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/employees', EmployeeListComponent);
    await harness.fixture.whenStable();
    await attendreGrille(harness.fixture);
    harness.detectChanges();

    expect(lignesGrille(racine())[0].cells[9].textContent).toContain('À compléter');
  });

  describe('filtres de l’URL', () => {
    it('cherche avec les filtres de l’URL dès l’arrivée', async () => {
      await afficher('/employees?nom=ali&cin=AB1&fonctionIds=1,3&chantierIds=2&statut=INACTIF');

      expect(criteres()).toEqual({ nomPrenom: 'ali', cin: 'AB1', fonctionIds: [1, 3], chantierIds: [2], statut: 'INACTIF' });
    });

    it('relance la recherche, depuis la première page, quand les filtres de l’URL changent', async () => {
      await afficher();
      service.search.mockClear();

      await TestBed.inject(Router).navigateByUrl('/employees?chantierIds=4');
      await harness.fixture.whenStable();
    await attendreGrille(harness.fixture);

      expect(service.search).toHaveBeenCalledTimes(1);
      expect(criteres()).toMatchObject({ chantierIds: [4] });
      expect(service.search.mock.lastCall![1]).toMatchObject({ page: 0 });
    });

    it('annule la recherche précédente pour qu’une réponse tardive ne remplace pas le filtre courant', async () => {
      await afficher();
      const ancienne = new Subject<ReturnType<typeof page>>();
      const courante = new Subject<ReturnType<typeof page>>();
      service.search.mockReturnValueOnce(ancienne).mockReturnValueOnce(courante);

      await TestBed.inject(Router).navigateByUrl('/employees?nom=ali');
      await TestBed.inject(Router).navigateByUrl('/employees?nom=zahra');
      courante.next(page([EMPLOYES[1]]));
      courante.complete();
      ancienne.next(page([EMPLOYES[0]]));
      ancienne.complete();
      harness.detectChanges();
      await attendreGrille(harness.fixture);

      expect(racine().querySelector('.ag-root')?.textContent).toContain('Zahra Idrissi');
      expect(racine().querySelector('.ag-root')?.textContent).not.toContain('Ali Alaoui');
    });
  });

  it('distingue un échec réseau d’une liste vide et recharge les mêmes critères au réessai', async () => {
    await afficher();
    service.search.mockReturnValueOnce(throwError(() => new Error('indisponible')));
    await TestBed.inject(Router).navigateByUrl('/employees?nom=ali');
    harness.detectChanges();
    expect(racine().querySelector('[role="alert"]')?.textContent).toContain('Impossible de charger les employés');

    (Array.from(racine().querySelectorAll('button')).find((b) => b.textContent?.includes('Réessayer')) as HTMLButtonElement).click();
    await harness.fixture.whenStable();
    await attendreGrille(harness.fixture);
    harness.detectChanges();

    expect(criteres()).toMatchObject({ nomPrenom: 'ali' });
    expect(racine().querySelector('[role="alert"]')).toBeNull();
    expect(racine().querySelector('.ag-root')?.textContent).toContain('Ali Alaoui');
  });

  describe('permissions', () => {
    it('propose chaque action selon les droits et l’état de la fiche, la suppression en dernier', async () => {
      await afficher();

      expect(bouton('Actions pour Ali Alaoui')).not.toBeNull();
      expect(actionsDe('Ali Alaoui').map((a) => a.label)).toEqual(['Voir la fiche', 'Modifier', 'Enregistrer une sortie', 'Supprimer']);
      expect(actionsDe('Zahra Idrissi').map((a) => a.label)).toEqual(['Voir la fiche', 'Modifier', 'Réembaucher', 'Supprimer']);
      expect(actionsDe('Ali Alaoui').at(-1)?.danger).toBe(true);
    });

    it('ne propose que la consultation à qui peut seulement lire', async () => {
      await afficher('/employees', ['EMPLOYEE_READ']);

      expect(actionsDe('Ali Alaoui').map((a) => a.label)).toEqual(['Voir la fiche']);
    });
  });

  describe('page et tri dans l’URL', () => {
    it('rouvre la page, la taille et le tri de l’URL', async () => {
      await afficher('/employees?page=3&taille=50&tri=chantier.code,desc');

      expect(service.search.mock.lastCall![1]).toEqual({ page: 2, size: 50, sort: 'chantier.code,desc' });
    });

    it('écrit la page dans l’URL sans revenir à la première, et y revient quand un filtre change', async () => {
      await afficher();
      const liste = harness.routeDebugElement!.componentInstance as EmployeeListComponent;

      liste['onLazyLoad']({ first: 40, rows: 20, sortField: 'nomPrenom', sortOrder: 1 });
      await harness.fixture.whenStable();
      expect(TestBed.inject(Router).url).toBe('/employees?page=3');
      expect(service.search.mock.lastCall![1]).toMatchObject({ page: 2 });

      await TestBed.inject(Router).navigateByUrl('/employees?page=3&nom=ali');
      await harness.fixture.whenStable();
      expect(service.search.mock.lastCall![1]).toMatchObject({ page: 0 });
      expect(TestBed.inject(Router).url).toBe('/employees?nom=ali');
    });

    it('reprend les valeurs par défaut quand l’URL est invalide', async () => {
      await afficher('/employees?page=-1&taille=7&tri=x;drop');

      expect(service.search.mock.lastCall![1]).toEqual({ page: 0, size: 20, sort: 'nomPrenom,asc' });
    });
  });

  describe('actions', () => {
    it('ouvre la consultation et la modification', async () => {
      await afficher();
      const navigation = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);

      expect(racine().querySelector('.ag-cell a')?.getAttribute('href')).toBe('/employees/1');
      lancer('Ali Alaoui', 'Voir la fiche');
      lancer('Zahra Idrissi', 'Modifier');

      expect(navigation).toHaveBeenNthCalledWith(1, ['/employees', 1]);
      expect(navigation).toHaveBeenNthCalledWith(2, ['/employees', 2, 'edit']);
    });

    const boutonTexte = (texte: string) =>
      Array.from(document.querySelectorAll('button')).find((b) => b.textContent?.trim() === texte) as HTMLButtonElement | undefined;

    it('lit le bilan, annonce le compte détaché, supprime après confirmation et recharge (KAN-330)', async () => {
      await afficher();
      service.search.mockClear();

      lancer('Ali Alaoui', 'Supprimer');
      harness.detectChanges();
      await harness.fixture.whenStable();

      expect(service.bilanSuppression).toHaveBeenCalledWith(1);
      expect(document.body.textContent).toContain('Le compte de connexion « ali » sera détaché');
      boutonTexte('Supprimer')!.click();

      expect(service.delete).toHaveBeenCalledWith(1);
      expect(TestBed.inject(NotificationService).notifications().map((n) => n.summary)).toEqual(['Employé supprimé']);
      expect(service.search).toHaveBeenCalledTimes(1);
    });

    it('refuse une fiche avec historique et propose la sortie sur place', async () => {
      await afficher();
      service.bilanSuppression.mockReturnValue(
        of({ statut: 'ACTIF', bulletins: 8, heuresSupp: 0, sorties: 1, comptes: [], supprimable: false })
      );

      lancer('Ali Alaoui', 'Supprimer');
      harness.detectChanges();
      await harness.fixture.whenStable();

      expect(document.body.textContent).toContain('8 bulletins de paie et 1 sortie');
      expect(boutonTexte('Supprimer')).toBeUndefined();
      expect(boutonTexte('Enregistrer sa sortie')).toBeDefined();
      expect(service.delete).not.toHaveBeenCalled();
    });
  });
});
