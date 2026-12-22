import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

import { mockApi, page as pageDe } from './support/api-mock';

const DROITS = ['EMPLOYEE_READ', 'PAIE_READ', 'CHANTIER_READ', 'EQUIPE_READ', 'FUNCTION_READ'];

const CHANTIERS = [
  { id: 3, code: 'C168', libelle: 'Nador', effectif: 30, actifs: 27 },
  { id: 4, code: 'C059', libelle: 'Voirie', effectif: 10, actifs: 10 }
];
const EQUIPES = [
  { id: 5, code: 'OP', libelle: 'Opérateurs', effectif: 20, actifs: 18 },
  { id: 0, code: null, libelle: 'Orphelins', effectif: 10, actifs: 9 }
];
const FONCTIONS = [{ id: 2, code: null, libelle: 'CH. CAMION', effectif: 1, actifs: 1 }];
const EMPLOYE = {
  id: 9, version: 0, nomPrenom: 'ALAMI Karim', cin: 'AB1234', dateNaissance: '1988-04-12', dateEmbauche: '2019-03-01',
  fonction: { id: 2, abreviation: 'CH. CAMION' }, chantier: { id: 3, code: 'C168' }, equipe: { id: 5, code: 'OP', libelle: 'Opérateurs' }, salaire: null, typeSalaire: null, statut: 'ACTIF'
};

function routes() {
  return {
    'POST /employees/regroupements': (requete: { url: () => string }) =>
      new URL(requete.url()).searchParams.get('dimension') === 'EQUIPE'
        ? EQUIPES
        : new URL(requete.url()).searchParams.get('dimension') === 'FONCTION' ? FONCTIONS : CHANTIERS,
    'POST /employees/analytique': () => ({
      effectif: 40, actifs: 37, inactifs: 3, ageMoyen: 37.4, ancienneteMoyenne: 5.2, embauchesDouzeMois: 6,
      parAge: [{ min: 0, max: 25, effectif: 4 }, { min: 25, max: 35, effectif: 16 }, { min: 55, max: null, effectif: 20 }],
      parAnciennete: [{ min: 0, max: 1, effectif: 6 }, { min: 1, max: null, effectif: 34 }]
    }),
    'GET /paie/periodes': () => [{ periode: '2026-09', nombreBulletins: 40, nombreChantiers: 2, masse: 200000, stc: 1, stcMontant: 5000 }],
    'POST /paie/analytique': () => ({
      periode: '2026-09',
      kpis: { masse: 200000, effectif: 40, coutMoyen: 5000, nombreChantiers: 2, stc: 1, stcMontant: 5000 },
      moisPrecedent: null, parEquipe: [], parFonction: [], tranches: [{ min: 0, max: null, effectif: 40 }], qualite: { sansEquipe: 0, sansObservation: 0 },
      parChantier: [{ id: 3, code: 'C168', libelle: 'Nador', masse: 150000, effectif: 30, stc: 1, stcMontant: 5000 }],
      evolution: [{ periode: '2026-09', masse: 200000, effectif: 40, stc: 1, stcMontant: 5000 }]
    }),
    'POST /paie/effectifs': () => [
      { periode: '2026-08', effectif: 38, entrees: null, sorties: 1, mutations: null },
      { periode: '2026-09', effectif: 40, entrees: 3, sorties: 1, mutations: 2 }
    ],
    'POST /employees/search': () => pageDe([EMPLOYE]),
    'GET /chantiers/3': () => ({ id: 3, code: 'C168', designation: 'Nador', actif: true }),
    'GET /equipes/5': () => ({ id: 5, code: 'OP', libelle: 'Opérateurs', actif: true }),
    'GET /functions/2': () => ({ id: 2, abreviation: 'CH. CAMION', actif: true }),
    'POST /chantiers/search': () => pageDe([]),
    'POST /equipes/search': () => pageDe([]),
    'POST /functions/search': () => pageDe([])
  };
}

