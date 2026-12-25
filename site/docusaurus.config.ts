import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';

// Exécuté par Node.js : pas d'API navigateur ici.

const config: Config = {
  title: 'Staport Intelligence',
  tagline: 'Le personnel et la paie de vos chantiers',
  favicon: 'img/favicon.svg',

  future: {
    v4: true,
    experimental_faster: {
      rspackBundler: true,
      swcJsLoader: true,
      swcJsMinimizer: true,
      swcHtmlMinimizer: true,
      lightningCssMinimizer: true,
      mdxCrossCompilerCache: true,
      ssgWorkerThreads: true,
    },
  },

  // Site statique servi chez nous (nginx), jamais public : voir site/docs/exploitation.
  url: 'https://docs.staport.local',
  baseUrl: '/',

  onBrokenLinks: 'throw',

  markdown: {
    // Les .md restent du Markdown standard (les < et { du texte repris ne sont pas du JSX) ; seuls les .mdx sont du MDX.
    format: 'detect',
    mermaid: true,
    hooks: {
      onBrokenMarkdownLinks: 'throw',
    },
  },
  themes: [
    '@docusaurus/theme-mermaid',
    [
      '@easyops-cn/docusaurus-search-local',
      {
        // Recherche locale : index construit au build, aucun service externe.
        hashed: true,
        language: ['fr', 'en'],
        docsRouteBasePath: '/',
        indexBlog: false,
      },
    ],
  ],

  i18n: {
    defaultLocale: 'fr',
    locales: ['fr'],
  },

  presets: [
    [
      'classic',
      {
        docs: {
          // L'accueil est src/pages/index.tsx ; les pages gardent leur adresse courte, sans préfixe /docs.
          routeBasePath: '/',
          sidebarPath: './sidebars.ts',
        },
        blog: false,
        theme: {
          customCss: './src/css/custom.css',
        },
      } satisfies Preset.Options,
    ],
  ],

  themeConfig: {
    colorMode: {
      // Sombre par défaut comme l'application (DESIGN.md).
      defaultMode: 'dark',
      respectPrefersColorScheme: false,
    },
    navbar: {
      title: 'Staport Intelligence',
      logo: {
        alt: 'Staport Intelligence',
        src: 'img/logo.svg',
      },
      items: [
        {to: '/decouvrir/presentation', label: 'Présentation', position: 'left', activeBaseRegex: '^/decouvrir/(presentation|un-mois|roles|assistant)'},
        {to: '/guide/employes', label: 'Guides', position: 'left', activeBaseRegex: '^/(guide|processus)/'},
        {to: '/decouvrir/architecture', label: 'Architecture et sécurité', position: 'left', activeBaseRegex: '^/decouvrir/(architecture|securite)'},
        {type: 'docSidebar', sidebarId: 'technique', position: 'right', label: 'Espace technique'},
      ],
    },
    mermaid: {
      theme: {light: 'neutral', dark: 'dark'},
      // Mermaid mesure ses textes avec cette police : la donner ici, pas en CSS, sinon les libellés sont coupés.
      options: {fontFamily: "'Inter Variable', system-ui, sans-serif"},
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
      additionalLanguages: ['bash', 'python', 'sql', 'yaml', 'docker'],
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
