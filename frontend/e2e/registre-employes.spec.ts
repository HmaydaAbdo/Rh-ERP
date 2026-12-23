import AxeBuilder from '@axe-core/playwright';
import { expect, Page, test } from '@playwright/test';

import { mockApi } from './support/api-mock';

/**
 * Parcours Employés de l'interface « le Registre » (KAN-360) : trouver, consulter, agir, revenir là où l'on était. Les nombres de gestes sont
 * ceux promis au propriétaire ; un geste de plus fait échouer le test. Données fictives.
 */

const LECTURE = ['EMPLOYEE_READ', 'PAIE_READ', 'CHANTIER_READ', 'EQUIPE_READ', 'FUNCTION_READ'];
const GESTION = [...LECTURE, 'EMPLOYEE_CREATE', 'EMPLOYEE_UPDATE', 'EMPLOYEE_DELETE', 'EMPLOYEE_SORTIE', 'EMPLOYEE_REMUNERATION_READ'];
const EMPLOYES = Array.from({ length: 45 }, (_, i) => ({
  id: i + 1, version: 0, nomPrenom: `FICTIF ${String(i + 1).padStart(2, '0')}`, cin: `ZZ${900000 + i}`, dateNaissance: '1988-04-12', dateEmbauche: '2019-03-01',
  fonction: { id: 2, abreviation: 'MACON' }, chantier: { id: 3, code: 'C901' }, equipe: null, salaire: i === 1 ? null : 4200, typeSalaire: i === 1 ? null : 'MENSUEL',
  statut: 'ACTIF'
}));

async function ouvrir(page: Page, permissions: string[], url: string) {
  const vide = { content: [], page: { size: 20, number: 0, totalElements: 0, totalPages: 1 } };
  const mock = await mockApi(page, { username: 'rh', permissions }, {
    'POST /employees/search': (requete) => {
      const params = new URL(requete.url()).searchParams;
      const taille = Number(params.get('size') ?? 20);
      const numero = Number(params.get('page') ?? 0);
      return {
        content: EMPLOYES.slice(numero * taille, (numero + 1) * taille),
        page: { size: taille, number: numero, totalElements: EMPLOYES.length, totalPages: Math.ceil(EMPLOYES.length / taille) }
      };
    },
    'GET /employees/*': (requete) => EMPLOYES.find((e) => e.id === Number(new URL(requete.url()).pathname.split('/').pop())),
    'GET /employees/*/periodes': () => [],
    'GET /paie/employes/*/parcours': () => ({ mois: [] }),
    'GET /paie/periodes': () => [],
    'POST /paie/search': () => vide,
    'POST /chantiers/search': () => vide,
    'POST /equipes/search': () => vide,
    'POST /functions/search': () => vide
  });
  await page.goto(url);
  return mock;
}

test('retrouve la liste telle qu’on l’a quittée : page et filtres', async ({ page }) => {
  await ouvrir(page, GESTION, '/employees?statut=ACTIF');
  await page.getByRole('button', { name: 'Page suivante' }).click();
  await expect(page).toHaveURL(/page=2/);

  await page.getByRole('link', { name: 'FICTIF 21', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1, name: /FICTIF 21/ })).toBeVisible();
  await page.getByRole('link', { name: 'Employés' }).last().click();

  await expect(page).toHaveURL(/\/employees\?(?=.*statut=ACTIF)(?=.*page=2)/);
  await expect(page.getByRole('link', { name: 'FICTIF 21', exact: true })).toBeVisible();
});

test('montre les nouvelles colonnes et retient celles qu’on masque, même après un rechargement', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await ouvrir(page, [...GESTION, 'EMPLOYEE_PERSONNEL_READ', 'EMPLOYEE_CNSS_READ', 'EMPLOYEE_SORTIE_READ'], '/employees');
  const choix = page.getByRole('combobox', { name: 'Choisir les colonnes visibles' });
  await expect(choix).toHaveValue('Colonnes (16)');

  await choix.click();
  await expect(page.getByRole('listbox').getByText('Emploi', { exact: true })).toBeVisible();
  await page.getByRole('option', { name: 'CIN', exact: true }).click();
  await page.keyboard.press('Escape');
  await expect(choix).toHaveValue('Colonnes (15)');

  await page.reload();
  await expect(choix).toHaveValue('Colonnes (15)');
  await expect(page.getByRole('columnheader', { name: 'Statut' })).toBeVisible();
  await expect(page.getByRole('columnheader', { name: 'CIN', exact: true })).toHaveCount(0);
  await expect(page.getByRole('columnheader', { name: 'Paiement' })).toBeVisible();
});

test('ouvre la sortie d’un employé en deux clics, et montre ce qui va changer', async ({ page }) => {
  await ouvrir(page, GESTION, '/employees');

  await page.getByRole('button', { name: 'Actions pour FICTIF 03' }).click();
  await page.getByRole('menuitem', { name: 'Enregistrer une sortie' }).click();

  const dialogue = page.getByRole('dialog', { name: 'Sortie de l’employé' });
  await expect(dialogue).toContainText('Sans chantier');
  await expect(dialogue.getByRole('button', { name: 'Enregistrer la sortie' })).toBeDisabled();
});

test('va de la paie à une fiche au clavier seul', async ({ page }) => {
  await ouvrir(page, GESTION, '/paie');
  const champ = page.getByRole('combobox', { name: 'Rechercher dans l’application' });
  await expect(champ).toBeVisible();

  await page.keyboard.press('Alt+r');
  await expect(champ).toBeFocused();
  await page.keyboard.type('fictif');
  await expect(page.getByRole('option', { name: /FICTIF 01/ })).toBeVisible();
  // Le premier résultat est déjà choisi : Entrée l'ouvre.
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/employees\/1$/);

  // Les onglets : une flèche suffit, et l'adresse suit.
  await page.getByRole('tab', { name: 'Résumé' }).focus();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('tab', { name: 'Paie' })).toBeFocused();
});

test('un compte en lecture seule ne voit aucune action, et la création lui est refusée', async ({ page }) => {
  await ouvrir(page, LECTURE, '/employees');
  await expect(page.getByRole('link', { name: 'FICTIF 01', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Nouvel employé' })).toHaveCount(0);

  await page.getByRole('button', { name: 'Actions pour FICTIF 01' }).click();
  await expect(page.getByRole('menuitem')).toHaveText(['Voir la fiche']);

  await page.goto('/employees/new');
  await expect(page).toHaveURL(/\/acces-refuse$/);
});

// Un test par écran et par largeur : réunis, les deux écrans et leurs quatre analyses axe approchent les 30 s sur une machine lente.
const ECRANS = [['liste', '/employees', 'link'], ['fiche', '/employees/2', 'heading']] as const;
for (const [largeur, hauteur] of [[375, 812], [768, 1024], [1280, 800], [1440, 900]] as const) {
  for (const [ecran, url, role] of ECRANS) {
    test(`${ecran} : tient dans ${largeur} px, de jour et de nuit, sans violation d’accessibilité`, async ({ page }) => {
      await page.setViewportSize({ width: largeur, height: hauteur });
      await ouvrir(page, GESTION, url);
      await expect(page.getByRole(role, { name: 'FICTIF 02' }).first()).toBeVisible();
      for (const theme of ['light', 'dark']) {
        await page.evaluate((valeur) => document.documentElement.setAttribute('data-theme', valeur), theme);
        await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
        const resultat = await new AxeBuilder({ page }).analyze();
        expect(resultat.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(' | ')}`), theme).toEqual([]);
      }
    });
  }
}