test.describe('Employés — Cartes et Analytique', () => {
  test('suit la hiérarchie chantier, équipe, fonction puis ouvre la liste sur le même périmètre', async ({ page }) => {
    await mockApi(page, { username: 'rh', permissions: DROITS }, routes());
    await page.goto('/employees/cartes');

    await expect(page.getByRole('navigation', { name: 'Vue des employés' }).getByRole('link')).toHaveCount(3);
    await page.setViewportSize({ width: 390, height: 844 });
    // Contenu des cartes rendu avant de mesurer : le serveur de développement de la CI charge les données après la navigation.
    await expect(page.getByRole('button', { name: 'Ouvrir C168' })).toBeVisible();
    await expect
      .poll(() => page.evaluate(() => new Promise<number>(resolve => {
        requestAnimationFrame(() => requestAnimationFrame(() => resolve(document.documentElement.scrollWidth)));
      })))
      .toBeLessThanOrEqual(390);
    await page.getByRole('button', { name: 'Ouvrir C168' }).click();
    await expect(page).toHaveURL(/\/employees\/cartes\?chantierIds=3$/);
    await expect(page.getByRole('navigation', { name: /Position dans les employés/ })).toContainText('Chantier C168');
    await expect(page.getByRole('button', { name: 'Ouvrir Orphelins' })).toBeVisible();

    await page.getByRole('button', { name: 'Ouvrir Opérateurs' }).click();
    await expect(page).toHaveURL(/\/employees\/cartes\?chantierIds=3&equipeIds=5$/);
    await page.getByRole('button', { name: 'Ouvrir CH. CAMION' }).click();
    await expect(page).toHaveURL(/\/employees\/cartes\?chantierIds=3&equipeIds=5&fonctionIds=2$/);
    await expect(page.getByRole('link', { name: /ALAMI Karim/ })).toHaveAttribute('href', '/employees/9');
    const accessibilite = await new AxeBuilder({ page }).include('.app-entitys').analyze();
    expect(accessibilite.violations.map((v) => v.id)).toEqual([]);

    // Les onglets de vue gardent le périmètre : la vue Tabulaire reprend les mêmes filtres.
    await page.getByRole('navigation', { name: /Vues? des employés/ }).getByRole('link', { name: 'Tabulaire' }).click();
    await expect(page).toHaveURL(/\/employees\?(?=.*chantierIds=3)(?=.*equipeIds=5)(?=.*fonctionIds=2).*$/);
  });

  test('l’Analytique montre les chiffres clés, les tranches et les mouvements de la paie', async ({ page }) => {
    // Le bloc de la paie (masses, tranches, mouvements) demande la lecture de la rémunération (KAN-338).
    await mockApi(page, { username: 'paie', permissions: [...DROITS, 'EMPLOYEE_PERSONNEL_READ', 'EMPLOYEE_REMUNERATION_READ'] }, routes());
    await page.goto('/employees/analytique');

    await expect(page.getByText('37,4 ans')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Pyramide des âges' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Mouvements mois par mois' })).toBeVisible();
    await expect(page.locator('a.stp-button', { hasText: 'Voir les cartes' })).toBeVisible();
    await page.setViewportSize({ width: 390, height: 844 });
    // Les graphiques se redimensionnent après la fenêtre.
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    const accessibilite = await new AxeBuilder({ page }).include('.app-dashboard').analyze();
    expect(accessibilite.violations.map((v) => v.id)).toEqual([]);
  });
});

test.describe('Employés — en-tête', () => {
  test('les actions ne recouvrent jamais les onglets de vue, quelle que soit la largeur', async ({ page }) => {
    await mockApi(page, { username: 'rh', permissions: [...DROITS, 'EMPLOYEE_CREATE', 'EMPLOYEE_UPDATE', 'EMPLOYEE_IDENTITE_WRITE', 'EMPLOYEE_EMPLOI_WRITE', 'EMPLOYEE_PERSONNEL_READ', 'EMPLOYEE_PERSONNEL_WRITE', 'EMPLOYEE_IMPORT', 'EMPLOYEE_EXPORT'] }, routes());
    await page.goto('/employees');
    // Les exports sont réunis dans le menu « Exporter » (KAN-346).
    await page.getByRole('button', { name: 'Exporter' }).click();
    await expect(page.getByRole('menuitem', { name: 'Mouvements du mois (PDF)' })).toBeVisible();
    await page.keyboard.press('Escape');
    for (const largeur of [1500, 1024, 900, 800]) {
      await page.setViewportSize({ width: largeur, height: 800 });
      // Chaque onglet et le titre comparés à chaque bouton d'action : le conteneur des onglets peut se réduire à rien
      // pendant que ses onglets débordent, comparer les conteneurs ne verrait pas le recouvrement.
      const boites = await page.evaluate(() => {
        const boites = (selecteur: string) => Array.from(document.querySelectorAll(selecteur)).map((e) => e.getBoundingClientRect().toJSON() as DOMRect);
        return {
          actions: boites('.app-vues__actions button'),
          entete: boites('.app-vues__header h1, app-vue-switcher a'),
          debordement: document.documentElement.scrollWidth - document.documentElement.clientWidth
        };
      });
      const chevauche = (a: DOMRect, b: DOMRect) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      expect(boites.actions.length, `${largeur} px`).toBeGreaterThan(0);
      expect(boites.actions.some((action) => boites.entete.some((element) => chevauche(action, element))), `${largeur} px`).toBe(false);
      expect(boites.debordement, `${largeur} px`).toBeLessThanOrEqual(0);
      // Le titre et les onglets restent sur la même ligne, posés sur le filet.
      const bas = boites.entete.map((element) => element.bottom);
      expect(Math.max(...bas) - Math.min(...bas), `${largeur} px`).toBeLessThan(12);
    }
  });
});
