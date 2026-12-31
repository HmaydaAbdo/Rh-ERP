---
title: "Module Employé : guide métier"
sidebar_position: 2
---

> Ce guide décrit le module Employé de Staport Intelligence dans le langage du métier : ce qu'il contient, ce qu'on peut
> y faire, les règles qu'il applique, et ses liens avec les autres modules. Il ne suppose aucune connaissance technique.
> État au 22 décembre 2026.

## 1. À quoi sert le module

Le module Employé tient le **dossier de chaque personne** qui travaille ou a travaillé pour l'entreprise : qui elle est,
où elle travaille, depuis quand, comment elle est payée, si elle est déclarée à la CNSS et sur quel compte son salaire
est versé.

Il répond à quatre besoins :

| Besoin | Ce que le module apporte |
|---|---|
| Connaître l'effectif | Qui est en poste aujourd'hui, sur quel chantier, dans quelle équipe, à quelle fonction |
| Suivre les mouvements | Qui est entré, qui est sorti, qui est revenu, mois par mois |
| Tenir les obligations | Déclarations CNSS à faire, domiciliations de salaire, attestations et certificats de travail |
| Garder l'historique | Toutes les périodes d'emploi d'une personne, et la trace de chaque modification |

Tous les autres modules s'appuient sur lui : la paie, les heures supplémentaires, les chantiers, les équipes, les
documents et l'assistant Staport Intelligence.

## 2. La fiche de l'employé

Chaque personne a **une seule fiche**, reconnue par son numéro de CIN. Les informations sont rangées en six groupes ;
chaque groupe a ses propres droits de lecture et de modification (voir la section 9). Le départ (mois et motif) a aussi son
droit de lecture.

| Groupe | Informations | À savoir |
|---|---|---|
| Identité | Nom et prénom, CIN, civilité | Le CIN est unique et toujours écrit de la même façon (majuscules, sans espace) |
| Emploi | Date d'embauche, fonction, chantier, équipe, situation (en poste ou sorti) | Un employé en poste a toujours un chantier ; l'équipe est facultative |
| Données personnelles | Date de naissance | Sert au calcul de l'âge et au contrôle de l'âge à l'embauche |
| Rémunération | Salaire et type de salaire (mensuel ou journalier) | Le salaire peut être complété plus tard : la fiche est alors marquée « Salaire à compléter » |
| CNSS | Matricule CNSS, début de déclaration, et fin de déclaration après un départ | Un employé en poste non déclaré est marqué « CNSS à déclarer » |
| Banque | Banque et RIB du salaire | La banque et le RIB vont toujours ensemble |

La fiche montre aussi, sans qu'on ait à les saisir : l'ancienneté, l'âge, les périodes d'emploi successives, les mois
payés, le total perçu et le parcours mois par mois (chantier, fonction, salaire).

## 3. Les écrans

| Écran | Ce qu'on y fait |
|---|---|
| **Employés** | Chercher, filtrer, consulter, créer, modifier, importer. Trois vues : Tabulaire (la liste), Cartes (par chantier, équipe, fonction) et Analytique (indicateurs et graphiques) |
| **Fiche d'un employé** | Tout le dossier d'une personne, avec les actions Modifier, Sortie, Réembaucher, Historique et Supprimer |
| **STC / Sortie** | Les départs d'un mois, par motif, avec l'export PDF |
| **Entrants** | Les arrivées d'un mois : nouvelles embauches et retours d'anciens employés |
| **Cycles d'emploi** | Toutes les périodes d'emploi (une ligne par période), avec la déclaration CNSS de chacune et l'export Excel |
| **Documents** | L'attestation de travail, le certificat de travail et la lettre de domiciliation de salaire, prêts à imprimer |
| **Banques** | La liste des banques et le nombre d'employés domiciliés dans chacune |

### Le tableau des employés

Les colonnes sont réunies par thème, toujours dans cet ordre :

| Thème | Colonnes |
|---|---|
| Identité | CIN, nom et prénom, civilité, naissance et âge |
| Emploi | Chantier, fonction, équipe, statut, embauche, ancienneté |
| CNSS | Matricule, début et fin de déclaration |
| Paiement | Salaire, type de salaire, banque, RIB |
| Sortie | Motif et mois |

