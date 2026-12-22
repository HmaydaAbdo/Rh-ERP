import { expect, Page, test } from '@playwright/test';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { EMBAUCHE } from '../../site/scenarios/employe/embauche';
import { Geste, rendreMdx, Scenario } from '../../site/scenarios/scenario';
import { Handler, mockApi, page as pageDe } from './support/api-mock';

/**
 * Rejoue les scénarios de la documentation client (KAN-359) : les gestes doivent aboutir et la page générée doit être celle du
 * scénario. `DOC_ECRIRE=1 npx playwright test scenarios` réécrit la page et ses captures après un changement voulu.
 */
const ECRIRE = !!process.env['DOC_ECRIRE'];
const SITE = resolve(process.cwd(), '..', 'site');

const FONCTION = { id: 2, abreviation: 'MACON', libelle: 'Maçon', actif: true };
const CHANTIER = { id: 3, code: 'C168', designation: 'Chantier d’exemple', actif: true, nature: 'AO' };
const EMPLOYE = {
  id: 9, version: 0, nomPrenom: 'EXEMPLE YOUSSEF', cin: 'ZZ100200', dateNaissance: '1995-05-12', dateEmbauche: '2026-12-01',
  fonction: FONCTION, chantier: CHANTIER, equipe: null, salaire: null, typeSalaire: null, statut: 'ACTIF',
  matriculeCnss: null, dateDeclarationCnss: null, civilite: null, banque: null, rib: null
};
const COLLEGUES = ['EXEMPLE AMINA', 'EXEMPLE HASSAN', 'EXEMPLE SALMA'].map((nomPrenom, i) => ({
  ...EMPLOYE, id: 20 + i, nomPrenom, cin: `ZZ10030${i}`, dateEmbauche: '2025-03-01', salaire: 4000, typeSalaire: 'MENSUEL'
}));

const CHAPITRES: { scenario: Scenario; permissions: string[]; routes: Record<string, Handler> }[] = [
  {
    scenario: EMBAUCHE,
    permissions: [
      'EMPLOYEE_READ', 'EMPLOYEE_CREATE', 'EMPLOYEE_IDENTITE_WRITE', 'EMPLOYEE_EMPLOI_WRITE', 'EMPLOYEE_PERSONNEL_READ',
      'EMPLOYEE_PERSONNEL_WRITE', 'EMPLOYEE_REMUNERATION_READ', 'EMPLOYEE_REMUNERATION_WRITE', 'FUNCTION_READ', 'CHANTIER_READ', 'EQUIPE_READ'
    ],
    routes: {
      // Personne ne porte encore ce CIN ; les trois collègues sont en poste, avec un salaire.
      'POST /employees/search': (requete) => {
        const criteres = requete.postDataJSON() as { cin?: string; statut?: string; salaireACompleter?: boolean } | null;
        return pageDe(criteres?.cin || criteres?.statut === 'INACTIF' || criteres?.salaireACompleter ? [] : COLLEGUES);
      },
      'POST /functions/search': () => pageDe([FONCTION]),
      'POST /chantiers/search': () => pageDe([CHANTIER]),
      'POST /equipes/search': () => pageDe([]),
      'GET /functions/2': () => FONCTION,
      'GET /chantiers/3': () => CHANTIER,
      'POST /employees': () => EMPLOYE,
      'GET /employees/9': () => EMPLOYE,
      'GET /employees/9/periodes': () => []
    }
  }
];

async function faire(page: Page, geste: Geste): Promise<void> {
  switch (geste.type) {
    case 'clic':
      return page.getByRole(geste.role, { name: geste.nom, exact: true }).click();
    case 'remplir': {
      const champ = page.getByLabel(geste.champ).first();
      await champ.fill(geste.valeur);
      return champ.blur();
    }
    case 'choisir':
      await page.getByRole('combobox', { name: geste.champ }).click();
      return page.getByRole('option', { name: geste.option }).click();
  }
}

for (const { scenario, permissions, routes } of CHAPITRES) {
  test.describe(`Documentation client : ${scenario.id}`, () => {
    test.use({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: ECRIRE ? 2 : 1, colorScheme: 'light' });

    test('les gestes du scénario aboutissent sur l’application', async ({ page }) => {
      const captures = resolve(SITE, 'static', 'img', 'scenarios', scenario.id);
      await mockApi(page, { username: 'rh', permissions }, routes);
      await page.goto(scenario.depart);
      for (const etape of scenario.etapes) {
        await test.step(etape.titre, async () => {
          for (const geste of etape.gestes) {
            await faire(page, geste);
          }
          for (const texte of etape.attendu) {
            await expect(page.getByText(texte).first()).toBeVisible();
          }
          if (ECRIRE) {
            if (etape.cadre) {
              await page.getByRole('heading', { name: etape.cadre }).evaluate((titre) => titre.scrollIntoView({ block: 'start' }));
            }
            mkdirSync(captures, { recursive: true });
            await page.waitForLoadState('networkidle');
            await page.screenshot({ path: resolve(captures, `${etape.id}.png`), animations: 'disabled' });
          }
        });
      }
    });

    test('la page du site est celle du scénario', () => {
      const fichier = resolve(SITE, 'docs', 'processus', `_${scenario.page}-pas-a-pas.mdx`);
      if (ECRIRE) {
        writeFileSync(fichier, rendreMdx(scenario));
      }
      expect(readFileSync(fichier, 'utf8').replace(/\r\n/g, '\n')).toBe(rendreMdx(scenario));
      for (const etape of scenario.etapes) {
        expect(readFileSync(resolve(SITE, 'static', 'img', 'scenarios', scenario.id, `${etape.id}.png`)).length).toBeGreaterThan(0);
      }
    });
  });
}
