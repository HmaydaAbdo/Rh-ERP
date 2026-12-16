import { Routes } from '@angular/router';

import { permissionGuard } from '../../core/auth/guards/auth.guard';
import { unsavedChangesGuard } from '../../shared/forms/unsaved-changes.guard';

export const BANQUE_ROUTES: Routes = [
  {
    path: '',
    canActivate: [permissionGuard],
    data: { permission: 'BANQUE_READ' },
    loadComponent: () => import('./vues/banque-vues.component').then((m) => m.BanqueVuesComponent),
    children: [
      { path: '', loadComponent: () => import('./list/banque-list.component').then((m) => m.BanqueListComponent) },
      { path: 'cartes', loadComponent: () => import('./cartes/banque-cartes.component').then((m) => m.BanqueCartesComponent) },
      { path: 'analytique', loadComponent: () => import('./analytique/banque-analytique.component').then((m) => m.BanqueAnalytiqueComponent) }
    ]
  },
  {
    path: 'new',
    canActivate: [permissionGuard],
    canDeactivate: [unsavedChangesGuard],
    data: { permission: 'BANQUE_WRITE' },
    loadComponent: () => import('./form/banque-form.component').then((m) => m.BanqueFormComponent)
  },
  {
    path: ':id',
    canActivate: [permissionGuard],
    data: { permission: 'BANQUE_READ' },
    loadComponent: () => import('./details/banque-detail.component').then((m) => m.BanqueDetailComponent)
  },
  {
    path: ':id/edit',
    canActivate: [permissionGuard],
    canDeactivate: [unsavedChangesGuard],
    data: { permission: 'BANQUE_WRITE' },
    loadComponent: () => import('./form/banque-form.component').then((m) => m.BanqueFormComponent)
  }
];
