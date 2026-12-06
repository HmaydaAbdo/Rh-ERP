import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';

import { LazySelectPage, LazySelectSource } from '../ui/lazy-select/lazy-select.model';
import { Page } from '../models/page.model';
import { ChantierReference } from './chantier-reference.model';

function marquerCloture(chantier: ChantierReference): ChantierReference {
  return chantier.actif ? chantier : { ...chantier, code: `${chantier.code} (clôturé)` };
}

/** Source paginée des chantiers actifs pour le sélecteur partagé. La recherche porte sur le code,
 * le nom et la désignation, tous présentés dans l'option (désignation en repli du nom). */
@Injectable({ providedIn: 'root' })
export class ChantierReferenceService implements LazySelectSource<ChantierReference> {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = 'chantiers';

  /** Tous les chantiers, les clôturés marqués : pour proposer d'en réactiver un à l'embauche. */
  readonly avecClotures: LazySelectSource<ChantierReference> = {
    fetchPage: (page, size, search) =>
      this.rechercher(page, size, { recherche: search || undefined }).pipe(
        map((resultat) => ({ ...resultat, items: resultat.items.map(marquerCloture) }))
      ),
    fetchById: (id) => this.fetchById(id).pipe(map(marquerCloture))
  };

  fetchPage(page: number, size: number, search: string): Observable<LazySelectPage<ChantierReference>> {
    return this.rechercher(page, size, { actif: true, recherche: search || undefined });
  }

  private rechercher(page: number, size: number, criteria: object): Observable<LazySelectPage<ChantierReference>> {
    const params = new HttpParams().set('page', page).set('size', size).set('sort', 'code,asc');
    return this.http
      .post<Page<ChantierReference>>(`${this.baseUrl}/search`, criteria, { params })
      .pipe(map((result) => ({ items: result.content, totalRecords: result.page.totalElements })));
  }

  fetchById(id: number | string): Observable<ChantierReference> {
    return this.http.get<ChantierReference>(`${this.baseUrl}/${id}`);
  }
}
