import type { FrontendToolConfig } from '@copilotkit/angular';
import { z } from 'zod';

import { AUCUN_FILTRE } from '../employee/filtres/employee-filtres';
import { formeFiltresMouvement } from '../mouvement/mouvement-outil-assistant';
import { CycleFiltres } from './cycle.model';

const { nom, cin, fonctionIds, chantierIds, surCarte, equipeIds } = formeFiltresMouvement;

const parametres = z.object({
  nom,
  cin,
  fonctionIds,
  chantierIds,
  surCarte,
  equipeIds,
  reembauches: z.boolean().optional().describe('Vrai : seulement les employés partis puis revenus.'),
  situation: z.enum(['EN_COURS', 'TERMINEE', 'A_VERIFIER']).nullable().optional().describe('Situation de la période ; null = toutes.'),
  datesCnssACompleter: z.boolean().optional().describe('Vrai : seulement les périodes terminées sans début ou sans fin de déclaration CNSS.'),
  reinitialiser: z.boolean().optional().describe('Efface les filtres avant d’appliquer les autres champs.')
});

export type ArgumentsFiltresCycles = z.infer<typeof parametres>;

/** Les filtres résultants : ceux de la page, remplacés champ par champ par ce que l'agent précise. */
export function fusionnerFiltresCycles(courants: CycleFiltres, demande: ArgumentsFiltresCycles): CycleFiltres {
  const base: CycleFiltres = demande.reinitialiser ? { employes: AUCUN_FILTRE, reembauches: false, situation: null, datesCnssACompleter: false } : courants;
  return {
    employes: {
      ...base.employes,
      nomPrenom: demande.nom ?? base.employes.nomPrenom,
      cin: demande.cin ?? base.employes.cin,
      fonctionIds: demande.fonctionIds ?? base.employes.fonctionIds,
      chantierIds: demande.chantierIds ?? base.employes.chantierIds,
      surCarte: demande.surCarte === undefined ? base.employes.surCarte : demande.surCarte,
      equipeIds: demande.equipeIds ?? base.employes.equipeIds
    },
    reembauches: demande.reembauches ?? base.reembauches,
    situation: demande.situation === undefined ? base.situation : demande.situation,
    datesCnssACompleter: demande.datesCnssACompleter ?? base.datesCnssACompleter
  };
}

/** Outil de la page Cycles d'emploi (KAN-339) : l'agent règle les filtres de la page ouverte ; ni navigation, ni lecture, ni écriture. */
export function outilFiltresCycles(courants: () => CycleFiltres, appliquer: (filtres: CycleFiltres) => void): FrontendToolConfig<ArgumentsFiltresCycles> {
  return {
    name: 'cycles_regler_filtres',
    description:
      'Règle les filtres de la page « Cycles d’emploi » actuellement ouverte (nom, CIN, fonctions, chantiers, chantiers sur la carte ou non, équipes, réembauchés seulement, situation, dates CNSS à compléter). ' +
      'À utiliser seulement si l’écran ouvert est celui des cycles d’emploi. Ne change pas de page.',
    parameters: parametres,
    handler: async (demande) => {
      appliquer(fusionnerFiltresCycles(courants(), demande));
      return 'Filtres appliqués à la page des cycles d’emploi.';
    }
  };
}
