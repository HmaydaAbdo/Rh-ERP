import { TestBed } from '@angular/core/testing';

import { FiltresRapidesComponent } from './filtres-rapides.component';

describe('FiltresRapidesComponent', () => {
  it('montre chaque dossier avec son nombre, signale celui qui est ouvert et émet le choix', () => {
    const fixture = TestBed.createComponent(FiltresRapidesComponent);
    fixture.componentRef.setInput('label', 'Dossiers');
    fixture.componentRef.setInput('filtres', [{ id: 'tous', libelle: 'Tous', total: 12 }, { id: 'rib', libelle: 'RIB manquant', total: null }]);
    fixture.componentRef.setInput('actif', 'tous');
    const choix: string[] = [];
    fixture.componentInstance.choisi.subscribe((id) => choix.push(id));
    fixture.detectChanges();
    const boutons = Array.from((fixture.nativeElement as HTMLElement).querySelectorAll('button'));

    expect(boutons.map((b) => b.textContent?.replace(/\s+/g, ' ').trim())).toEqual(['Tous 12', 'RIB manquant']);
    expect(boutons.map((b) => b.getAttribute('aria-pressed'))).toEqual(['true', 'false']);
    boutons[1].click();
    expect(choix).toEqual(['rib']);
  });
});
