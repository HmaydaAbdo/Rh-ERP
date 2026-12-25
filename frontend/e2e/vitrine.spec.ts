import { expect, Page, Route, test } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { resolve } from 'node:path';

import { mockApi, page as pageDe } from './support/api-mock';
import { simulerRuntime } from './support/assistant-mock';

/**
 * Captures de la documentation client (KAN-371) : l'accueil et la présentation du site montrent les vrais écrans de l'application, en
 * clair et en sombre, avec des personnes, des chantiers et des montants **fictifs**. Régénération : `npm run e2e:references` (écrit
 * dans `site/static/img/vitrine/`). Tous les totaux sont calculés depuis la même liste de personnes : les écrans se recoupent.
 */
test.skip(!process.env['E2E_REFERENCES'], 'Captures de référence : lancer `npm run e2e:references`.');

const DOSSIER = resolve(process.cwd(), '..', 'site', 'static', 'img', 'vitrine');
const MOIS = '2026-11';

const CHANTIERS = [
  { id: 1, code: 'C901', designation: 'Route de la vallée', nom: 'Route de la vallée' },
  { id: 2, code: 'C902', designation: 'Pont du littoral', nom: 'Pont du littoral' },
  { id: 3, code: 'C903', designation: 'Centrale à béton nord', nom: 'Centrale à béton nord' },
  { id: 4, code: 'C904', designation: 'Voirie du parc', nom: 'Voirie du parc' }
].map((c) => ({ ...c, version: 0, actif: true, sourceErp: true, nature: 'AO' }));

const EQUIPES = ['Chauffeurs', 'Opérateurs', 'Atelier', 'Encadrement'].map((libelle, i) => ({
  id: i + 1, code: ['CH', 'OP', 'AT', 'EN'][i], libelle
}));

const FONCTIONS = ['CH. CAMION', 'MACON', 'OP. PELLE', 'CHEF CHANTIER', 'MECANICIEN', 'TOPOGRAPHE'].map((abreviation, i) => ({
  id: i + 1, abreviation, libelle: null, actif: true
}));

/** nom, fonction, chantier, équipe, salaire, embauche. */
const PERSONNES: [string, number, number, number, number, string][] = [
  ['EXEMPLE AMINA', 6, 1, 4, 7200, '2021-03-01'],
  ['EXEMPLE BRAHIM', 1, 1, 1, 4600, '2019-09-16'],
  ['EXEMPLE DRISS', 4, 2, 4, 9500, '2016-05-02'],
  ['EXEMPLE FATIMA', 3, 2, 2, 5400, '2022-01-10'],
  ['EXEMPLE HASSAN', 2, 1, 2, 3900, '2023-06-05'],
  ['EXEMPLE IMANE', 5, 3, 3, 5100, '2020-11-23'],
  ['EXEMPLE KARIM', 1, 2, 1, 4500, '2018-02-12'],
  ['EXEMPLE LEILA', 6, 4, 4, 7000, '2024-04-15'],
  ['EXEMPLE MEHDI', 2, 4, 2, 3800, '2025-10-01'],
  ['EXEMPLE NADIA', 3, 1, 2, 5200, '2021-07-19'],
  ['EXEMPLE OMAR', 5, 3, 3, 4900, '2017-12-04'],
  ['EXEMPLE SALMA', 2, 2, 2, 4000, '2026-10-05']
];

const NAISSANCES = ['1990-02-14', '1983-08-03', '1976-11-27', '1994-06-09', '1998-01-21', '1989-10-05', '1981-04-18', '1995-12-30', '2002-03-11',
  '1987-09-24', '1979-07-02', '2001-05-16'];
const FEMMES = new Set(['EXEMPLE AMINA', 'EXEMPLE FATIMA', 'EXEMPLE IMANE', 'EXEMPLE LEILA', 'EXEMPLE NADIA', 'EXEMPLE SALMA']);

