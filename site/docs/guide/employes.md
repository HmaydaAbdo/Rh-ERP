---
title: "Guide : les employés"
sidebar_position: 1
---

Ce guide s'adresse aux utilisateurs de Staport Intelligence. Il explique comment suivre un employé, de son embauche à
son départ, puis à son retour. Un bouton absent ou grisé signifie que votre compte n'a pas le droit correspondant :
demandez-le à votre administrateur.

## Une personne, une fiche

Chaque personne a **une seule fiche**, reconnue par sa **CIN**. La fiche montre sa situation du moment : fonction,
chantier, équipe, salaire, et s'il est « En poste » ou « Sorti ». Le passé reste dans les bulletins de paie, les départs
enregistrés et les périodes d'emploi.

## Lire le tableau

Les colonnes sont réunies par thème : Identité, Emploi, CNSS, Paiement, Sortie. Vous voyez celles que vos droits ouvrent, et
les mêmes règles valent dans les trois vues, sur la fiche et dans l'export.

- Bouton « Colonnes » : masquer ou remettre une colonne.
- Glisser un en-tête : changer l'ordre dans son thème.
- Votre choix est retenu sur votre navigateur.
- Le menu de gauche s'ouvre en passant la souris sur le bouton à trois traits, et se referme quand vous le quittez.

Une information vous manque ? Votre administrateur peut
[ouvrir ou fermer un droit](../processus/administrer-les-droits.mdx), pour un rôle ou pour vous seul.

## Embaucher

Écran **Employés**, bouton « Nouvel employé ». Voir la [vidéo, le schéma et le pas à pas](../processus/embaucher.mdx).

- Obligatoires : nom et prénom, CIN, date de naissance, date d'embauche, fonction et chantier.
- Le salaire peut être saisi plus tard : la fiche est alors marquée « Salaire à compléter ».
- La date d'embauche ne peut pas être dans le futur.
- Il faut avoir 15 ans au moins à l'embauche. De 15 à 17 ans, une confirmation est demandée.
- Un chantier clôturé peut être réouvert à cette occasion, si vous en avez le droit. Quand on clôture un chantier,
  l'application annonce le nombre d'employés en poste qui y sont encore affectés.
- Si la CIN appartient à un ancien employé, l'application vous propose de le **réembaucher** au lieu de créer un doublon.

## Corriger une fiche

Bouton « Modifier ». Vous pouvez corriger les informations, mais :

- le statut « En poste » ou « Sorti » ne se change pas ici (utilisez « Sortie » ou « Réembaucher ») ;
- un salaire enregistré se remplace, il ne s'efface pas ;
- changer une CIN ou un matricule CNSS demande une confirmation.

## Enregistrer un départ

