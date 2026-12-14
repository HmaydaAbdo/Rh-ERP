---
title: "Permissions et routes : function"
sidebar_position: 3
---

> Trace exhaustive des accès du module Function. Toute évolution des autorisations de ce module
> met à jour ce fichier dans le même changement (conventions/security.md).

## Endpoints backend

| Endpoint | Permission requise |
|---|---|
| `POST /functions` | `FUNCTION_WRITE` |
| `PUT /functions/{id}` | `FUNCTION_WRITE` |
| `GET /functions/{id}` | `FUNCTION_READ` |
| `POST /functions/search` | `FUNCTION_READ` |
| `GET /functions/export` | `FUNCTION_READ` |
| `DELETE /functions/{id}` | `FUNCTION_DELETE` |
| `POST /functions/import` | `FUNCTION_IMPORT` |
| `GET /functions/import/modele` | `FUNCTION_IMPORT` |

## Frontend

| Élément | Condition |
|---|---|
| Lien sidebar « Fonctions » | `FUNCTION_READ` (`NAV_ITEMS`) |
| Routes `/functions`, `/functions/cartes`, `/functions/analytique` et `/functions/:id` | `authGuard` + `permissionGuard` (`FUNCTION_READ`) |
| Routes `/functions/new` et `/functions/:id/edit` | `authGuard` + `permissionGuard` (`FUNCTION_WRITE`) |
| Boutons « Nouvelle fonction » et « Modifier » (liste, détail) | `FUNCTION_WRITE` — `canWrite()` |
| Boutons « Importer » / « Modèle Excel » (en-tête commun aux trois vues) | `FUNCTION_IMPORT` — `canImport()` |
| Bouton « Exporter » (en-tête commun aux trois vues) | `FUNCTION_READ` (accès à l'écran) |
| Bouton « Supprimer » (liste) | `FUNCTION_DELETE` — `canDelete()` |
| Effectifs des fiches Employé dans Cartes et Analytique | Appel au service Employé uniquement avec `EMPLOYEE_READ` |
| Indicateurs et montants Paie dans Cartes et Analytique | Appel au service Paie uniquement avec `PAIE_READ` |

## Note — import automatique de fonctions depuis Paie

L'import de paie crée les fonctions dont l'abréviation est inconnue (voir [Paie](../paie/index.md)),
sans libellé, uniquement si l'utilisateur qui déclenche l'import a aussi `FUNCTION_WRITE` ; sinon l'absence
est signalée dans l'analyse et bloque l'import.

## Rôles disposant de ces permissions (seed initial)

`SYSTEM_ADMIN` et `PAIE_MANAGER` ont les quatre permissions (voir
`V4__seed_permissions_et_roles.sql`) — administrable ensuite via `/admin/roles`.