const EMPLOYES = PERSONNES.map(([nomPrenom, f, c, e, salaire, dateEmbauche], i) => ({
  id: 100 + i, version: 0, nomPrenom, cin: `ZZ1002${String(i).padStart(2, '0')}`, dateNaissance: NAISSANCES[i], dateEmbauche,
  fonction: FONCTIONS[f - 1], chantier: CHANTIERS[c - 1], equipe: EQUIPES[e - 1], salaire, typeSalaire: 'MENSUEL', statut: 'ACTIF',
  matriculeCnss: null, dateDeclarationCnss: null, civilite: FEMMES.has(nomPrenom) ? 'MADAME' : 'MONSIEUR', banque: null, rib: null
}));

const somme = (lignes: { salaire: number }[]) => lignes.reduce((total, { salaire }) => total + salaire, 0);
const MASSE = somme(EMPLOYES);

function regrouper<T extends { id: number }>(groupes: T[], cle: (e: (typeof EMPLOYES)[number]) => number) {
  return groupes
    .map((groupe) => {
      const membres = EMPLOYES.filter((e) => cle(e) === groupe.id);
      return { groupe, masse: somme(membres), effectif: membres.length, stc: 0, stcMontant: 0 };
    })
    .sort((a, b) => b.masse - a.masse);
}

const EVOLUTION = [
  ['2026-06', 54200, 10], ['2026-07', 55100, 10], ['2026-08', 57900, 11], ['2026-09', 58600, 11], ['2026-10', 63400, 12], [MOIS, MASSE, 12]
].map(([periode, masse, effectif], i) => ({ periode: periode as string, masse: masse as number, effectif: effectif as number, stc: i === 3 ? 1 : 0, stcMontant: i === 3 ? 4100 : 0 }));

const PRECEDENT = EVOLUTION[4];
const PAR_CHANTIER = regrouper(CHANTIERS, (e) => e.chantier.id).map(({ groupe, ...m }) => ({ id: groupe.id, code: groupe.code, libelle: groupe.nom, ...m }));
const kpis = (mois: (typeof EVOLUTION)[number]) => ({
  masse: mois.masse, effectif: mois.effectif, coutMoyen: Math.round(mois.masse / mois.effectif), nombreChantiers: 4, stc: mois.stc, stcMontant: mois.stcMontant
});

const ANALYSE = {
  periode: MOIS,
  kpis: kpis(EVOLUTION[5]),
  moisPrecedent: kpis(PRECEDENT),
  parChantier: PAR_CHANTIER,
  parEquipe: regrouper(EQUIPES, (e) => e.equipe.id).map(({ groupe, ...m }) => ({ ...groupe, ...m })),
  parFonction: regrouper(FONCTIONS, (e) => e.fonction.id).map(({ groupe, ...m }) => ({ id: groupe.id, libelle: groupe.abreviation, ...m })),
  tranches: [[3500, 4500], [4500, 5500], [5500, 7500], [7500, null]].map(([min, max]) => ({
    min, max, effectif: EMPLOYES.filter((e) => e.salaire >= (min ?? 0) && (max === null || e.salaire < max)).length
  })),
  evolution: EVOLUTION,
  qualite: { sansEquipe: 0, sansObservation: 0, payesHorsPaie: 0 }
};

/** Années entières écoulées à la fin du mois affiché. */
const annees = (date: string) => Math.floor((Date.parse('2026-11-30') - Date.parse(date)) / (365.25 * 24 * 3600 * 1000));
const moyenne = (valeurs: number[]) => Math.round((valeurs.reduce((a, b) => a + b, 0) / valeurs.length) * 10) / 10;
const trancher = (bornes: [number, number | null][], valeurs: number[]) =>
  bornes.map(([min, max]) => ({ min, max, effectif: valeurs.filter((v) => v >= min && (max === null || v < max)).length }));
const AGES = EMPLOYES.map((e) => annees(e.dateNaissance));
const ANCIENNETES = EMPLOYES.map((e) => annees(e.dateEmbauche));

const FICHES = {
  effectif: 12, actifs: 12, inactifs: 0, ageMoyen: moyenne(AGES), ancienneteMoyenne: moyenne(ANCIENNETES),
  embauchesDouzeMois: EMPLOYES.filter((e) => e.dateEmbauche >= '2025-12-01').length,
  parAge: trancher([[0, 25], [25, 35], [35, 45], [45, 55], [55, null]], AGES),
  parAnciennete: trancher([[0, 1], [1, 3], [3, 5], [5, 10], [10, null]], ANCIENNETES)
};

