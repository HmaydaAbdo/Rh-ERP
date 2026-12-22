import { DOCUMENT, inject, Injectable, signal } from '@angular/core';

export type Densite = 'compacte' | 'confortable';

const CLE_STOCKAGE = 'staport-densite';

/**
 * Densité des tableaux, portée par `data-densite` sur `<html>` (hauteurs dans `styles/_tokens.scss`) : compacte par défaut,
 * confortable au choix de l'utilisateur, mémorisée sur ce navigateur. Au doigt, les lignes gardent 44 px dans les deux cas.
 */
@Injectable({ providedIn: 'root' })
export class DensiteService {
  private readonly document = inject(DOCUMENT);
  readonly densite = signal<Densite>(this.lire());

  constructor() {
    this.appliquer();
  }

  basculer(): void {
    this.densite.update((d) => (d === 'compacte' ? 'confortable' : 'compacte'));
    this.appliquer();
    try {
      localStorage.setItem(CLE_STOCKAGE, this.densite());
    } catch {
      // Stockage indisponible (navigation privée) : le choix vaut pour la session.
    }
  }

  private appliquer(): void {
    this.document.documentElement.setAttribute('data-densite', this.densite());
  }

  private lire(): Densite {
    try {
      return localStorage.getItem(CLE_STOCKAGE) === 'confortable' ? 'confortable' : 'compacte';
    } catch {
      return 'compacte';
    }
  }
}
