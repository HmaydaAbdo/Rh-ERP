import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { mockApi } from './support/api-mock';

/**
 * Parcours Paie de l'interface « le Registre » (KAN-361) : trouver un bulletin, le lire, agir, revenir là où l'on était. Les nombres de
 * gestes sont ceux promis au propriétaire ; un geste de plus fait échouer le test. Données fictives.
 */

const LECTURE = ['PAIE_READ', 'CHANTIER_READ', 'EQUIPE_READ', 'FUNCTION_READ'];
const GESTION = [...LECTURE, 'PAIE_WRITE', 'PAIE_DELETE', 'PAIE_IMPORT', 'PAIE_EXPORT', 'EMPLOYEE_READ', 'EMPLOYEE_UPDATE', 'AUDIT_READ'];
const BULLETINS = Array.from({ length: 45 }, (_, i) => ({
  id: i + 1, version: 0, employee: { id: 100 + i, nomPrenom: `FICTIF ${String(i + 1).padStart(2, '0')}`, cin: `ZZ${900000 + i}` },
  fonction: { id: 2, abreviation: 'MACON' }, chantier: { id: 3, code: 'C901', designation: 'Route fictive' }, equipe: null, periode: '2026-11',
  nombreJoursTravailles: 26, joursRecuperationOuvrable: 0, joursRecuperationDimanche: null, salaireMensuel: i === 3 ? 0 : 4200, primeRoulageOrdinaire: 300,
  primeRoulageDimanche: null, salaireTotal: 4500, observation: null
}));

async function ouvrir(page: Page, permissions: string[], url: string) {
  const vide = { content: [], page: { size: 20, number: 0, totalElements: 0, totalPages: 1 } };
  const mock = await mockApi(page, { username: 'paie', permissions }, {
    'POST /paie/search': (requete) => {
      const params = new URL(requete.url()).searchParams;
      const taille = Number(params.get('size') ?? 20);
      const numero = Number(params.get('page') ?? 0);
      return {
        content: BULLETINS.slice(numero * taille, (numero + 1) * taille),
        page: { size: taille, number: numero, totalElements: BULLETINS.length, totalPages: Math.ceil(BULLETINS.length / taille) }
      };
    },
    'GET /paie/periodes': () => [{ periode: '2026-11', nombreBulletins: 45, nombreChantiers: 1, masse: 202500, stc: 0, stcMontant: 0 }],
    'GET /paie/materiel': () => [],
    'GET /paie/materiel/valeurs': () => [],
    'GET /paie/*': (requete) => BULLETINS.find((b) => b.id === Number(new URL(requete.url()).pathname.split('/').pop())),
    'POST /paie/options/chantiers': () => vide,
    'POST /paie/options/equipes': () => vide,
    'POST /chantiers/search': () => vide,
    'POST /equipes/search': () => vide,
    'POST /functions/search': () => vide
  });
  await page.goto(url);
  return mock;
}

test('retrouve la liste telle qu’on l’a quittée : mois et page', async ({ page }) => {
  await ouvrir(page, GESTION, '/paie?periode=2026-11');
  await page.getByRole('button', { name: 'Page suivante' }).click();
  await expect(page).toHaveURL(/page=2/);

  await page.getByRole('link', { name: 'FICTIF 21', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'FICTIF 21, novembre 2026' })).toBeVisible();
  await page.getByRole('main').getByRole('link', { name: 'Paie', exact: true }).click();

  await expect(page).toHaveURL(/\/paie\?(?=.*periode=2026-11)(?=.*page=2)/);
  await expect(page.getByRole('link', { name: 'FICTIF 21', exact: true })).toBeVisible();
});

test('un seul champ cherche par nom et par CIN', async ({ page }) => {
  const mock = await ouvrir(page, GESTION, '/paie');
  await page.getByRole('textbox', { name: 'Nom ou CIN' }).fill('fictif ZZ900003');

  await expect.poll(() => (mock.bodies['POST /paie/search'] ?? []).at(-1)).toMatchObject({ nomPrenom: 'fictif', cin: 'ZZ900003' });
  await page.getByRole('button', { name: 'Réinitialiser' }).click();
  await expect(page.getByRole('textbox', { name: 'Nom ou CIN' })).toHaveValue('');
  await expect(page).toHaveURL(/\/paie$/);
});

