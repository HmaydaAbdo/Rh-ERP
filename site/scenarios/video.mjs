/**
 * Monte la vidéo d'un chapitre (KAN-359) à partir de son scénario et des vues prises par `frontend/e2e/scenarios.spec.ts`.
 *
 *   DOC_ECRIRE=1 npx playwright test scenarios     (dans frontend : prend les vues)
 *   node site/scenarios/video.mjs embauche --rendre (voix, montage, MP4, affiche, sous-titres ; sans l'option, ni MP4 ni affiche)
 *
 * Demande HyperFrames 0.10.61 (`HYPERFRAMES_CLI` : chemin de son `dist/cli.js`), ffmpeg et ffprobe dans le PATH, et la voix
 * locale Kokoro (`HYPERFRAMES_PYTHON` : un Python avec kokoro-onnx et soundfile). Aucun service en ligne.
 */
import { execFileSync } from 'node:child_process';
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { EMBAUCHE } from './employe/embauche.ts';

const CHAPITRES = [EMBAUCHE];
const SITE = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const VOIX = 'ff_siwis';
/** L'écran de l'application (1280 × 800 points) dans l'image de 1920 × 1080. */
const ECRAN = { largeur: 1280, hauteur: 800, echelle: 1.15, x: 224, y: 28 };
const PAUSE = 0.45;

const chapitre = CHAPITRES.find((c) => c.id === process.argv[2]);
if (!chapitre) {
  throw new Error(`Chapitre inconnu. Choix : ${CHAPITRES.map((c) => c.id).join(', ')}`);
}
const DOSSIER = resolve(SITE, '.video', chapitre.id);
const ENV = { ...process.env, HYPERFRAMES_NO_TELEMETRY: '1', DO_NOT_TRACK: '1' };
const hyperframes = (...args) => execFileSync(process.execPath, [process.env.HYPERFRAMES_CLI, ...args], { cwd: DOSSIER, env: ENV, stdio: 'inherit' });
const r = (n) => Math.round(n * 1000) / 1000;

function dire(id, texte) {
  const wav = resolve(DOSSIER, `${id}.wav`);
  hyperframes('tts', texte, '--voice', VOIX, '--speed', '0.95', '--output', wav);
  const duree = execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', wav], { encoding: 'utf8' });
  return Number(duree);
}

const vues = JSON.parse(readFileSync(resolve(DOSSIER, 'vues.json'), 'utf8'));
const plans = [
  { id: 'ouverture', titre: chapitre.ouverture.titre, voix: chapitre.ouverture.voix, vues: [] },
  ...chapitre.etapes.map((e) => ({ id: e.id, titre: e.titre, voix: e.voix, vues: vues[e.id] })),
  { id: 'fin', titre: chapitre.fin.titre, voix: chapitre.fin.voix, vues: [] }
];

let t = 0;
for (const plan of plans) {
  plan.debut = r(t);
  plan.voixDuree = dire(plan.id, plan.voix);
  const gestes = plan.vues.filter((v) => v.effet !== 'ecran').length;
  plan.duree = r(Math.max(plan.voixDuree + 2 * PAUSE, gestes * 1.05 + 1.4) + (plan.id === 'fin' ? 0.9 : 0));
  t += plan.duree;
}
const total = r(t);

const images = [];
const tl = [];
const anime = (code) => tl.push(`  ${code}`);
const centre = (b) => ({ x: b.x + b.width / 2, y: b.y + b.height / 2 });
/** Déplacement de la caméra qui amène (x, y) au centre, sans jamais sortir de l'écran. */
const camera = (zoom, c) => {
  const borne = (v, taille) => Math.min(0, Math.max(taille - taille * zoom, taille / 2 - v * zoom));
  return { scale: zoom, x: r(borne(c.x, ECRAN.largeur)), y: r(borne(c.y, ECRAN.hauteur)) };
};

