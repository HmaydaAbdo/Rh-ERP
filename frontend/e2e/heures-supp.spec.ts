import { expect, test } from '@playwright/test';

import { mockApi, page as pageDe } from './support/api-mock';

const ligne = {
  id: 1, version: 0, employeeId: 7, nomPrenom: 'Salma Alaoui', cin: 'AB123', fonction: 'Chauffeur', chantierId: 4,
  codeChantier: 'C4', chantier: 'Site', periode: '2026-10', salaireReferenceDh: 4000,
  typeSalaireReference: 'MENSUEL', salaireHoraireDh: 15, heuresSupplementaires: 2, montantDh: 30,
  stcOuSortie: false, stcDh: 0, forfaitDh: 100, netAPayerDh: 130
};

const permissions = ['HEURES_SUP_READ', 'HEURES_SUP_IMPORT', 'HEURES_SUP_DELETE', 'HEURES_SUP_PURGE', 'PAIE_READ', 'EMPLOYEE_READ', 'CHANTIER_READ', 'EQUIPE_READ', 'FUNCTION_READ'];

test('la liste filtrée affiche les champs métier et le total', async ({ page }) => {
  const api = await mockApi(page, { username: 'rh', permissions }, {
    'POST /heures-supp/search': () => pageDe([ligne]),
    'POST /heures-supp/analytique': () => ({ periode: '2026-10', indicateurs: { employes: 1, lignesHeures: 1, heures: 2, montantDh: 30, stcDh: 0, forfaitDh: 100, netAPayerDh: 130 }, parChantier: [], parEquipe: [], parFonction: [], definitions: {} }),
    'GET /heures-supp/periodes': () => ['2026-10']
  });

  await page.goto('/heures-supp?periode=2026-10&cin=AB123&nom=Salma');
  await expect(page.getByRole('heading', { name: 'Heures sup.' })).toBeVisible();
  await expect(page.getByText('AB123', { exact: true })).toBeVisible();
  await expect(page.getByText(/15 DH\/h/)).toBeVisible();
  await expect(page.getByText(/130 DH/).first()).toBeVisible();
  await expect(page.locator('.app-table-bar__summary')).toContainText('Net à payer');
  const presentation = await page.evaluate(() => {
    const filtres = document.querySelector('form.app-toolbar[aria-label="Filtres des heures supplémentaires"]');
    const tops = filtres ? Array.from(filtres.children).filter((element) => getComputedStyle(element).display !== 'none').map((element) => Math.round(element.getBoundingClientRect().top)) : [];
    const actions = document.querySelector<HTMLElement>('.app-vues__actions');
    return { lignesFiltres: new Set(tops).size, espaceActions: actions ? Number.parseFloat(getComputedStyle(actions).columnGap) : 0 };
  });
  expect(presentation.lignesFiltres).toBe(1);
  expect(presentation.espaceActions).toBeGreaterThan(0);
  expect(api.calls).toContain('POST /heures-supp/search');
  expect(api.bodies['POST /heures-supp/search']?.[0]).toMatchObject({ periode: '2026-10', cin: 'AB123', nomPrenom: 'Salma' });

  await page.setViewportSize({ width: 390, height: 844 });
  // La colonne d'actions du tableau se replie après le redimensionnement.
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  const diagnostic = await page.evaluate(() => ({
    debordement: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    elements: Array.from(document.querySelectorAll<HTMLElement>('body *')).map((element) => ({
      tag: element.tagName, classe: typeof element.className === 'string' ? element.className : '',
      texte: element.innerText?.slice(0, 40), droite: Math.round(element.getBoundingClientRect().right), largeur: Math.round(element.getBoundingClientRect().width)
    })).filter((element) => element.droite > document.documentElement.clientWidth + 1).slice(0, 12)
  }));
  expect(diagnostic.debordement, JSON.stringify(diagnostic.elements)).toBeLessThanOrEqual(0);
});

test('l’écran de modification présente les données historiques et enregistre sur son parcours dédié', async ({ page }) => {
  const api = await mockApi(page, { username: 'rh', permissions }, {
    'GET /heures-supp/1': () => ligne,
    'PUT /heures-supp/1': () => ({ ...ligne, heuresSupplementaires: 3, montantDh: 46, netAPayerDh: 146 })
  });

  await page.goto('/heures-supp/1/edit');
  await expect(page.getByRole('heading', { name: 'Modifier la ligne d’heures supplémentaires' })).toBeVisible();
  await expect(page.getByText('AB123', { exact: true })).toBeVisible();
  await expect(page.getByText(/15 DH\/h/)).toBeVisible();
  await page.getByLabel('Heures supplémentaires (P/H)').fill('3');
  await page.getByRole('button', { name: 'Enregistrer' }).click();
  await expect(page).toHaveURL(/\/heures-supp\?periode=2026-10/);
  expect(api.bodies['PUT /heures-supp/1']?.[0]).toMatchObject({ version: 0, heuresSupplementaires: 3, forfaitDh: 100 });
});

