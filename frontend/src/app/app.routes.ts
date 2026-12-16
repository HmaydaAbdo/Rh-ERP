import { isDevMode } from '@angular/core';
import { Routes } from '@angular/router';

import { authGuard, homeGuard, permissionGuard } from './core/auth/guards/auth.guard';

export const routes: Routes = [
  // Catalogue des composants partagés : développement seulement, jamais dans le build de production.
  ...(isDevMode()
    ? [
        {
          path: 'catalogue',
          title: 'Catalogue',
          loadComponent: () => import('./shared/ui/catalogue/catalogue.component').then((m) => m.CatalogueComponent)
        }
      ]
    : []),
  { path: '', pathMatch: 'full', canActivate: [homeGuard], children: [] },
  {
    path: 'acces-refuse',
    title: 'Accès refusé',
    canActivate: [authGuard],
    loadComponent: () => import('./core/auth/access-denied/access-denied.component').then((m) => m.AccessDeniedComponent)
  },
  {
    path: 'login',
    title: 'Connexion',
    loadComponent: () => import('./core/auth/login/login.component').then((m) => m.LoginComponent)
  },
  {
    path: 'forgot-password',
    title: 'Mot de passe oublié',
    loadComponent: () => import('./core/auth/forgot-password/forgot-password.component').then((m) => m.ForgotPasswordComponent)
  },
  {
    path: 'reset-password',
    title: 'Nouveau mot de passe',
    loadComponent: () => import('./core/auth/reset-password/reset-password.component').then((m) => m.ResetPasswordComponent)
  },
  // L'Accueil n'est pas disponible avant la définition des fiches de poste : l'ancienne adresse renvoie à l'arrivée (`homeGuard`).
  { path: 'accueil', redirectTo: '', pathMatch: 'full' },
  {
    path: 'employees',
    title: 'Employés',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/employee/employee.routes').then((m) => m.EMPLOYEE_ROUTES)
  },
  {
    path: 'sorties',
    title: 'STC / Sortie',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/sortie/sortie.routes').then((m) => m.SORTIE_ROUTES)
  },
  {
    path: 'cycles',
    title: 'Cycles d’emploi',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/cycle/cycle.routes').then((m) => m.CYCLE_ROUTES)
  },
  {
    path: 'entrants',
    title: 'Entrants',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/entrant/entrant.routes').then((m) => m.ENTRANT_ROUTES)
  },
  {
    path: 'chantiers',
    title: 'Chantiers',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/chantier/chantier.routes').then((m) => m.CHANTIER_ROUTES)
  },
  // Espace Staport Intelligence (KAN-91) : l'univers dédié à l'IA, rendu plein écran par l'assistant (chargé à la demande)
  // au-dessus de la coque ; la route ne porte que l'adresse, le titre et le droit.
  { path: 'assistant', title: 'Staport Intelligence', canActivate: [permissionGuard], data: { permission: 'IA_UTILISER' }, children: [] },
  {
    // Droit propre à la carte (CARTE_READ), distinct de CHANTIER_READ ; route de premier niveau pour que le menu « Chantiers »
    // ne soit pas surligné en même temps que « Carte ».
    path: 'carte',
    title: 'Carte des chantiers',
    canActivate: [permissionGuard],
    data: { permission: 'CARTE_READ' },
    loadComponent: () => import('./portail/chantier/carte/chantier-carte-page.component').then((m) => m.ChantierCartePageComponent)
  },
  {
    path: 'functions',
    title: 'Fonctions',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/function/function.routes').then((m) => m.FUNCTION_ROUTES)
  },
  {
    path: 'banks',
    title: 'Banques',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/banque/banque.routes').then((m) => m.BANQUE_ROUTES)
  },
  {
    path: 'equipes',
    title: 'Équipes',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/equipe/equipe.routes').then((m) => m.EQUIPE_ROUTES)
  },
  {
    path: 'paie',
    title: 'Paie',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/paie/paie.routes').then((m) => m.PAIE_ROUTES)
  },
  {
    path: 'heures-supp',
    title: 'Heures supplémentaires',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/heures-supp/heures-supp.routes').then((m) => m.HEURES_SUPP_ROUTES)
  },
  {
    path: 'documents',
    title: 'Documents administratifs',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/documents/documents.routes').then((m) => m.DOCUMENTS_ROUTES)
  },
  {
    path: 'audit',
    title: "Journal d’audit",
    canActivate: [authGuard],
    loadChildren: () => import('./portail/audit/audit.routes').then((m) => m.AUDIT_ROUTES)
  },
  {
    path: 'admin',
    canActivate: [authGuard],
    loadChildren: () => import('./portail/admin/admin.routes').then((m) => m.ADMIN_ROUTES)
  },
  // Dernière route : une adresse inconnue affiche une page claire (derrière la connexion, comme les écrans) au lieu d'un écran vide.
  {
    path: '**',
    title: 'Page introuvable',
    canActivate: [authGuard],
    loadComponent: () => import('./core/not-found/page-introuvable.component').then((m) => m.PageIntrouvableComponent)
  }
];