const PERIODES = [...EVOLUTION].reverse().map((mois) => ({ periode: mois.periode, nombreBulletins: mois.effectif, nombreChantiers: 4, masse: mois.masse, stc: mois.stc, stcMontant: mois.stcMontant, payesHorsPaie: 0 }));

const PAR_CHANTIER_MOIS = PAR_CHANTIER.map((c) => ({ ...c, moisPrecedent: { periode: PRECEDENT.periode, effectif: c.effectif, masse: c.masse - 300, stc: 0, stcMontant: 0 }, sansEquipeMoisPrecedent: null, equipes: [] }));

const ROUTES = {
  'POST /employees/search': (requete: { postDataJSON(): unknown }) => {
    const criteres = requete.postDataJSON() as { statut?: string; salaireACompleter?: boolean } | null;
    return pageDe(criteres?.statut === 'INACTIF' || criteres?.salaireACompleter ? [] : EMPLOYES, 20);
  },
  'POST /employees/analytique': () => FICHES,
  'POST /employees/regroupements': (requete: { url(): string }) => {
    const dimension = new URL(requete.url()).searchParams.get('dimension');
    const lignes = dimension === 'EQUIPE' ? ANALYSE.parEquipe : dimension === 'FONCTION' ? ANALYSE.parFonction : ANALYSE.parChantier;
    return lignes.map((ligne) => ({ id: ligne.id, code: 'code' in ligne ? ligne.code : null, libelle: ligne.libelle, effectif: ligne.effectif, actifs: ligne.effectif }));
  },
  'POST /paie/search': () => pageDe([]),
  'GET /paie/periodes': () => PERIODES,
  'POST /paie/periodes/search': () => PERIODES,
  'GET /paie/chantiers': () => PAR_CHANTIER_MOIS,
  'POST /paie/chantiers/search': () => PAR_CHANTIER_MOIS,
  'POST /paie/analytique': () => ANALYSE,
  'POST /paie/options/chantiers': () => pageDe(CHANTIERS),
  'POST /paie/options/equipes': () => pageDe(EQUIPES),
  'GET /paie/materiel': () => [],
  'GET /paie/materiel/valeurs': () => [],
  'POST /paie/effectifs': () => [],
  'POST /chantiers/search': () => pageDe(CHANTIERS),
  'POST /equipes/search': () => pageDe(EQUIPES),
  'POST /functions/search': () => pageDe(FONCTIONS)
};

const DROITS = ['IA_UTILISER', 'PAIE_READ', 'PAIE_EXPORT', 'PAIE_IMPORT', 'EMPLOYEE_READ', 'EMPLOYEE_CREATE', 'EMPLOYEE_UPDATE', 'EMPLOYEE_IDENTITE_WRITE', 'EMPLOYEE_PERSONNEL_WRITE', 'EMPLOYEE_EMPLOI_WRITE', 'EMPLOYEE_EXPORT', 'EMPLOYEE_REMUNERATION_READ',
  'EMPLOYEE_PERSONNEL_READ', 'CHANTIER_READ', 'EQUIPE_READ', 'FUNCTION_READ'];

const montant = (valeur: number) => `${valeur.toLocaleString('fr-FR').replace(/\s/g, '\u00a0')}\u00a0DH`;
const QUESTION = 'Combien coûte la paie de novembre, par chantier ?';
const REPONSE = `La paie de novembre 2026 est de ${montant(MASSE)}, pour 12 bulletins. Le chantier ${PAR_CHANTIER[0].code} porte la plus grande part : ${montant(PAR_CHANTIER[0].masse)}.`;

