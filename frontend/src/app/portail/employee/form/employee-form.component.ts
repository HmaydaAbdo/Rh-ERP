import { ChangeDetectionStrategy, Component, computed, DestroyRef, effect, inject, signal, untracked } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { disabled, form, FormField, FormRoot, maxLength, min, required, validate } from '@angular/forms/signals';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catchError, EMPTY, finalize, firstValueFrom, from, Observable, switchMap } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { LazySelectComponent } from '../../../shared/ui/lazy-select/lazy-select.component';
import { ConfirmDialogService, NotificationService } from '../../../shared/ui/feedback/feedback.service';
import { focaliserPremiereErreur } from '../../../shared/forms/focus-first-error';
import { attendreEnregistrement } from '../../../shared/forms/soumission';
import { ChantierReferenceService } from '../../../shared/reference-data/chantier-reference.service';
import { EquipeReferenceService } from '../../../shared/reference-data/equipe-reference.service';
import { BanqueReferenceService } from '../../../shared/reference-data/banque-reference.service';
import { FunctionReferenceService } from '../../../shared/reference-data/function-reference.service';
import { RIB_REGLE, ribCanonique, ribValide } from '../models/rib';
import { ButtonComponent } from '../../../shared/ui/button/button.directive';
import { DateInputComponent } from '../../../shared/ui/date-input/date-input.component';
import { FieldErrorComponent } from '../../../shared/ui/field-error/field-error.component';
import { ListesVisitees } from '../../../shared/ui/retour/listes-visitees.service';
import { RetourComponent } from '../../../shared/ui/retour/retour.component';
import { NumberInputComponent } from '../../../shared/ui/number-input/number-input.component';
import { MessageComponent } from '../../../shared/ui/message/message.component';
import { SelectComponent } from '../../../shared/ui/select/select.component';
import { EmployeeDroits } from '../models/employee-droits';
import { Employee, EmployeeSearchCriteria, Civilite, CIVILITE_OPTIONS, EmployeeCreateRequest, EmployeeStatut, EmployeeUpdateRequest, FicheProche, TypeSalaire } from '../models/employee.model';
import { STATUT_EMPLOYE_OPTIONS } from '../models/employee-statut';
import { EmployeeReembaucheComponent } from '../reembauche/employee-reembauche.component';
import { EmployeeService } from '../services/employee.service';
import { AGE_MAJORITE, AGE_MINIMUM, ageALEmbauche } from '../models/age-embauche';

const TYPE_SALAIRE_OPTIONS: { label: string; value: TypeSalaire }[] = [
  { label: 'Mensuel', value: 'MENSUEL' },
  { label: 'Journalier (tarif d’une journée)', value: 'JOURNALIER' }
];

/** Le refus d'un CIN presque identique à un CIN connu porte les fiches ressemblantes (KAN-372). */
interface ErreurDoublon {
  status?: number;
  error?: { details?: { fichesProches?: FicheProche[] } } | null;
}

/** Même règle que l'API (`type_pour`) : jusqu'à 500 DH journalier, au-delà mensuel. */
const SEUIL_JOURNALIER = 500;

/** Même forme canonique que l'API : majuscules, sans aucun espace. */
function cinCanonique(cin: string): string {
  return cin.replace(/\s/g, '').toUpperCase();
}

