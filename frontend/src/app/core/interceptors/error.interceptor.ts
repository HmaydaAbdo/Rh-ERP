import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { Observable, catchError, from, map, of, switchMap, throwError } from 'rxjs';

import { NotificationService } from '@shared/ui/feedback/feedback.service';

interface ApiErrorResponse {
  message?: string;
}

/** La restauration de session au démarrage est silencieuse : un visiteur sans session n'a pas à voir « Erreur ». */
const APPELS_SILENCIEUX = ['auth/refresh'];
/** HTTP 428 : une étape manque (par exemple réembaucher avant un bulletin) et l'écran la propose sur place ; ce n'est pas une
 * erreur à afficher (conventions/frontend.md, « L'action se termine là où elle commence »). */
const ETAPE_A_PROPOSER = 428;

/** Le corps d'erreur de l'API ; une requête qui attend un fichier (Word, Excel) le reçoit en Blob, à relire en JSON. */
function corpsErreur(error: HttpErrorResponse): Observable<ApiErrorResponse | null> {
  if (error.error instanceof Blob) {
    return from(error.error.text()).pipe(
      map((texte) => JSON.parse(texte) as ApiErrorResponse),
      catchError(() => of(null))
    );
  }
  return of(error.error as ApiErrorResponse | null);
}

export const errorInterceptor: HttpInterceptorFn = (req, next) => {
  const notifications = inject(NotificationService);
  const silencieux = APPELS_SILENCIEUX.some((url) => req.url.startsWith(url));

  return next(req).pipe(
    catchError((error: HttpErrorResponse) => {
      if (silencieux || error.status === ETAPE_A_PROPOSER) {
        return throwError(() => error);
      }

      return corpsErreur(error).pipe(
        switchMap((apiError) => {
          const detail = apiError?.message ?? "Une erreur est survenue lors de la communication avec le serveur.";
          notifications.add({
            severity: 'error',
            summary: 'Erreur',
            detail,
            life: 6000
          });
          return throwError(() => error);
        })
      );
    })
  );
};
