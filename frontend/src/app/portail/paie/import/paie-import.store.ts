import { HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, finalize, switchMap } from 'rxjs';

import { AuthService } from '../../../core/auth/services/auth.service';
import { ChantierService } from '../../chantier/services/chantier.service';
import { PaieImportAnalyse, PaieImportCorrections, PaieImportEcart, PaieImportResult } from '../models/paie.model';
import { libellePeriode, moisCivilPrecedent } from '../paie-format';
import { SousCategorie, sousCategoriesEcarts } from './paie-import-categories';
import { PaieService } from '../services/paie.service';
import { AGE_MAJORITE, ageALEmbauche, refusEmbauche } from '../../employee/models/age-embauche';

export type EtapeImport = 'fichier' | 'controle' | 'departs' | 'retours' | 'recap';
export type EtatImport = 'saisie' | 'import' | 'termine';

/** Catégories de problèmes du contrôle, dans l'ordre où elles se règlent : chacune suppose les précédentes réglées. */
export type CategorieControle = 'info' | 'blocages' | 'periode' | 'erreurs' | 'chantiers' | 'cin' | 'ecarts' | 'avertissements';

const CATEGORIES: CategorieControle[] = ['info', 'blocages', 'periode', 'erreurs', 'chantiers', 'cin', 'ecarts', 'avertissements'];
/** Catégories qui se règlent par une confirmation (et un bouton « Continuer »), non par une correction. */
const CATEGORIES_CONFIRMEES: CategorieControle[] = ['info', 'periode', 'avertissements'];
export const LIBELLES_CATEGORIES: Record<CategorieControle, string> = {
  info: 'À savoir',
  blocages: 'Mois impossible',
  periode: 'Mois à confirmer',
  erreurs: 'Erreurs du fichier',
  chantiers: 'Chantiers clôturés',
  cin: 'Nouvelles embauches',
  ecarts: 'Mises à jour de fiches',
  avertissements: 'Points à confirmer'
};

export interface EtatCategorie {
  cle: CategorieControle;
  libelle: string;
  /** Éléments restant à régler dans la catégorie. */
  nombre: number;
  resolue: boolean;
}

const ETAPES: EtapeImport[] = ['fichier', 'controle', 'departs', 'retours', 'recap'];
const LIBELLES_ETAPES: Record<EtapeImport, string> = {
  fichier: 'Fichier',
  controle: 'Contrôle',
  departs: 'Départs',
  retours: 'Retours',
  recap: 'Import'
};

/** Un retour proposé (employé sorti présent dans le fichier) : le confirmer (coché) et sa nouvelle date d'embauche. Décoché, la
 * ligne est refusée : l'import attend qu'elle soit retirée du fichier (KAN-329). */
export interface RetourSaisi {
  coche: boolean;
  date: Date | null;
}