test('ouvre les actions d’un bulletin au clavier, et la suppression demande une confirmation', async ({ page }) => {
  await ouvrir(page, GESTION, '/paie');
  await page.getByRole('button', { name: 'Actions pour FICTIF 03, novembre 2026' }).press('Enter');
  await expect(page.getByRole('menuitem')).toHaveText(['Voir le bulletin', 'Modifier', 'Supprimer']);
  await page.getByRole('menuitem', { name: 'Supprimer' }).click();

  const dialogue = page.getByRole('alertdialog').or(page.getByRole('dialog'));
  await expect(dialogue).toContainText('FICTIF 03 (novembre 2026)');
  await dialogue.getByRole('button', { name: 'Annuler' }).click();
  await expect(page.getByRole('link', { name: 'FICTIF 03', exact: true })).toBeVisible();
});

test('un salaire à 0 avec un versement est « Payé hors paie », dans la liste et le bulletin', async ({ page }) => {
  await ouvrir(page, GESTION, '/paie');
  await expect(page.getByRole('row', { name: /FICTIF 04/ })).toContainText('Payé hors paie');
  await expect(page.getByRole('row', { name: /FICTIF 05/ })).not.toContainText('Payé hors paie');
  await page.getByRole('link', { name: 'FICTIF 04', exact: true }).click();
  await expect(page.getByRole('main')).toContainText('Payé hors paie');
});

test('annuler une modification ramène au bulletin', async ({ page }) => {
  await ouvrir(page, GESTION, '/paie/3');
  await page.getByRole('link', { name: 'Modifier' }).click();
  await expect(page).toHaveURL(/\/paie\/3\/edit$/);
  await page.getByRole('link', { name: 'Annuler' }).click();
  await expect(page).toHaveURL(/\/paie\/3$/);
});

test('un compte en lecture seule ne voit aucune action, et la création lui est refusée', async ({ page }) => {
  await ouvrir(page, LECTURE, '/paie');
  await expect(page.getByRole('link', { name: 'FICTIF 01', exact: true })).toBeVisible();
  for (const nom of ['Nouveau bulletin', 'Importer', 'Exporter']) {
    await expect(page.getByRole('button', { name: nom, exact: true })).toHaveCount(0);
  }
  await page.getByRole('button', { name: 'Actions pour FICTIF 01, novembre 2026' }).click();
  await expect(page.getByRole('menuitem')).toHaveText(['Voir le bulletin']);

  await page.goto('/paie/new');
  await expect(page).toHaveURL(/\/acces-refuse$/);
});

test('sans droit sur la paie, la liste et un bulletin sont refusés', async ({ page }) => {
  for (const url of ['/paie', '/paie/3']) {
    await ouvrir(page, ['EMPLOYEE_READ'], url);
    await expect(page).toHaveURL(/\/acces-refuse$/);
  }
});

// Un test par écran et par largeur : réunis, les trois écrans et leurs six analyses axe dépassaient 30 s en CI.
const ECRANS = [['liste', '/paie?periode=2026-11', 'Paie'], ['bulletin', '/paie/2', 'FICTIF 02, novembre 2026'], ['formulaire', '/paie/new', 'Nouveau bulletin de paie']] as const;
for (const [largeur, hauteur] of [[375, 812], [768, 1024], [1280, 800], [1440, 900]] as const) {
  for (const [ecran, url, titre] of ECRANS) {
    test(`${ecran} : tient dans ${largeur} px, de jour et de nuit, sans violation d’accessibilité`, async ({ page }) => {
      await page.setViewportSize({ width: largeur, height: hauteur });
      await ouvrir(page, GESTION, url);
      await expect(page.getByRole('heading', { level: 1, name: titre })).toBeVisible();
      if (ecran === 'liste') await expect(page.getByRole('link', { name: 'FICTIF 02' })).toBeVisible();
      for (const theme of ['light', 'dark']) {
        await page.evaluate((valeur) => document.documentElement.setAttribute('data-theme', valeur), theme);
        await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
        const resultat = await new AxeBuilder({ page }).analyze();
        expect(resultat.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`), theme).toEqual([]);
      }
    });
  }
}
