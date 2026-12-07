import { Routes } from '@angular/router';

import { permissionGuard } from '../../core/auth/guards/auth.guard';

/** Module Cycles d'emploi : les périodes d'emploi calculées (KAN-339), en trois vues. */
export const CYCLE_ROUTES: Routes = [
  {
    path: '',
    canActivate: [permissionGuard],
    data: { permission: 'CYCLE_READ' },
    loadComponent: () => import('./cycle-vues.component').then((m) => m.CycleVuesComponent),
    children: [
      { path: '', loadComponent: () => import('./cycle-list.component').then((m) => m.CycleListComponent) },
      { path: 'cartes', loadComponent: () => import('./cycle-cartes.component').then((m) => m.CycleCartesComponent) },
      { path: 'analytique', loadComponent: () => import('./cycle-analytique.component').then((m) => m.CycleAnalytiqueComponent) }
    ]
  }
];