test('la purge mensuelle utilise le dialogue partagé et confirme le nombre exact', async ({ page }) => {
  const api = await mockApi(page, { username: 'rh', permissions }, {
    'POST /heures-supp/search': () => pageDe([ligne]),
    'POST /heures-supp/analytique': () => ({ periode: '2026-10', indicateurs: { employes: 1, lignesHeures: 1, heures: 2, montantDh: 30, stcDh: 0, forfaitDh: 100, netAPayerDh: 130 }, parChantier: [], parEquipe: [], parFonction: [], definitions: {} }),
    'GET /heures-supp/periodes': () => ['2026-10'],
    'POST /heures-supp/suppression-mois': () => 1
  });

  await page.goto('/heures-supp?periode=2026-10');
  await page.getByRole('button', { name: 'Supprimer tout le mois 2026-10' }).click();
  await expect(page.getByRole('dialog', { name: 'Supprimer toutes les lignes du mois 2026-10 ?' })).toBeVisible();
  await page.getByLabel('Confirmer le nombre de lignes à supprimer').fill('1');
  await page.getByRole('button', { name: 'Confirmer la suppression' }).click();
  await expect.poll(() => api.bodies['POST /heures-supp/suppression-mois']?.[0]).toEqual({ periode: '2026-10', nombreAttendu: 1 });
});

