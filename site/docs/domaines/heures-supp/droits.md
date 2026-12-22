---
title: "Permissions et routes : heures-supp"
sidebar_position: 3
---

## Endpoints

| Endpoint | Permission |
|---|---|
| `POST /heures-supp/search`, `GET /heures-supp/{id}`, `POST /heures-supp/analytique`, `GET /heures-supp/periodes` | `HEURES_SUP_READ` **et** `PAIE_READ` |
| `PUT /heures-supp/{id}` | `HEURES_SUP_IMPORT` et `PAIE_READ` |
| `POST /heures-supp` | `HEURES_SUP_IMPORT`, `PAIE_READ`, `EMPLOYEE_READ` et `CHANTIER_READ` |
| `DELETE /heures-supp/{id}` | `HEURES_SUP_DELETE` et `PAIE_READ` |
| `POST /heures-supp/suppression-mois` | `HEURES_SUP_PURGE` et `PAIE_READ` |
| `POST /heures-supp/suppression-groupe` | `HEURES_SUP_PURGE` et `PAIE_READ` |
| `GET /heures-supp/import/prerequis` | `HEURES_SUP_IMPORT`, `PAIE_READ` et `CHANTIER_READ` |
| `POST /heures-supp/export/pdf` | `HEURES_SUP_READ` **et** `PAIE_READ` |
| `POST /heures-supp/analytique/export/xlsx`, `POST /heures-supp/analytique/export/pdf` | `HEURES_SUP_READ` **et** `PAIE_READ` (les mêmes que la vue Analytique qu'ils exportent) |
| `GET /heures-supp/import/modele` | `HEURES_SUP_IMPORT` **et** `PAIE_READ` |
| `POST /heures-supp/import/analyse`, `POST /heures-supp/import` | `HEURES_SUP_IMPORT`, `PAIE_READ` et `EMPLOYEE_READ` |
| `POST /heures-supp/import/corrections` | `HEURES_SUP_IMPORT`, `PAIE_READ` et `FUNCTION_READ` ; puis `EMPLOYEE_CREATE` ou `EMPLOYEE_UPDATE` et l'écriture des groupes touchés |
| `heures_supp_periodes`, `heures_supp_indicateurs`, `heures_supp_rechercher` | `IA_UTILISER`, `HEURES_SUP_READ` et `PAIE_READ` |
| `heures_supp_import_prerequis` | `IA_UTILISER`, `HEURES_SUP_IMPORT`, `PAIE_READ` et `CHANTIER_READ` |

La lecture exige `PAIE_READ`, car les réponses exposent un taux horaire dérivé du salaire et des montants dus.
Le serveur revérifie chaque permission ; masquer un bouton Angular ne constitue pas un contrôle d'accès.

Compléter le salaire manquant d'une fiche (`salaireDh`, `corrections.salaires`) demande en plus `EMPLOYEE_UPDATE` et
`EMPLOYEE_REMUNERATION_WRITE` ; sans eux, l'utilisateur peut seulement confirmer l'enregistrement à 0 DH.

## Interface

- Le menu et les routes Tabulaire, Cartes et Analytique exigent `HEURES_SUP_READ` et `PAIE_READ`.
- Les suppressions groupées depuis les cartes et la purge depuis le Tabulaire exigent `HEURES_SUP_PURGE` et `PAIE_READ` ; le serveur contrôle les deux droits sur chaque requête.
- L'importateur et le modèle Excel exigent `HEURES_SUP_IMPORT` et `PAIE_READ`.
- L'ajout depuis son écran dédié exige aussi `EMPLOYEE_READ` et `CHANTIER_READ` pour sélectionner les références ; la modification charge la ligne avec la permission de lecture.
- La création d'une fiche depuis l'assistant suit les règles d'embauche et demande `EMPLOYEE_CREATE` (voir [Paie](../paie/index.md), KAN-335) ; l'alignement d'un nom demande `EMPLOYEE_UPDATE` et l'écriture de l'Identité. `FUNCTION_READ` sert à choisir la fonction.
- Les corrections suivent le même parcours explicite que l'import Paie ; sans les droits d'Employés, l'utilisateur doit corriger la fiche avant de relancer l'analyse.

La migration `V40__permissions_heures_supp.sql` ajoute les permissions de lecture et d'import au rôle `SYSTEM_ADMIN` et au rôle
`PAIE_MANAGER`. La migration V41 ajoute les permissions distinctes de suppression unitaire et de purge ; `HEURES_SUP_PURGE`
protège la purge mensuelle et les suppressions groupées de la vue Cartes.
Les droits restent ensuite administrables dans l'écran Rôles.
