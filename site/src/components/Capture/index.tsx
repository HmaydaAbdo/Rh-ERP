import type {ReactNode} from 'react';
import clsx from 'clsx';
import useBaseUrl from '@docusaurus/useBaseUrl';
import ThemedImage from '@theme/ThemedImage';
import styles from './styles.module.css';

type Props = {
  /** Nom de la capture dans `static/img/vitrine/`, sans thème ni extension (`frontend/e2e/vitrine.spec.ts` les écrit). */
  nom: 'employes' | 'paie-analytique' | 'paie-cartes' | 'assistant';
  alt: string;
  legende?: ReactNode;
  /** Première image de la page : chargée tout de suite. */
  prioritaire?: boolean;
};

/** Écran réel de l'application, dans le thème choisi par le lecteur. */
export default function Capture({nom, alt, legende, prioritaire = false}: Props): ReactNode {
  return (
    <figure className={styles.capture}>
      <div className={clsx(styles.cadre, nom === 'assistant' && styles.droite)}>
        <ThemedImage
          alt={alt}
          width={1920}
          height={nom === 'assistant' ? 1440 : 1200}
          loading={prioritaire ? 'eager' : 'lazy'}
          sources={{
            light: useBaseUrl(`/img/vitrine/${nom}-light.png`),
            dark: useBaseUrl(`/img/vitrine/${nom}-dark.png`),
          }}
        />
      </div>
      {legende && <figcaption>{legende}</figcaption>}
    </figure>
  );
}
