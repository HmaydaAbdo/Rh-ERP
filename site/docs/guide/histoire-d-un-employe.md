---
title: "L'histoire d'un employé"
sidebar_position: 2
---

# L'histoire d'un employé

Youssef est un employé fictif. Son parcours montre ce que fait le module Employé, et ce que chaque moment change ailleurs.

```mermaid
stateDiagram-v2
  direction LR
  [*] --> EnPoste : embauche
  EnPoste --> EnPoste : modification, paie du mois
  EnPoste --> Sorti : sortie STC ou Abandon
  Sorti --> EnPoste : réembauche, nouvelle période
  Sorti --> EnPoste : rétablissement, même période
  EnPoste : En poste
```

## Mars : Youssef arrive

La chargée RH crée sa fiche : nom, CIN, date de naissance, fonction de maçon, chantier. Elle n'a pas encore son salaire :
la fiche est créée quand même, avec le signal « Salaire à compléter ». Le chantier compte une personne de plus.
→ [Embaucher](../processus/embaucher.mdx)

## Avril : il est en règle

Sa déclaration CNSS est faite. Le matricule et la date arrivent par le fichier des déclarations, et « CNSS à déclarer »
disparaît. Youssef demande une attestation de travail : elle est prête en Word.
→ [Importer les déclarations CNSS](../processus/importer-les-declarations-cnss.mdx) ·
[Délivrer un document](../processus/delivrer-un-document.mdx)

## Juin : la paie le suit

Youssef change de chantier. Le fichier de paie de juin le montre, le gestionnaire de paie confirme, et la fiche se met à jour.
Ses bulletins d'avant gardent l'ancien chantier : le passé ne change pas.
→ [Suivre la paie du mois](../processus/suivre-la-paie-du-mois.mdx)

## Septembre : il part

Son départ est enregistré en « STC ». En une seule fois, la fiche passe à « Sorti », le bulletin du mois porte « STC »,
ses heures supplémentaires sont recalculées et ses accès sont coupés.

Il demande un certificat de travail. Il manque la fin de sa déclaration CNSS : la chargée RH la saisit sur place, et le
certificat est prêt en Word, « depuis » le début « jusqu'à » la fin de sa déclaration.
→ [Enregistrer une sortie](../processus/enregistrer-une-sortie.mdx) ·
[Délivrer un certificat de travail](../processus/delivrer-un-certificat-de-travail.mdx)

## Janvier : il revient

On ne crée pas de deuxième fiche. Youssef est réembauché sur la sienne, avec une nouvelle date d'embauche. Sa première
période reste entière. Il faut le déclarer de nouveau à la CNSS : la fiche le signale.
→ [Réembaucher](../processus/reembaucher.mdx)

## Et chacun voit ce qui le concerne

Pendant toute cette histoire, la chargée RH suit la CNSS et la banque de Youssef, sans voir son salaire. Le gestionnaire de
paie suit son salaire, sans voir sa CNSS ni son RIB, et peut pourtant lui délivrer une attestation. Ces règles sont des
permissions : l'administrateur les change pour un rôle ou pour une personne.
→ [Administrer les droits](../processus/administrer-les-droits.mdx)

## Ce qu'il faut retenir

- **Une personne, une fiche**, reconnue par son CIN.
- **Chaque passage est une période**, avec sa date d'embauche, sa déclaration et sa sortie.
- **Un départ s'enregistre une fois**, et les autres modules suivent.
- **Rien d'important ne se fait en silence** : l'application montre, on confirme, elle garde la trace.
