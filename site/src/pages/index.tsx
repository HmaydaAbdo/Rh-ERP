import type {ReactNode} from 'react';
import Link from '@docusaurus/Link';
import useBaseUrl from '@docusaurus/useBaseUrl';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';
import Capture from '@site/src/components/Capture';
import styles from './index.module.css';

type Volet = {
  titre: string;
  texte: string;
  points: string[];
  lien: {vers: string; texte: string};
  capture: ReactNode;
};

const VOLETS: Volet[] = [
  {
    titre: 'Une personne, une seule fiche',
    texte:
      'De l’embauche au départ, puis au retour : la fiche montre la situation du moment, et le passé reste consultable dans les périodes d’emploi et les bulletins.',
    points: [
      'La CIN reconnaît un ancien employé et propose de le réembaucher au lieu de créer un doublon.',
      'Attestation de travail, certificat de travail et lettre de domiciliation sortent en Word, déjà remplis.',
      'Chaque profil ne voit que les colonnes de son métier : salaire, CNSS ou banque.',
    ],
    lien: {vers: '/guide/employes', texte: 'Lire le guide des employés'},
    capture: <Capture nom="employes" alt="Liste des employés, avec identité, chantier, fonction, équipe et statut" />,
  },
  {
    titre: 'La paie du mois, comparée au mois précédent',
    texte:
      'Le fichier Excel de la paie est analysé avant d’être enregistré. Les écarts avec les fiches sont montrés, et chaque correction se confirme.',
    points: [
      'Un import n’écrase jamais un bulletin déjà enregistré.',
      'Montant, effectif, départs et coût moyen se lisent par chantier, par équipe et par fonction.',
      'Export Excel et rapport PDF prêts à transmettre.',
    ],
    lien: {vers: '/processus/suivre-la-paie-du-mois', texte: 'Voir le suivi de la paie'},
    capture: <Capture nom="paie-cartes" alt="La paie en cartes : un mois par carte, avec les écarts sur le mois précédent" />,
  },
  {
    titre: 'Un assistant qui répond avec vos chiffres',
    texte:
      'Posez la question en français. L’assistant lit les données de l’application et répond avec un tableau ou un graphique quand c’est plus clair.',
    points: [
      'Il a exactement vos droits : ce que vous ne voyez pas à l’écran, il ne vous le dit pas.',
      'Il lit les données de gestion, il ne les modifie pas.',
      'L’application reste entièrement utilisable sans lui.',
    ],
    lien: {vers: '/decouvrir/assistant', texte: 'Comprendre l’assistant'},
    capture: <Capture nom="assistant" alt="L’assistant répond à une question sur la paie par des indicateurs et un graphique par chantier" />,
  },
];

const PARCOURS = [
  {
    qui: 'Vous dirigez',
    lectures: [
      {vers: '/decouvrir/presentation', texte: 'Présentation du produit'},
      {vers: '/decouvrir/un-mois', texte: 'Un mois avec l’application'},
      {vers: '/decouvrir/securite', texte: 'Sécurité et confidentialité'},
    ],
  },
  {
    qui: 'Vous gérez le personnel',
    lectures: [
      {vers: '/processus/embaucher', texte: 'Embaucher, en vidéo'},
      {vers: '/guide/employes', texte: 'Guide des employés'},
      {vers: '/guide/histoire-d-un-employe', texte: 'L’histoire d’un employé'},
    ],
  },
  {
    qui: 'Vous gérez la paie',
    lectures: [
      {vers: '/processus/suivre-la-paie-du-mois', texte: 'Suivre la paie du mois'},
      {vers: '/processus/importer-les-heures-supplementaires', texte: 'Importer les heures supplémentaires'},
      {vers: '/decouvrir/assistant', texte: 'Interroger l’assistant'},
    ],
  },
  {
    qui: 'Vous administrez',
    lectures: [
      {vers: '/decouvrir/roles', texte: 'Qui fait quoi'},
      {vers: '/processus/administrer-les-droits', texte: 'Administrer les droits'},
      {vers: '/decouvrir/architecture', texte: 'Architecture'},
    ],
  },
];

