import { ApplicationRef } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';

import { ConfirmDialogService, NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { fournirSignalForms } from '../../../shared/forms/signal-forms.config';
import { ChantierReferenceService } from '../../../shared/reference-data/chantier-reference.service';
import { FunctionReferenceService } from '../../../shared/reference-data/function-reference.service';
import { EquipeReferenceService } from '../../../shared/reference-data/equipe-reference.service';
import { fournirPermissions, fournirRoute } from '../../../shared/testing/ecrans';
import { saisir, soumettre } from '../../../shared/testing/formulaire';
import { Employee } from '../models/employee.model';
import { EmployeeService } from '../services/employee.service';
import { EmployeeFormComponent } from './employee-form.component';

const FONCTIONS = [
  { id: 1, abreviation: 'MACON', libelle: null },
  { id: 3, abreviation: 'CHAUFFEUR', libelle: null }
];
const CHANTIERS = [
  { id: 2, code: 'C196', designation: 'Marrakech', actif: true },
  { id: 4, code: 'C168', designation: 'Nador', actif: true }
];
const referentiel = <T extends { id: number }>(items: T[]) => ({
  fetchPage: () => of({ items, totalRecords: items.length }),
  fetchById: (id: number) => of(items.find((i) => i.id === Number(id))!)
});

const EMPLOYE: Employee = {
  id: 9,
  version: 0,
  nomPrenom: 'Ali Alaoui',
  cin: 'AB123',
  dateNaissance: '1990-03-07',
  dateEmbauche: '2020-11-02',
  fonction: { id: 1, abreviation: 'MACON' },
  chantier: { id: 2, code: 'C196' },
  equipe: null,
  salaire: null,
  typeSalaire: null,
  statut: 'ACTIF',
  matriculeCnss: null, dateDeclarationCnss: null, civilite: null
};

/** Le chargé RH : toute la gestion des fiches, sans la Rémunération (KAN-338). */
const GESTION_SANS_REMUNERATION = [
  'EMPLOYEE_READ',
  'EMPLOYEE_CREATE',
  'EMPLOYEE_UPDATE',
  'EMPLOYEE_IDENTITE_WRITE',
  'EMPLOYEE_EMPLOI_WRITE',
  'EMPLOYEE_PERSONNEL_READ',
  'EMPLOYEE_PERSONNEL_WRITE',
  'EMPLOYEE_CNSS_READ',
  'EMPLOYEE_CNSS_WRITE'
];
const TOUT = [...GESTION_SANS_REMUNERATION, 'EMPLOYEE_REMUNERATION_READ', 'EMPLOYEE_REMUNERATION_WRITE'];

describe('EmployeeFormComponent', () => {
  let fixture: ComponentFixture<EmployeeFormComponent>;
  let service: {
    getById: ReturnType<typeof vi.fn>; create: ReturnType<typeof vi.fn>; update: ReturnType<typeof vi.fn>; search: ReturnType<typeof vi.fn>;
  };
  let navigation: ReturnType<typeof vi.spyOn>;
  const racine = () => fixture.nativeElement as HTMLElement;
  const erreurs = () => Array.from(racine().querySelectorAll('[role="alert"]')).map((e) => e.textContent);
  const formulaire = () => fixture.componentInstance['form'];

  async function stabiliser(): Promise<void> {
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  async function afficher(id?: string, permissions: string[] = TOUT, reponse = of(EMPLOYE)): Promise<void> {
    service = {
      getById: vi.fn().mockReturnValue(reponse),
      create: vi.fn().mockReturnValue(of({ id: 15 })),
      update: vi.fn().mockReturnValue(of({ id: 9 })),
      search: vi.fn().mockReturnValue(of({ content: [] }))
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        fournirSignalForms(),
        fournirRoute(id ? { id } : {}),
        fournirPermissions(permissions).providers,
        { provide: EquipeReferenceService, useValue: {
          fetchPage: () => of({ items: [
            { id: 5, code: 'OP', libelle: 'Opérateurs' },
            { id: 0, code: '', libelle: 'Orphelins (sans équipe)' }
          ], totalRecords: 2 }),
          fetchById: (id: number) => of(Number(id) === 0
            ? { id: 0, code: '', libelle: 'Orphelins (sans équipe)' }
            : { id, code: 'OP', libelle: 'Opérateurs' })
        } },
        { provide: EmployeeService, useValue: service },
        { provide: FunctionReferenceService, useValue: referentiel(FONCTIONS) },
        { provide: ChantierReferenceService, useValue: { ...referentiel(CHANTIERS), avecClotures: referentiel(CHANTIERS) } }
      ]
    });
    navigation = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    fixture = TestBed.createComponent(EmployeeFormComponent);
    await stabiliser();
  }

  async function envoyer(): Promise<void> {
    if (fixture.componentInstance['form']().valid()) {
      void fixture.componentInstance['enregistrer']();
    } else {
      soumettre(racine());
    }
    await vi.waitFor(() => {
      fixture.detectChanges();
      const confirmation = TestBed.inject(ConfirmDialogService).request();
      const enregistre = service.create.mock.calls.length > 0 || service.update.mock.calls.length > 0;
      expect(confirmation !== null || enregistre || erreurs().length > 0).toBe(true);
    });
    await stabiliser();
  }

  async function remplir(): Promise<void> {
    saisir(racine(), '#nomPrenom', 'Zahra Idrissi');
    saisir(racine(), '#cin', 'CD456');
    saisir(racine(), 'input#dateNaissance', '1985-01-31');
    saisir(racine(), 'input#dateEmbauche', '2018-05-14');
    formulaire().fonctionId().value.set(3);
    formulaire().chantierId().value.set(4);
    formulaire().salaire().value.set(5500);
    await stabiliser();
  }

  afterEach(() => document.querySelectorAll('.cdk-overlay-container > *').forEach((e) => e.remove()));

  describe('création', () => {
    it('présente les six champs obligatoires et pas de choix du statut', async () => {
      await afficher();

      expect(racine().querySelector('h1')?.textContent).toBe('Nouvel employé');
      expect(racine().querySelectorAll('.field__req')).toHaveLength(6);
      expect(racine().querySelector('#statut')).toBeNull();
    });

    it('refuse un formulaire vide : chaque champ obligatoire est signalé, le focus va au premier', async () => {
      await afficher();

      await envoyer();

      expect(service.create).not.toHaveBeenCalled();
      expect(erreurs()).toEqual([
        'Le nom et prénom sont obligatoires.',
        'Le CIN est obligatoire.',
        'La date de naissance est obligatoire.',
        "La date d'embauche est obligatoire.",
        'La fonction est obligatoire.',
        'Le chantier est obligatoire.'
      ]);
      expect(document.activeElement?.id).toBe('nomPrenom');
    });

    it('crée sans salaire même avec le droit sur la rémunération : il sera complété ensuite', async () => {
      await afficher();
      await remplir();
      formulaire().salaire().value.set(null);
      await stabiliser(); // le type proposé suit le salaire effacé

      await envoyer();

      expect(service.create).toHaveBeenCalledWith(expect.objectContaining({ salaire: null, typeSalaire: null }));
    });

    it('limite le nom à 150 caractères et le CIN à 30', async () => {
      await afficher();

      expect(racine().querySelector('#nomPrenom')?.getAttribute('maxlength')).toBe('150');
      expect(racine().querySelector('#cin')?.getAttribute('maxlength')).toBe('30');
    });

    it('refuse un nom ou un CIN composé uniquement d’espaces comme l’API', async () => {
      await afficher();
      await remplir();
      saisir(racine(), '#nomPrenom', '   ');
      saisir(racine(), '#cin', '   ');

      await envoyer();

      expect(service.create).not.toHaveBeenCalled();
      expect(erreurs()).toContain('Le nom et prénom sont obligatoires.');
      expect(erreurs()).toContain('Le CIN est obligatoire.');
    });

    it('refuse une date de naissance aujourd’hui ou future comme l’API', async () => {
      await afficher();
      await remplir();
      for (const decalage of [0, 1]) {
        const naissance = new Date();
        naissance.setDate(naissance.getDate() + decalage);
        formulaire().dateNaissance().value.set(naissance);
        await envoyer();

        expect(service.create).not.toHaveBeenCalled();
        expect(erreurs()).toContain('La date de naissance doit être antérieure à aujourd’hui.');
      }
    });

    it('envoie le focus au premier champ composé invalide (date) quand les textes sont remplis', async () => {
      await afficher();
      saisir(racine(), '#nomPrenom', 'Zahra Idrissi');
      saisir(racine(), '#cin', 'CD456');

      await envoyer();

      expect(document.activeElement?.id).toBe('dateNaissance');
    });

    it('crée l’employé : dates au format ISO, fonction et chantier par identifiant', async () => {
      await afficher();
      await remplir();

      await envoyer();

      expect(service.create).toHaveBeenCalledWith({
        nomPrenom: 'Zahra Idrissi',
        cin: 'CD456',
        dateNaissance: '1985-01-31',
        dateEmbauche: '2018-05-14',
        fonctionId: 3,
        chantierId: 4,
        equipeId: null,
        salaire: 5500,
        typeSalaire: 'MENSUEL',
        matriculeCnss: null, dateDeclarationCnss: null, civilite: null
      });
      expect(TestBed.inject(NotificationService).notifications()[0].summary).toBe('Employé créé');
      expect(navigation).toHaveBeenCalledWith(['/employees', 15]);
      expect(formulaire()().dirty()).toBe(false);
    });

    it('enregistre le choix Orphelins comme une absence d’équipe, sans envoyer son identifiant synthétique', async () => {
      await afficher();
      await remplir();
      formulaire().equipeId().value.set(0);

      await envoyer();

      expect(service.create).toHaveBeenCalledWith(expect.objectContaining({ equipeId: null }));
    });

    it('affiche le libellé de la fonction et du chantier choisis', async () => {
      await afficher();
      await remplir();

      expect((racine().querySelector('input#fonctionId') as HTMLInputElement).value).toBe('CHAUFFEUR');
      expect((racine().querySelector('input#chantierId') as HTMLInputElement).value).toBe('C168 · Nador');
    });

    it('reste sur le formulaire quand le serveur refuse (CIN déjà utilisé)', async () => {
      await afficher();
      service.create.mockReturnValue(throwError(() => new Error('409')));
      await remplir();

      await envoyer();

      expect(navigation).not.toHaveBeenCalled();
      expect(formulaire()().dirty()).toBe(true);
    });
  });

  describe('règles de l’embauche', () => {
    const confirmation = () => TestBed.inject(ConfirmDialogService);

    it('refuse une date d’embauche future et un employé de moins de 15 ans', async () => {
      await afficher();
      await remplir();
      const demain = new Date();
      demain.setDate(demain.getDate() + 1);
      formulaire().dateEmbauche().value.set(demain);
      await envoyer();
      expect(erreurs()).toContain('La date d’embauche ne peut pas être future.');

      formulaire().dateEmbauche().value.set(new Date(2018, 4, 14));
      formulaire().dateNaissance().value.set(new Date(2003, 4, 15));
      await envoyer();
      expect(erreurs()).toContain('L’employé doit avoir au moins 15 ans à la date d’embauche.');
      expect(service.create).not.toHaveBeenCalled();
    });

    it('demande confirmation pour un mineur puis la transmet à l’API', async () => {
      await afficher();
      await remplir();
      formulaire().dateNaissance().value.set(new Date(2001, 0, 1));

      await envoyer();
      expect(confirmation().request()?.header).toBe('Embauche d’un mineur');
      expect(service.create).not.toHaveBeenCalled();

      confirmation().accept();
      // La suite de la soumission s'enchaîne en promesses natives, que whenStable ne suit pas.
      await new Promise((suite) => setTimeout(suite));
      await stabiliser();
      expect(service.create).toHaveBeenCalledWith(expect.objectContaining({ confirmerMineur: true }));
    });

    it('montre la fiche au CIN presque identique et ne crée qu’une fois les deux personnes confirmées', async () => {
      const refus = { status: 428, error: { details: { fichesProches: [{ employeId: 7, numeroLigne: null, nomPrenom: 'Fiche Connue', cin: 'ZD372001' }] } } };
      await afficher();
      service.create.mockReturnValueOnce(throwError(() => refus));
      await remplir();

      await envoyer();
      await new Promise((suite) => setTimeout(suite));
      expect(confirmation().request()?.header).toBe('Doublon probable');
      expect(confirmation().request()?.message).toContain('Fiche Connue (CIN ZD372001)');
      expect(service.create).toHaveBeenCalledTimes(1);

      confirmation().accept();
      await new Promise((suite) => setTimeout(suite));
      await stabiliser();
      expect(service.create).toHaveBeenCalledTimes(2);
      expect(service.create).toHaveBeenLastCalledWith(expect.objectContaining({ confirmerDoublon: true }));
    });

    it('n’envoie rien quand la confirmation est refusée', async () => {
      await afficher();
      await remplir();
      formulaire().dateNaissance().value.set(new Date(2001, 0, 1));
      await envoyer();

      confirmation().reject();
      await stabiliser();

      expect(service.create).not.toHaveBeenCalled();
    });

    it('applique l’âge minimum à une date de naissance changée sur une fiche existante', async () => {
      await afficher('9');
      formulaire().dateNaissance().value.set(new Date(2015, 0, 1));

      await envoyer();

      expect(erreurs()).toContain('L’employé doit avoir au moins 15 ans à la date d’embauche.');
      expect(service.update).not.toHaveBeenCalled();
    });

    it('demande à réactiver un chantier clôturé choisi sur une fiche existante', async () => {
      await afficher('9', [...TOUT, 'CHANTIER_WRITE']);
      vi.spyOn(TestBed.inject(ChantierReferenceService), 'fetchById').mockReturnValue(of({ id: 4, code: 'C168', actif: false }) as never);
      formulaire().chantierId().value.set(4);

      await envoyer();
      expect(confirmation().request()?.header).toBe('Chantier clôturé');

      confirmation().accept();
      await new Promise((suite) => setTimeout(suite));
      await stabiliser();
      expect(service.update).toHaveBeenCalledWith(9, expect.objectContaining({ chantierId: 4, reactiverChantier: true }));
    });

    it('interdit la création sans les droits d’embauche', async () => {
      await afficher(undefined, ['EMPLOYEE_READ', 'EMPLOYEE_CREATE']);

      expect(racine().textContent).toContain('demande le droit de créer et de modifier l’identité');
      expect((racine().querySelector('button[type="submit"]') as HTMLButtonElement).disabled).toBe(true);
    });
  });

  describe('équipe et salaire', () => {
    it('verrouille le salaire d’une fiche existante sans le droit de modifier la rémunération', async () => {
      await afficher('7', [...GESTION_SANS_REMUNERATION, 'EMPLOYEE_REMUNERATION_READ']);

      expect(formulaire().salaire().disabled()).toBe(true);
      expect(formulaire().typeSalaire().disabled()).toBe(true);
      expect(racine().textContent).toContain('Changer le salaire demande le droit de modifier la rémunération.');
    });

    it('grise les groupes non modifiables et ne les envoie pas', async () => {
      await afficher('9', ['EMPLOYEE_READ', 'EMPLOYEE_UPDATE', 'EMPLOYEE_IDENTITE_WRITE', 'EMPLOYEE_PERSONNEL_READ']);

      expect(formulaire().dateEmbauche().disabled()).toBe(true);
      expect(formulaire().dateNaissance().disabled()).toBe(true);
      expect(racine().querySelector('#salaire')).toBeNull();
      expect(racine().querySelector('#matriculeCnss')).toBeNull();
      formulaire().nomPrenom().value.set('Ali Alaoui Corrigé');
      await envoyer();

      expect(service.update).toHaveBeenCalledWith(9, { version: 0, nomPrenom: 'Ali Alaoui Corrigé', cin: 'AB123', civilite: null });
    });

    it('signale au gestionnaire de paie une fiche dont le salaire est à compléter', async () => {
      await afficher('9');

      expect(racine().textContent).toContain('Salaire à compléter');
    });

    it('refuse de remplacer un salaire saisi par 0 (KAN-363)', async () => {
      await afficher('9', TOUT, of({ ...EMPLOYE, salaire: 4000, typeSalaire: 'MENSUEL' as const }));
      formulaire().salaire().value.set(0);
      await envoyer();

      expect(racine().textContent).toContain('Le salaire doit être supérieur à 0.');
      expect(service.update).not.toHaveBeenCalled();
    });

    it('laisse modifier le salaire avec le droit de modifier la rémunération', async () => {
      await afficher('7', TOUT);

      expect(formulaire().salaire().disabled()).toBe(false);
      expect(formulaire().typeSalaire().disabled()).toBe(false);
    });

    it('crée sans salaire pour qui ne modifie pas la rémunération : la paie le complétera', async () => {
      await afficher(undefined, GESTION_SANS_REMUNERATION);
      expect(racine().querySelector('#equipeId')).not.toBeNull();
      expect(racine().querySelector('#salaire')).toBeNull();
      expect(racine().textContent).toContain('Le salaire sera complété par le gestionnaire de paie.');
      await remplir();
      await envoyer();
      expect(service.create).toHaveBeenCalledWith(expect.not.objectContaining({ salaire: expect.anything() }));

      TestBed.resetTestingModule();
      await afficher(undefined, TOUT);
      expect(racine().querySelector('#salaire')).not.toBeNull();
      expect(racine().querySelector('#typeSalaire')).not.toBeNull();
    });

    it('propose le type d’après le salaire, que l’utilisateur peut modifier, puis envoie l’équipe, le salaire et le type', async () => {
      await afficher(undefined, TOUT);
      await remplir();
      formulaire().salaire().value.set(120);

      await TestBed.inject(ApplicationRef).whenStable();
      expect(formulaire().typeSalaire().value()).toBe('JOURNALIER'); // 120 DH : journalier, proposé automatiquement
      formulaire().salaire().value.set(5500);
      await TestBed.inject(ApplicationRef).whenStable();
      expect(formulaire().typeSalaire().value()).toBe('MENSUEL');
      formulaire().typeSalaire().value.set('JOURNALIER'); // l’utilisateur garde la main
      formulaire().salaire().value.set(120);
      formulaire().equipeId().value.set(5);
      await envoyer();
      expect(service.create).toHaveBeenCalledWith(expect.objectContaining({ equipeId: 5, salaire: 120, typeSalaire: 'JOURNALIER' }));
    });
  });

  describe('modification', () => {
    it('refuse d’effacer un salaire saisi', async () => {
      await afficher('9', TOUT, of({ ...EMPLOYE, salaire: 5500, typeSalaire: 'MENSUEL' as const }));
      formulaire().salaire().value.set(null);
      await stabiliser();
      await envoyer();

      expect(erreurs()).toContain('Un salaire saisi ne peut pas être effacé.');
      expect(service.update).not.toHaveBeenCalled();
    });

    it('attend la fiche avant de proposer le formulaire de modification', async () => {
      const reponse = new Subject<Employee>();
      await afficher('9', GESTION_SANS_REMUNERATION, reponse);
      expect(racine().querySelector('form')).toBeNull();
      expect(racine().querySelector('[role="status"]')?.textContent).toContain('Chargement');

      reponse.next(EMPLOYE);
      reponse.complete();
      await stabiliser();

      expect((racine().querySelector('#cin') as HTMLInputElement).value).toBe('AB123');
      expect(service.update).not.toHaveBeenCalled();
    });

    it('annonce l’échec de lecture, interdit une saisie vide et permet de réessayer', async () => {
      await afficher('9', GESTION_SANS_REMUNERATION, throwError(() => new Error('indisponible')));
      expect(racine().querySelector('form')).toBeNull();
      expect(racine().querySelector('[role="alert"]')?.textContent).toContain('Impossible de charger l’employé');

      service.getById.mockReturnValue(of(EMPLOYE));
      (racine().querySelector('stp-message button') as HTMLButtonElement).click();
      await stabiliser();

      expect(service.getById).toHaveBeenCalledTimes(2);
      expect(racine().querySelector('form')).not.toBeNull();
      expect(service.update).not.toHaveBeenCalled();
    });

    it('charge l’employé de l’adresse dans tous les champs', async () => {
      await afficher('9');

      expect(service.getById).toHaveBeenCalledWith(9);
      expect(racine().querySelector('h1')?.textContent).toBe("Modifier l'employé");
      expect((racine().querySelector('#nomPrenom') as HTMLInputElement).value).toBe('Ali Alaoui');
      expect((racine().querySelector('input#dateNaissance') as HTMLInputElement).value).toBe('1990-03-07');
      expect((racine().querySelector('input#dateEmbauche') as HTMLInputElement).value).toBe('2020-11-02');
      expect((racine().querySelector('input#fonctionId') as HTMLInputElement).value).toBe('MACON');
      expect((racine().querySelector('input#chantierId') as HTMLInputElement).value).toBe('C196 · Marrakech');
      expect(formulaire()().dirty()).toBe(false);
    });

    it('montre le titulaire d’un CIN déjà pris au lieu de demander une confirmation', async () => {
      await afficher('9');
      service.search.mockReturnValue(of({ content: [{ ...EMPLOYE, id: 12, nomPrenom: 'Sara Idrissi', cin: 'AB999', statut: 'INACTIF' }] }));
      saisir(racine(), '#cin', 'AB999');

      await envoyer();
      await new Promise((suite) => setTimeout(suite));
      await stabiliser();

      expect(racine().textContent).toContain('Le CIN AB999 appartient déjà à Sara Idrissi (Sorti).');
      expect(TestBed.inject(ConfirmDialogService).request()).toBeFalsy();
      expect(service.update).not.toHaveBeenCalled();
    });

    it('demande confirmation avant d’effacer un matricule CNSS enregistré', async () => {
      await afficher('9', [...TOUT, 'EMPLOYEE_CNSS_READ', 'EMPLOYEE_CNSS_WRITE'], of({ ...EMPLOYE, matriculeCnss: '123456' }));
      formulaire().matriculeCnss().value.set('');

      await envoyer();
      await new Promise((suite) => setTimeout(suite));

      expect(TestBed.inject(ConfirmDialogService).request()?.header).toBe('Matricule CNSS');
      expect(service.update).not.toHaveBeenCalled();
    });

    it('montre le titulaire d’un matricule CNSS déjà pris au lieu de demander une confirmation', async () => {
      await afficher('9', [...TOUT, 'EMPLOYEE_CNSS_READ', 'EMPLOYEE_CNSS_WRITE'], of({ ...EMPLOYE, matriculeCnss: '123456' }));
      service.search.mockReturnValue(of({ content: [{ ...EMPLOYE, id: 12, nomPrenom: 'Sara Idrissi', matriculeCnss: '654321' }] }));
      formulaire().matriculeCnss().value.set('654321');

      await envoyer();
      await new Promise((suite) => setTimeout(suite));
      await stabiliser();

      expect(racine().textContent).toContain('Le matricule CNSS 654321 appartient déjà à Sara Idrissi');
      expect(TestBed.inject(ConfirmDialogService).request()).toBeFalsy();
      expect(service.update).not.toHaveBeenCalled();
    });

    it('enregistre les changements sans le statut, qui suit l’action Sortie', async () => {
      await afficher('9');
      expect(racine().querySelector('#statut')).toBeNull();
      saisir(racine(), '#cin', 'AB999');

      await envoyer();
      await new Promise((suite) => setTimeout(suite));
      expect(TestBed.inject(ConfirmDialogService).request()?.header).toBe('Changement de CIN');
      TestBed.inject(ConfirmDialogService).accept();
      await new Promise((suite) => setTimeout(suite));
      await stabiliser();

      expect(service.update).toHaveBeenCalledWith(9, {
        confirmerCin: true,
        version: 0,
        nomPrenom: 'Ali Alaoui',
        cin: 'AB999',
        dateNaissance: '1990-03-07',
        dateEmbauche: '2020-11-02',
        fonctionId: 1,
        chantierId: 2,
        equipeId: null,
        salaire: null,
        typeSalaire: null,
        matriculeCnss: null, dateDeclarationCnss: null, civilite: null
      });
      expect(TestBed.inject(NotificationService).notifications()[0].summary).toBe('Employé modifié');
      expect(navigation).toHaveBeenCalledWith(['/employees', 9]);
    });
  });
});
