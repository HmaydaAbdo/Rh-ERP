import { convertToParamMap } from '@angular/router';
import { of } from 'rxjs';

import { moduleFunction } from './function-module';

const params = (valeurs: Record<string, string>) => convertToParamMap(valeurs);

describe('moduleFunction', () => {
  const recherche = vi.fn();
  const module = moduleFunction({ search: recherche } as never);

  beforeEach(() => {
    recherche.mockReset();
    recherche.mockReturnValue(of({ content: [{ id: 7, version: 0, abreviation: 'MACON', libelle: 'Maçon' }], page: { size: 200, number: 0, totalElements: 1, totalPages: 1 } }));
  });

  it('décrit le module : référentiel de fonctions, descente fonction → chantier → équipe', () => {
    expect(module).toMatchObject({
      cle: 'function', dimension: 'FONCTION', route: '/functions', permission: 'FUNCTION_READ',
      sourcesAnalytique: ['PAIE'], ordreAnalytique: ['PAIE'], periodePaieRecenteFixe: true,
      sansRaccourciCartes: true, sansLienEmployes: true,
      lienEmployesPresDuNiveau: true, resumeCartesPresDuNiveau: true, sansEffectifFichesDansCartes: true,
      sansOrphelinsDansCartes: true, afficherQualiteOrphelins: true,
      triCartesPaie: ['masse', 'effectif']
    });
    expect(module.ordre).toEqual(['FONCTION', 'CHANTIER', 'EQUIPE']);
  });

  it('charge le référentiel filtré par abréviation ou libellé ; l’abréviation s’affiche, le libellé la précise', () => {
    let items: unknown;
    module.catalogue!.charger(params({ recherche: 'mac' })).subscribe((valeur) => (items = valeur));

    expect(recherche).toHaveBeenCalledWith({ recherche: 'mac' }, { page: 0, size: 200, sort: 'abreviation,asc' });
    expect(items).toEqual([{ id: 7, code: null, libelle: 'MACON', detail: 'Maçon', statut: null }]);
  });

  it('sait si un filtre restreint le référentiel et où mène la fiche', () => {
    expect(module.catalogue!.filtreActif(params({}))).toBe(false);
    expect(module.catalogue!.filtreActif(params({ recherche: 'mac' }))).toBe(true);
    expect(module.catalogue!.lien(7)).toEqual(['/functions', 7]);
  });

  it('revient à la vue Tabulaire avec son filtre propre, et passe le périmètre aux fiches et à la paie', () => {
    const portee = { chantierIds: [3], equipeIds: undefined, fonctionIds: [7] };

    expect(module.critereEmployes(params({}), portee)).toEqual({ chantierIds: [3], equipeIds: undefined, fonctionIds: [7] });
    expect(module.criterePaie(params({}), portee, null)).toEqual({ periode: undefined, chantierIds: [3], equipeIds: undefined, fonctionIds: [7] });
  });
});
