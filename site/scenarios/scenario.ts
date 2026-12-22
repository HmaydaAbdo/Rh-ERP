/**
 * Un chapitre de la documentation client et de la vidéo (KAN-359) : un seul fichier par chapitre, d'où sortent la page
 * « Pas à pas » du site, ses captures et le texte de la voix off. `frontend/e2e/scenarios.spec.ts` rejoue les gestes sur
 * l'application avec des données fictives : si l'écran ne correspond plus, le test échoue.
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
  /** Champ ou texte à amener à l'écran pour la capture. */
  cadre?: string;
}

export interface Scenario {
  id: string;
  /** Page du site qui reçoit le pas à pas, sans extension. */
  page: string;
  depart: string;
  recit: string;
  etapes: Etape[];
}

/** Le pas à pas, tel qu'il est versionné dans `site/docs/processus/_<page>-pas-a-pas.mdx`. */
export function rendreMdx(s: Scenario): string {
  const etapes = s.etapes.map(
    (e, i) => `### ${i + 1}. ${e.titre}\n\n${e.texte}\n\n![${e.titre}](/img/scenarios/${s.id}/${e.id}.png)`
  );
  return [
    `{/* Page générée depuis site/scenarios (scénario « ${s.id} ») : ne pas la modifier à la main. */}`,
    s.recit,
    ...etapes
  ].join('\n\n') + '\n';
}
