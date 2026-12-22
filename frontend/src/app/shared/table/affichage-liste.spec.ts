import { convertToParamMap } from '@angular/router';

import { lireAffichage, parametresAffichage } from './affichage-liste';

const TRI = 'periode,desc';

describe('affichage d’une liste dans l’URL', () => {
  it('lit la page, la taille et le tri, et ignore une valeur invalide', () => {
    expect(lireAffichage(convertToParamMap({ page: '3', taille: '50', tri: 'chantier.code,asc' }), TRI)).toEqual({ page: 2, taille: 50, tri: 'chantier.code,asc' });
    expect(lireAffichage(convertToParamMap({ page: '-1', taille: '7', tri: 'x;drop' }), TRI)).toEqual({ page: 0, taille: 20, tri: TRI });
  });

  it('n’écrit que ce qui s’écarte du défaut, et rien quand l’URL est déjà juste', () => {
    const vide = convertToParamMap({});
    expect(parametresAffichage({ page: 0, taille: 20, tri: TRI }, TRI, vide)).toBeNull();
    expect(parametresAffichage({ page: 1, taille: 20, tri: TRI }, TRI, vide)).toEqual({ page: '2', taille: null, tri: null });
    expect(parametresAffichage({ page: 0, taille: 20, tri: TRI }, TRI, convertToParamMap({ page: '2' }))).toEqual({ page: null, taille: null, tri: null });
  });
});