Bouton « Sortie » sur la fiche ou dans la liste. Indiquez le mois et le motif : **STC** (solde de tout compte) ou
**Abandon** (la personne ne s'est plus présentée).

La fiche passe « Sorti », sans chantier ni équipe, et le compte de connexion lié à cette personne est désactivé.

Si le départ est annulé (erreur, ou employé resté après négociation d'un STC), le bouton « Rétablir en poste » sur la
fiche de l'employé sorti le remet « En poste » sans réembauche, même si une paie existe déjà après la sortie. Il retrouve
son chantier et son équipe d'avant la sortie, son compte de connexion est réactivé, et le bulletin et les heures
supplémentaires du mois de la sortie repassent en règle normale (plus de STC). Cela vaut aussi pour un départ venu d'un
bulletin « STC » ou « sortie ».

## Réembaucher

Bouton « Réembaucher » sur un employé sorti. Donnez la **nouvelle date d'embauche**, après le départ. Les autres
informations sont préremplies. Une nouvelle période d'emploi commence et l'ancienneté repart de zéro.

Un départ et un retour dans le même mois sont une simple absence : annulez la sortie.

### Redéclarer à la CNSS

Une personne qui revient est **à redéclarer à la CNSS**. Son numéro CNSS est gardé ; seule la date est à refaire.
La réembauche et la paie ne sont pas bloquées : seule l'attestation de travail attend la nouvelle date.

- saisissez-la dans « Réembaucher » si vous la connaissez déjà, sinon laissez le champ vide ;
- ensuite, saisissez-la depuis la fiche ou l'écran **Documents** (« Saisir la nouvelle date »), ou par l'import CNSS ;
- dans **Employés**, la case « CNSS à déclarer » montre toutes les personnes à déclarer : celles qui reviennent, et
  aussi celles qui n'ont jamais eu de date de déclaration CNSS, avec un export Excel.
- sur la fiche, le badge « CNSS à déclarer » (ou « CNSS à redéclarer » pour une personne revenue) rappelle ce qui reste à faire.

## Supprimer

La suppression sert uniquement à effacer une fiche **créée par erreur**. Une personne qui a des bulletins, des heures
supplémentaires ou un départ ne se supprime pas : enregistrez sa sortie.

## Importer depuis Excel

Écran **Employés**, bouton « Importer ». Partez toujours du modèle téléchargé, sans changer ses colonnes. L'application
analyse le fichier avant d'écrire :

| La CIN du fichier | Ce qui se passe |
|---|---|
| est inconnue | une fiche est créée |
| est celle d'un ancien employé | il est réembauché |
| est celle d'un employé en poste | son nom, ses dates et son chantier sont mis à jour s'ils diffèrent ; sa fonction et son salaire restent, car la paie les tient (un salaire vide est complété) |

Une fonction ou un chantier inconnu de l'application n'est créé que si vous **cochez sa création** à l'étape
« Vérification ». Si c'est une faute de frappe, laissez la case vide et corrigez le fichier. Le type de salaire n'est pas
demandé : jusqu'à 500 DH, c'est un tarif journalier ; au-delà, un salaire mensuel.

Une ligne incorrecte est ignorée, avec sa raison ; les autres sont enregistrées.

Les **déclarations CNSS** s'importent par le même bouton. Le fichier est aussi vérifié avant l'enregistrement : vous voyez
ce qui sera enregistré, les déclarations remplacées et les lignes ignorées avec leur raison.

Remplissez ce que vous avez : seul le CIN est obligatoire et **une case vide ne change rien**. Le plus rapide est de partir
d'un modèle déjà rempli : « Employés sortis, dates manquantes » ou « Employés en poste à déclarer ». Ajoutez le début, la fin,
ou les deux, puis redéposez le fichier.

Les **statuts de sortie** aussi (type « Statuts de sortie », droit de sortie) : un fichier avec une colonne CIN et une
colonne Statut, « sortie » (Abandon) ou « STC ». Les autres colonnes (nom, fonction) ne sont pas lues : votre fichier
habituel convient. Toutes les sorties se posent au **dernier mois de paie importé**. L'assistant les montre en groupes
(STC, Abandons, Motifs à corriger quand le mois a déjà une sortie avec l'autre motif), cochées d'office : confirmez une
par une ou par « Tout confirmer » / « Tout décocher ». Un CIN inconnu, un statut illisible ou un employé sans paie ce
mois-là est listé dans « Non traitées » sans bloquer le reste.

Les exports (liste des employés en Excel avec les filtres affichés, Mouvements du mois en PDF, CNSS à déclarer en Excel quand ce filtre est posé) sont réunis dans le menu
du bouton « Exporter ».

## Ce que la paie fait aux fiches

La fiche suit la dernière paie. Pendant l'import de paie :

- vous **confirmez les départs**, un par un ou en lot : « STC », ou « Abandon » (observation « sortie », ou employé payé le mois précédent et absent du fichier) ;
- pour un ancien employé présent dans le fichier, vous donnez sa **nouvelle date d'embauche** ;
- pour une CIN inconnue, vous pouvez créer la fiche sur place, avec les mêmes règles qu'à l'embauche ;
- si cette CIN ressemble à une CIN connue (un seul caractère de différence), l'application affiche « Doublon probable » et la
  fiche ressemblante. Si c'est la même personne, corrigez la CIN dans le fichier. Sinon, cochez « Ce sont deux personnes
  différentes ». Le formulaire de création pose la même question.

L'import signale aussi les personnes **de nouveau payées après une absence** : un ou plusieurs mois sans paie, sans sortie
enregistrée. C'est un avertissement : lisez, puis continuez. Si la personne avait quitté l'entreprise, enregistrez d'abord sa
sortie. Le même avertissement paraît quand vous créez un bulletin à la main.

Ces actions demandent les mêmes droits que sur la fiche (créer, sortie, réembauche).

## Suivre les mouvements

| Écran | Ce qu'il montre |
|---|---|
| **Entrants** | les personnes payées ce mois-ci et pas le mois précédent : nouvelles embauches et retours |
| **STC / Sortie** | les départs du mois, par motif |
| **Cycles d'emploi** | toutes les périodes d'emploi, une ligne par embauche |

« Entrants » et « STC / Sortie » s'ouvrent sur le dernier mois qui a une paie.

Ces écrans proposent trois vues : un tableau, des cartes et des graphiques. Les montants ne s'affichent qu'aux
personnes autorisées à voir les salaires.

### Une période « À vérifier »

Elle signale un retour sans nouvelle date d'embauche, ou une date manquante. Ouvrez la fiche, puis « Modifier », et
saisissez la bonne date d'embauche, postérieure au dernier départ.

Pour les départs anciens, certaines dates d'embauche ont été déduites de la paie : elles peuvent être plus tardives que
la date réelle.

## Attestation de travail

Écran **Documents**. Le chargé RH et le gestionnaire de paie la délivrent. Elle est disponible pour un employé en poste et déclaré à la CNSS (après un retour : redéclaré) ;
la liste propose les employés en poste et indique à côté du nom ce qui manque ; un employé sorti se trouve par son nom ou son CIN, mais le document est refusé : « cet employé a quitté son poste » (KAN-365). La date « depuis le » est celle de la déclaration CNSS. Le document Word peut être retouché avant
impression.

## Certificat de travail

Écran **Documents**, lien « Certificat de travail ». Il est réservé aux personnes **sorties**, en STC ou en abandon. « Depuis
le … jusqu'au … » reprend le début et la fin de déclaration CNSS de la période quittée.

1. Cherchez la personne par son nom ou son CIN.
2. Si elle est partie plusieurs fois, choisissez la période. La dernière est proposée.
3. S'il manque une date, la page le dit : cliquez sur « Compléter les dates CNSS » et saisissez-la.
4. Vérifiez la civilité, puis « Télécharger en Word ».

La fin de déclaration est facultative tant que personne ne demande de certificat. Elle se saisit à quatre endroits :

| Où | Quand |
|---|---|
| Fenêtre « Sortie » | vous la connaissez déjà au moment du départ |
| Fiche, onglet « Périodes d'emploi » | vous la complétez plus tard, pour une personne |
| Écran **Documents** | elle manque au moment du certificat |
| Import des déclarations CNSS | vous en avez plusieurs à saisir |

L'écran **Cycles d'emploi**, avec la case « Dates CNSS à compléter », montre toutes les périodes concernées.
