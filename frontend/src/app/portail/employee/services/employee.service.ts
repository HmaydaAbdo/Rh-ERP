import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { MouvementRequete } from '../../mouvement/mouvement-filtres';

import { Page } from '../../../shared/models/page.model';
import { DossierTravail, PeriodeEmploi } from '../../cycle/cycle.model';
import { GenreDirecteur } from '../../banque/models/banque.model';
import {
  CnssImportResult,
  DeclarationPeriodeRequest,
  SituationModeleCnss,
  DomiciliationImportResult,
  Civilite,
  Employee,
  DimensionEmployes,
  EmployeeAnalytique,
  EmployeeCreateRequest,
  EmployeeImportAnalyse,
  EmployeeImportResult,
  EmployeeReembauchePreparation,
  EmployeeReembaucheRequest,
  EmployeeRegroupement,
  EmployeeSearchCriteria,
  EmployeeSortieRequest,
  EmployeeSortieResultat,
  EmployeeStatutsAnalyse,
  EmployeeStatutsImportResult,
  EmployeeSuppressionBilan,
  EmployeeUpdateRequest,
  MotifSortie
} from '../models/employee.model';

/** Ce que l'utilisateur confirme à l'étape « Vérification » de l'import des employés. */
export interface ConfirmationsImport {
  mineurs?: boolean;
  fonctions?: string[];
  chantiers?: string[];
  /** CIN confirmés malgré un CIN presque identique. */
  doublons?: string[];
}

export interface EmployeePageRequest {
  page: number;
  size: number;
  sort?: string;
}