for (const plan of plans.filter((p) => p.vues.length)) {
  const gestes = plan.vues.filter((v) => v.effet !== 'ecran');
  const pas = gestes.length ? (plan.duree - 1.4) / gestes.length : 0;
  gestes.forEach((vue, i) => {
    const quand = r(plan.debut + 0.5 + i * pas + Math.min(0.55, pas * 0.6));
    const cible = centre(vue.boite);
    const point = vue.effet === 'saisie' ? { x: vue.boite.x + 26, y: cible.y } : cible;
    // La caméra suit le geste ; elle recule quand l'écran change de page.
    const zoom = plan.id === chapitre.etapes[0].id || vue.boite.y < 100 ? 1 : 1.45;
    anime(`tl.to('#camera', ${JSON.stringify({ ...camera(zoom, cible), duration: 0.55, ease: 'power2.inOut' })}, ${r(quand - 0.6)});`);
    anime(`tl.to('#curseur', ${JSON.stringify({ ...point, duration: 0.5, ease: 'power2.inOut' })}, ${r(quand - 0.55)});`);
    if (vue.effet === 'clic') {
      anime(`tl.fromTo('#curseur-fleche', { scale: 1 }, { scale: 0.8, duration: 0.08, yoyo: true, repeat: 1, immediateRender: false }, ${r(quand - 0.08)});`);
    }
    const n = images.push({ ...vue, quand });
    if (vue.effet === 'saisie') {
      // Le texte apparaît lettre à lettre dans le champ, puis la vue entière prend la place.
      const b = vue.boite;
      const bord = (droite) => `inset(${r(b.y)}px ${r(ECRAN.largeur - droite)}px ${r(ECRAN.hauteur - b.y - b.height)}px ${r(b.x)}px)`;
      anime(`tl.fromTo('#vue-${n}', { clipPath: '${bord(b.x + 8)}' }, { clipPath: '${bord(b.x + 170)}', duration: 0.42, ease: 'steps(12)' }, ${quand});`);
      anime(`tl.set('#vue-${n}', { clipPath: 'inset(0px 0px 0px 0px)' }, ${r(quand + 0.43)});`);
    }
  });
  // La dernière vue de l'étape est l'écran stable : elle remplace celle du dernier geste, qui peut être en transition.
  const ecran = plan.vues.at(-1);
  images.push({ ...ecran, quand: gestes.length ? r(images.at(-1).quand + 0.45) : plan.debut });
  if (gestes.length) {
    const recul = gestes.length === 1 ? images.at(-1).quand - 0.35 : plan.debut + plan.duree - 0.65;
    anime(`tl.to('#camera', { scale: 1, x: 0, y: 0, duration: 0.6, ease: 'power2.inOut' }, ${r(recul)});`);
    // Un seul geste, puis la voix commente le résultat : la caméra s'approche du haut de l'écran obtenu, à gauche, où est le titre.
    if (gestes.length === 1) {
      anime(`tl.to('#camera', ${JSON.stringify({ ...camera(1.4, { x: 0, y: 0 }), duration: 1, ease: 'power2.inOut' })}, ${r(plan.debut + plan.duree * 0.42)});`);
    }
  } else {
    // Rien à faire à cette étape : le regard va vers le prochain geste, quand la voix le nomme.
    const suivant = plans[plans.indexOf(plan) + 1]?.vues.find((v) => v.boite);
    if (suivant) {
      const cible = centre(suivant.boite);
      const quand = r(plan.debut + plan.duree * 0.5);
      anime(`tl.to('#camera', ${JSON.stringify({ ...camera(1.45, cible), duration: 0.8, ease: 'power2.inOut' })}, ${quand});`);
      anime(`tl.to('#curseur', ${JSON.stringify({ x: cible.x - 60, y: cible.y + 70, duration: 0.8, ease: 'power2.inOut' })}, ${quand});`);
    }
  }
}

const attribut = (s) => s.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
const [ouverture, fin] = [plans[0], plans.at(-1)];
const etapes = plans.slice(1, -1);
for (const plan of [ouverture, fin]) {
  anime(`tl.fromTo('#titre-${plan.id}', { opacity: 0, filter: 'blur(8px)' }, { opacity: 1, filter: 'blur(0px)', duration: 0.3, ease: 'power4.out' }, ${r(plan.debut + 0.15)});`);
}
anime(`tl.fromTo('#ecran', { opacity: 0, scale: 0.94 }, { opacity: 1, scale: 1, duration: 0.6, ease: 'expo.out' }, ${etapes[0].debut});`);
anime(`tl.to('#ecran', { opacity: 0, duration: 0.25 }, ${r(fin.debut - 0.27)});`);
for (const plan of etapes) {
  anime(`tl.fromTo('#legende-${plan.id} span', { opacity: 0, filter: 'blur(6px)' }, { opacity: 1, filter: 'blur(0px)', duration: 0.18 }, ${r(plan.debut + 0.1)});`);
}

