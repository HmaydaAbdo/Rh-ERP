import type { Scenario } from '../scenario';

/** Chapitre « Embauche » : la chargée RH crée la fiche de Youssef, un employé fictif, sans connaître encore son salaire. */
export const EMBAUCHE: Scenario = {
  id: 'embauche',
  page: 'embaucher',
  depart: '/employees',
  recit:
    'Youssef commence sur le chantier C168. La chargée RH a son identité et son poste, mais pas encore son salaire. ' +
    'Les données de cet exemple sont fictives.',
  ouverture: { titre: 'Embaucher un employé', voix: 'Voici comment embaucher un employé dans Staport Intelligence.' },
  fin: { titre: 'Une personne, une seule fiche.', voix: 'Une personne, une seule fiche. Tout le reste part de là.' },
  etapes: [
    {
      id: '1-liste',
      titre: 'Partir de la liste des employés',
      texte: 'Dans l’écran **Employés**, le bouton **Nouvel employé** ouvre une fiche vide.',
      voix: 'Youssef rejoint l’entreprise. Tout part de la liste des employés, avec le bouton Nouvel employé.',
      gestes: [],
      attendu: ['Nouvel employé']
    },
    {
      id: '2-identite',
      titre: 'Saisir l’identité',
      texte:
        'Le nom, le CIN et la date de naissance sont obligatoires. Si le CIN existe déjà, l’écran montre à qui il appartient : ' +
        'on ne crée jamais deux fiches pour une personne.',
      voix: 'On saisit son identité. Le CIN est unique : si la personne est déjà connue, l’application le dit tout de suite.',
      gestes: [
        { type: 'clic', role: 'button', nom: 'Nouvel employé' },
        { type: 'remplir', champ: 'Nom & prénom', valeur: 'EXEMPLE YOUSSEF' },
        { type: 'remplir', champ: 'CIN', valeur: 'ZZ100200' },
        { type: 'remplir', champ: 'Date de naissance', valeur: '1995-05-12' }
      ],
      attendu: ['Identité']
    },
    {
      id: '3-emploi',
      titre: 'Choisir le poste et le chantier',
      texte: 'La date d’embauche n’est jamais future. La fonction et le chantier sont obligatoires, l’équipe est facultative.',
      voix: 'Puis son emploi : la date d’embauche, la fonction et le chantier.',
      gestes: [
        { type: 'remplir', champ: 'Date d\'embauche', valeur: '2026-12-01' },
        { type: 'choisir', champ: 'Fonction', option: 'MACON' },
        { type: 'choisir', champ: 'Chantier', option: 'C168' }
      ],
      attendu: ['Emploi']
    },
    {
      id: '4-fiche',
      titre: 'Créer la fiche',
      texte:
        'Le bouton **Créer** enregistre la fiche. Le salaire est facultatif : sans lui, la fiche est créée et marquée « À compléter ». ' +
        'Youssef est en poste, et le chantier compte une personne de plus.',
      voix: 'On crée. Le salaire manque encore ? Ce n’est pas bloquant, la fiche le signale. Youssef est en poste.',
      gestes: [{ type: 'clic', role: 'button', nom: 'Créer' }],
      attendu: ['EXEMPLE YOUSSEF', 'Le salaire manque sur cette fiche.', 'À compléter']
    }
  ]
};
