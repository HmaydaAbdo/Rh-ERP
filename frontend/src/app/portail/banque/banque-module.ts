import { map } from 'rxjs';

import { critereEmployesDe, criterePaieDe } from '../perimetre/perimetre';
import { chargerToutLeReferentiel, ModulePerimetre } from '../perimetre/perimetre-module';
import { filtreBanqueActif, lireFiltresBanque, versCriteresBanque } from './filtres/banque-filtres';
import { BanqueService } from './services/banque.service';

/**
 * Ce que le module Banques apporte aux vues Cartes et Analytique partagées (voir `portail/perimetre/`). Les chiffres
 * viennent des fiches Employé (effectif domicilié par banque, puis par chantier et par équipe) : la paie ne porte pas la
 * banque, elle n'est donc jamais interrogée ici.
 */
export function moduleBanque(banqueService: BanqueService): ModulePerimetre {
  return {
    cle: 'banque',
    libellePluriel: 'banques',
    libelleRacine: 'Toutes les banques',
    dimension: 'BANQUE',
    ordre: ['BANQUE', 'CHANTIER', 'EQUIPE'],
    ordreAnalytique: ['EMPLOYEE'],
    sourcesAnalytique: ['EMPLOYEE'],
    cartesFichesSeules: true,
    introAnalytique: 'Répartition des employés domiciliés par banque, puis par chantier et par équipe.',
    route: '/banks',
    permission: 'BANQUE_READ',
    // Les employés domiciliés seulement : l'analyse des banques ne compte pas les fiches sans banque (2026-12-18).
    critereEmployes: (_params, portee) => ({ ...critereEmployesDe(portee), ribManquant: false }),
    criterePaie: (_params, portee, periode) => criterePaieDe(portee, periode),
    catalogue: {
      filtreActif: (params) => filtreBanqueActif(lireFiltresBanque(params)),
      charger: (params) => {
        const criteres = versCriteresBanque(lireFiltresBanque(params));
        return chargerToutLeReferentiel((page, taille) => banqueService.search(criteres, { page, size: taille, sort: 'sigle,asc' })).pipe(
          map((banques) => banques.map((banque) => ({ id: banque.id, code: banque.sigle, libelle: banque.nom, detail: null, statut: null })))
        );
      },
      lien: (id) => ['/banks', id]
    }
  };
}