@Injectable({ providedIn: 'root' })
export class EmployeeService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = 'employees';

  /** Les employés du périmètre regroupés par chantier, équipe ou fonction (vue Cartes). */
  regrouper(criteria: EmployeeSearchCriteria, dimension: DimensionEmployes): Observable<EmployeeRegroupement[]> {
    return this.http.post<EmployeeRegroupement[]>(`${this.baseUrl}/regroupements`, criteria, { params: new HttpParams().set('dimension', dimension) });
  }

  /** Chiffres clés et tranches d'âge et d'ancienneté du périmètre (vue Analytique). */
  analyser(criteria: EmployeeSearchCriteria): Observable<EmployeeAnalytique> {
    return this.http.post<EmployeeAnalytique>(`${this.baseUrl}/analytique`, criteria);
  }

  search(criteria: EmployeeSearchCriteria, pageRequest: EmployeePageRequest): Observable<Page<Employee>> {
    let params = new HttpParams().set('page', pageRequest.page).set('size', pageRequest.size);
    if (pageRequest.sort) {
      params = params.set('sort', pageRequest.sort);
    }

    return this.http.post<Page<Employee>>(`${this.baseUrl}/search`, criteria, { params });
  }

  /** Les périodes d'emploi calculées d'un employé (KAN-339). */
  periodes(id: number): Observable<PeriodeEmploi[]> {
    return this.http.get<PeriodeEmploi[]>(`${this.baseUrl}/${id}/periodes`);
  }

  /** Ce que l'attestation ou le certificat de travail imprimera (`DOCUMENT_TRAVAIL_EDITER`) : CNSS et sortie comprises. */
  dossierTravail(id: number): Observable<DossierTravail> {
    return this.http.get<DossierTravail>(`${this.baseUrl}/${id}/dossier-travail`);
  }

  /** Début et fin de déclaration CNSS d'une période terminée ; `null` efface la date. Rend toutes les périodes. */
  declarerPeriode(id: number, dto: DeclarationPeriodeRequest): Observable<PeriodeEmploi[]> {
    return this.http.put<PeriodeEmploi[]>(`${this.baseUrl}/${id}/periodes/declaration-cnss`, dto);
  }

  getById(id: number): Observable<Employee> {
    return this.http.get<Employee>(`${this.baseUrl}/${id}`);
  }

  create(dto: EmployeeCreateRequest): Observable<Employee> {
    return this.http.post<Employee>(this.baseUrl, dto);
  }

  update(id: number, dto: EmployeeUpdateRequest): Observable<Employee> {
    return this.http.put<Employee>(`${this.baseUrl}/${id}`, dto);
  }

  sortir(id: number, dto: EmployeeSortieRequest): Observable<EmployeeSortieResultat> {
    return this.http.post<EmployeeSortieResultat>(`${this.baseUrl}/${id}/sortie`, dto);
  }

  annulerSortie(id: number, dto: { version: number; reactiverChantier?: boolean }): Observable<EmployeeSortieResultat> {
    return this.http.post<EmployeeSortieResultat>(`${this.baseUrl}/${id}/sortie/annulation`, dto);
  }

  /** Préremplissage de « Réembaucher » : affectation d'avant la sortie, dernier salaire, comptes désactivés. */
  preparerReembauche(id: number): Observable<EmployeeReembauchePreparation> {
    return this.http.get<EmployeeReembauchePreparation>(`${this.baseUrl}/${id}/reembauche`);
  }

  reembaucher(id: number, dto: EmployeeReembaucheRequest): Observable<EmployeeSortieResultat> {
    return this.http.post<EmployeeSortieResultat>(`${this.baseUrl}/${id}/reembauche`, dto);
  }

  /** Avant la confirmation : l'historique qui interdit la suppression, et les comptes qui seront détachés. */
  bilanSuppression(id: number): Observable<EmployeeSuppressionBilan> {
    return this.http.get<EmployeeSuppressionBilan>(`${this.baseUrl}/${id}/suppression`);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/${id}`);
  }

  /** Vérification de l'assistant : ce que l'import fera, sans rien écrire (`EMPLOYEE_IMPORT`). */
  analyserImport(file: File): Observable<EmployeeImportAnalyse> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<EmployeeImportAnalyse>(`${this.baseUrl}/import/analyse`, formData);
  }

  /** Enregistre les lignes valides ; les mineurs, doublons probables, fonctions et chantiers inconnus ne sont créés que confirmés. */
  importer(file: File, { mineurs = false, fonctions = [], chantiers = [], doublons = [] }: ConfirmationsImport = {}): Observable<EmployeeImportResult> {
    const formData = this.fichier(file);
    fonctions.forEach((fonction) => formData.append('creerFonctions', fonction));
    chantiers.forEach((chantier) => formData.append('creerChantiers', chantier));
    doublons.forEach((cin) => formData.append('confirmerDoublons', cin));
    const params = new HttpParams({ fromObject: { confirmerMineurs: mineurs } });
    return this.http.post<EmployeeImportResult>(`${this.baseUrl}/import`, formData, { params });
  }

  /** Déclarations CNSS (CIN, matricule, date de déclaration) : les lignes valides sont enregistrées, les autres listées (`EMPLOYEE_CNSS_IMPORT`). */
  importerCnss(file: File): Observable<CnssImportResult> {
    return this.http.post<CnssImportResult>(`${this.baseUrl}/import/cnss`, this.fichier(file));
  }

  /** Ce que l'import des déclarations CNSS fera, sans rien écrire. */
  analyserCnss(file: File): Observable<CnssImportResult> {
    return this.http.post<CnssImportResult>(`${this.baseUrl}/import/cnss/analyse`, this.fichier(file));
  }

  telechargerModeleCnss(): Observable<Blob> {
    return this.http.get(`${this.baseUrl}/import/cnss/modele`, { responseType: 'blob' });
  }

  /** Le même modèle, déjà rempli avec les employés à compléter. */
  telechargerModeleCnssPrerempli(situation: SituationModeleCnss): Observable<Blob> {
    return this.http.get(`${this.baseUrl}/import/cnss/modele/prerempli`, { params: { situation }, responseType: 'blob' });
  }

  /** Domiciliations (CIN, banque, RIB) : l'analyse n'écrit rien, l'import enregistre ; `mettreAJour` change aussi celles qui diffèrent (`EMPLOYEE_BANQUE_IMPORT`). */
  analyserDomiciliations(file: File, mettreAJour: boolean): Observable<DomiciliationImportResult> {
    return this.http.post<DomiciliationImportResult>(`${this.baseUrl}/import/domiciliation/analyse`, this.fichier(file), { params: { mettreAJour } });
  }

  importerDomiciliations(file: File, mettreAJour: boolean): Observable<DomiciliationImportResult> {
    return this.http.post<DomiciliationImportResult>(`${this.baseUrl}/import/domiciliation`, this.fichier(file), { params: { mettreAJour } });
  }

  telechargerModeleDomiciliations(): Observable<Blob> {
    return this.http.get(`${this.baseUrl}/import/domiciliation/modele`, { responseType: 'blob' });
  }

  private fichier(file: File): FormData {
    const formData = new FormData();
    formData.append('file', file);
    return formData;
  }

  /** Statuts de sortie en lot : ce que la confirmation fera, sans rien écrire. */
  analyserStatuts(file: File): Observable<EmployeeStatutsAnalyse> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<EmployeeStatutsAnalyse>(`${this.baseUrl}/import/statuts/analyse`, formData);
  }

  /** Enregistre les sorties et corrections confirmées, au mois montré par l'analyse. */
  importerStatuts(periode: string, lignes: { employeId: number; motif: MotifSortie }[]): Observable<EmployeeStatutsImportResult> {
    return this.http.post<EmployeeStatutsImportResult>(`${this.baseUrl}/import/statuts`, { periode, lignes });
  }

  telechargerModeleStatuts(): Observable<Blob> {
    return this.http.get(`${this.baseUrl}/import/statuts/modele`, { responseType: 'blob' });
  }

  /** La liste filtrée en Excel ; le serveur retire les colonnes des groupes que l'utilisateur ne lit pas. */
  exporterListe(criteres: EmployeeSearchCriteria): Observable<Blob> {
    return this.http.post(`${this.baseUrl}/export`, criteres, { responseType: 'blob' });
  }

  /** La liste Excel des employés à déclarer à la CNSS, parmi ceux des filtres. */
  exporterCnssADeclarer(criteres: EmployeeSearchCriteria): Observable<Blob> {
    return this.http.post(`${this.baseUrl}/cnss-a-declarer/export`, criteres, { responseType: 'blob' });
  }

  /** L'attestation de travail en Word ; la civilité choisie reste sur la fiche (`DOCUMENT_ADMIN_EDITER`). */
  attestationTravail(id: number, civilite: Civilite): Observable<Blob> {
    return this.http.post(`${this.baseUrl}/${id}/attestation-travail`, { civilite }, { responseType: 'blob' });
  }

  /** Le certificat de travail d'un employé sorti, en Word, pour la période terminée au mois `sortie`. */
  certificatTravail(id: number, dto: { sortie: string; civilite: Civilite }): Observable<Blob> {
    return this.http.post(`${this.baseUrl}/${id}/certificat-travail`, dto, { responseType: 'blob' });
  }

  /** La lettre de domiciliation irrévocable du salaire en Word ; la civilité reste sur la fiche, le destinataire sur la banque. */
  domiciliationSalaire(id: number, civilite: Civilite, genreDirecteur: GenreDirecteur): Observable<Blob> {
    return this.http.post(`${this.baseUrl}/${id}/domiciliation-salaire`, { civilite, genreDirecteur }, { responseType: 'blob' });
  }

  telechargerModele(): Observable<Blob> {
    return this.http.get(`${this.baseUrl}/import/modele`, { responseType: 'blob' });
  }

  /** Le PDF des entrées et sorties d'un mois, regroupé par chantier, pour le périmètre filtré (`EMPLOYEE_EXPORT`). */
  exporterMouvementsPdf(requete: MouvementRequete): Observable<Blob> {
    return this.http.post(`${this.baseUrl}/mouvements-mois/pdf`, requete, { responseType: 'blob' });
  }
}
