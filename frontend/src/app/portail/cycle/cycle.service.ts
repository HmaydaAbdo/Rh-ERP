import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { CycleEmploi, CycleRequete } from './cycle.model';

/** Lecture des périodes d'emploi (`CYCLE_READ`) et export Excel des mêmes lignes (`CYCLE_EXPORT`). */
@Injectable({ providedIn: 'root' })
export class CycleService {
  private readonly http = inject(HttpClient);

  rechercher(requete: CycleRequete): Observable<CycleEmploi[]> {
    return this.http.post<CycleEmploi[]>('employees/cycles', requete);
  }

  exporter(requete: CycleRequete): Observable<Blob> {
    return this.http.post('employees/cycles/export', requete, { responseType: 'blob' });
  }
}
