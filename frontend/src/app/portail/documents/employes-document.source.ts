import { map, Observable } from 'rxjs';

import { LazySelectPage, LazySelectSource } from '../../shared/ui/lazy-select/lazy-select.model';
import { Employee, EmployeeStatut } from '../employee/models/employee.model';
import { EmployeeService } from '../employee/services/employee.service';

export type EmployeDocument = Employee & { displayLabel: string };

/** La seule raison donnée pour un employé sorti, dans les mots du serveur (KAN-365). */
export const EMPLOYE_SORTI = 'cet employé a quitté son poste';
/** La seule raison donnée pour un employé en poste à qui on demande un certificat de travail (KAN-366). */
export const EMPLOYE_EN_POSTE = 'cet employé est encore en poste';

/**
 * Les employés proposés pour un document administratif (KAN-356) : en poste, ou sortis pour le certificat de travail
 * (`statut`), car le serveur refuse les autres. Une recherche par nom ou CIN trouve aussi ces autres, avec la raison du refus,
 * au lieu d'une liste vide inexpliquée (KAN-365). Ce qui manque encore à la fiche se lit dans la liste, avant de la choisir.
 */
export function employesPourDocument(service: EmployeeService, raisons: (employe: Employee) => string[], statut: EmployeeStatut = 'ACTIF'): LazySelectSource<EmployeDocument> {
  const avecLibelle = (employe: Employee): EmployeDocument => {
    const manques = raisons(employe);
    return { ...employe, displayLabel: `${employe.nomPrenom} — ${employe.cin}${manques.length ? ` (impossible : ${manques.join(' ; ')})` : ''}` };
  };
  return {
    fetchPage: (page: number, size: number, search: string): Observable<LazySelectPage<EmployeDocument>> =>
      service
        .search(search.trim() ? { recherche: search.trim() } : { statut }, { page, size, sort: 'nomPrenom,asc' })
        .pipe(map((resultat) => ({ items: resultat.content.map(avecLibelle), totalRecords: resultat.page.totalElements }))),
    fetchById: (id: number | string): Observable<EmployeDocument> => service.getById(Number(id)).pipe(map(avecLibelle))
  };
}
