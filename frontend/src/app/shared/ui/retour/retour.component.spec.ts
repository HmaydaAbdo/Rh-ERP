import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { ListesVisitees } from './listes-visitees.service';
import { RetourComponent } from './retour.component';

describe('RetourComponent', () => {
  function lien(derniere?: string): string | null {
    TestBed.configureTestingModule({ providers: [provideRouter([])] });
    if (derniere) TestBed.inject(ListesVisitees).retenir('/employees', derniere);
    const fixture = TestBed.createComponent(RetourComponent);
    fixture.componentRef.setInput('liste', '/employees');
    fixture.componentRef.setInput('libelle', 'Employés');
    fixture.detectChanges();
    return (fixture.nativeElement as HTMLElement).querySelector('a')!.getAttribute('href');
  }

  it('ramène à la liste telle qu’elle a été quittée', () => expect(lien('/employees?chantierIds=3&page=2')).toBe('/employees?chantierIds=3&page=2'));

  it('ramène à la liste nue quand elle n’a pas été visitée', () => expect(lien()).toBe('/employees'));
});
