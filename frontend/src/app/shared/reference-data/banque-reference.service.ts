import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';

import { Page } from '../models/page.model';
import { LazySelectPage, LazySelectSource } from '../ui/lazy-select/lazy-select.model';

/** Une banque vue par les sélecteurs : le sigle court s'affiche, le nom complet précise. */
export interface BanqueReference {
  id: number;
  nom: string;
  sigle: string;
}

/** Source du sélecteur générique (voir `shared/ui/lazy-select`) pour les banques. */
@Injectable({ providedIn: 'root' })
export class BanqueReferenceService implements LazySelectSource<BanqueReference> {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = 'banks';

  fetchPage(page: number, size: number, search: string): Observable<LazySelectPage<BanqueReference>> {
    const params = new HttpParams().set('page', page).set('size', size).set('sort', 'sigle,asc');
    return this.http
      .post<Page<BanqueReference>>(`${this.baseUrl}/search`, { recherche: search || undefined }, { params })
      .pipe(map((result) => ({ items: result.content, totalRecords: result.page.totalElements })));
  }

  fetchById(id: number | string): Observable<BanqueReference> {
    return this.http.get<BanqueReference>(`${this.baseUrl}/${id}`);
  }
}