/** Réponse de l'assistant : un outil de lecture, une vue composée avec les briques de l'application, puis la phrase. */
async function repondre(route: Route): Promise<void> {
  const composants = [
    { id: 'root', component: 'Column', children: ['kpis', 'graphique'] },
    { id: 'kpis', component: 'KpiGrid', items: [{ label: 'Montant de la paie', value: montant(MASSE), detail: 'Novembre 2026' }, { label: 'Bulletins de paie', value: '12', detail: '4 chantiers' }] },
    { id: 'graphique', component: 'Chart', title: 'Montant de la paie par chantier', type: 'bar', labels: PAR_CHANTIER.map((c) => c.code), series: [{ name: 'Montant (DH)', values: PAR_CHANTIER.map((c) => c.masse) }] }
  ];
  const surface = {
    a2ui_operations: [
      { version: 'v0.9', createSurface: { surfaceId: 's1', catalogId: 'staport-intelligence://a2ui/catalogue-erp' } },
      { version: 'v0.9', updateComponents: { surfaceId: 's1', components: composants } }
    ]
  };
  const evenements = [
    { type: 'RUN_STARTED', threadId: 't', runId: 'r' },
    { type: 'TOOL_CALL_START', toolCallId: 'a1', toolCallName: 'paie_indicateurs', parentMessageId: 'a1' },
    { type: 'TOOL_CALL_ARGS', toolCallId: 'a1', delta: JSON.stringify({ periode: MOIS }) },
    { type: 'TOOL_CALL_END', toolCallId: 'a1' },
    { type: 'TOOL_CALL_RESULT', messageId: 'r1', toolCallId: 'a1', role: 'tool', content: JSON.stringify({ masse: MASSE }) },
    { type: 'ACTIVITY_SNAPSHOT', messageId: 'a2ui-surface-a2', activityType: 'a2ui-surface', content: surface, replace: true },
    { type: 'TEXT_MESSAGE_START', messageId: 'm1', role: 'assistant' },
    { type: 'TEXT_MESSAGE_CONTENT', messageId: 'm1', delta: REPONSE },
    { type: 'TEXT_MESSAGE_END', messageId: 'm1' },
    { type: 'RUN_FINISHED', threadId: 't', runId: 'r' }
  ];
  await route.fulfill({ status: 200, headers: { 'content-type': 'text/event-stream' }, body: evenements.map((e) => `data: ${JSON.stringify(e)}\n\n`).join('') });
}

async function photographier(page: Page, nom: string): Promise<void> {
  mkdirSync(DOSSIER, { recursive: true });
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(800);
  // Une route oubliée dans la simulation s'affiche en bandeau : jamais dans une image livrée au client.
  await expect(page.getByText('Non simulé')).toHaveCount(0);
  await page.screenshot({ path: resolve(DOSSIER, `${nom}.png`), animations: 'disabled' });
}

for (const theme of ['light', 'dark'] as const) {
  test.describe(`Vitrine — ${theme}`, () => {
    test.use({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1.5 });

    test.beforeEach(async ({ page }) => {
      await page.addInitScript((valeur) => localStorage.setItem('staport-theme', valeur), theme);
      await mockApi(page, { username: 'rh', permissions: DROITS }, ROUTES);
    });

    test('employés', async ({ page }) => {
      await page.goto('/employees');
      await expect(page.getByText('EXEMPLE AMINA').first()).toBeVisible();
      await photographier(page, `employes-${theme}`);
    });

    test('paie, vue analytique', async ({ page }) => {
      await page.goto('/paie/analytique');
      await expect(page.getByText('Montant de la paie').first()).toBeVisible();
      await photographier(page, `paie-analytique-${theme}`);
    });

    test('paie, vue cartes', async ({ page }) => {
      await page.goto('/paie/cartes');
      await expect(page.locator('.app-entity').first()).toBeVisible();
      await photographier(page, `paie-cartes-${theme}`);
    });

    test('assistant', async ({ page }) => {
      await page.setViewportSize({ width: 1280, height: 960 });
      await simulerRuntime(page, { run: repondre });
      await page.goto('/paie/analytique');
      await expect(page.getByText('Montant de la paie').first()).toBeVisible();
      await page.keyboard.press('Control+k');
      const assistant = page.getByRole('region', { name: 'Staport Intelligence' });
      const question = assistant.getByPlaceholder('Posez votre question…');
      await question.fill(QUESTION);
      await question.press('Enter');
      await expect(assistant.getByText(REPONSE)).toBeVisible();
      await photographier(page, `assistant-${theme}`);
    });
  });
}