test('les vues Cartes et Analytique affichent les heures supplémentaires et suivent les filtres', async ({ page }) => {
  const groupe = { id: 4, code: 'C4', libelle: 'Site', lignesHeures: 1, effectif: 1, heures: 2, montantDh: 30, stcDh: 0, forfaitDh: 100, netAPayerDh: 130 };
  const api = await mockApi(page, { username: 'rh', permissions }, {
    'POST /heures-supp/analytique': () => ({ periode: '2026-10', indicateurs: { employes: 1, lignesHeures: 1, heures: 2, montantDh: 30, stcDh: 0, forfaitDh: 100, netAPayerDh: 130 }, parChantier: [groupe], parEquipe: [groupe], parFonction: [groupe], definitions: {} }),
    'GET /heures-supp/periodes': () => ['2026-10']
  });

  await page.goto('/heures-supp/cartes?periode=2026-10&cin=AB123');
  await expect(page.getByText('Aucune donnée n’est disponible pour votre compte.')).toHaveCount(0);
  await expect(page.getByText('C4', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Exporter', exact: true })).toBeVisible();

  await page.goto('/heures-supp/analytique?periode=2026-10&cin=AB123');
  await expect(page.getByRole('heading', { name: 'Analyse des heures supplémentaires' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Exporter', exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Répartition par chantier' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Exporter en Excel' })).toBeEnabled();
  await expect(page.getByRole('button', { name: 'Exporter en PDF' })).toBeEnabled();
  await expect(page.getByRole('button', { name: /Importer/ }).first()).toBeVisible();
  await expect(page.getByText(/130 DH/).first()).toBeVisible();
  expect(api.bodies['POST /heures-supp/analytique']?.at(-1)).toMatchObject({ periode: '2026-10', cin: 'AB123' });
});

test('sans mois dans l’URL, Cartes et Analytique prennent le dernier mois d’heures supplémentaires', async ({ page }) => {
  const groupe = { id: 4, code: 'C4', libelle: 'Site', lignesHeures: 1, effectif: 1, heures: 2, montantDh: 30, stcDh: 0, forfaitDh: 100, netAPayerDh: 130 };
  const mois = { id: 202610, code: '2026-10', libelle: '2026-10', nombreLignes: 1, lignesHeures: 1, effectif: 1, heures: 2, montantDh: 30, stcDh: 0, forfaitDh: 100, netAPayerDh: 130 };
  const api = await mockApi(page, { username: 'rh', permissions }, {
    'POST /heures-supp/analytique': () => ({ periode: '2026-10', indicateurs: { employes: 1, lignesHeures: 1, heures: 2, montantDh: 30, stcDh: 0, forfaitDh: 100, netAPayerDh: 130 }, parPeriode: [mois], parChantier: [groupe], parEquipe: [groupe], parFonction: [groupe], definitions: {} }),
    'GET /heures-supp/periodes': () => ['2026-10', '2026-09']
  });

  await page.goto('/heures-supp/cartes');
  await page.getByRole('button', { name: /Ouvrir.*octobre 2026/i }).click();
  await expect(page.getByText('C4', { exact: true })).toBeVisible();
  expect(api.bodies['POST /heures-supp/analytique']?.at(-1)).toMatchObject({ periode: '2026-10' });

  await page.goto('/heures-supp/analytique');
  await expect(page.getByRole('heading', { name: 'Analyse des heures supplémentaires' })).toBeVisible();
  await expect(page.getByText(/130 DH/).first()).toBeVisible();
  expect(api.bodies['POST /heures-supp/analytique']?.at(-1)).toMatchObject({ periode: '2026-10' });
});

test('l’import demande une réponse pour chaque employé déjà présent sur un autre chantier', async ({ page }) => {
  const cumulMois = { deja: [{ chantierId: 5, codeChantier: 'C5', heures: 10, netAPayerDh: 200 }],
    aAjouter: { chantierId: 4, codeChantier: 'C4', heures: 5, netAPayerDh: 100 }, heures: 15, netAPayerDh: 300 };
  const analysee = (numeroLigne: number, cin: string, nomPrenom: string) => ({ numeroLigne, cin, nomPrenom, fonction: 'Chauffeur', employeId: numeroLigne,
    nomFichier: nomPrenom, fonctionFichier: null, identiteEcart: false, fonctionEcart: false, forfaitSeul: false, heuresSupplementaires: 5, salaireHoraireDh: 20,
    montantDh: 100, stcOuSortie: false, stcDh: 0, forfaitDh: null, netAPayerDh: 100, salaireACompleter: false, cumulMois, erreurs: [] });
  const chantier = { id: 4, code: 'C4', designation: 'Site', nom: null, actif: true };
  const api = await mockApi(page, { username: 'rh', permissions }, {
    'GET /paie/periodes': () => [{ periode: '2026-10' }],
    'GET /chantiers': () => pageDe([chantier]),
    'POST /chantiers/search': () => pageDe([chantier]),
    'GET /chantiers/4': () => chantier,
    'POST /employees/search': () => pageDe([]),
    'GET /heures-supp/import/prerequis': () => ({ periode: '2026-10', chantierId: 4, bulletins: 2, pret: true, message: null }),
    'GET /heures-supp/import/forfaits-precedents': () => [],
    'POST /heures-supp/import/analyse': () => ({ periode: '2026-10', chantierId: 4, totalLignes: 2, lignesZero: 0, salairesACompleter: 0, autresChantiers: 2,
      pret: true, erreurs: [], lignes: [analysee(2, 'AB123', 'Salma Alaoui'), analysee(3, 'CD456', 'Omar Test')] }),
    'POST /heures-supp/import': () => ({ periode: '2026-10', chantierId: 4, lignesHeures: 1, lignesZero: 0, forfaitsSeuls: 0, lignesEcartees: 1,
      heuresTotales: 5, montantTotalDh: 100, stcTotalDh: 0, forfaitTotalDh: 0, netTotalDh: 100 })
  });

  await page.goto('/heures-supp/import');
  await page.getByRole('combobox', { name: 'Chantier à importer' }).click();
  await page.getByRole('dialog').getByRole('option', { name: /C4/ }).or(page.locator('.stp-select__option').filter({ hasText: 'C4' })).first().click();
  await page.getByRole('button', { name: 'Continuer' }).click();
  await page.locator('input[type=file]').setInputFiles({ name: 'heures.xlsx', mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', buffer: Buffer.from('xlsx') });
  await page.getByRole('button', { name: 'Continuer' }).click();
  await page.getByRole('button', { name: 'Analyser le pointage' }).click();

  const importer = page.getByRole('button', { name: 'Confirmer l’import' });
  await expect(page.getByText('2 employé(s) ont déjà des heures supplémentaires ce mois-là')).toBeVisible();
  await expect(page.getByText('Total du mois').first()).toBeVisible();
  await expect(page.getByText('300 DH').first()).toBeVisible();
  await expect(importer).toBeDisabled();
  await page.getByRole('button', { name: 'Tout ajouter' }).click();
  await page.getByRole('group', { name: 'Réponse pour Omar Test' }).getByRole('button', { name: 'Ne pas importer cette ligne' }).click();
  await importer.click();
  await expect(page.getByText('1 ligne(s) non importée(s)')).toBeVisible();
  expect(api.calls).toContain('POST /heures-supp/import');
});
