import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { Page } from '../../../shared/models/page.model';
import { Banque, BanqueCreateRequest, BanqueSearchCriteria, BanqueUpdateRequest } from '../models/banque.model';

export interface BanquePageRequest {
  page: number;
  size: number;
  sort?: string;
}

@Injectable({ providedIn: 'root' })
export class BanqueService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = 'banks';

  search(criteria: BanqueSearchCriteria, pageRequest: BanquePageRequest): Observable<Page<Banque>> {
    let params = new HttpParams().set('page', pageRequest.page).set('size', pageRequest.size);
    if (pageRequest.sort) {
      params = params.set('sort', pageRequest.sort);
    }
    return this.http.post<Page<Banque>>(`${this.baseUrl}/search`, criteria, { params });
  }

  getById(id: number): Observable<Banque> {
    return this.http.get<Banque>(`${this.baseUrl}/${id}`);
  }

  create(dto: BanqueCreateRequest): Observable<Banque> {
    return this.http.post<Banque>(this.baseUrl, dto);
  }

  update(id: number, dto: BanqueUpdateRequest): Observable<Banque> {
    return this.http.put<Banque>(`${this.baseUrl}/${id}`, dto);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}/${id}`);
  }
}
