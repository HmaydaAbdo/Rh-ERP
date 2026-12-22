import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { OngletDirective, OngletsComponent } from './onglets.component';

@Component({
  imports: [OngletDirective, OngletsComponent],
  template: `
    <stp-onglets label="Rubriques" [(actif)]="actif">
      <ng-template stpOnglet="a" libelle="Résumé"><p id="a">Résumé de la fiche</p></ng-template>
      <ng-template stpOnglet="b" libelle="Paie"><p id="b">Paie de la fiche</p></ng-template>
    </stp-onglets>
  `
})
class HoteComponent {
  readonly actif = signal<string | null>(null);
}

describe('OngletsComponent', () => {
  async function afficher(actif: string | null = null) {
    const fixture = TestBed.createComponent(HoteComponent);
    fixture.componentInstance.actif.set(actif);
    await fixture.whenStable();
    fixture.detectChanges();
    return { fixture, racine: fixture.nativeElement as HTMLElement };
  }

  it('ouvre le premier onglet et ne crée le contenu des autres qu’à leur ouverture', async () => {
    const { fixture, racine } = await afficher();
    expect(racine.querySelector('#a')).not.toBeNull();
    expect(racine.querySelector('#b')).toBeNull();

    (racine.querySelectorAll('[role="tab"]')[1] as HTMLElement).click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.componentInstance.actif()).toBe('b');
    expect(racine.querySelector('#b')).not.toBeNull();
  });

  it('ouvre l’onglet demandé, et le premier si l’identifiant est inconnu', async () => {
    expect((await afficher('b')).racine.querySelector('[aria-selected="true"]')?.textContent?.trim()).toBe('Paie');
    expect((await afficher('zz')).racine.querySelector('[aria-selected="true"]')?.textContent?.trim()).toBe('Résumé');
  });
});
