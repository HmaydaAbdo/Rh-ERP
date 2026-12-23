import { defineConfig, devices } from '@playwright/test';
import { resolve } from 'node:path';

// Garde le navigateur téléchargé dans le workspace entre les sessions locales.
process.env['PLAYWRIGHT_BROWSERS_PATH'] ??= resolve(process.cwd(), '.angular', 'playwright-browsers');

/**
 * Parcours E2E du frontend contre une API simulée (voir `e2e/support/api-mock.ts`) : rapides, déterministes, sans backend.
 * Le contrat réel avec le backend est couvert par les tests d'intégration de `api/tests` ; ici on vérifie ce que l'utilisateur voit
 * et peut faire (connexion, permissions, listes, formulaires, export) et l'accessibilité (axe).
 * Hors CI, le Chrome installé sur la machine est utilisé ; en CI, `npx playwright install chromium`.
 */
const PORT = Number(process.env['E2E_PORT'] ?? 4300);
const channel = undefined;
const fullStack = !!process.env['E2E_FULL_STACK'];

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  // Le serveur de développement compile les écrans à la demande : peu de navigateurs à la fois et des attentes un peu plus larges
  // évitent des échecs dus à sa seule lenteur, pas à l'application.
  workers: process.env['CI'] ? undefined : 4,
  expect: { timeout: 10_000 },
  forbidOnly: !!process.env['CI'],
  retries: process.env['CI'] ? 1 : 0,
  reporter: process.env['CI'] ? [['list'], ['github'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: `http://localhost:${PORT}`,
    trace: 'retain-on-failure',
    locale: 'fr-FR',
    timezoneId: 'Africa/Casablanca',
    // Animations d'entrée neutralisées : les mesures de contraste (axe) et les clics ne dépendent pas d'un fondu en cours
    contextOptions: { reducedMotion: 'reduce' }
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'], channel }, testIgnore: fullStack ? /responsive\.spec\.ts/ : /(?:responsive|full-stack)\.spec\.ts/ },
    { name: 'mobile', use: { ...devices['Pixel 7'], channel }, testMatch: /responsive\.spec\.ts/ }
  ],
  webServer: {
    command: `npx ng serve --port ${PORT}${fullStack ? ' --proxy-config proxy.conf.js' : ''}`,
    url: `http://localhost:${PORT}`,
    reuseExistingServer: !process.env['CI'],
    timeout: 180_000
  }
});
