import { map } from 'rxjs';

import { critereEmployesDe, criterePaieDe } from '../perimetre/perimetre';
import { chargerToutLeReferentiel, ModulePerimetre } from '../perimetre/perimetre-module';
import { filtreFunctionActif, lireFiltresFunction, versCriteresFunction } from './filtres/function-filtres';
import { FunctionService } from './services/function.service';

/** Ce que le module Fonctions apporte aux vues Cartes et Analytique partagées (voir `portail/perimetre/`). */
export function moduleFunction(functionService: FunctionService): ModulePerimetre {
  return {
    cle: 'function',
    libellePluriel: 'fonctions',
    libelleRacine: 'Toutes les fonctions',
    dimension: 'FONCTION',
    ordre: ['FONCTION', 'CHANTIER', 'EQUIPE'],
    ordreAnalytique: ['PAIE'],
    sourcesAnalytique: ['PAIE'],
    vueEffectifParDimension: true,
    introAnalytique: 'Répartition du montant de la paie et de l’effectif payé par fonction, puis évolution mensuelle.',
    periodePaieRecenteFixe: true,
    sansRaccourciCartes: true,
    sansLienEmployes: true,
    lienEmployesPresDuNiveau: true,
    resumeCartesPresDuNiveau: true,
    sansEffectifFichesDansCartes: true,
    afficherQualiteOrphelins: true,
    sansOrphelinsDansCartes: true,
    triCartesPaie: ['masse', 'effectif'],
    route: '/functions',
    permission: 'FUNCTION_READ',
    critereEmployes: (_params, portee) => critereEmployesDe(portee),
    criterePaie: (_params, portee, periode) => criterePaieDe(portee, periode),
    catalogue: {
      filtreActif: (params) => filtreFunctionActif(lireFiltresFunction(params)),
      charger: (params) => {
        const criteres = versCriteresFunction(lireFiltresFunction(params));
        return chargerToutLeReferentiel((page, taille) => functionService.search(criteres, { page, size: taille, sort: 'abreviation,asc' })).pipe(
          map((fonctions) => fonctions.map((fonction) => ({ id: fonction.id, code: null, libelle: fonction.abreviation, detail: fonction.libelle, statut: null })))
        );
      },
      lien: (id) => ['/functions', id]
    }
  };
}
