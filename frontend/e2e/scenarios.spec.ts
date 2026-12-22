import { expect, Locator, Page, test } from '@playwright/test';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { EMBAUCHE } from '../../site/scenarios/employe/embauche';
import { Geste, rendreMdx, Scenario, Vue } from '../../site/scenarios/scenario';
import { Handler, mockApi, page as pageDe } from './support/api-mock';

/**
 * Rejoue les scénarios de la documentation client (KAN-359) : les gestes doivent aboutir et la page générée doit être celle du
 * scénario. `DOC_ECRIRE=1 npx playwright test scenarios` réécrit la page et ses captures après un changement voulu, et
 * prend les vues de la vidéo (`site/.video`, non versionné) que `site/scenarios/video.mjs` monte ensuite.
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

/** Fait une action sur un élément ; en écriture, garde aussi sa place à l'écran et la vue qui suit. */
type Action = (effet: Vue['effet'], cible: Locator, action: () => Promise<void>) => Promise<void>;

async function faire(page: Page, geste: Geste, agir: Action): Promise<void> {
  switch (geste.type) {
    case 'clic': {
      const cible = page.getByRole(geste.role, { name: geste.nom, exact: true });
      return agir('clic', cible, () => cible.click());
    }
    case 'remplir': {
      const champ = page.getByLabel(geste.champ).first();
      return agir('saisie', champ, async () => {
        await champ.fill(geste.valeur);
        await champ.blur();
      });
    }
    case 'choisir': {
      const liste = page.getByRole('combobox', { name: geste.champ });
      const option = page.getByRole('option', { name: geste.option });
      await agir('clic', liste, async () => {
        await liste.click();
        await expect(option).toBeVisible();
      });
      return agir('clic', option, () => option.click());
    }
  }
}

for (const { scenario, permissions, routes } of CHAPITRES) {
  test.describe(`Documentation client : ${scenario.id}`, () => {
    test.use({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: ECRIRE ? 2 : 1, colorScheme: 'light' });

    test('les gestes du scénario aboutissent sur l’application', async ({ page }) => {
      const captures = resolve(SITE, 'static', 'img', 'scenarios', scenario.id);
      const video = resolve(SITE, '.video', scenario.id);
      const vues: Record<string, Vue[]> = {};
      let numero = 0;
      const photographier = async (etape: string, effet: Vue['effet'], boite: Vue['boite']): Promise<void> => {
        const image = `vue-${String(++numero).padStart(2, '0')}.png`;
        mkdirSync(video, { recursive: true });
        await page.waitForLoadState('networkidle');
        await page.screenshot({ path: resolve(video, image), animations: 'disabled' });
        (vues[etape] ??= []).push({ image, effet, boite });
      };
      await mockApi(page, { username: 'rh', permissions }, routes);
      await page.goto(scenario.depart);
      for (const etape of scenario.etapes) {
        await test.step(etape.titre, async () => {
          for (const geste of etape.gestes) {
            await faire(page, geste, async (effet, cible, action) => {
              const boite = ECRIRE ? await cible.boundingBox() : null;
              await action();
              if (ECRIRE) {
                await photographier(etape.id, effet, boite);
              }
            });
          }
          for (const texte of etape.attendu) {
            await expect(page.getByText(texte).first()).toBeVisible();
          }
          if (ECRIRE) {
            mkdirSync(captures, { recursive: true });
            await page.waitForLoadState('networkidle');
            await page.screenshot({ path: resolve(captures, `${etape.id}.png`), animations: 'disabled' });
            await photographier(etape.id, 'ecran', null);
          }
        });
      }
      if (ECRIRE) {
        writeFileSync(resolve(video, 'vues.json'), JSON.stringify(vues, null, 2));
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