const clip = (id, debut, duree, piste, reste = '') => `id="${id}" class="clip ${reste}" data-start="${debut}" data-duration="${r(duree)}" data-track-index="${piste}"`;
const html = `<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>${attribut(chapitre.ouverture.titre)}</title>
<script src="assets/gsap.min.js"></script>
<style>
  * { margin: 0; box-sizing: border-box; }
  body { background: #0f1729; }
  #root { position: absolute; inset: 0; width: 1920px; height: 1080px; overflow: hidden; background: #0f1729; color: #fff; font-family: Inter, sans-serif; }
  .carton { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 34px; }
  .carton img { width: 116px; height: 116px; }
  .carton strong { font-size: 92px; font-weight: 700; letter-spacing: -2px; }
  .carton small { font-size: 36px; color: #b9c6e4; }
  #scene { position: absolute; inset: 0; }
  #ecran { position: absolute; left: ${ECRAN.x}px; top: ${ECRAN.y}px; width: ${ECRAN.largeur * ECRAN.echelle}px; height: ${ECRAN.hauteur * ECRAN.echelle}px; overflow: hidden; border-radius: 18px; background: #f3f3f1; }
  #zoom { width: ${ECRAN.largeur}px; height: ${ECRAN.hauteur}px; transform: scale(${ECRAN.echelle}); transform-origin: 0 0; }
  #camera { position: relative; width: ${ECRAN.largeur}px; height: ${ECRAN.hauteur}px; transform-origin: 0 0; }
  #camera > img { position: absolute; left: 0; top: 0; width: ${ECRAN.largeur}px; height: ${ECRAN.hauteur}px; }
  #curseur { position: absolute; left: 0; top: 0; width: 26px; height: 26px; }
  #curseur-fleche { display: block; width: 26px; height: 26px; transform-origin: 3px 2px; }
  .legende { position: absolute; left: ${ECRAN.x}px; right: ${ECRAN.x}px; top: 974px; text-align: center; font-size: 46px; font-weight: 700; }
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="${total}" data-width="1920" data-height="1080" data-fps="30">
  <div ${clip('carton-ouverture', 0, ouverture.duree, 1, 'carton')}><img src="assets/logo.svg" alt=""><strong id="titre-ouverture">${attribut(ouverture.titre)}</strong><small>Staport Intelligence</small></div>
  <div ${clip('scene', etapes[0].debut, fin.debut - etapes[0].debut, 1)}>
    <div id="ecran"><div id="zoom"><div id="camera">
${images.map((v, i) => `      <img id="vue-${i + 1}" src="assets/${v.image}" alt="" style="z-index:${i + 1};opacity:${i ? 0 : 1}">`).join('\n')}
      <div id="curseur" style="z-index:${images.length + 1}"><svg id="curseur-fleche" viewBox="0 0 24 24"><path d="M3 2l7 18 2.6-7.4L20 10z" fill="#111827" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg></div>
    </div></div></div>
  </div>
${etapes.map((p) => `  <div ${clip(`legende-${p.id}`, p.debut, p.duree, 2, 'legende')}><span>${attribut(p.titre)}</span></div>`).join('\n')}
  <div ${clip('carton-fin', fin.debut, fin.duree, 1, 'carton')}><strong id="titre-fin">${attribut(fin.titre)}</strong><small>Staport Intelligence</small></div>
${plans.map((p) => `  <audio id="voix-${p.id}" class="clip" src="assets/${p.id}.wav" data-start="${r(p.debut + PAUSE)}" data-duration="${r(p.voixDuree)}" data-track-index="3" data-volume="1"></audio>`).join('\n')}
</div>
<script>
  window.__timelines = window.__timelines || {};
  const tl = gsap.timeline({ paused: true });
${images.map((v, i) => (i ? `  tl.set('#vue-${i + 1}', { opacity: 1 }, ${v.quand});` : '')).filter(Boolean).join('\n')}
  gsap.set('#curseur', { x: 900, y: 620 });
${tl.join('\n')}
  window.__timelines['main'] = tl;
</script>
</body>
</html>
`;

const assets = resolve(DOSSIER, 'assets');
mkdirSync(assets, { recursive: true });
for (const image of images) copyFileSync(resolve(DOSSIER, image.image), resolve(assets, image.image));
for (const plan of plans) copyFileSync(resolve(DOSSIER, `${plan.id}.wav`), resolve(assets, `${plan.id}.wav`));
copyFileSync(resolve(SITE, 'static', 'img', 'logo.svg'), resolve(assets, 'logo.svg'));
copyFileSync(process.env.GSAP_JS, resolve(assets, 'gsap.min.js'));
writeFileSync(resolve(DOSSIER, 'index.html'), html);

const heure = (s) => new Date(Math.round(s * 1000)).toISOString().slice(11, 23);
const sortie = resolve(SITE, 'static', 'video');
mkdirSync(sortie, { recursive: true });
writeFileSync(
  resolve(sortie, `${chapitre.id}.vtt`),
  `WEBVTT\n\n${plans.map((p) => `${heure(p.debut + PAUSE)} --> ${heure(p.debut + PAUSE + p.voixDuree)}\n${p.voix}\n`).join('\n')}`
);
console.log(plans.map((p) => `${p.id} ${p.debut} s, ${p.duree} s`).join('\n'), `\nTotal : ${total} s`);
if (process.argv.includes('--rendre')) {
  const brut = resolve(DOSSIER, 'rendu.mp4');
  hyperframes('render', '.', '--quality', 'delivery', '--output', brut);
  execFileSync('ffmpeg', ['-y', '-v', 'error', '-i', brut, '-c:v', 'libx264', '-crf', '24', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-af', 'loudnorm=I=-16:TP=-1.5', '-ar', '48000', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', resolve(sortie, `${chapitre.id}.mp4`)]);
  execFileSync('ffmpeg', ['-y', '-v', 'error', '-ss', '1.5', '-i', brut, '-frames:v', '1', '-q:v', '3', resolve(sortie, `${chapitre.id}.jpg`)]);
}
