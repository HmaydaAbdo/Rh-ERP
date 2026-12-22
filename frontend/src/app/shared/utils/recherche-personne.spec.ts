import { lireRecherche, versRecherche } from './recherche-personne';

describe('recherche par nom ou CIN', () => {
  it('sépare le nom et le CIN d’une même saisie', () => {
    expect(lireRecherche('  alami karim AB12 ')).toEqual({ nomPrenom: 'alami karim', cin: 'AB12' });
    expect(lireRecherche('   ')).toEqual({ nomPrenom: '', cin: '' });
  });

  it('réaffiche les deux critères dans un seul champ', () => {
    expect(versRecherche({ nomPrenom: 'alami', cin: 'AB12' })).toBe('alami AB12');
    expect(versRecherche({ nomPrenom: '', cin: 'AB12' })).toBe('AB12');
  });
});
