import { z } from 'zod';

import { SelectOption } from '../../shared/ui/select/select.component';

/**
 * Filtre commun « chantier sur la carte » de tous les écrans qui filtrent par chantier : `true` = chantier affiché sur la
 * carte, `false` = hors carte (ou sans chantier), `null` = tous. Dans l'URL : `?carte=oui` ou `?carte=non`.
 */
export const OPTIONS_SUR_CARTE: SelectOption<boolean>[] = [
  { value: true, label: 'Sur la carte' },
  { value: false, label: 'Hors carte' }
];

export function lireSurCarte(valeur: string | null): boolean | null {
  return valeur === 'oui' ? true : valeur === 'non' ? false : null;
}

export function parametreSurCarte(surCarte: boolean | null): string | null {
  return surCarte === null ? null : surCarte ? 'oui' : 'non';
}

/** Le choix du sélecteur (`null` quand il est vidé). */
export function choixSurCarte(valeur: unknown): boolean | null {
  return typeof valeur === 'boolean' ? valeur : null;
}

/** Le même filtre, pour l'outil de page de l'assistant. */
export const argumentSurCarte = z
  .boolean()
  .nullable()
  .optional()
  .describe('Vrai : chantiers affichés sur la carte ; faux : chantiers hors carte (ou sans chantier) ; null retire le filtre.');
