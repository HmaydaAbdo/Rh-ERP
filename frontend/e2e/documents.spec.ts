import { expect, Page, test } from '@playwright/test';

import { mockApi, page as pageDe } from './support/api-mock';

const DROITS = ['DOCUMENT_ADMIN_EDITER', 'EMPLOYEE_READ', 'DOCUMENT_TRAVAIL_EDITER', 'EMPLOYEE_CNSS_READ'];
const EMPLOYE = {
  id: 9, version: 0, nomPrenom: 'ALAMI YOUSSEF', cin: 'AB123456', dateNaissance: '1990-03-07', dateEmbauche: '2024-06-01',
  fonction: { id: 1, abreviation: 'CHAUFFEUR CAMION' }, chantier: { id: 2, code: 'C196' }, equipe: null, salaire: null,
  typeSalaire: null, statut: 'ACTIF', matriculeCnss: '123456789', dateDeclarationCnss: '2024-06-01', civilite: null
};

async function choisir(page: Page, nom: string, option: string): Promise<void> {
  await page.getByRole('combobox', { name: nom }).click();
  await page.getByRole('option', { name: option }).click();
}

test.describe('Documents administratifs', () => {
  test('attestation de travail : la civilité choisie reste choisie et part avec la demande du Word', async ({ page }) => {
    const mock = await mockApi(page, { username: 'rh', permissions: DROITS }, {
      'POST /employees/search': () => pageDe([EMPLOYE]),
      'GET /employees/9': () => EMPLOYE,
      'GET /employees/9/dossier-travail': () => ({ employe: EMPLOYE, periodes: [] }),
      'POST /employees/9/attestation-travail': (_requete, route) => {
        void route.fulfill({
          body: 'PK',
          contentType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        });
        return null;
      }
    });
    await page.goto('/documents');

    await choisir(page, 'Employé', 'ALAMI YOUSSEF — AB123456');
    await expect(page.getByText('123456789')).toBeVisible();
    await choisir(page, 'Civilité', 'Madame');
    await expect(page.getByRole('combobox', { name: 'Civilité' })).toHaveValue('Madame');
    // Changer la civilité ne recharge pas la fiche (qui remettait sa propre civilité par-dessus le choix).
    expect(mock.calls.filter((appel) => appel === 'GET /employees/9/dossier-travail').length).toBeLessThanOrEqual(2);

    await page.getByRole('combobox', { name: 'Civilité' }).click();
    await expect(page.getByRole('option')).toHaveText(['Monsieur', 'Madame']);
    await page.keyboard.press('Escape');

    await expect(page.getByRole('button', { name: 'Imprimer l’attestation' })).toHaveCount(0);
    const telechargement = page.waitForEvent('download');
    await page.getByRole('button', { name: 'Télécharger en Word' }).click();
    expect((await telechargement).suggestedFilename()).toBe('Attestation_de_travail_AB123456.docx');
    expect(mock.bodies['POST /employees/9/attestation-travail']).toEqual([{ civilite: 'MADAME' }]);
  });

  test('certificat de travail : la fin de déclaration se complète sur place, puis le Word se télécharge', async ({ page }) => {
    const sorti = { ...EMPLOYE, statut: 'INACTIF', chantier: null };
    const periode = {
      numero: 1, dateEmbauche: '2024-06-01', sortie: '2025-03', motif: 'STC', enCours: false, dureeMois: 9, chantier: 'C196',
      dateDeclarationCnss: '2024-06-01', dateFinDeclarationCnss: null
    };
    let fin: string | null = null;
    const mock = await mockApi(page, { username: 'rh', permissions: [...DROITS, 'EMPLOYEE_UPDATE', 'EMPLOYEE_CNSS_WRITE'] }, {
      'POST /employees/search': () => pageDe([sorti]),
      'GET /employees/9': () => sorti,
      'GET /employees/9/dossier-travail': () => ({ employe: sorti, periodes: [{ ...periode, dateFinDeclarationCnss: fin }] }),
      'PUT /employees/9/periodes/declaration-cnss': () => {
        fin = '2025-03-31';
        return [{ ...periode, sortie: null, motif: null, dateFinDeclarationCnss: fin }];
      },
      'POST /employees/9/certificat-travail': (_requete, route) => {
        void route.fulfill({ body: 'PK', contentType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' });
        return null;
      }
    });
    await page.goto('/documents');
    await page.getByRole('link', { name: 'Certificat de travail' }).click();
    // L'attestation a le même champ « Employé » : on attend la page du certificat avant de choisir.
    await expect(page.getByRole('heading', { name: 'Certificat de travail' })).toBeVisible();

    await choisir(page, 'Employé', 'ALAMI YOUSSEF — AB123456');
    await expect(page.getByText('la date de fin de déclaration CNSS n’est pas renseignée')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Télécharger en Word' })).toBeDisabled();
    await page.getByRole('button', { name: 'Compléter les dates CNSS' }).click();
    await page.getByLabel('Fin de déclaration').fill('2025-03-31');
    await page.getByRole('button', { name: 'Enregistrer' }).click();
    await expect(page.getByText('31/03/2025')).toBeVisible();
    await choisir(page, 'Civilité', 'Monsieur');

    const telechargement = page.waitForEvent('download');
    await page.getByRole('button', { name: 'Télécharger en Word' }).click();
    expect((await telechargement).suggestedFilename()).toBe('Certificat_de_travail_AB123456.docx');
    expect(mock.bodies['PUT /employees/9/periodes/declaration-cnss']).toEqual([
      { numero: 1, dateDeclarationCnss: '2024-06-01', dateFinDeclarationCnss: '2025-03-31' }
    ]);
    expect(mock.bodies['POST /employees/9/certificat-travail']).toEqual([{ sortie: '2025-03', civilite: 'MONSIEUR' }]);
    if (process.env['CAPTURE']) {
      await page.screenshot({ path: `${process.env['CAPTURE']}/certificat.png`, fullPage: true });
    }
  });

  test('attestation de travail : un employé sorti se trouve par son nom, avec la raison du refus', async ({ page }) => {
    const sorti = { ...EMPLOYE, statut: 'INACTIF' };
    await mockApi(page, { username: 'rh', permissions: DROITS }, {
      'POST /employees/search': () => pageDe([sorti]),
      'GET /employees/9': () => sorti,
      'GET /employees/9/dossier-travail': () => ({ employe: sorti, periodes: [] })
    });
    await page.goto('/documents');

    await choisir(page, 'Employé', 'ALAMI YOUSSEF — AB123456 (impossible : cet employé a quitté son poste)');
    await expect(page.getByText('Attestation impossible : cet employé a quitté son poste.')).toBeVisible();
    await expect(page.getByRole('button', { name: 'Télécharger en Word' })).toBeDisabled();
  });
});
