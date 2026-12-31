import { TestBed } from '@angular/core/testing';

import { DoublonCinComponent } from './doublon-cin.component';

describe('DoublonCinComponent', () => {
  it('montre la fiche et la ligne ressemblantes, et ne confirme que sur la case cochée', () => {
    const fixture = TestBed.createComponent(DoublonCinComponent);
    fixture.componentRef.setInput('cin', 'ZD372002');
    fixture.componentRef.setInput('fiches', [
      { employeId: 7, numeroLigne: null, nomPrenom: 'Fiche Connue', cin: 'ZD372001' },
      { employeId: null, numeroLigne: 5, nomPrenom: 'Autre Ligne', cin: 'ZD372003' }
    ]);
    fixture.detectChanges();
    const racine = fixture.nativeElement as HTMLElement;

    expect(racine.textContent).toContain('corrigez le CIN dans le fichier');
    expect(racine.querySelector('a')?.getAttribute('href')).toBe('/employees/7');
    expect(racine.textContent).toContain('ligne 5 du fichier');
    expect(fixture.componentInstance.confirme()).toBe(false);

    racine.querySelector<HTMLInputElement>('input')!.click();
    expect(fixture.componentInstance.confirme()).toBe(true);
  });
});
