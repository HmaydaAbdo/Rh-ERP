---
title: "Module Banque"
sidebar_position: 1
---

> Référentiel des banques où les salaires sont domiciliés, et **domiciliation irrévocable du salaire** d'un employé : sa
> banque, son RIB et la lettre Word adressée au directeur de l'agence. Décisions du propriétaire du 2026-12-16.

---

## Vue d'ensemble

| | |
|---|---|
| Backend | `api/src/staport/domains/banque/` (référentiel) et `api/src/staport/domains/employee/` (RIB, import, lettre) |
| Frontend | `frontend/src/app/portail/banque/` (écran Banques) et fiche Employé |
| Tables | `banque`, colonnes `employe.banque_id` et `employe.rib` |
| Endpoints | `/banks`, `/banks/search`, `/employees/import/domiciliation*`, `/employees/{id}/domiciliation-salaire` |
| Migration | `0027_banques_et_rib` |

### Guide agent

- Une banque a un **nom complet** (imprimé dans la lettre), un **sigle** unique et le **genre du directeur** (Monsieur ou
  Madame, facultatif : il pré-remplit le destinataire de la lettre, qui se choisit sinon sur place à l'impression).
- L'employé porte `banque_id` et `rib`, **toujours ensemble ou aucun** (contrainte `ck_employe_banque_avec_rib`). Le RIB
  compte 24 chiffres, sa clé (les deux derniers) suit la norme `97 - ((22 premiers chiffres x 100) mod 97)`, il est unique
  (`uk_employe_rib`) ; la base applique les mêmes règles que l'API.
- **Aucun RIB réel n'est dans Git ni dans une migration** : les données arrivent par l'assistant d'import.
- Les RIB ne sont jamais rendus en entier à l'IA ni dans les comptes rendus d'import : seuls les quatre derniers chiffres.

## Couche application

- **Référentiel.** `POST /banks`, `PUT /banks/{id}`, `GET /banks/{id}`, `POST /banks/search` (avec l'effectif domicilié) et
  `DELETE /banks/{id}` (refusé en `409` tant qu'un employé y est domicilié). Version optimiste, audit (`BANQUE_CREATION`,
  `BANQUE_MODIFICATION`, `BANQUE_SUPPRESSION`, historique `banque_aud`). Nom et sigle uniques sans casse.
- **Banques de départ** (créées par la migration) : Al Barid Bank, Attijariwafa (qui reprend Wafacash), Banque Populaire,
  CIH, Crédit Agricole, Bank of Africa, Crédit du Maroc, Saham, Barid Cash, Cash Plus.
- **Fiche Employé.** Groupe de droits à part « banque et RIB » (`EMPLOYEE_BANQUE_READ`, `EMPLOYEE_BANQUE_WRITE`), voir
  [droits](droits.md) ; filtres « banque » et « RIB manquant », tri par banque.
- **Import des domiciliations** (`EMPLOYEE_BANQUE_IMPORT`), comme l'import CNSS : l'assistant analyse le fichier
  (`POST /employees/import/domiciliation/analyse`, rien n'est écrit) puis l'enregistre (`POST /employees/import/domiciliation`).
  Le fichier est un `.xlsx` dont l'en-tête (cherché dans les quinze premières lignes) contient `CIN`, `Banque` et
  `Compte N°` ; l'employé est retrouvé par son CIN, la banque par son nom complet ou son sigle. Un CIN inconnu, une banque
  inconnue, un RIB faux ou en doublon **ignorent la ligne avec sa raison** sans bloquer le reste ; un employé déjà
  domicilié à l'identique est « inchangé » ; une domiciliation **différente est signalée** (RIB masqué) et ne change que si
  `mettreAJour` est demandé. L'import peut être rejoué à tout moment. Audit `EMPLOYE_IMPORT_DOMICILIATION`.
- **Lettre Word.** `POST /employees/{id}/domiciliation-salaire` (`DOCUMENT_ADMIN_EDITER` et `EMPLOYEE_BANQUE_READ`, corps
  `{civilite, genreDirecteur}`), sur le papier à en-tête de l'attestation de travail : « À Monsieur le Directeur d'… » ou
  « À Madame la Directrice … », objet « Domiciliation irrévocable du salaire », trois paragraphes (instruction irrévocable
  de virement, accord préalable de la banque pour tout changement, solde de tout compte en cas de départ). Le
  **destinataire se choisit à l'impression** (champ « Destinataire », pré-rempli par la banque) : un choix nouveau ne
  reste sur la banque (audit `BANQUE_MODIFICATION`, origine `DOMICILIATION_SALAIRE`) que pour qui a `BANQUE_WRITE` ; pour
  les autres, il ne sert qu'à cette lettre (décision du 2026-12-22, KAN-358), comme la civilité sur la fiche. Le choix sur
  place date du 2026-12-18 ( en production, 9 banques sur 10 n'avaient pas de genre et la lettre était refusée pour 272
  domiciliés). Refusée (`400`) si l'employé n'est pas en poste, sans banque ou RIB, ou sans destinataire ni sur la
  banque ni dans la demande ; l'écran affiche la raison donnée par le serveur, une seule fois.

## Couche IA

Outils MCP en lecture seule : `banque_rechercher` et `banque_fiche` (permission `BANQUE_READ`) ; `employe_fiche` rend la
banque et `ribMasque` aux seuls détenteurs de `EMPLOYEE_BANQUE_READ`. Aucun outil d'écriture.

---

## Effets entre modules

### Ce que les autres modules changent ici (effets entrants)

| Module | Effet sur Banque | Par où |
|---|---|---|
| Employé (fiche, formulaires) | Domicilie l'employé (`banque_id`, `rib`) : l'effectif de la banque change | `employee/service.py` |
| Employé (import des domiciliations) | Renseigne ou met à jour banque et RIB en lot, par CIN | `employee/import_domiciliation.py`, dans une transaction auditée |
| Paie, Heures supplémentaires, Chantier, Équipe, Fonction | Aucun | — |

### Ce que Banque change ailleurs (effets sortants)

| Module touché | Effet | Synchronisation |
|---|---|---|
| Employé | Affiche, filtre et trie par banque ; le groupe de droits masque banque et RIB aux autres rôles | lecture directe |
| Documents | La lettre de domiciliation imprime le nom de la banque et la civilité du directeur | lecture à la génération |
| IA | `banque_rechercher`, `banque_fiche`, `employe_fiche` | lecture directe |
| Suppression d'une banque | Refusée tant qu'un employé y est domicilié | clé étrangère `fk_employe_banque` |

### Écrans du portail

| Route | Écran | Permission |
|---|---|---|
| `/banks` | Banques, vue Tabulaire (sigle, nom, directeur, employés domiciliés ; voir, modifier, supprimer) | `BANQUE_READ` |
| `/banks/cartes` | Vue Cartes : fiches des banques, puis descente banque, chantier, équipe | `BANQUE_READ` |
| `/banks/analytique` | Vue Analytique : effectif **domicilié** par banque et répartitions (fiches courantes seulement, sans les fiches sans banque, aucun salaire) | `BANQUE_READ` |
| `/banks/new`, `/banks/:id/edit`, `/banks/:id` | Création, modification, fiche | `BANQUE_WRITE`, `BANQUE_READ` |
| `/documents/domiciliation` | Lettre de domiciliation (grisée avec avertissement si l'employé est sorti, sans banque ou sans RIB) | `DOCUMENT_ADMIN_EDITER` et `EMPLOYEE_BANQUE_READ` |

Cartes et Analytique utilisent les composants partagés du périmètre : la banque est une dimension (`BANQUE`, paramètre d'URL
`banqueIds`) ajoutée à `POST /employees/regroupements?dimension=BANQUE` (groupe « Sans banque » inclus ; refusé `403` sans
`EMPLOYEE_BANQUE_READ`). Le module se déclare avec `cartesFichesSeules`, car il n'expose aucun montant de paie. Le menu
« Banques » apparaît avec `BANQUE_READ`. L'assistant d'import des employés propose le type « Domiciliations » avec le modèle
Excel à remplir (`Modele_Import_Domiciliations.xlsx`).

### Processus

| Processus | Page |
|---|---|
| Importer les domiciliations des salaires | [Importer les domiciliations](../../processus/importer-domiciliations.mdx) |

## Modèle de données

| Table | Colonnes |
|---|---|
| `banque` | `nom` (unique sans casse), `sigle` (unique sans casse), `genre_directeur` (`MONSIEUR`, `MADAME` ou nul), `version` |
| `employe` | `banque_id` (FK `fk_employe_banque`), `rib` (24 chiffres, clé juste, unique) ; les deux nuls ou les deux renseignés |
