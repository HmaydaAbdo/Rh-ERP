import { convertToParamMap } from '@angular/router';

import { AUCUN_FILTRE_BANQUE, filtreBanqueActif, lireFiltresBanque, memesFiltresBanque, versCriteresBanque, versParametresBanque } from './banque-filtres';

describe('filtres des banques (URL)', () => {
  it('lit et réécrit la recherche', () => {
    const filtres = lireFiltresBanque(convertToParamMap({ recherche: ' BT ' }));

    expect(versParametresBanque(filtres)).toEqual({ recherche: 'BT' });
    expect(versCriteresBanque(filtres)).toEqual({ recherche: 'BT' });
    expect(filtreBanqueActif(filtres)).toBe(true);
  });

  it('retire un filtre vide', () => {
    expect(versParametresBanque(AUCUN_FILTRE_BANQUE)).toEqual({ recherche: null });
    expect(versCriteresBanque(AUCUN_FILTRE_BANQUE)).toEqual({ recherche: undefined });
    expect(filtreBanqueActif(AUCUN_FILTRE_BANQUE)).toBe(false);
    expect(memesFiltresBanque(AUCUN_FILTRE_BANQUE, { recherche: '' })).toBe(true);
  });
});
