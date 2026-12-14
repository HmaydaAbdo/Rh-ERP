import type { FrontendToolConfig } from '@copilotkit/angular';
import { z } from 'zod';

import { FunctionFiltres } from './function-filtres';

const parametres = z.object({
  recherche: z
    .string()
    .max(255)
    .describe(
      'Texte cherché dans l’abréviation ou le libellé de la fonction ; chaîne vide pour retirer le filtre.',
    ),
});

export type ArgumentsFiltresFonctions = z.infer<typeof parametres>;

/** Outil de la page des fonctions (KAN-270) : l'agent règle le filtre de la page ouverte, comme la barre ; ni navigation, ni lecture, ni écriture. */
export function outilFiltresFonctions(
  appliquer: (filtres: FunctionFiltres) => void,
): FrontendToolConfig<ArgumentsFiltresFonctions> {
  return {
    name: 'fonctions_regler_filtres',
    description:
      'Règle le filtre de la page « Fonctions » actuellement ouverte (abréviation ou libellé). À utiliser seulement si l’écran ouvert est la liste des fonctions. Ne change pas de page.',
    parameters: parametres,
    handler: async ({ recherche }) => {
      appliquer({ recherche });
      return 'Filtre appliqué à la page des fonctions.';
    },
  };
}
