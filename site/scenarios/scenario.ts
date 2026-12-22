/**
 * Un chapitre de la documentation client et de la vidéo (KAN-359) : un seul fichier par chapitre, d'où sortent la page
 * « Pas à pas » du site, ses captures et le texte de la voix off. `frontend/e2e/scenarios.spec.ts` rejoue les gestes sur
 * l'application avec des données fictives : si l'écran ne correspond plus, le test échoue. `video.mjs` monte la vidéo à
 * partir du même fichier et des vues prises pendant ce rejeu.
 */
export type Geste =
  | { type: 'clic'; role: 'button' | 'link'; nom: string }
  | { type: 'remplir'; champ: string; valeur: string }
  | { type: 'choisir'; champ: string; option: string };

export interface Etape {
  id: string;
  titre: string;
  /** Texte de la page, dans les mots de l'utilisateur. */
  texte: string;
  /** Texte de la voix off. */
  voix: string;
  gestes: Geste[];
  /** Ce que l'écran doit montrer après les gestes, avant la capture. */
  attendu: string[];
}

export interface Scenario {
  id: string;
  /** Page du site qui reçoit le pas à pas, sans extension. */
  page: string;
  depart: string;
  recit: string;
  /** Ouverture et fin de la vidéo : ce qui s'affiche et ce que dit la voix. */
  ouverture: { titre: string; voix: string };
  fin: { titre: string; voix: string };
  etapes: Etape[];
}

/** Une image de la vidéo : l'écran après un geste, et l'endroit du geste (en points de la page). */
export interface Vue {
  image: string;
  effet: 'ecran' | 'clic' | 'saisie';
  boite: { x: number; y: number; width: number; height: number } | null;
}

/** Le pas à pas, tel qu'il est versionné dans `site/docs/processus/_<page>-pas-a-pas.mdx`. */
export function rendreMdx(s: Scenario): string {
  const etapes = s.etapes.map(
    (e, i) => `### ${i + 1}. ${e.titre}\n\n${e.texte}\n\n![${e.titre}](/img/scenarios/${s.id}/${e.id}.png)`
  );
  return [
    `{/* Page générée depuis site/scenarios (scénario « ${s.id} ») : ne pas la modifier à la main. */}`,
    s.recit,
    `<video controls preload="none" width="100%" poster={require('@site/static/video/${s.id}.jpg').default} src={require('@site/static/video/${s.id}.mp4').default}>\n` +
      `  <track kind="captions" srcLang="fr" label="Français" src={require('!!file-loader!@site/static/video/${s.id}.vtt').default} />\n</video>`,
    ...etapes
  ].join('\n\n') + '\n';
}