function toIsoDate(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function fromIsoDate(isoDate: string): Date {
  const [year, month, day] = isoDate.split('-').map(Number);
  return new Date(year, month - 1, day);
}

interface EmployeeSaisie {
  nomPrenom: string;
  cin: string;
  dateNaissance: Date | null;
  dateEmbauche: Date | null;
  fonctionId: number | null;
  chantierId: number | null;
  equipeId: number | null;
  salaire: number | null;
  typeSalaire: TypeSalaire | null;
  statut: EmployeeStatut;
  matriculeCnss: string;
  dateDeclarationCnss: Date | null;
  civilite: Civilite | null;
  banqueId: number | null;
  rib: string;
}

@Component({
  selector: 'app-employee-form',
  imports: [FormField, FormRoot, RouterLink, LazySelectComponent, ButtonComponent, FieldErrorComponent, RetourComponent, SelectComponent, DateInputComponent, NumberInputComponent, MessageComponent, EmployeeReembaucheComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './employee-form.component.html'
})
export class EmployeeFormComponent {
  private readonly employeeService = inject(EmployeeService);
  protected readonly functionReferenceService = inject(FunctionReferenceService);
  protected readonly banqueReferenceService = inject(BanqueReferenceService);
  protected readonly chantierReferenceService = inject(ChantierReferenceService);
  protected readonly equipeReferenceService = inject(EquipeReferenceService);
  private readonly authService = inject(AuthService);
  private readonly droits = inject(EmployeeDroits);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly messageService = inject(NotificationService);
  private readonly confirmation = inject(ConfirmDialogService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly statutOptions = STATUT_EMPLOYE_OPTIONS;
  protected readonly typeSalaireOptions = TYPE_SALAIRE_OPTIONS;
  protected readonly civiliteOptions = CIVILITE_OPTIONS;
  /**
   * Chaque groupe de champs suit les droits (`EmployeeDroits`) : un groupe non lisible n'est pas affiché, un groupe non
   * modifiable est grisé et n'est pas envoyé. À la création, la Rémunération et la CNSS ne s'affichent qu'à qui peut les
   * écrire : sans la Rémunération, la fiche naît « Salaire à compléter ».
   */
  protected readonly ecritIdentite = computed(() => this.droits.ecrit('IDENTITE'));
  protected readonly ecritEmploi = computed(() => this.droits.ecrit('EMPLOI'));
  protected readonly voitPersonnel = computed(() => this.droits.lit('PERSONNEL'));
  protected readonly ecritPersonnel = computed(() => this.droits.ecrit('PERSONNEL'));
  protected readonly ecritRemuneration = computed(() => this.droits.ecrit('REMUNERATION'));
  protected readonly voitSalaire = computed(() =>
    this.isEditMode() ? this.droits.lit('REMUNERATION') : this.ecritRemuneration()
  );
  protected readonly salaireVerrouille = computed(() => !this.ecritRemuneration());
  protected readonly ecritCnss = computed(() => this.droits.ecrit('CNSS'));
  protected readonly voitCnss = computed(() => (this.isEditMode() ? this.droits.lit('CNSS') : this.ecritCnss()));
  protected readonly ecritBanque = computed(() => this.droits.ecrit('BANQUE'));
  protected readonly voitBanque = computed(() => (this.isEditMode() ? this.droits.lit('BANQUE') : this.ecritBanque()));

  /** Dernier salaire pour lequel le type a été proposé : le type ne se recalcule que quand le salaire change. */
  private salaireSuivi: number | null = null;
  protected readonly employeeId = signal<number | null>(null);
  private readonly version = signal<number | null>(null);
  protected readonly isEditMode = computed(() => this.employeeId() !== null);
  /** Créer demande l'action et l'écriture d'Identité, d'Emploi et des Données personnelles. */
  protected readonly creationInterdite = computed(() => !this.isEditMode() && !this.droits.peutCreer());
  /** Le gestionnaire de paie voit qu'une fiche attend son salaire : vide ou à 0, il manque. */
  protected readonly salaireACompleter = computed(
    () => this.isEditMode() && this.droits.lit('REMUNERATION') && this.chargee() && !this.salaireEnregistre() && !this.modele().salaire
  );
  private readonly chargee = signal(false);
  /** Salaire de la fiche chargée : une fois saisi, il se remplace mais ne s'efface pas. */
  private readonly salaireEnregistre = signal<number | null>(null);
  protected readonly salaireEffacementInterdit = computed(
    () => this.isEditMode() && this.ecritRemuneration() && !!this.salaireEnregistre() && this.modele().salaire === null
  );
  /** Dates de la fiche chargée : la règle d'âge ne rejoue en modification que si l'une change. */
  private readonly datesEnregistrees = signal<{ naissance: string | null; embauche: string } | null>(null);
  private readonly chantierEnregistre = signal<number | null>(null);
  private readonly cinEnregistre = signal('');
  /** Déclaration CNSS enregistrée : une ancienne date d'avant l'embauche ne bloque pas les autres corrections. */
  private readonly declarationInitiale = signal<string | null>(null);
  private readonly matriculeEnregistre = signal('');
  private readonly cinPris = signal<Employee | null>(null);
  /** Créer avec le CIN d'un ancien employé : « Réembaucher » s'ouvre sur place (KAN-329). */
  protected readonly peutReembaucher = this.droits.peutReembaucher;
  protected readonly reembaucheOuverte = signal(false);
  protected readonly dateEmbaucheSaisie = computed(() => {
    const date = this.modele().dateEmbauche;
    return date ? toIsoDate(date) : null;
  });
  private readonly matriculePris = signal<Employee | null>(null);
  /** La fiche qui porte déjà le matricule CNSS saisi. */
  protected readonly titulaireDuMatricule = computed(() => {
    const titulaire = this.matriculePris();
    return titulaire && titulaire.matriculeCnss === this.modele().matriculeCnss.replace(/\s/g, '') ? titulaire : null;
  });
  /** La fiche qui porte déjà le CIN saisi ; l'avis disparaît dès que le CIN est corrigé. */
  protected readonly titulaireDuCin = computed(() => {
    const titulaire = this.cinPris();
    return titulaire && cinCanonique(titulaire.cin) === cinCanonique(this.modele().cin) ? titulaire : null;
  });
  /** Qui peut modifier les chantiers voit aussi les clôturés, et peut en réactiver un en y affectant l'employé. */
  protected readonly sourceChantiers = computed(() =>
    this.authService.hasPermission('CHANTIER_WRITE')
      ? this.chantierReferenceService.avecClotures
      : this.chantierReferenceService
  );
  private readonly listes = inject(ListesVisitees);
  /** Annuler ramène d'où l'on vient : la fiche en modification, la liste telle qu'elle était en création. */
  protected readonly adresseAnnulation = computed(() => {
    const id = this.employeeId();
    return this.router.parseUrl(id === null ? this.listes.adresse('/employees') : `/employees/${id}`);
  });
  protected readonly estInactif = computed(() => this.modele().statut === 'INACTIF');
  protected readonly loading = signal(false);
  protected readonly erreurChargement = signal(false);

  private readonly modele = signal<EmployeeSaisie>({
    nomPrenom: '',
    cin: '',
    dateNaissance: null,
    dateEmbauche: null,
    fonctionId: null,
    chantierId: null,
    equipeId: null,
    salaire: null,
    typeSalaire: null,
    statut: 'ACTIF',
    matriculeCnss: '',
    dateDeclarationCnss: null,
    civilite: null,
    banqueId: null,
    rib: ''
  });
  protected readonly form = form(
    this.modele,
    (chemin) => {
      required(chemin.nomPrenom, { message: 'Le nom et prénom sont obligatoires.' });
      validate(chemin.nomPrenom, ({ value }) => value().length > 0 && value().trim().length === 0
        ? { kind: 'notBlank', message: 'Le nom et prénom sont obligatoires.' } : undefined);
      maxLength(chemin.nomPrenom, 150, { message: 'Le nom et prénom ne dépassent pas 150 caractères.' });
      required(chemin.cin, { message: 'Le CIN est obligatoire.' });
      validate(chemin.cin, ({ value }) => value().length > 0 && value().trim().length === 0
        ? { kind: 'notBlank', message: 'Le CIN est obligatoire.' } : undefined);
      maxLength(chemin.cin, 30, { message: 'Le CIN ne dépasse pas 30 caractères.' });
      disabled(chemin.nomPrenom, () => !this.ecritIdentite());
      disabled(chemin.cin, () => !this.ecritIdentite());
      disabled(chemin.civilite, () => !this.ecritIdentite());
      disabled(chemin.dateEmbauche, () => !this.ecritEmploi());
      disabled(chemin.fonctionId, () => !this.ecritEmploi());
      disabled(chemin.chantierId, () => !this.ecritEmploi());
      disabled(chemin.equipeId, () => !this.ecritEmploi());
      disabled(chemin.statut, () => true); // le statut suit les actions Sortie et Rétablir en poste
      disabled(chemin.dateNaissance, () => !this.ecritPersonnel());
      disabled(chemin.salaire, () => this.salaireVerrouille());
      disabled(chemin.typeSalaire, () => this.salaireVerrouille());
      disabled(chemin.matriculeCnss, () => !this.ecritCnss());
      disabled(chemin.dateDeclarationCnss, () => !this.ecritCnss());
      disabled(chemin.banqueId, () => !this.ecritBanque());
      disabled(chemin.rib, () => !this.ecritBanque());
      validate(chemin.rib, ({ value, valueOf }) => {
        const rib = ribCanonique(value());
        const banque = valueOf(chemin.banqueId);
        if (rib === '') {
          return banque !== null ? { kind: 'rib', message: 'Le RIB est obligatoire quand la banque est choisie.' } : undefined;
        }
        return ribValide(rib) ? undefined : { kind: 'rib', message: RIB_REGLE };
      });
      validate(chemin.banqueId, ({ value, valueOf }) =>
        value() === null && ribCanonique(valueOf(chemin.rib)) !== '' ? { kind: 'banque', message: 'La banque est obligatoire quand le RIB est saisi.' } : undefined
      );
      required(chemin.dateNaissance, { message: 'La date de naissance est obligatoire.', when: () => this.voitPersonnel() });
      validate(chemin.dateNaissance, ({ value }) => {
        const naissance = value();
        return naissance !== null && toIsoDate(naissance) >= toIsoDate(new Date())
          ? { kind: 'past', message: 'La date de naissance doit être antérieure à aujourd’hui.' }
          : undefined;
      });
      required(chemin.dateEmbauche, { message: "La date d'embauche est obligatoire." });
      // Date future et âge minimum : à la création, et en modification quand la date change. Les bornes tirées des
      // sorties et des bulletins sont vérifiées par le serveur.
      validate(chemin.dateEmbauche, ({ value }) => {
        const embauche = value();
        const inchangee = embauche !== null && this.datesEnregistrees()?.embauche === toIsoDate(embauche);
        return embauche !== null && !inchangee && toIsoDate(embauche) > toIsoDate(new Date())
          ? { kind: 'future', message: 'La date d’embauche ne peut pas être future.' }
          : undefined;
      });
      validate(chemin.dateNaissance, ({ value, valueOf }) => {
        const naissance = value();
        const embauche = valueOf(chemin.dateEmbauche);
        return naissance !== null && embauche !== null && this.datesChangees(naissance, embauche)
          && ageALEmbauche(naissance, embauche) < AGE_MINIMUM
          ? { kind: 'age', message: `L’employé doit avoir au moins ${AGE_MINIMUM} ans à la date d’embauche.` }
          : undefined;
      });
      validate(chemin.salaire, ({ value }) =>
        value() === 0 && this.salaireEnregistre() !== 0 ? { kind: 'positif', message: 'Le salaire doit être supérieur à 0.' } : undefined
      );
      required(chemin.fonctionId, { message: 'La fonction est obligatoire.' });
      validate(chemin.chantierId, ({ value, valueOf }) =>
        valueOf(chemin.statut) !== 'INACTIF' && value() === null
          ? { kind: 'required', message: 'Le chantier est obligatoire.' }
          : undefined
      );
      min(chemin.salaire, 0, { message: 'Le salaire ne peut pas être négatif.' });
      // Même règle que l'API : espaces ignorés, chiffres seulement, 20 au plus.
      validate(chemin.matriculeCnss, ({ value }) =>
        /^\d{0,20}$/.test(value().replace(/\s/g, ''))
          ? undefined
          : { kind: 'matriculeCnss', message: 'Le matricule CNSS ne contient que des chiffres, 20 au plus.' }
      );
      // Mêmes règles que l'API : jamais future, jamais avant l'embauche (on recrute d'abord, on déclare ensuite).
      validate(chemin.dateDeclarationCnss, ({ value, valueOf }) => {
        const declaration = value();
        if (declaration === null) {
          return undefined;
        }
        if (toIsoDate(declaration) > toIsoDate(new Date())) {
          return { kind: 'future', message: 'La date de déclaration CNSS ne peut pas être future.' };
        }
        const embauche = valueOf(chemin.dateEmbauche);
        const initiale = this.declarationInitiale();
        const inchangee = initiale !== null && toIsoDate(declaration) === initiale;
        return embauche !== null && !inchangee && toIsoDate(declaration) < toIsoDate(embauche)
          ? { kind: 'avantEmbauche', message: 'La déclaration CNSS ne peut pas précéder la date d’embauche.' }
          : undefined;
      });
      // Le type n'est pas demandé (vide, le serveur le déduit du montant) ; seul, sans salaire, il n'a pas de sens.
      validate(chemin.typeSalaire, ({ value, valueOf }) =>
        value() !== null && valueOf(chemin.salaire) === null
          ? { kind: 'salaireEtType', message: 'Renseignez le salaire de ce type.' }
          : undefined
      );
    },
    { submission: { action: () => this.enregistrer(), onInvalid: (formulaire) => focaliserPremiereErreur(formulaire) } }
  );

  constructor() {
    const idParam = this.route.snapshot.paramMap.get('id');
    if (idParam) {
      const id = Number(idParam);
      this.employeeId.set(id);
      this.charger();
    }
    // Le type se propose tout seul à chaque changement du salaire ; l'utilisateur peut ensuite le modifier.
    effect(() => {
      const salaire = this.form.salaire().value();
      untracked(() => this.proposerLeType(salaire));
    });
  }

  /** Vrai à la création ; en modification, seulement si une des deux dates diffère de la fiche. */
  private datesChangees(naissance: Date, embauche: Date): boolean {
    const avant = this.datesEnregistrees();
    return !this.isEditMode() || (avant !== null
      && (avant.naissance !== toIsoDate(naissance) || avant.embauche !== toIsoDate(embauche)));
  }

  private proposerLeType(salaire: number | null): void {
    if (salaire === this.salaireSuivi) {
      return;
    }
    this.salaireSuivi = salaire;
    this.form.typeSalaire().value.set(salaire === null ? null : salaire <= SEUIL_JOURNALIER ? 'JOURNALIER' : 'MENSUEL');
  }

  protected charger(): void {
    const id = this.employeeId();
    if (id === null) {
      return;
    }
    this.loading.set(true);
    this.erreurChargement.set(false);
    this.employeeService.getById(id).pipe(takeUntilDestroyed(this.destroyRef), finalize(() => this.loading.set(false))).subscribe({
      next: (employee) => {
        this.version.set(employee.version);
        this.salaireSuivi = employee.salaire; // le type enregistré (éventuellement choisi à la main) est conservé
        this.salaireEnregistre.set(employee.salaire);
        this.cinEnregistre.set(employee.cin);
        this.declarationInitiale.set(employee.dateDeclarationCnss ?? null);
        this.matriculeEnregistre.set(employee.matriculeCnss ?? '');
        this.chantierEnregistre.set(employee.chantier?.id ?? null);
        this.datesEnregistrees.set({ naissance: employee.dateNaissance ?? null, embauche: employee.dateEmbauche });
        this.modele.set({
          nomPrenom: employee.nomPrenom,
          cin: employee.cin,
          dateNaissance: employee.dateNaissance ? fromIsoDate(employee.dateNaissance) : null,
          dateEmbauche: fromIsoDate(employee.dateEmbauche),
          fonctionId: employee.fonction.id,
          chantierId: employee.chantier?.id ?? null,
          equipeId: employee.equipe?.id ?? null,
          salaire: employee.salaire,
          typeSalaire: employee.typeSalaire,
          statut: employee.statut,
          matriculeCnss: employee.matriculeCnss ?? '',
          dateDeclarationCnss: employee.dateDeclarationCnss ? fromIsoDate(employee.dateDeclarationCnss) : null,
          civilite: employee.civilite,
          banqueId: employee.banque?.id ?? null,
          rib: employee.rib ?? ''
        });
        this.chargee.set(true);
      },
      error: () => this.erreurChargement.set(true)
    });
  }

  protected apresReembauche(employe: Employee): void {
    this.form().reset();
    this.router.navigate(['/employees', employe.id]);
  }

  private async enregistrer(): Promise<void> {
    if (this.loading() || this.erreurChargement() || this.creationInterdite()) {
      return;
    }
    if (this.salaireEffacementInterdit()) {
      return;
    }
    const saisie = this.modele();
    const id = this.employeeId();
    const confirmations = id === null ? await this.confirmerEmbauche(saisie) : await this.confirmerModification(saisie);
    if (!confirmations) {
      return;
    }

    const envoyer = (doublon: { confirmerDoublon?: boolean }): Observable<Employee> =>
      id !== null
        ? this.employeeService.update(id, { ...this.modification(saisie), ...confirmations, ...doublon })
        : this.employeeService.create({ ...this.creation(saisie), ...confirmations, ...doublon });
    const employee = await attendreEnregistrement(
      envoyer({}).pipe(catchError((erreur: ErreurDoublon) => from(this.confirmerDoublon(erreur)).pipe(
        switchMap((accepte) => (accepte ? envoyer({ confirmerDoublon: true }) : EMPTY))
      )))
    );
    if (!employee) {
      return;
    }
    this.messageService.add({
      severity: 'success',
      summary: id !== null ? 'Employé modifié' : 'Employé créé',
      life: 4000
    });
    this.form().reset();
    this.router.navigate(['/employees', employee.id]);
  }

  /** HTTP 428 : le CIN est à un caractère près d'un CIN connu. On montre la fiche et on demande si ce sont deux personnes. */
  private async confirmerDoublon(erreur: ErreurDoublon): Promise<boolean> {
    const proches = erreur.status === 428 ? erreur.error?.details?.fichesProches : undefined;
    if (!proches?.length) {
      return false; // toute autre erreur est déjà annoncée par l'intercepteur
    }
    const connus = proches.map((f) => `${f.nomPrenom ?? 'Sans nom'} (CIN ${f.cin})`).join(', ');
    return this.demander(
      'Doublon probable',
      `Le CIN saisi est à un caractère près de celui de ${connus}. Si c’est la même personne, annulez et corrigez le CIN. Sinon, confirmez que ce sont deux personnes différentes.`,
      'Deux personnes différentes'
    );
  }

  private salaire(saisie: EmployeeSaisie): Pick<EmployeeUpdateRequest, 'salaire' | 'typeSalaire'> {
    return { salaire: saisie.salaire, typeSalaire: saisie.typeSalaire };
  }

  private cnss(saisie: EmployeeSaisie): Pick<EmployeeUpdateRequest, 'matriculeCnss' | 'dateDeclarationCnss'> {
    return {
      matriculeCnss: saisie.matriculeCnss.replace(/\s/g, '') || null,
      dateDeclarationCnss: saisie.dateDeclarationCnss ? toIsoDate(saisie.dateDeclarationCnss) : null
    };
  }

  private banque(saisie: EmployeeSaisie): Pick<EmployeeUpdateRequest, 'banqueId' | 'rib'> {
    const rib = ribCanonique(saisie.rib);
    return { banqueId: rib ? saisie.banqueId : null, rib: rib || null };
  }

  private creation(saisie: EmployeeSaisie): EmployeeCreateRequest {
    return {
      nomPrenom: saisie.nomPrenom,
      cin: saisie.cin,
      civilite: saisie.civilite,
      dateNaissance: toIsoDate(saisie.dateNaissance!),
      dateEmbauche: toIsoDate(saisie.dateEmbauche!),
      fonctionId: saisie.fonctionId!,
      chantierId: saisie.chantierId!,
      equipeId: saisie.equipeId === 0 ? null : saisie.equipeId,
      ...(this.ecritRemuneration() ? this.salaire(saisie) : {}),
      ...(this.ecritCnss() ? this.cnss(saisie) : {}),
      ...(this.ecritBanque() ? this.banque(saisie) : {})
    };
  }

  /** Seuls les groupes modifiables partent : un champ absent reste inchangé côté serveur. */
  private modification(saisie: EmployeeSaisie): EmployeeUpdateRequest {
    const sorti = saisie.statut === 'INACTIF';
    return {
      version: this.version()!,
      ...(this.ecritIdentite() ? { nomPrenom: saisie.nomPrenom, cin: saisie.cin, civilite: saisie.civilite } : {}),
      ...(this.ecritEmploi()
        ? {
            dateEmbauche: toIsoDate(saisie.dateEmbauche!),
            fonctionId: saisie.fonctionId!,
            chantierId: sorti ? null : saisie.chantierId!,
            equipeId: sorti || saisie.equipeId === 0 ? null : saisie.equipeId
          }
        : {}),
      ...(this.ecritPersonnel() ? { dateNaissance: toIsoDate(saisie.dateNaissance!) } : {}),
      ...(this.ecritRemuneration() ? this.salaire(saisie) : {}),
      ...(this.ecritCnss() ? this.cnss(saisie) : {}),
      ...(this.ecritBanque() ? this.banque(saisie) : {})
    };
  }

  /** Les confirmations que l'embauche demande ; `null` si l'utilisateur renonce. */
  private async confirmerEmbauche(
    saisie: EmployeeSaisie
  ): Promise<{ confirmerMineur?: boolean; reactiverChantier?: boolean } | null> {
    if (await this.signalerDoublons(saisie)) {
      return null;
    }
    const confirmations: { confirmerMineur?: boolean; reactiverChantier?: boolean } | null = await this.confirmerAge(saisie);
    if (!confirmations) {
      return null;
    }
    const chantier = await this.confirmerChantier(saisie.chantierId!, 'y embaucher');
    return chantier && { ...confirmations, ...chantier };
  }

  /** En modification : CIN ou matricule CNSS changé, âge si une date change, réactivation si le chantier change. */
  private async confirmerModification(
    saisie: EmployeeSaisie
  ): Promise<Pick<EmployeeUpdateRequest, 'confirmerCin' | 'confirmerMatriculeCnss' | 'confirmerMineur' | 'reactiverChantier'> | null> {
    if (await this.signalerDoublons(saisie)) {
      return null;
    }
    const remplacement = await this.confirmerCin(saisie.cin);
    if (!remplacement) {
      return null;
    }
    const matricule = await this.confirmerMatricule(saisie.matriculeCnss);
    if (!matricule) {
      return null;
    }
    const cin = { ...remplacement, ...matricule };
    const mineur = await this.confirmerAge(saisie);
    const age = mineur && { ...cin, ...mineur };
    const nouveau = saisie.statut !== 'INACTIF' && saisie.chantierId !== this.chantierEnregistre() ? saisie.chantierId : null;
    if (!age || !this.ecritEmploi() || nouveau === null) {
      return age;
    }
    const chantier = await this.confirmerChantier(nouveau, 'y affecter l’employé');
    return chantier && { ...age, ...chantier };
  }

  private async confirmerCin(saisi: string): Promise<{ confirmerCin?: boolean } | null> {
    const ancien = cinCanonique(this.cinEnregistre());
    const nouveau = cinCanonique(saisi);
    if (!this.ecritIdentite() || nouveau === ancien) {
      return {};
    }
    const accepte = await this.demander(
      'Changement de CIN',
      `Remplacer le CIN « ${ancien} » par « ${nouveau} » ? Les imports reconnaissent l’employé par son CIN.`,
      'Remplacer'
    );
    return accepte ? { confirmerCin: true } : null;
  }

  private async confirmerMatricule(saisi: string): Promise<{ confirmerMatriculeCnss?: boolean } | null> {
    const ancien = this.matriculeEnregistre();
    const nouveau = saisi.replace(/\s/g, '');
    if (!this.ecritCnss() || !ancien || nouveau === ancien) {
      return {};
    }
    const question = nouveau ? `Remplacer le matricule CNSS « ${ancien} » par « ${nouveau} » ?` : `Effacer le matricule CNSS « ${ancien} » ?`;
    const accepte = await this.demander(
      'Matricule CNSS',
      `${question} L’attestation de travail en dépend.`,
      nouveau ? 'Remplacer' : 'Effacer'
    );
    return accepte ? { confirmerMatriculeCnss: true } : null;
  }

  /** Un CIN ou un matricule déjà pris ne se confirme pas : on montre le titulaire. */
  private async signalerDoublons(saisie: EmployeeSaisie): Promise<boolean> {
    const cin = cinCanonique(saisie.cin);
    const matricule = saisie.matriculeCnss.replace(/\s/g, '');
    const [parCin, parMatricule] = await Promise.all([
      this.ecritIdentite() && cin !== cinCanonique(this.cinEnregistre())
        ? this.chercherTitulaire({ cin }, (e) => cinCanonique(e.cin) === cin)
        : null,
      this.ecritCnss() && matricule && matricule !== this.matriculeEnregistre()
        ? this.chercherTitulaire({ matriculeCnss: matricule }, (e) => e.matriculeCnss === matricule)
        : null
    ]);
    this.cinPris.set(parCin);
    this.matriculePris.set(parMatricule);
    return parCin !== null || parMatricule !== null;
  }

  /** Si la recherche échoue, le serveur reste le garde-fou : il refuse tout doublon. */
  private async chercherTitulaire(criteres: EmployeeSearchCriteria, porte: (e: Employee) => boolean): Promise<Employee | null> {
    try {
      const page = await firstValueFrom(this.employeeService.search(criteres, { page: 0, size: 50 }));
      return page.content.find((e) => e.id !== this.employeeId() && porte(e)) ?? null;
    } catch {
      return null;
    }
  }

  private async confirmerChantier(id: number, suite: string): Promise<{ reactiverChantier?: boolean } | null> {
    const chantier = await firstValueFrom(this.chantierReferenceService.fetchById(id));
    if (chantier.actif !== false) {
      return {};
    }
    const accepte = await this.demander('Chantier clôturé', `Le chantier ${chantier.code} est clôturé. Le réactiver et ${suite} ?`, 'Réactiver');
    return accepte ? { reactiverChantier: true } : null;
  }

  /** Moins de 18 ans à l'embauche, dates saisies ou changées : confirmation ; `null` si l'utilisateur renonce. */
  private async confirmerAge(saisie: EmployeeSaisie): Promise<{ confirmerMineur?: boolean } | null> {
    const { dateNaissance, dateEmbauche } = saisie;
    if (!dateNaissance || !dateEmbauche || !this.datesChangees(dateNaissance, dateEmbauche)) {
      return {};
    }
    const age = ageALEmbauche(dateNaissance, dateEmbauche);
    if (age >= AGE_MAJORITE) {
      return {};
    }
    const accepte = await this.demander('Embauche d’un mineur', `L’employé a ${age} ans à la date d’embauche. Confirmez-vous ?`, 'Confirmer');
    return accepte ? { confirmerMineur: true } : null;
  }

  private demander(header: string, message: string, acceptLabel: string): Promise<boolean> {
    return new Promise((resoudre) =>
      this.confirmation.confirm({
        header,
        message,
        acceptLabel,
        rejectLabel: 'Annuler',
        accept: () => resoudre(true),
        reject: () => resoudre(false)
      })
    );
  }
}
