import { Injectable } from '@angular/core';

/**
 * La dernière adresse de chaque collection, filtres, tri et page compris : le « Retour » d'une fiche y ramène, au lieu d'une liste
 * remise à zéro. En mémoire seulement, le temps de la session de la page.
 */
@Injectable({ providedIn: 'root' })
export class ListesVisitees {
  private readonly adresses = new Map<string, string>();

  retenir(liste: string, url: string): void {
    this.adresses.set(liste, url);
  }

  adresse(liste: string): string {
    return this.adresses.get(liste) ?? liste;
  }
}
