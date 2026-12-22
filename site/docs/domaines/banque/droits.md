---
title: "Permissions et routes : banque"
sidebar_position: 3
---

> Trace exhaustive des accès du module Banque (conventions/security.md).

## Endpoints backend

| Endpoint | Permission requise |
|---|---|
| `POST /banks` | `BANQUE_WRITE` |
| `PUT /banks/{id}` | `BANQUE_WRITE` |
| `GET /banks/{id}` | `BANQUE_READ` |
| `POST /banks/search` | `BANQUE_READ` |
| `DELETE /banks/{id}` | `BANQUE_DELETE` |
| `GET /employees/import/domiciliation/modele` | `EMPLOYEE_BANQUE_IMPORT` |
| `POST /employees/import/domiciliation/analyse` | `EMPLOYEE_BANQUE_IMPORT` et écriture du groupe banque et RIB |
| `POST /employees/import/domiciliation` | `EMPLOYEE_BANQUE_IMPORT` et écriture du groupe banque et RIB |
| `POST /employees/{id}/domiciliation-salaire` | `DOCUMENT_ADMIN_EDITER`, `EMPLOYEE_READ` et `EMPLOYEE_BANQUE_READ` ([règle](../employee/droits.md), KAN-358) ; le destinataire choisi ne reste sur la banque qu'avec `BANQUE_WRITE` |

## Groupe de droits « banque et RIB » de la fiche Employé

| Permission | Effet |
|---|---|
| `EMPLOYEE_BANQUE_READ` | Voir banque et RIB sur la fiche, filtrer et trier par banque |
| `EMPLOYEE_BANQUE_WRITE` | Les saisir ou les changer |
| `EMPLOYEE_BANQUE_IMPORT` | Utiliser l'assistant d'import des domiciliations |

## Rôles

`SYSTEM_ADMIN` et `CHARGE_RH` ont les six permissions `BANQUE_*` et `EMPLOYEE_BANQUE_*` (migration `0027`). `PAIE_MANAGER` ne
les a pas : il ne voit ni banque ni RIB, et ne délivre pas la lettre de domiciliation. Administrable ensuite via `/admin/roles`.

## Outils MCP

| Outil | Permission |
|---|---|
| `banque_rechercher` | `BANQUE_READ` |
| `banque_fiche` | `BANQUE_READ` |
