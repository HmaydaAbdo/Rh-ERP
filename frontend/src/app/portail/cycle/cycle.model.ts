import { ParamMap, Params } from '@angular/router';

import { EmployeeFiltres, lireFiltres, versCriteres, versParametres } from '../employee/filtres/employee-filtres';
import { Employee, EmployeeSearchCriteria } from '../employee/models/employee.model';

/** Une période d'emploi, calculée par le serveur (`/employees/{id}/periodes`). Date vide : à vérifier sur la fiche. */
export interface PeriodeEmploi {
  numero: number;
  dateEmbauche: string | null;
  sortie: string | null;
  motif: string | null;
  enCours: boolean;
  dureeMois: number | null;
  chantier: string | null;
  /** Déclaration CNSS de la période ; vide : à déclarer, ou non lisible sans le droit de la CNSS. */
  dateDeclarationCnss?: string | null;
  /** Fin de cette déclaration, pour une période terminée (KAN-366). */
  dateFinDeclarationCnss?: string | null;
}

/** Ce que l'attestation ou le certificat de travail imprime, pour qui a le droit de les délivrer (KAN-368). */
export interface DossierTravail {
  employe: Employee;
  periodes: PeriodeEmploi[];
}

/** Une ligne de l'écran Cycles d'emploi : la période et son employé. */
export interface CycleEmploi extends PeriodeEmploi {
  employeId: number;
  nomPrenom: string;
  cin: string;
  nombrePeriodes: number;
  chantierId: number | null;
  equipeId: number | null;
  equipe: string | null;
  fonctionId: number | null;
  fonction: string | null;
}

export type SituationPeriode = 'EN_COURS' | 'TERMINEE' | 'A_VERIFIER';

export const SITUATIONS: Record<SituationPeriode, { libelle: string; severite: 'success' | 'neutral' | 'warning' }> = {
  EN_COURS: { libelle: 'En cours', severite: 'success' },
  TERMINEE: { libelle: 'Terminée', severite: 'neutral' },
  A_VERIFIER: { libelle: 'À vérifier', severite: 'warning' }
};

/** La même règle que le filtre du serveur (`cycles.situation`), pour la pastille de chaque ligne. */
export function situationDe(periode: PeriodeEmploi): SituationPeriode {
  if (periode.dateEmbauche === null || (!periode.enCours && periode.sortie === null)) {
    return 'A_VERIFIER';
  }
  return periode.enCours ? 'EN_COURS' : 'TERMINEE';
}

/** Les filtres de l'écran, dans l'URL et partagés par les trois vues : ceux des employés (sans statut), la situation et les réembauchés. */
export interface CycleFiltres {
  employes: EmployeeFiltres;
  reembauches: boolean;
  situation: SituationPeriode | null;
  /** Périodes terminées sans début ou sans fin de déclaration CNSS (réservé à qui voit la CNSS). */
  datesCnssACompleter: boolean;
}

/** Le corps envoyé à l'API, pour la liste comme pour l'export. */
export type CycleRequete = EmployeeSearchCriteria & { reembauches?: boolean; situation?: SituationPeriode; datesCnssACompleter?: boolean };

export function lireFiltresCycle(parametres: ParamMap): CycleFiltres {
  const situation = parametres.get('situation');
  return {
    employes: { ...lireFiltres(parametres), statut: null, salaireACompleter: false },
    reembauches: parametres.get('reembauches') === 'true',
    situation: situation !== null && situation in SITUATIONS ? (situation as SituationPeriode) : null,
    datesCnssACompleter: parametres.get('datesCnss') === 'true'
  };
}

/** Les filtres sous forme de paramètres d'URL : `null` retire un paramètre vide de l'URL. */
export function parametresCycle(filtres: CycleFiltres): Params {
  return {
    ...versParametres({ ...filtres.employes, statut: null, salaireACompleter: false }),
    reembauches: filtres.reembauches ? 'true' : null,
    situation: filtres.situation,
    datesCnss: filtres.datesCnssACompleter ? 'true' : null
  };
}

export function requeteCycle(filtres: CycleFiltres): CycleRequete {
  return {
    ...versCriteres({ ...filtres.employes, statut: null, salaireACompleter: false }),
    ...(filtres.reembauches ? { reembauches: true } : {}),
    ...(filtres.situation ? { situation: filtres.situation } : {}),
    ...(filtres.datesCnssACompleter ? { datesCnssACompleter: true } : {})
  };
}