function isoJour(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

function depuisIso(iso: string): Date {
  const [annee, mois, jour] = iso.split('-').map(Number);
  return new Date(annee, mois - 1, jour);
}

/** Saisie d'un employé à créer depuis l'assistant : ce que le fichier de paie n'a pas. */
export interface CreationSaisie {
  dateNaissance: Date | null;
  dateEmbauche: Date | null;
  /** Confirmation explicite d'un mineur de 15 à 17 ans, exigée aussi par le serveur. */
  confirmerMineur?: boolean;
  /** Le CIN ressemble à un CIN connu : confirmation que ce sont deux personnes, exigée aussi par le serveur. */
  confirmerDoublon?: boolean;
}

/** Choix de l'utilisateur pour un départ proposé : le confirmer (coché) et son motif (STC ou Abandon, déjà proposé). */
export interface DepartSaisi {
  coche: boolean;
  motif: string;
}

/** Le fichier choisi dans un champ `<input type="file">`, qu'on vide pour pouvoir rechoisir le même fichier corrigé. */
export function fichierChoisi(evenement: Event): File | null {
  const champ = evenement.target as HTMLInputElement;
  const fichier = champ.files?.[0] ?? null;
  champ.value = '';
  return fichier;
}

function dateIso(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

/**
 * État et logique de l'assistant d'import de la paie (voir `PaieImportWizardComponent` et
 * site/docs/decisions/0010-employe-etat-du-dernier-mois-de-paie.md). Le fichier est analysé sans rien enregistrer ; les écarts avec les
 * fiches se corrigent ici (mettre à jour la fiche, créer un CIN inconnu, rouvrir un chantier clôturé) ou dans le fichier,
 * qu'on réimporte — autant de fois qu'il faut. L'import n'est possible qu'une fois l'analyse prête ; les départs proposés sont cochés d'office.
 */
@Injectable()
export class PaieImportStore {
  private readonly paieService = inject(PaieService);
  private readonly authService = inject(AuthService);
  private readonly chantierService = inject(ChantierService);

  readonly etapes = ETAPES;
  readonly libelleEtapes = LIBELLES_ETAPES;
  readonly libellePeriode = libellePeriode;

  /** Corriger les fiches depuis l'assistant demande en plus le droit d'écrire les employés. */
  readonly peutCorriger = computed(() => this.authService.hasPermission('EMPLOYEE_UPDATE'));
  /** Créer la fiche d'un CIN inconnu demande le droit de créer un employé, avec les règles d'embauche. */
  readonly peutCreer = computed(() => this.authService.hasPermission('EMPLOYEE_CREATE'));
  /** Confirmer un départ ou un retour demande les mêmes droits que sur la fiche employé. */
  readonly peutSortir = computed(() => this.authService.hasPermission('EMPLOYEE_SORTIE'));
  readonly peutReembaucher = computed(
    () => this.authService.hasPermission('EMPLOYEE_REEMBAUCHE') && this.authService.hasPermission('EMPLOYEE_EMPLOI_WRITE')
  );
  /** Rouvrir un chantier clôturé demande le droit de lire et d'écrire les chantiers (domaine Chantier). */
  readonly peutRouvrir = computed(() => this.authService.hasPermission('CHANTIER_READ') && this.authService.hasPermission('CHANTIER_WRITE'));

  readonly etape = signal<EtapeImport>('fichier');
  readonly etat = signal<EtatImport>('saisie');
  readonly occupe = signal(false);
  readonly erreur = signal<string | null>(null);

  /** Mois à importer, au choix de l'utilisateur ; proposé par défaut : le mois civil précédent. */
  readonly mois = signal<string | null>(null);
  readonly moisDate = computed(() => {
    const mois = this.mois();
    if (!mois) return null;
    const [annee, numero] = mois.split('-').map(Number);
    return new Date(annee, numero - 1, 1);
  });
  /** L'utilisateur a confirmé la période signalée (mois en cours ou à venir, fichier déjà importé sous un autre mois). */
  readonly periodeConfirmee = signal(false);
  readonly fichier = signal<File | null>(null);
  readonly analyse = signal<PaieImportAnalyse | null>(null);
  /** Catégories rencontrées dans le contrôle en cours : une catégorie réglée reste dans le fil, cochée. */
  readonly categoriesVues = signal<CategorieControle[]>([]);
  /** Catégories de confirmation que l'utilisateur a validées par « Continuer ». */
  readonly categoriesValidees = signal<CategorieControle[]>([]);
  readonly bilan = signal<PaieImportResult | null>(null);
  readonly confirmerSalaireZero = signal(false);
  /** Nombre de cas qu'avait chaque sous-étape à son plus haut, pour dire « cas 12 sur 140 » quand les cas réglés disparaissent. */
  readonly totauxCas = signal<Record<string, number>>({});
  /** Sous-étape choisie des mises à jour de fiches ; par défaut, la première qui a encore des cas. */
  readonly sousEcartChoisie = signal<string | null>(null);
  /** Décalage du cas affiché dans la sous-étape : « Passer » avance, « Précédent » recule. */
  readonly decalage = signal(0);

  /** Saisies des employés à créer, par numéro de ligne du fichier. */
  readonly creations = signal<Record<number, CreationSaisie>>({});
  /** Choix de l'utilisateur quand le fichier laisse vide l'équipe d'un employé qui en a une (par employé). */
  readonly decisionsEquipe = signal<Record<number, 'CONSERVER' | 'VIDER'>>({});
  /** Départs proposés, par identifiant d'employé. */
  readonly departs = signal<Record<number, DepartSaisi>>({});
  /** Retours proposés, par identifiant d'employé. */
  readonly retours = signal<Record<number, RetourSaisi>>({});

  readonly indexEtape = computed(() => ETAPES.indexOf(this.etape()));
  readonly pret = computed(() => {
    const analyse = this.analyse();
    if (!analyse) return false;
    const avertissementsNonConfirmes = analyse.avertissements.filter((a) =>
      !((a.codeAvertissement === 'SALAIRE_ZERO' && this.confirmerSalaireZero()) ||
        (a.codeAvertissement === 'EQUIPE_VIDE' && a.employeId != null && this.decisionsEquipe()[a.employeId] !== undefined))
    );
    // Le serveur déclare `pret` sans contrôle de période non confirmé : on le retrouve en ne comptant pas ce contrôle.
    const sansControle = analyse.pret || (analyse.controlesPeriode.length > 0 && analyse.erreurs.length === 0 && analyse.avertissements.length === 0 && analyse.ecarts.length === 0);
    const periodeAcceptee = analyse.controlesPeriode.length === 0 || this.periodeConfirmee();
    return analyse.blocagesPeriode.length === 0 && analyse.erreurs.length === 0 && avertissementsNonConfirmes.length === 0 && periodeAcceptee &&
      (sansControle || (analyse.avertissements.length > 0 && avertissementsNonConfirmes.length === 0));
  });
  /** Ce qui se lit sans rien régler : fonctions à créer, chantiers à rouvrir, reprises après une absence. */
  readonly nombreInfos = computed(() => {
    const a = this.analyse();
    return (a?.fonctionsACreer?.length ?? 0) + (a?.chantiersARouvrir?.length ?? 0) + (a?.reprises?.length ?? 0);
  });
  /** Les mises à jour de fiches rangées par nature (mutations, équipes, fonctions, salaires, noms). */
  readonly sousEcarts = computed<SousCategorie<PaieImportEcart>[]>(() => sousCategoriesEcarts(this.analyse()?.ecarts ?? []));
  readonly sousEcartActive = computed(() => {
    const sous = this.sousEcarts();
    return sous.find((s) => s.cle === this.sousEcartChoisie()) ?? sous[0] ?? null;
  });
  /** Le cas affiché des mises à jour de fiches. */
  readonly ecartCourant = computed(() => {
    const elements = this.sousEcartActive()?.elements ?? [];
    return elements.length === 0 ? null : elements[((this.decalage() % elements.length) + elements.length) % elements.length];
  });
  /** Les nouvelles embauches : le cas affiché suit le même décalage. */
  readonly embaucheCourante = computed(() => {
    const elements = this.analyse()?.cinInconnus ?? [];
    return elements.length === 0 ? null : elements[((this.decalage() % elements.length) + elements.length) % elements.length];
  });
  private readonly avertissementsNonConfirmes = computed(() =>
    (this.analyse()?.avertissements ?? []).filter(
      (a) =>
        !(
          (a.codeAvertissement === 'SALAIRE_ZERO' && this.confirmerSalaireZero()) ||
          (a.codeAvertissement === 'EQUIPE_VIDE' && a.employeId != null && this.decisionsEquipe()[a.employeId] !== undefined)
        )
    )
  );
  /** État de chaque catégorie présente dans le contrôle, dans l'ordre de résolution. */
  readonly categories = computed<EtatCategorie[]>(() => {
    const analyse = this.analyse();
    if (!analyse) return [];
    const nombres: Record<CategorieControle, number> = {
      info: this.categoriesValidees().includes('info') ? 0 : this.nombreInfos(),
      blocages: analyse.blocagesPeriode.length,
      periode: this.periodeConfirmee() ? 0 : analyse.controlesPeriode.length,
      erreurs: analyse.erreurs.length,
      chantiers: analyse.chantiersClotures.length,
      cin: analyse.cinInconnus.length,
      ecarts: analyse.ecarts.length,
      avertissements: this.avertissementsNonConfirmes().length
    };
    const vues = this.categoriesVues();
    const validees = this.categoriesValidees();
    const totaux: Partial<Record<CategorieControle, number>> = {
      info: this.nombreInfos(),
      periode: analyse.controlesPeriode.length,
      avertissements: analyse.avertissements.length
    };
    return CATEGORIES.filter((cle) => vues.includes(cle) || nombres[cle] > 0).map((cle) => {
      const total = totaux[cle] ?? 0;
      // Une catégorie de confirmation n'est réglée qu'une fois validée par « Continuer » ; un mois bloqué ne se règle jamais ici.
      const resolue = CATEGORIES_CONFIRMEES.includes(cle)
        ? total === 0 || (nombres[cle] === 0 && validees.includes(cle))
        : nombres[cle] === 0;
      return { cle, libelle: LIBELLES_CATEGORIES[cle], nombre: nombres[cle], resolue };
    });
  });
  /** La catégorie à traiter : la première non réglée ; `null` quand le contrôle est terminé. */
  readonly categorieActive = computed<CategorieControle | null>(() => this.categories().find((c) => !c.resolue)?.cle ?? null);
  /** Position de la catégorie active parmi celles du contrôle (« 2 sur 4 »). */
  readonly positionCategorie = computed(() => {
    const categories = this.categories();
    const index = categories.findIndex((c) => !c.resolue);
    return { courante: index < 0 ? categories.length : index + 1, total: categories.length };
  });
  readonly controleTermine = computed(() => this.pret() && this.categorieActive() === null);
  readonly avertissementSalaireZero = computed(() => {
    const avertissements = this.analyse()?.avertissements ?? [];
    return avertissements.some((a) => a.codeAvertissement === 'SALAIRE_ZERO');
  });
  readonly nombreProblemes = computed(() => {
    const a = this.analyse();
    return a ? a.blocagesPeriode.length + a.erreurs.length + a.avertissements.length + a.chantiersClotures.length + a.cinInconnus.length + a.ecarts.length : 0;
  });
  readonly decisionsEquipeEnvoyees = computed(() =>
    Object.entries(this.decisionsEquipe()).map(([id, action]) => ({ employeId: Number(id), action }))
  );
  /** Les départs d'un motif (« STC » ou « Abandon »), à confirmer un par un ou en lot. */
  readonly departsStc = computed(() => (this.analyse()?.departs ?? []).filter((d) => d.motif === 'STC'));
  readonly abandons = computed(() => (this.analyse()?.departs ?? []).filter((d) => d.motif === 'Abandon'));
  readonly departsConfirmes = computed(() =>
    (this.analyse()?.departs ?? [])
      .filter((d) => this.departs()[d.employeId]?.coche)
      .map((d) => ({ employeId: d.employeId, motif: d.motif }))
  );
  /** Rien à saisir : le motif vient du fichier, le responsable paie confirme seulement. */
  readonly departsValides = computed(() => true);

  readonly retoursConfirmes = computed(() =>
    (this.analyse()?.retours ?? [])
      .filter((r) => this.retours()[r.employeId]?.coche && this.retours()[r.employeId]?.date)
      .map((r) => ({ employeId: r.employeId, dateEmbauche: isoJour(this.retours()[r.employeId].date!) }))
  );
  /** Ce qui empêche un retour : décoché (ligne à retirer du fichier), sans date, ou date hors de ses bornes. */
  erreurRetour(employeId: number): string | null {
    const retour = this.analyse()?.retours.find((r) => r.employeId === employeId);
    const saisi = this.retours()[employeId];
    const mois = this.mois();
    if (!retour || !saisi) {
      return null;
    }
    if (!saisi.coche) {
      return 'Ligne refusée : retirez-la du fichier puis réimportez-le.';
    }
    if (!saisi.date) {
      return 'Saisissez la nouvelle date d’embauche.';
    }
    const iso = isoJour(saisi.date);
    if (iso > isoJour(new Date())) {
      return 'La date d’embauche ne peut pas être future.';
    }
    if (retour.periodeSortie && iso.slice(0, 7) <= retour.periodeSortie) {
      return `La date doit suivre la sortie de ${libellePeriode(retour.periodeSortie)}.`;
    }
    if (mois && iso.slice(0, 7) > mois) {
      return `La date ne peut pas dépasser ${libellePeriode(mois)}.`;
    }
    return null;
  }
  readonly retoursValides = computed(() => {
    const retours = this.analyse()?.retours ?? [];
    if (retours.length > 0 && !this.peutReembaucher()) return false;
    return retours.every((r) => this.erreurRetour(r.employeId) === null);
  });

  saisirRetour(employeId: number, saisie: Partial<RetourSaisi>): void {
    this.retours.update((retours) => ({ ...retours, [employeId]: { ...retours[employeId], ...saisie } }));
  }

  readonly sousTitre = computed(() => {
    switch (this.etape()) {
      case 'fichier':
        return 'Choisissez le fichier de paie du mois';
      case 'controle':
        return this.pret() ? 'Le fichier concorde avec les fiches des employés' : 'Corrigez les fiches ici, ou le fichier puis réimportez-le';
      case 'departs':
        return 'Confirmez les employés qui quittent Staport';
      case 'retours':
        return 'Confirmez la nouvelle date d’embauche des employés qui reviennent';
      default:
        return 'Dernière vérification';
    }
  });

  /** Ouvre l'assistant sur un état neuf, avec le mois civil précédent proposé : le mois reste au choix de l'utilisateur. */
  ouvrir(): void {
    this.etape.set('fichier');
    this.etat.set('saisie');
    this.occupe.set(false);
    this.erreur.set(null);
    this.mois.set(moisCivilPrecedent(new Date()));
    this.periodeConfirmee.set(false);
    this.fichier.set(null);
    this.analyse.set(null);
    this.categoriesVues.set([]);
    this.categoriesValidees.set([]);
    this.bilan.set(null);
    this.confirmerSalaireZero.set(false);
    this.creations.set({});
    this.departs.set({});
    this.retours.set({});
  }

  choisirMois(date: Date | null): void {
    this.mois.set(date ? `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}` : null);
    this.periodeConfirmee.set(false);
  }

  confirmerPeriode(confirmee: boolean): void {
    this.periodeConfirmee.set(confirmee);
    if (!confirmee) {
      this.categoriesValidees.update((c) => c.filter((x) => x !== 'periode'));
    }
  }

  choisirSousEcart(cle: string): void {
    this.sousEcartChoisie.set(cle);
    this.decalage.set(0);
  }

  passer(): void {
    this.decalage.update((d) => d + 1);
  }

  reculer(): void {
    this.decalage.update((d) => d - 1);
  }

  /** Recopie la date d'embauche d'une embauche saisie sur les autres qui n'en ont pas encore. */
  propagerCreation(numeroLigneSource: number): void {
    const source = this.creations()[numeroLigneSource];
    if (!source) return;
    this.creations.update((creations) => {
      const suite = { ...creations };
      for (const inconnu of this.analyse()?.cinInconnus ?? []) {
        const actuelle = suite[inconnu.numeroLigne] ?? { dateNaissance: null, dateEmbauche: null };
        suite[inconnu.numeroLigne] = {
          ...actuelle,
          dateEmbauche: actuelle.dateEmbauche ?? source.dateEmbauche
        };
      }
      return suite;
    });
  }

  /** Embauches dont les trois valeurs sont saisies (ou proposées) : prêtes à créer d'un seul envoi. */
  readonly embauchesCompletes = computed(() =>
    (this.analyse()?.cinInconnus ?? []).filter((i) => this.creationComplete(i.numeroLigne))
  );

  creerCompletes(): void {
    const creer = this.embauchesCompletes().flatMap((inconnu) => this.creationDe(inconnu.numeroLigne));
    if (creer.length > 0) this.corriger({ aligner: [], creer });
  }

  /** Valide une catégorie de confirmation (période, avertissements) : le contrôle passe à la suivante. */
  validerCategorie(cle: CategorieControle): void {
    this.categoriesValidees.update((c) => (c.includes(cle) ? c : [...c, cle]));
  }

  /** Analyse un fichier (premier choix ou fichier corrigé) : rien n'est enregistré. */
  analyser(fichier: File): void {
    const mois = this.mois();
    if (!mois) {
      this.erreur.set('Choisissez d’abord le mois du fichier.');
      return;
    }
    this.fichier.set(fichier);
    // Une confirmation ne vaut que pour le fichier affiché : la même ligne d'un autre fichier peut être une autre personne.
    this.creations.update((c) => Object.fromEntries(Object.entries(c).map(([ligne, saisie]) => [ligne, { ...saisie, confirmerDoublon: false }])));
    this.envoyer(this.paieService.analyserImport(fichier, mois), (analyse) => {
      this.recevoir(analyse, true);
      this.etape.set('controle');
    });
  }

  /** Met à jour les fiches choisies avec les valeurs de leur ligne ; chacune disparaît alors de la liste des écarts. */
  aligner(employeIds: number[]): void {
    this.corriger({ aligner: employeIds.map((employeId) => ({ employeId })), creer: [] });
  }

  alignerTout(): void {
    this.aligner((this.analyse()?.ecarts ?? []).map((e) => e.employeId));
  }

  saisirCreation(numeroLigne: number, saisie: Partial<CreationSaisie>): void {
    this.creations.update((creations) => ({
      ...creations,
      [numeroLigne]: { ...(creations[numeroLigne] ?? { dateNaissance: null, dateEmbauche: null }), ...saisie }
    }));
  }

  /** Ce qui empêche l'embauche aux dates saisies, ou `null` (aussi tant que les deux dates manquent). */
  refusCreation(numeroLigne: number): string | null {
    const saisie = this.creations()[numeroLigne];
    return saisie?.dateNaissance && saisie.dateEmbauche ? refusEmbauche(saisie.dateNaissance, saisie.dateEmbauche) : null;
  }

  estMineur(numeroLigne: number): boolean {
    const saisie = this.creations()[numeroLigne];
    if (!saisie?.dateNaissance || !saisie.dateEmbauche || this.refusCreation(numeroLigne)) return false;
    return ageALEmbauche(saisie.dateNaissance, saisie.dateEmbauche) < AGE_MAJORITE;
  }

  /** Le CIN de la ligne est à un caractère près d'un CIN connu. */
  estDoublon(numeroLigne: number): boolean {
    return !!this.analyse()?.cinInconnus.find((i) => i.numeroLigne === numeroLigne)?.fichesProches?.length;
  }

  creationComplete(numeroLigne: number): boolean {
    const saisie = this.creations()[numeroLigne];
    if (!saisie?.dateNaissance || !saisie.dateEmbauche || this.refusCreation(numeroLigne)) return false;
    return (!this.estMineur(numeroLigne) || !!saisie.confirmerMineur) && (!this.estDoublon(numeroLigne) || !!saisie.confirmerDoublon);
  }

  creer(numeroLigne: number): void {
    const creer = this.creationDe(numeroLigne);
    if (creer.length > 0) this.corriger({ aligner: [], creer });
  }

  private creationDe(numeroLigne: number): PaieImportCorrections['creer'] {
    const saisie = this.creations()[numeroLigne];
    if (!saisie?.dateNaissance || !saisie.dateEmbauche || !this.creationComplete(numeroLigne)) return [];
    return [{
      numeroLigne,
      dateNaissance: dateIso(saisie.dateNaissance),
      dateEmbauche: dateIso(saisie.dateEmbauche),
      ...(this.estMineur(numeroLigne) ? { confirmerMineur: true } : {}),
      ...(this.estDoublon(numeroLigne) ? { confirmerDoublon: true } : {})
    }];
  }

  /** Rouvre un chantier clôturé que le fichier cite, puis réanalyse le fichier (inchangé). */
  rouvrir(chantierId: number): void {
    const fichier = this.fichier();
    const mois = this.mois();
    if (!fichier || !mois) {
      return;
    }
    this.envoyer(
      this.chantierService.getById(chantierId).pipe(
        switchMap((chantier) => this.chantierService.changerStatut(chantier, true)),
        switchMap(() => this.paieService.analyserImport(fichier, mois))
      ),
      (analyse) => this.recevoir(analyse)
    );
  }

  saisirDepart(employeId: number, saisie: Partial<DepartSaisi>): void {
    this.departs.update((departs) => ({ ...departs, [employeId]: { ...departs[employeId], ...saisie } }));
  }

  /** Confirme ou décoche en lot tous les départs d'un motif. */
  confirmerLot(motif: string, coche: boolean): void {
    if (!this.peutSortir()) {
      return;
    }
    this.departs.update((departs) => {
      const suite = { ...departs };
      for (const d of this.analyse()?.departs ?? []) {
        if (d.motif === motif) {
          suite[d.employeId] = { ...suite[d.employeId], coche };
        }
      }
      return suite;
    });
  }

  suivant(): void {
    const index = this.indexEtape();
    if (this.etape() === 'controle' && !this.pret()) {
      return;
    }
    if (this.etape() === 'departs' && !this.departsValides()) {
      return;
    }
    if (this.etape() === 'retours' && !this.retoursValides()) {
      return;
    }
    if (index < ETAPES.length - 1 && this.analyse()) {
      this.etape.set(ETAPES[index + 1]);
    }
  }

  precedent(): void {
    const index = this.indexEtape();
    if (index > 0) {
      this.etape.set(ETAPES[index - 1]);
    }
  }

  /** On ne revient qu'aux étapes déjà franchies. */
  allerA(etape: EtapeImport): void {
    if (ETAPES.indexOf(etape) < this.indexEtape()) {
      this.etape.set(etape);
    }
  }

  /** Importe le fichier prêt, avec les départs confirmés ; `importe` est rappelé après un import réussi. */
  importer(importe: () => void): void {
    const fichier = this.fichier();
    const mois = this.mois();
    if (!fichier || !mois || !this.pret() || !this.departsValides() || !this.retoursValides()) {
      return;
    }
    this.etat.set('import');
    this.envoyer(
      this.paieService.importer(
        fichier, mois, this.departsConfirmes(), this.confirmerSalaireZero(), this.decisionsEquipeEnvoyees(), this.periodeConfirmee(),
        this.retoursConfirmes()
      ),
      (bilan) => {
        this.bilan.set(bilan);
        this.etat.set('termine');
        importe();
      },
      () => this.etat.set('saisie')
    );
  }

  private corriger(corrections: Parameters<PaieService['corrigerImport']>[2]): void {
    const fichier = this.fichier();
    const mois = this.mois();
    if (!fichier || !mois) {
      return;
    }
    this.envoyer(this.paieService.corrigerImport(fichier, mois, corrections), (analyse) => this.recevoir(analyse));
  }

  decider(employeId: number, action: 'CONSERVER' | 'VIDER'): void {
    this.decisionsEquipe.update((d) => ({ ...d, [employeId]: action }));
  }

  /** Nouvelle analyse : les départs gardent ce que l'utilisateur a déjà saisi, les nouveaux sont cochés d'office. */
  private recevoir(analyse: PaieImportAnalyse, nouveauFichier = false): void {
    this.analyse.set(analyse);
    const presentes: CategorieControle[] = [
      ...((analyse.fonctionsACreer?.length ?? 0) + (analyse.chantiersARouvrir?.length ?? 0) + (analyse.reprises?.length ?? 0) > 0 ? (['info'] as const) : []),
      ...(analyse.blocagesPeriode.length > 0 ? (['blocages'] as const) : []),
      ...(analyse.controlesPeriode.length > 0 ? (['periode'] as const) : []),
      ...(analyse.erreurs.length > 0 ? (['erreurs'] as const) : []),
      ...(analyse.chantiersClotures.length > 0 ? (['chantiers'] as const) : []),
      ...(analyse.cinInconnus.length > 0 ? (['cin'] as const) : []),
      ...(analyse.ecarts.length > 0 ? (['ecarts'] as const) : []),
      ...(analyse.avertissements.length > 0 ? (['avertissements'] as const) : [])
    ];
    const totaux: Record<string, number> = nouveauFichier ? {} : { ...this.totauxCas() };
    const maj = (cle: string, n: number): void => {
      totaux[cle] = Math.max(totaux[cle] ?? 0, n);
    };
    maj('cin', analyse.cinInconnus.length);
    for (const sous of sousCategoriesEcarts(analyse.ecarts)) maj(sous.cle, sous.elements.length);
    this.totauxCas.set(totaux);
    if (nouveauFichier) {
      this.sousEcartChoisie.set(null);
      this.decalage.set(0);
      this.categoriesVues.set(presentes);
      this.categoriesValidees.set([]);
    } else {
      this.categoriesVues.update((vues) => [...new Set([...vues, ...presentes])]);
    }
    if (!analyse.avertissements.some((a) => a.codeAvertissement === 'SALAIRE_ZERO')) {
      this.confirmerSalaireZero.set(false);
    }
    if (analyse.controlesPeriode.length === 0) {
      this.periodeConfirmee.set(false);
    }
    const precedents = this.departs();
    const departs: Record<number, DepartSaisi> = {};
    for (const depart of analyse.departs) {
      departs[depart.employeId] = precedents[depart.employeId] ?? { coche: this.peutSortir(), motif: depart.motif };
    }
    this.departs.set(departs);
    const retoursPrecedents = this.retours();
    const retours: Record<number, RetourSaisi> = {};
    for (const retour of analyse.retours) {
      retours[retour.employeId] = retoursPrecedents[retour.employeId] ?? {
        coche: true,
        date: retour.dateEmbaucheProposee ? depuisIso(retour.dateEmbaucheProposee) : null
      };
    }
    this.retours.set(retours);
  }

  private envoyer<T>(requete: Observable<T>, succes: (valeur: T) => void, echec?: () => void): void {
    this.occupe.set(true);
    this.erreur.set(null);
    requete.pipe(finalize(() => this.occupe.set(false))).subscribe({
      next: succes,
      error: (err: HttpErrorResponse) => {
        this.erreur.set(err.error?.message ?? 'Le serveur n’a pas pu traiter le fichier.');
        echec?.();
      }
    });
  }
}