- Chacun voit les colonnes que ses droits lui ouvrent ; un thème sans colonne disparaît.
- Le CIN et le nom restent en vue quand on fait défiler le tableau.
- Le bouton « Colonnes » masque ou remet une colonne, et l'en-tête se glisse pour changer l'ordre dans son thème. Ce choix
  est retenu pour chaque utilisateur, sur son navigateur.
- L'export Excel suit le même ordre et les mêmes droits. L'ancienneté d'une personne sortie s'arrête à son mois de sortie.

**Les mêmes droits valent partout** : dans les trois vues, sur la fiche, dans l'export et par l'assistant.

Le menu de gauche se masque pour laisser la place au tableau : il s'ouvre au survol du bouton à trois traits et se referme
quand la souris le quitte.

Les filtres (nom, CIN, fonction, chantier, équipe, situation, banque, « Salaire à compléter », « CNSS à déclarer »,
« RIB manquant ») sont les mêmes dans les trois vues et restent en place quand on passe de l'une à l'autre.

Les indicateurs de la vue Analytique : effectif, en poste, sortis, âge moyen, ancienneté moyenne, embauches des douze
derniers mois, répartition par tranche d'âge et d'ancienneté, par chantier, équipe et fonction.

## 4. La vie d'un employé

### 4.1 L'embauche

Une fiche naît de trois façons :

1. **À la main**, par le bouton « Nouvel employé ».
2. **Par l'import des employés**, à partir d'un fichier Excel (plusieurs fiches à la fois).
3. **Par l'import de la paie ou des heures supplémentaires** : une personne présente dans le fichier et inconnue du système
   est proposée ; on complète ses dates de naissance et d'embauche, puis on confirme sa création.

**Une même personne n'a qu'une fiche.** Quand le CIN saisi ou lu dans le fichier ressemble à un CIN connu (un seul caractère
de différence), l'application montre la fiche existante et demande : même personne, ou deux personnes différentes ? Rien n'est
créé sans cette réponse. Cette vérification vaut pour les trois chemins ci-dessus.

Dans les trois cas, la fiche porte la **période d'emploi en cours** : sa date d'embauche, sa fonction, son chantier.

### 4.2 Les modifications

La fonction, le chantier, l'équipe, le salaire, la CNSS et la banque se modifient depuis la fiche. Deux personnes ne
peuvent pas écraser le travail l'une de l'autre : si la fiche a changé entre-temps, le système demande de la relire.

Certaines corrections sensibles demandent une **confirmation explicite** : changer un CIN, changer un matricule CNSS,
embaucher une personne de 15 à 17 ans, affecter quelqu'un à un chantier clôturé (le chantier est alors rouvert).

### 4.3 La sortie

Un départ s'enregistre avec son **mois** et son **motif**. Il n'existe que deux motifs :

| Motif | Sens |
|---|---|
| **STC** | Solde de tout compte : le départ est réglé |
| **Abandon** | La personne ne s'est plus présentée |

À la sortie, l'employé passe « Sorti », il n'a plus de chantier ni d'équipe en cours (sa fonction est gardée), et ses
accès à l'application sont coupés. Son historique reste entier. Une sortie enregistrée par erreur peut être **annulée** :
l'employé retrouve son poste, son chantier et son équipe.

Une sortie peut aussi venir de la paie (voir la section 8) ou d'un fichier de statuts (section 6). Les effets sont les mêmes.
Si la sortie est enregistrée avant la paie du mois, le dernier bulletin reprend son motif et ne la défait pas.

### 4.4 Le retour (réembauche)

Une personne sortie qui revient n'a **pas de nouvelle fiche** : on la réembauche sur sa fiche. Elle reçoit une
**nouvelle date d'embauche**, celle de sa nouvelle période, qui ne peut pas être antérieure au mois qui suit son départ.
On choisit sa fonction, son chantier, son équipe et, si besoin, son salaire.

