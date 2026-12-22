import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { mockApi } from './support/api-mock';

const EMPLOYE = {
  id: 9, version: 2, nomPrenom: 'ALAMI Karim', cin: 'AB1234', dateNaissance: '1988-04-12', dateEmbauche: '2026-03-01',
  fonction: { id: 2, abreviation: 'CH. CAMION' }, chantier: { id: 3, code: 'C168' }, equipe: null, salaire: null, typeSalaire: null, statut: 'ACTIF'
};
const PERIODES = [
  { numero: 1, dateEmbauche: '2024-01-02', sortie: '2025-06', motif: 'STC', enCours: false, dureeMois: 17, chantier: 'C57' },
  { numero: 2, dateEmbauche: '2026-03-01', sortie: null, motif: null, enCours: true, dureeMois: 9, chantier: 'C168' }
];
const VIDE = () => ({ content: [], totalElements: 0 });
const REFERENTIELS = { 'POST /functions/search': VIDE, 'POST /chantiers/search': VIDE, 'POST /equipes/search': VIDE };
const CYCLES = [
  ...PERIODES.map((periode) => ({ ...periode, employeId: 9, nomPrenom: 'ALAMI Karim', cin: 'AB1234', nombrePeriodes: 2, chantierId: periode.chantier === 'C57' ? 2 : 3, equipeId: null, equipe: null, fonctionId: 2, fonction: 'CH. CAMION' })),
  { numero: 1, dateEmbauche: null, sortie: null, motif: null, enCours: true, dureeMois: null, chantier: 'C58', employeId: 7, nomPrenom: 'BENANI Zineb', cin: 'CD5678', nombrePeriodes: 1, chantierId: 4, equipeId: 1, equipe: 'Gros œuvre', fonctionId: 5, fonction: 'Maçon' }
];

async function axeDansLesDeuxThemes(page: Page): Promise<void> {
  for (const theme of ['light', 'dark'] as const) {
    await page.emulateMedia({ colorScheme: theme });
    await page.evaluate((valeur) => document.documentElement.setAttribute('data-theme', valeur), theme);
    // Les couleurs changent par transition : axe doit lire l'état final, pas un mélange des deux thèmes.
    await page.waitForFunction(() => document.getAnimations().every((animation) => animation.playState !== 'running'));
    expect((await new AxeBuilder({ page }).analyze()).violations.map((violation) => `${violation.id} : ${violation.nodes.map((n) => n.html + ' ' + n.any.map((a) => a.message).join()).join(' | ')}`), `axe ${theme}`).toEqual([]);
  }
}

async function capture(page: Page, nom: string): Promise<void> {
  const dossier = process.env['E2E_CAPTURES'];
  if (dossier) {
    await page.waitForFunction(() => document.getAnimations().every((animation) => animation.playState !== 'running'));
    await page.screenshot({ path: `${dossier}/${nom}.png`, fullPage: true });
  }
}

test('Cycles d’emploi : les trois vues, filtres dans l’URL, export, axe', async ({ page }) => {
  test.slow(); // trois vues, six analyses axe (deux thèmes) et trois captures : plus de 30 s sous charge
  const mock = await mockApi(page, { username: 'rh', permissions: ['EMPLOYEE_READ', 'CYCLE_READ', 'CYCLE_EXPORT'] }, {
    'POST /employees/cycles': () => CYCLES,
    ...REFERENTIELS
  });
  await page.goto('/cycles');

  await expect(page.getByRole('heading', { level: 1, name: 'Cycles d’emploi' })).toBeVisible();
  await expect(page.getByRole('status').filter({ hasText: '3 périodes, 2 employés' })).toBeVisible();
  await expect(page.getByRole('gridcell', { name: 'À vérifier' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Exporter en Excel' })).toBeVisible();
  await page.getByRole('checkbox', { name: 'Réembauchés seulement' }).check();
  await expect(page).toHaveURL(/\/cycles\?reembauches=true$/);
  await expect.poll(() => mock.calls.filter((appel) => appel === 'POST /employees/cycles').length).toBe(2);
  await capture(page, 'cycles');
  await axeDansLesDeuxThemes(page);

  const vues = page.getByRole('navigation', { name: 'Vues des cycles d’emploi' });
  await vues.getByRole('link', { name: 'Cartes' }).click();
  await expect(page).toHaveURL(/\/cycles\/cartes\?reembauches=true$/);
  await expect(page.getByRole('status').filter({ hasText: '3 périodes · 3 groupes' })).toBeVisible();
  await capture(page, 'cycles-cartes');
  await axeDansLesDeuxThemes(page);

  await vues.getByRole('link', { name: 'Analytique' }).click();
  await expect(page.getByRole('region', { name: 'Chiffres des périodes' })).toContainText('Durée moyenne');
  await expect(page.getByRole('heading', { name: 'Répartition par chantier' })).toBeVisible();
  await capture(page, 'cycles-analytique');
  await axeDansLesDeuxThemes(page);
  // Changer d'onglet ne recharge pas la liste.
  expect(mock.calls.filter((appel) => appel === 'POST /employees/cycles').length).toBe(2);
});

test('Fiche employé : les périodes d’emploi, la plus récente d’abord', async ({ page }) => {
  await mockApi(page, { username: 'rh', permissions: ['EMPLOYEE_READ'] }, {
    'GET /employees/9': () => EMPLOYE,
    'GET /employees/9/periodes': () => PERIODES,
    ...REFERENTIELS
  });
  await page.goto('/employees/9');
  await page.getByRole('tab', { name: 'Périodes d’emploi' }).click();
  await expect(page).toHaveURL(/onglet=periodes/);

  const section = page.getByRole('region', { name: 'Périodes d’emploi' });
  await expect(section.locator('dt').first()).toContainText('Période 2');
  await expect(section).toContainText('Depuis le 02/01/2024');
  await expect(section).toContainText('Sortie en juin 2025');
  await capture(page, 'fiche-periodes');
  await axeDansLesDeuxThemes(page);
});
