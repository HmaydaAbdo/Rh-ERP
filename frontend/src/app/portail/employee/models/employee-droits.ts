import { computed, inject, Injectable } from '@angular/core';

import { AuthService } from '../../../core/auth/services/auth.service';

/**
 * Droits du domaine Employés : une permission par action, une lecture et une écriture par groupe de champs (KAN-338).
 * Reprend la déclaration unique du serveur (`api/.../employee/droits.py`) : le serveur décide (champs vidés, écritures
 * refusées), l'écran masque ou grise ce que l'utilisateur ne peut ni voir ni changer.
 */
export type GroupeEmploye = 'IDENTITE' | 'EMPLOI' | 'PERSONNEL' | 'REMUNERATION' | 'CNSS' | 'BANQUE' | 'SORTIE';

export const GROUPES_EMPLOYE: Record<GroupeEmploye, { lecture: string; ecriture: string }> = {
  IDENTITE: { lecture: 'EMPLOYEE_READ', ecriture: 'EMPLOYEE_IDENTITE_WRITE' },
  EMPLOI: { lecture: 'EMPLOYEE_READ', ecriture: 'EMPLOYEE_EMPLOI_WRITE' },
  PERSONNEL: { lecture: 'EMPLOYEE_PERSONNEL_READ', ecriture: 'EMPLOYEE_PERSONNEL_WRITE' },
  REMUNERATION: { lecture: 'EMPLOYEE_REMUNERATION_READ', ecriture: 'EMPLOYEE_REMUNERATION_WRITE' },
  CNSS: { lecture: 'EMPLOYEE_CNSS_READ', ecriture: 'EMPLOYEE_CNSS_WRITE' },
  BANQUE: { lecture: 'EMPLOYEE_BANQUE_READ', ecriture: 'EMPLOYEE_BANQUE_WRITE' },
  SORTIE: { lecture: 'EMPLOYEE_SORTIE_READ', ecriture: 'EMPLOYEE_SORTIE' }
};

export const ACTIONS_EMPLOYE = {
  consulter: 'EMPLOYEE_READ',
  creer: 'EMPLOYEE_CREATE',
  modifier: 'EMPLOYEE_UPDATE',
  sortir: 'EMPLOYEE_SORTIE',
  reembaucher: 'EMPLOYEE_REEMBAUCHE',
  supprimer: 'EMPLOYEE_DELETE',
  importer: 'EMPLOYEE_IMPORT',
  importerCnss: 'EMPLOYEE_CNSS_IMPORT',
  importerBanque: 'EMPLOYEE_BANQUE_IMPORT',
  exporter: 'EMPLOYEE_EXPORT',
  delivrerDocumentsTravail: 'DOCUMENT_TRAVAIL_EDITER'
} as const;

@Injectable({ providedIn: 'root' })
export class EmployeeDroits {
  private readonly auth = inject(AuthService);

  /** Lire un groupe demande « Consulter » et sa lecture. */
  lit(groupe: GroupeEmploye): boolean {
    return this.auth.hasPermission(ACTIONS_EMPLOYE.consulter) && this.auth.hasPermission(GROUPES_EMPLOYE[groupe].lecture);
  }

  /** Écrire un groupe demande de pouvoir le lire. */
  ecrit(groupe: GroupeEmploye): boolean {
    return this.lit(groupe) && this.auth.hasPermission(GROUPES_EMPLOYE[groupe].ecriture);
  }

  peut(action: keyof typeof ACTIONS_EMPLOYE): boolean {
    return this.auth.hasPermission(ACTIONS_EMPLOYE[action]);
  }

  /** Créer ou importer des fiches : Identité, Emploi et Données personnelles modifiables (la Rémunération est facultative). */
  readonly embauche = computed(() => this.ecrit('IDENTITE') && this.ecrit('EMPLOI') && this.ecrit('PERSONNEL'));
  readonly peutCreer = computed(() => this.peut('creer') && this.embauche());
  readonly peutModifier = computed(() => this.peut('modifier'));
  /** Enregistrer une sortie, ou l'annuler. */
  readonly peutSortir = computed(() => this.peut('sortir'));
  /** Réembaucher : l'action et l'écriture de l'Emploi (date d'embauche, affectation). */
  readonly peutReembaucher = computed(() => this.peut('reembaucher') && this.ecrit('EMPLOI'));
  /** Réactiver un compte de connexion à la réembauche : le droit de l'écran Comptes. */
  readonly gereComptes = computed(() => this.auth.hasPermission('USER_MANAGE'));
  readonly peutImporter = computed(() => this.peut('importer') && this.embauche());
  readonly peutImporterCnss = computed(() => this.peut('importerCnss') && this.ecrit('CNSS'));
  readonly peutImporterBanque = computed(() => this.peut('importerBanque') && this.ecrit('BANQUE'));
  readonly voitBanque = computed(() => this.lit('BANQUE'));
  readonly voitRemuneration = computed(() => this.lit('REMUNERATION'));
  readonly voitCnss = computed(() => this.lit('CNSS'));
  readonly voitPersonnel = computed(() => this.lit('PERSONNEL'));
  /** Mois et motif de sortie, dans les trois vues, la fiche et l'export (KAN-368). */
  readonly voitSortie = computed(() => this.lit('SORTIE'));
  /** Attestation et certificat de travail : leur propre droit, sans la lecture de la CNSS dans le reste de l'application. */
  readonly delivreDocumentsTravail = computed(() => this.peut('delivrerDocumentsTravail'));
}