Le matricule CNSS est gardé, mais la personne doit être **déclarée de nouveau** : la fiche reste « CNSS à redéclarer »
jusqu'à la saisie de la nouvelle date de déclaration.

### 4.5 Les périodes d'emploi

Chaque passage dans l'entreprise est une **période d'emploi** : elle commence à une embauche et se termine à une sortie.
L'écran « Cycles d'emploi » les présente toutes, avec pour chacune : la date d'embauche, le début et la fin de
déclaration CNSS, le mois de sortie, le motif, la durée et le chantier. La fiche les rappelle, de la plus récente à la plus ancienne.

### 4.6 La suppression

Supprimer une fiche est réservé à une **fiche créée par erreur**. Une fiche qui a un historique (bulletins de paie,
heures supplémentaires, sorties) ne peut pas être supprimée : on enregistre sa sortie.

## 5. Les règles de gestion

| Sujet | Règle |
|---|---|
| CIN | Obligatoire et unique. Deux fiches ne peuvent pas porter le même CIN |
| Âge | 15 ans au moins à la date d'embauche. De 15 à 17 ans, l'embauche demande une confirmation |
| Dates | La date de naissance est passée. La date d'embauche n'est jamais future |
| Salaire | Facultatif à la création. Une fois saisi, il se remplace mais ne s'efface pas |
| Type de salaire | Déduit du montant : jusqu'à 500 DH, c'est un tarif journalier ; au-delà, un salaire mensuel |
| Matricule CNSS | Des chiffres seulement, unique : un matricule n'appartient qu'à une personne |
| Déclaration CNSS | Jamais future, et **jamais antérieure à la date d'embauche** : on recrute d'abord, on déclare ensuite |
| Fin de déclaration | Facultative, pour une période terminée : elle ne précède pas le début et n'est jamais future. Hors du mois de sortie, elle est acceptée et signalée |
| Déclaration et retour | Chaque période d'emploi a sa propre déclaration. Au retour, l'ancienne date est conservée sur la période passée et une nouvelle est demandée |
| Banque et RIB | Saisis ensemble. Le RIB compte 24 chiffres, sa clé est contrôlée, et il est unique |
| Sortie | Un seul départ par personne et par mois, avec un motif : STC ou Abandon |
| Situation | Elle ne change que par une sortie, une annulation de sortie, une réembauche ou la paie ; jamais par simple saisie |

### Les signaux à traiter

Le module ne bloque pas le travail quand une information manque : il la **signale** et permet de la compléter sur place.

