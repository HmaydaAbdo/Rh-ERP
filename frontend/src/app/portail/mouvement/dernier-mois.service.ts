import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { catchError, map, Observable, of } from 'rxjs';

import { moisCourant } from './mouvement-filtres';

/**
 * Le mois sur lequel les mouvements s'ouvrent : le dernier qui a une paie. Le mois en cours n'en a pas encore pendant
 * presque tout le mois, et les écrans s'ouvraient vides. Sans paie ou sans réponse, le mois en cours.
 */
@Injectable({ providedIn: 'root' })
export class DernierMoisService {
  private readonly http = inject(HttpClient);

  dernierMois(): Observable<string> {
    return this.http.get<{ periode: string | null }>('employees/mouvements-mois/dernier').pipe(
      map((reponse) => reponse.periode ?? moisCourant()),
      catchError(() => of(moisCourant()))
    );
  }
}