export default function Accueil(): ReactNode {
  return (
    <Layout
      title="Le personnel et la paie de vos chantiers"
      description="Staport Intelligence réunit les employés, la paie, les heures supplémentaires et les chantiers d’une entreprise du BTP.">
      <main>
        <header className={styles.ouverture}>
          <div className="container">
            <Heading as="h1" className={styles.titre}>
              Le personnel et la paie de vos chantiers, dans un seul outil
            </Heading>
            <p className={styles.chapeau}>
              Staport Intelligence suit chaque employé de l’embauche au départ, rapproche la paie du mois des fiches et montre ce que coûte
              chaque chantier.
            </p>
            <div className={styles.actions}>
              <Link className="button button--primary button--lg" to="/decouvrir/presentation">
                Découvrir le produit
              </Link>
              <Link className="button button--outline button--primary button--lg" to="/processus/embaucher">
                Voir une embauche en vidéo
              </Link>
            </div>
            <Capture
              nom="paie-analytique"
              prioritaire
              alt="Analyse de la paie d’un mois : montant, bulletins, coût moyen, départs et évolution sur six mois"
              legende="L’analyse de la paie. Tous les noms et montants de cette documentation sont fictifs."
            />
          </div>
        </header>

        <div className="container">
          {VOLETS.map(({titre, texte, points, lien, capture}) => (
            <section key={titre} className={styles.volet}>
              <div>
                <Heading as="h2">{titre}</Heading>
                <p>{texte}</p>
                <ul>
                  {points.map((point) => (
                    <li key={point}>{point}</li>
                  ))}
                </ul>
                <Link to={lien.vers}>{lien.texte}</Link>
              </div>
              {capture}
            </section>
          ))}

          <section className={styles.video}>
            <Heading as="h2">Une embauche en 37 secondes</Heading>
            <p>
              Créer une fiche, du premier champ à l’enregistrement. Le <Link to="/processus/embaucher">pas à pas et le schéma</Link>{' '}
              accompagnent la vidéo.
            </p>
            <video controls preload="metadata" poster={useBaseUrl('/video/embauche.jpg')} aria-label="Vidéo : embaucher un employé">
              <source src={useBaseUrl('/video/embauche.mp4')} type="video/mp4" />
              <track kind="captions" srcLang="fr" label="Français" src={useBaseUrl('/video/embauche.vtt')} default />
            </video>
          </section>

          <section className={styles.controle}>
            <Heading as="h2">Vos données restent sous votre contrôle</Heading>
            <dl>
              <div>
                <dt>Hébergé chez vous</dt>
                <dd>L’application et sa base de données tournent sur votre serveur. La base n’est pas exposée à Internet.</dd>
              </div>
              <div>
                <dt>Un droit par action</dt>
                <dd>Lire un salaire, importer une paie, enregistrer un départ : chaque action s’ouvre par rôle, et peut être refusée à une personne précise.</dd>
              </div>
              <div>
                <dt>Chaque modification est tracée</dt>
                <dd>Qui, quoi, quand, avec la valeur d’avant et celle d’après. L’application ne peut pas réécrire ce journal.</dd>
              </div>
              <div>
                <dt>Sauvegarde chiffrée chaque jour</dt>
                <dd>Les archives sont gardées 30 jours et ne s’ouvrent qu’avec une clé conservée hors du serveur.</dd>
              </div>
            </dl>
            <p>
              <Link to="/decouvrir/securite">Lire la page sécurité</Link>, qui dit aussi ce qui sort du serveur, et quand.
            </p>
          </section>

          <section className={styles.parcours}>
            <Heading as="h2">Par où commencer</Heading>
            <div className={styles.profils}>
              {PARCOURS.map(({qui, lectures}) => (
                <div key={qui}>
                  <Heading as="h3">{qui}</Heading>
                  <ol>
                    {lectures.map(({vers, texte}) => (
                      <li key={vers}>
                        <Link to={vers}>{texte}</Link>
                      </li>
                    ))}
                  </ol>
                </div>
              ))}
            </div>
          </section>
        </div>
      </main>
    </Layout>
  );
}