| Signal | Sens | Ce qu'on attend |
|---|---|---|
| Salaire à compléter | La fiche n'a pas de salaire, ou il est à 0 | La RH saisit le salaire ; il n'est jamais repris du bulletin sans elle |
| CNSS à déclarer | Employé en poste sans déclaration | Déclarer et saisir le matricule et la date |
| CNSS à redéclarer | Employé revenu, ou déclaration d'avant son embauche en cours | Saisir la nouvelle date de déclaration |
| RIB manquant | Pas de domiciliation de salaire | Saisir la banque et le RIB |
| Dates CNSS à compléter | Période terminée sans début ou sans fin de déclaration (écran « Cycles d'emploi ») | Compléter sur la fiche ou par import, avant un certificat de travail |
| Période « à vérifier » | Une date d'embauche ancienne manque | Corriger la date sur la fiche |

## 6. Les imports

Quatre imports partent du bouton « Importer » de l'écran Employés. Chacun propose son **modèle Excel** à télécharger.

| Import | Ce qu'il fait | Comment il retrouve l'employé |
|---|---|---|
| **Employés** | Crée de nouvelles fiches, fait revenir d'anciens employés et met à jour des employés en poste | Par le CIN |
| **Déclarations CNSS** | Renseigne le matricule, le début et la fin de déclaration ; une case vide ne change rien | Par le CIN, et le mois de sortie si la personne est partie plusieurs fois |
| **Domiciliations** | Renseigne la banque et le RIB du salaire | Par le CIN |
| **Statuts de sortie** | Enregistre des départs en lot (STC ou Abandon) au dernier mois de paie importé | Par le CIN |

Principes communs :

- Les quatre imports **vérifient le fichier avant d'enregistrer** : on voit ce qui sera créé, modifié, remplacé ou laissé
  de côté, puis on confirme. Rien n'est écrit avant.
- **Une référence inconnue ne se crée jamais seule** : une fonction ou un chantier absent de l'application est proposé, et
  n'est créé que si on le coche. Sinon, ses lignes sont laissées de côté : c'est souvent une faute de frappe.
- **La paie gagne** : pour un employé en poste, l'import des employés ne remplace ni la fonction ni le salaire, tenus par
  la paie. Les valeurs différentes du fichier sont montrées, sans être reprises ; un salaire vide est complété.
- **Le type de salaire n'est jamais demandé** : jusqu'à 500 DH, le salaire est un tarif journalier ; au-delà, il est
  mensuel.
- Une ligne refusée est listée avec son **numéro de ligne et sa raison** (CIN inconnu, date impossible, RIB faux…).
- Une ligne déjà à jour n'est pas réécrite ; un même fichier peut être réimporté sans risque.
- Une domiciliation qui **diffère** de celle déjà enregistrée n'est jamais remplacée en silence : elle est signalée et
  ne change que si on le demande.
- Les comptes rendus ne montrent jamais un RIB entier, seulement ses derniers chiffres.

## 7. Les documents et les exports

| Document | Contenu | Conditions |
|---|---|---|
| Attestation de travail | Atteste que la personne travaille dans l'entreprise depuis sa date de déclaration | Employé en poste, avec matricule et date de déclaration CNSS valables |
| Certificat de travail | Atteste que la personne a travaillé dans l'entreprise du début à la fin de sa déclaration CNSS | Employé sorti (STC ou Abandon), avec matricule, début et fin de déclaration |
| Lettre de domiciliation de salaire | Engagement de verser le salaire sur le compte indiqué, adressée à la banque | Employé en poste, avec banque et RIB |
| Liste des employés (Excel) | Les employés affichés, avec les filtres de l'écran | Chacun n'y trouve que les informations qu'il a le droit de lire |
| Mouvements du mois (PDF) | Les sortants et les entrants d'un mois | — |
| CNSS à déclarer (Excel) | La liste des employés à déclarer ou à redéclarer | — |
| Cycles d'emploi (Excel) | Les périodes d'emploi filtrées | — |

Quand une condition manque, le document n'est pas produit et l'écran **dit pourquoi** ; l'information manquante se
complète sur place. L'attestation et la lettre sont réservées aux employés en poste :
un employé sorti se trouve par son nom ou son CIN, mais le document est refusé : « cet employé a quitté son poste » (KAN-365).
Le certificat de travail suit la règle inverse : il est réservé aux employés sortis (KAN-366).

Une date de naissance au **1er janvier** signifie que la date est inconnue : la fiche affiche « Date inconnue » et un
âge approximatif.

## 8. Les liens avec les autres modules

```mermaid
flowchart LR
  subgraph Tiennent["Ce qui met la fiche à jour"]
    RH[Saisie et imports RH]
    P[Paie du mois]
    H[Heures supplémentaires]
  end
  E(("Fiche de l'employé"))
  subgraph Lisent["Ce qui suit la fiche"]
    C[Chantiers, équipes, fonctions, banques]
    D[Attestation, certificat et domiciliation]
    A[Comptes d'accès]
    I[Tableau de bord et assistant]
  end
  RH --> E
  P -- fonction, chantier, équipe, départs --> E
  H -- salaire manquant --> E
  E -- sortie : bulletin et heures du mois --> P
  E --> C
  E --> D
  E -- sortie : accès coupés --> A
  E --> I
```

Chaque processus a sa page et son schéma : voir [Processus](../../processus/index.md) ; l'[embauche](../../processus/embaucher.mdx)
a aussi sa vidéo. Pour une lecture en histoire :
[L'histoire d'un employé](../../guide/histoire-d-un-employe.md).

### 8.1 Ce que le module Employé apporte aux autres

| Module | Ce qu'il reçoit du module Employé |
|---|---|
| **Paie** | L'identité de chaque personne payée (par son CIN). Une sortie enregistrée sur la fiche marque le bulletin du mois « STC » ou « Abandon » ; son annulation retire la marque |
| **Heures supplémentaires** | L'employé concerné et son salaire de référence. Quand un employé sort dans le mois, ses heures suivent la règle du solde de tout compte |
| **Chantiers** | L'effectif en poste de chaque chantier. Une affectation à un chantier clôturé le rouvre, après confirmation |
| **Équipes** | L'effectif de chaque équipe |
| **Fonctions** | Le nombre de personnes par fonction ; une fonction utilisée ne peut pas être supprimée |
| **Banques** | Le nombre d'employés domiciliés dans chaque banque ; une banque utilisée ne peut pas être supprimée |
| **Documents** | Les informations de l'attestation, du certificat de travail et de la lettre de domiciliation. Une sortie ferme l'attestation et la lettre, et ouvre le certificat |
| **STC / Sortie, Entrants, Cycles d'emploi** | Les départs et les périodes, lus en direct sur les fiches |
| **Comptes d'accès** | À la sortie d'un employé, ses accès à l'application sont coupés ; à son retour, ils peuvent être rétablis |
| **Carte et tableau de bord** | Les effectifs par chantier et les indicateurs d'accueil |

### 8.2 Ce que les autres modules changent dans le module Employé

| Module | Son effet sur les fiches |
|---|---|
| **Paie (import du mois)** | C'est la source principale de mise à jour. La fiche suit le **dernier mois de paie importé** : nom, fonction, chantier et équipe ; le salaire, après confirmation. Une personne inconnue est proposée à la création. Un employé sorti présent dans le fichier **revient en poste**, avec une nouvelle date d'embauche à donner. Un employé en poste absent du fichier est **proposé en départ** (Abandon), à confirmer. Un bulletin marqué STC ou Abandon **enregistre la sortie** |
| **Paie (bulletin saisi ou corrigé à la main)** | Le dernier bulletin donne aussi sa fonction, son chantier et son équipe à la fiche. Marqué STC ou Abandon, il enregistre le départ et coupe les accès ; la marque retirée, la personne revient en poste et retrouve ses accès |
| **Paie (suppression d'un mois)** | Les départs que ce mois avait enregistrés sont retirés, et les accès rendus ; tout revient si le mois est rétabli |
| **Chantiers** | Clôturer ou renommer un chantier se voit aussitôt sur les fiches qui y sont affectées |
| **Équipes et Fonctions** | Renommer une équipe ou une fonction se voit aussitôt sur les fiches |
| **Banques** | Renommer une banque se voit aussitôt ; le destinataire de la lettre de domiciliation (directeur ou directrice) est tenu sur la banque |
| **Heures supplémentaires** | L'import peut créer une personne inconnue ou aligner un nom, sur confirmation. Un salaire vide ou à 0 peut être complété depuis la saisie ou l'import des heures, par qui a le droit de modifier le salaire. Un salaire déjà utilisable n'est jamais remplacé |
| **Documents** | La civilité choisie pour un document est retenue sur la fiche ; les dates CNSS complétées pour un certificat sont gardées sur la période quittée |
| **Comptes d'accès** | Un compte peut être rattaché à une fiche ; supprimer la fiche le détache sans le supprimer |
| **Administration (rôles et utilisateurs)** | Les permissions décident des champs visibles, des actions possibles et des documents délivrés, sans toucher aux données |

### 8.3 Une seule vérité par information

Pour éviter les contradictions, chaque information n'est tenue qu'à un endroit :

- le **salaire actuel** est sur la fiche ; le salaire d'un mois passé est sur le bulletin de ce mois ;
- le **départ** est enregistré une seule fois ; la paie, les heures supplémentaires, les effectifs et les cycles le
  lisent directement ;
- les **périodes d'emploi** ne sont pas ressaisies : elles se déduisent de la fiche, des départs et des bulletins.

## 9. Qui peut faire quoi

Les droits se règlent à deux niveaux : **par action** (consulter, créer, modifier, sortir, réembaucher, importer,
exporter, supprimer, délivrer un document) et **par groupe d'informations** (identité, emploi, données personnelles,
rémunération, CNSS, banque, sortie). Une personne qui n'a pas le droit de lire un groupe ne le voit ni dans le tableau, ni sur
la fiche, ni dans l'export, ni par l'assistant.

### Ce que voit chaque profil

| Informations | Administrateur | Gestionnaire de paie | Chargé RH |
|---|---|---|---|
| Identité, naissance et âge | oui | oui | oui |
| Emploi, statut, embauche, ancienneté | oui | oui | oui |
| CNSS : matricule, début, fin | oui | non | oui |
| Salaire et type de salaire | oui | oui | non |
| Banque et RIB | oui | non | oui |
| Sortie : motif et mois | oui | oui | non |

### Ce que fait chaque profil

| Profil | Ce qu'il fait sur les employés |
|---|---|
| **Administrateur** | Tout, y compris la suppression d'une fiche et la gestion des droits |
| **Gestionnaire de paie** | Crée, modifie, sort et réembauche ; gère le salaire ; importe la paie et les heures supplémentaires ; délivre l'attestation et le certificat de travail |
| **Chargé RH** | Crée, modifie, sort et réembauche ; gère la CNSS, les banques et les domiciliations ; délivre les trois documents |
| **Direction** | Consulte la carte des chantiers ; n'ouvre pas l'écran Employés |

Trois précisions :

- L'attestation et le certificat impriment le matricule et les dates CNSS. Le gestionnaire de paie les délivre donc avec ces
  informations, alors qu'il ne les voit pas dans le tableau, la fiche ni l'export.
- Le chargé RH ne voit pas les départs dans l'écran Employés. Les écrans « STC / Sortie » et « Cycles d'emploi » ont leur propre droit, qu'il
  a aujourd'hui.
- Une information manquante est complétée par le profil qui a le droit de l'écrire : le salaire par la paie, la CNSS et la
  banque par la RH.

### Tout se règle dans l'administration

Ces tableaux décrivent le réglage livré. L'administrateur le change quand il veut, sans intervention technique :

- **pour un rôle**, écran Rôles : il coche ou décoche une permission, et toutes les personnes du rôle suivent ;
- **pour une personne**, écran Utilisateurs : il lui retire une permission, même si son rôle la donne ;
- pour **ajouter** un droit à une seule personne, il lui donne un rôle qui le porte.

Le changement prend effet au renouvellement de la session, en quinze minutes au plus par défaut. Le pas à pas et son schéma
sont dans [Administrer les droits](../../processus/administrer-les-droits.mdx).

## 10. La traçabilité

Chaque opération qui change une fiche est **enregistrée** : qui l'a faite, quand, et ce qui a changé (ancienne et
nouvelle valeur). Cela couvre la création, la modification, la sortie, l'annulation, la réembauche, la suppression et
chaque import. Le bouton « Historique » de la fiche montre cette trace ; les consultations ne sont pas enregistrées.

Les corrections faites en masse sur les données sont tracées de la même façon. Exemple : le 18 décembre 2026, les fiches
dont la déclaration CNSS était antérieure à la date d'embauche ont été remises en ordre, et chaque fiche touchée garde
la trace de son ancienne date.

## 11. L'assistant Staport Intelligence

L'assistant répond en langage courant aux questions sur les employés, depuis l'écran où l'on se trouve : « Combien
d'employés en poste ? », « Quel est l'effectif par chantier ? », « Qui est sorti en novembre ? », « Quel est le parcours
de tel employé ? ». Il sait chercher une personne, lire sa fiche et ses périodes d'emploi, compter et répartir les
effectifs, lister les départs d'un mois et retracer un parcours à partir des bulletins.

Il travaille **en lecture seule** : il ne crée, ne modifie et ne supprime rien. Il respecte **les mêmes droits que les
écrans** : une information que l'utilisateur ne peut pas lire (salaire, CNSS, banque, date de naissance, sortie) ne lui est pas
donnée. Chaque chiffre qu'il annonce vient des données du système au moment de la question, et il peut ouvrir l'écran
correspondant, déjà filtré, pour vérifier ou agir.
