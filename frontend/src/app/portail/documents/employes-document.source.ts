import { map, Observable } from 'rxjs';

import { LazySelectPage, LazySelectSource } from '../../shared/ui/lazy-select/lazy-select.model';
import { Employee } from '../employee/models/employee.model';
import { EmployeeService } from '../employee/services/employee.service';

export type EmployeDocument = Employee & { displayLabel: string };

/**
 * Les employés proposés pour un document administratif (KAN-356) : en poste seulement, car le serveur refuse un sorti.
 * Ce qui manque encore à la fiche se lit dans la liste, avant de la choisir.
 */
export function employesPourDocument(service: EmployeeService, raisons: (employe: Employee) => string[]): LazySelectSource<EmployeDocument> {
  const avecLibelle = (employe: Employee): EmployeDocument => {
    const manques = raisons(employe);
    return { ...employe, displayLabel: `${employe.nomPrenom} — ${employe.cin}${manques.length ? ` (impossible : ${manques.join(' ; ')})` : ''}` };
  };
  return {
    fetchPage: (page: number, size: number, search: string): Observable<LazySelectPage<EmployeDocument>> =>
      service
        .search({ recherche: search.trim() || undefined, statut: 'ACTIF' }, { page, size, sort: 'nomPrenom,asc' })
        .pipe(map((resultat) => ({ items: resultat.content.map(avecLibelle), totalRecords: resultat.page.totalElements }))),
    fetchById: (id: number | string): Observable<EmployeDocument> => service.getById(Number(id)).pipe(map(avecLibelle))
  };
}
