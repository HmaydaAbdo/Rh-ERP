import { of } from 'rxjs';

import { moduleBanque } from './banque-module';

describe('moduleBanque', () => {
  const recherche = vi.fn();
  const module = moduleBanque({ search: recherche } as never);

  beforeEach(() => {
    recherche.mockReset();
    recherche.mockReturnValue(of({ content: [{ id: 7, version: 0, sigle: 'BT', nom: 'Banque test' }], page: { size: 200, number: 0, totalElements: 1, totalPages: 1 } }));
  });

  it('décrit le module : dimension banque, fiches seules en Cartes et Analytique', () => {
    expect(module).toMatchObject({ cle: 'banque', dimension: 'BANQUE', route: '/banks', permission: 'BANQUE_READ', cartesFichesSeules: true });
  });

  it('ne compte que les employés domiciliés, jamais les fiches sans banque', () => {
    expect(module.critereEmployes({} as never, {})).toMatchObject({ ribManquant: false });
    expect(module.critereEmployes({} as never, { banqueIds: [7] })).toMatchObject({ banqueIds: [7], ribManquant: false });
  });
});
