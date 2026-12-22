export interface NavItem {
  label: string;
  icon: 'users' | 'building' | 'map-pinned' | 'briefcase' | 'network' | 'user-cog' | 'shield' | 'settings' | 'history' | 'clock-3' | 'user-plus' | 'user-minus' | 'receipt-text' | 'landmark' | 'file-text';
  route: string;
  /** Permission de lecture qui donne accès à l'écran (jamais un rôle codé en dur). */
  permission: string;
  /** Regroupement visuel du menu, sans effet sur la route ni sur la permission. */
  group: NavGroupId;
}

export type NavGroupId = 'suivi' | 'personnel' | 'paie' | 'organisation' | 'administration';

/** Les groupes du menu, dans l'ordre d'affichage. Un groupe sans écran autorisé n'apparaît pas. */
export const NAV_GROUPES: readonly { readonly id: NavGroupId; readonly label: string }[] = [
  { id: 'suivi', label: 'Suivi' },
  { id: 'personnel', label: 'Personnel' },
  { id: 'paie', label: 'Paie' },
  { id: 'organisation', label: 'Organisation' },
  { id: 'administration', label: 'Administration' }
];

/**
 * Entrées du menu, dans l'ordre : l'écran d'arrivée est le premier auquel l'utilisateur a accès (voir `homeGuard`). L'Accueil n'est
 * pas disponible avant la définition des fiches de poste (décision du propriétaire, 2026-11-02) : il n'a ni entrée ni route.
 */
export const NAV_ITEMS: NavItem[] = [
  { label: 'Paie', icon: 'receipt-text', route: '/paie', permission: 'PAIE_READ', group: 'paie' },
  { label: 'Heures sup.', icon: 'clock-3', route: '/heures-supp', permission: 'HEURES_SUP_READ', group: 'paie' },
  { label: 'Employés', icon: 'users', route: '/employees', permission: 'EMPLOYEE_READ', group: 'personnel' },
  { label: 'STC / Sortie', icon: 'user-minus', route: '/sorties', permission: 'SORTIE_READ', group: 'personnel' },
  { label: 'Entrants', icon: 'user-plus', route: '/entrants', permission: 'ENTRANT_READ', group: 'personnel' },
  { label: 'Cycles d’emploi', icon: 'history', route: '/cycles', permission: 'CYCLE_READ', group: 'personnel' },
  { label: 'Documents', icon: 'file-text', route: '/documents', permission: 'DOCUMENT_ADMIN_EDITER', group: 'personnel' },
  { label: 'Chantiers', icon: 'building', route: '/chantiers', permission: 'CHANTIER_READ', group: 'organisation' },
  { label: 'Carte', icon: 'map-pinned', route: '/carte', permission: 'CARTE_READ', group: 'suivi' },
  { label: 'Fonctions', icon: 'briefcase', route: '/functions', permission: 'FUNCTION_READ', group: 'organisation' },
  { label: 'Banques', icon: 'landmark', route: '/banks', permission: 'BANQUE_READ', group: 'paie' },
  { label: 'Équipes', icon: 'network', route: '/equipes', permission: 'EQUIPE_READ', group: 'organisation' },
  { label: 'Utilisateurs', icon: 'user-cog', route: '/admin/users', permission: 'USER_MANAGE', group: 'administration' },
  { label: 'Rôles', icon: 'shield', route: '/admin/roles', permission: 'ROLE_MANAGE', group: 'administration' },
  { label: 'Paramètres', icon: 'settings', route: '/admin/parametres', permission: 'PARAMETRE_READ', group: 'administration' },
  { label: 'Journal', icon: 'history', route: '/audit', permission: 'AUDIT_READ', group: 'administration' }
];

/** Ordre des écrans dans leur groupe, du plus consulté au moins consulté ; cette présentation ne change pas l'arrivée (`homeGuard`). */
const ORDRE_MENU = [
  '/carte', '/employees', '/entrants', '/sorties', '/cycles', '/documents', '/paie', '/heures-supp', '/banks',
  '/chantiers', '/equipes', '/functions', '/admin/users', '/admin/roles', '/admin/parametres', '/audit'
];

export const SIDEBAR_ITEMS: readonly NavItem[] = [...NAV_ITEMS].sort((a, b) => ORDRE_MENU.indexOf(a.route) - ORDRE_MENU.indexOf(b.route));
