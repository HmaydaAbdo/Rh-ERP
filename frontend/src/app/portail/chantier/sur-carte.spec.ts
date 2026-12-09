import { choixSurCarte, lireSurCarte, parametreSurCarte } from './sur-carte';

describe('filtre « chantier sur la carte »', () => {
  it("lit et écrit le paramètre d'URL carte=oui|non", () => {
    expect(lireSurCarte('oui')).toBe(true);
    expect(lireSurCarte('non')).toBe(false);
    expect(lireSurCarte(null)).toBeNull();
    expect(lireSurCarte('peut-être')).toBeNull();
    expect(parametreSurCarte(true)).toBe('oui');
    expect(parametreSurCarte(false)).toBe('non');
    expect(parametreSurCarte(null)).toBeNull();
  });

  it('garde le choix faux du sélecteur et vide le reste', () => {
    expect(choixSurCarte(false)).toBe(false);
    expect(choixSurCarte(true)).toBe(true);
    expect(choixSurCarte(null)).toBeNull();
    expect(choixSurCarte('oui')).toBeNull();
  });
});
