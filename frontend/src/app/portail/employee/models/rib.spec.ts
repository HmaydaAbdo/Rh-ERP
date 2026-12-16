import { ribCanonique, ribLisible, ribValide } from './rib';

describe('rib', () => {
  it('accepte un RIB à clé juste et refuse une clé fausse ou une mauvaise longueur', () => {
    expect(ribValide('111111111111111111111189')).toBe(true);
    expect(ribValide('111111111111111111111188')).toBe(false);
    expect(ribValide('1111')).toBe(false);
    expect(ribValide('11111111111111111111118a')).toBe(false);
  });

  it('retire les espaces et groupe par quatre', () => {
    expect(ribCanonique('1111 1111 1111 1111 1111 1189')).toBe('111111111111111111111189');
    expect(ribLisible('111111111111111111111189')).toBe('1111 1111 1111 1111 1111 1189');
  });
});
