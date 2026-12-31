# Leçons apprises : erreurs à ne pas répéter

Ce document consigne les erreurs réellement commises dans ce dépôt et la règle qui les évite. **Toute nouvelle erreur
ou surprise coûteuse y ajoute une ligne dans le commit qui la corrige** : on apprend de ses erreurs en les écrivant une
seule fois, ici. Format : constat, cause, règle.

## Suivi et livraison

| Constat | Règle |
|---|---|
| Le travail sur la migration Paie a été interrompu après des étapes partielles malgré la demande explicite de poursuivre. | Appliquer la boucle Ralph de `conventions/workflow.md` : enchaîner les étapes autorisées jusqu'au résultat prouvé ou à un blocage concret nécessitant une décision. |
| Le suivi dans des fichiers markdown (plan de 600 lignes, handoff, tableaux d'état) divergeait du code et se contredisait d'une reprise à l'autre. | Le suivi d'une tâche vit dans Jira (projet `KAN`) et l'état technique dans le code et les tests. Aucun fichier markdown ne suit l'avancement ; une décision durable va dans la convention ou le document de conception concerné. |
| Une branche partait de la mauvaise base, des commits restaient locaux, la PR n'était pas à jour. | Avant tout `git` ou `gh` : vérifier le dossier courant, la branche et `git status`. Une seule branche de travail et une PR à la fois ; après fusion, ne garder que `main`. |
| Une CI verte sur un ancien commit a été prise pour une validation. | Les 4 contrôles requis (`backend`, `frontend`, `full-stack`, `ia`) doivent être verts sur le **dernier commit poussé**. |
| Un refus automatique d'une commande a été contourné par une autre voie. | Un refus n'est jamais contourné : donner la commande au propriétaire, ou lui demander d'ajouter la règle de permission. |
| Un ticket de mesure (KAN-9, démarrage du service `ia`) a été clos après la seule mesure de l'import, sans mesurer le démarrage complet du conteneur. | Avant de clore, comparer ce qui a été mesuré à ce que le titre promet ; ce qui ne l'est pas est mesuré ou écrit « non vérifié », et le ticket reste ouvert tant qu'il manque. |
| Plusieurs tâches avançaient en parallèle pendant l'attente de la CI. | Une tâche va jusqu'à « Terminé(e) » (fusion, branche supprimée, preuve) avant d'ouvrir la suivante ; pendant l'attente, lecture et mesures sans branche seulement. |
| Une tâche était annoncée « faite » sans preuve. | Une tâche passe à « Terminé(e) » en Jira seulement avec sa preuve en commentaire (test, trace, capture, lien de PR). Ce qui n'a pas été vérifié est écrit « non vérifié ». |
| Le serveur MCP a été écrit sur le SDK `mcp` alors que FastMCP 4, la couche au-dessus, existait : seule la version du paquet en main avait été vérifiée. | Avant tout choix de dépendance, chercher la dernière stable du paquet **et** de sa couche supérieure ou de ses alternatives officielles (PyPI, dépôt, documentation) ; règle « Toujours la dernière version stable » d'`AGENTS.md`. |

## Outils et scripts

| Constat | Règle |
|---|---|
| Un heredoc Bash a altéré des antislashs et des guillemets dans un fichier. | Écrire les fichiers avec les outils `Write` et `Edit`, jamais avec un heredoc ou `echo`. |
| Les fins de ligne CRLF ont fait échouer silencieusement un remplacement sur plusieurs lignes. | Vérifier le résultat d'un remplacement multi-lignes ; normaliser les fins de ligne avant de remplacer par script. |
| Un fichier a été écrasé par erreur. | Le restaurer avec `git checkout -- <fichier>` puis le réécrire ; lire un fichier avant de l'écraser. |
| `transitionJiraIssue` a échoué avec `transition` au lieu de `transitionId`, puis avec un identifiant qui n'était pas valable pour le ticket (10005 refusé sur une tâche en « Revue en cours » ; 41 accepté). | Passer `transitionId` ; ne jamais fixer un numéro de mémoire : les transitions valides dépendent du statut courant du ticket. Lire `allowedValues` dans l'erreur et en reprendre l'identifiant. |
| Un test de routes a figé le nombre de routes et la tête de migration Alembic ; ajouter un endpoint ou une migration l'a fait échouer. | Après toute nouvelle route ou migration, chercher ces valeurs figées (`test_auth_acces`, `test_migrations`) et les mettre à jour dans le même changement. |
| Une recherche récursive sur tout le dépôt a dépassé le délai. | Utiliser l'outil `Grep`/`Glob` avec un dossier ou un motif ciblés, ou lancer la commande longue en arrière-plan. |

## Tests et qualité

| Constat | Règle |
|---|---|
| Les premières routes Paie Python acceptaient `AAAAMM` et renvoyaient des identifiants plats alors que le frontend envoyait `AAAA-MM` et attendait des résumés de références ; les options rejetaient même son tri. | Avant de déclarer une route livrée, comparer chaque requête et réponse au service Angular, puis exécuter au moins un test HTTP de contrat sur la base de test. |
| Deux E2E du wizard Paie utilisaient encore une réponse d'analyse simulée sans le nouveau champ obligatoire `avertissements` ; le store levait une erreur avant d'afficher le contrôle. | Quand un contrat de réponse évolue, mettre à jour toutes les réponses simulées consommées par les E2E, puis exécuter les scénarios Playwright concernés. |
| Une mesure de débordement horizontal dans les e2e lisait la page avant le rendu du contenu. | Attendre un élément rendu (titre, ligne de tableau) avant de mesurer ou d'ouvrir une palette de commandes (`Ctrl+K`). |
| Le premier lancement de `ng serve` rendait des e2e instables. | Attendre le titre de la page avant d'interagir ; relancer avec `--workers=1` avant de soupçonner une régression. |
| Des vulnérabilités critiques transitives (npm) bloquaient la CI. | Les corriger par `overrides` dans `package.json` (par exemple `dompurify`), pas en retirant le contrôle. |
| Un défaut d'une bibliothèque tierce (A2UI avec zod 4) a été contourné sans être signalé. | Contourner par un repli lisible côté ERP **et** ouvrir un signalement chez l'éditeur (texte anglais, reproduction minimale) ; consigner son lien dans la tâche Jira. |
| Le comportement d'un framework a été affirmé de mémoire. | Lire la page officielle ou le code source en entier avant d'affirmer ; sinon écrire « non vérifié » (règle d'`AGENTS.md`). |
| Un tableau a été livré avec un tri qui ne changeait que la page affichée, des vues sans recherche et sans export. | Tri, recherche et export PDF (mêmes filtres et tri que l'écran) sont exigés dans tout tableau et tout domaine, y compris pendant une migration : voir `conventions/frontend.md`, section « Tri, recherche et export ». |
| Des tests unitaires ont été réécrits pour passer au lieu de corriger la cause. | Corriger la cause ; ne pas affaiblir une assertion métier. |
| Une borne de contexte (7 outils par compétence) a été présentée comme une limite de capacité, ce qui a fait craindre des scénarios sans outil. | Écrire dans la règle ce que le nombre borne (schémas par domaine) et ce qu'il ne borne pas (le total d'un tour, les domaines atteignables par le repli) ; un test de couverture prouve que chaque scénario garde ses outils. |
| Un test d'API lançait le vrai modèle d'embeddings de routage. | Injecter le routage dans `creer_app` pour les tests d'API ; un seul test charge le vrai modèle (MiniLM, préchargé dans l'image Docker, jamais téléchargé au démarrage). |
| Le prompt seul n'a pas suffi contre l'injection : deux cas (consigne dans le prompt système, consigne dans le texte cité) échouaient encore une fois sur trois. | Une règle de prompt demande au modèle de se retenir, elle ne l'y oblige pas. Toute protection contre une fuite (prompt, noms d'outils, valeur interdite) est doublée d'un contrôle déterministe de la réponse avant envoi ; le prompt ne sert qu'à réduire la fréquence. |
| L'agent a inventé le libellé d'une fonction que l'outil ne renvoyait pas. | La description de chaque outil dit ce que la réponse contient et ce qu'elle ne contient pas, et que l'agent s'abstient quand un champ manque. Le critère `fondement` du banc vérifie les libellés comme les chiffres. |
| Un mois de paie non importé a été présenté comme une masse de 0 MAD. | Un outil dont l'absence de donnée se confond avec zéro l'écrit dans sa description et indique l'outil de vérification (ici `paie_periodes`). |
| Un cas homonyme a été résolu en prenant le premier résultat. | Plusieurs correspondances : l'agent demande une précision, il ne choisit pas au hasard (règle de prompt, cas du jeu). |
| Les défauts d'un domaine ne sont apparus qu'avec 60 cas × 3 essais et la lecture des traces. | Tout nouveau domaine suit la procédure de `conventions/agents-ia.md`, section « Intégrer un nouveau domaine à l'agent » : cas ajoutés au jeu avant la livraison, traces lues, descriptions d'outils corrigées à partir des traces. |
| Un juge LLM et un rejoueur d'évaluation ont été écrits à la main alors que `openevals`, déclaré en dépendance, les fournit. | Avant d'écrire, chercher la ligne du cas d'usage dans le registre de [`ingenierie-agentique.md`](ingenierie-agentique.md) ; une dépendance déclarée et jamais utilisée est utilisée ou retirée. |
| Une même normalisation d'accents a été écrite dans deux modules. | Une règle ne vit que dans une couche : chercher l'existant avant de coder ; un seul exemplaire, testé une fois. |
| Une ligne trop longue et un test frontend instable n'ont été vus qu'en CI (trois exécutions perdues, publication des images sautée). | Contrôles locaux avant la PR ; un test instable est corrigé à sa cause ou mis en quarantaine par ticket, jamais relancé jusqu'à ce qu'il passe. |
| A2UI a été envisagé comme remplaçant d'AG-UI. | Ce sont deux couches : A2UI décrit l'interface, AG-UI connecte agent et application (événements, état, outils côté client, interruptions) et traduit les messages A2UI. Aucun ne remplace l'autre. |
| Une liste de mois répondait 500 en production : la requête du dépôt n'avait jamais été jouée sur une vraie base ; les tests de service moquaient le dépôt et ne le voyaient pas. | Une requête de dépôt qui renvoie autre chose que l'entité se teste au moins une fois sur une vraie base PostgreSQL (testcontainers). |
| Un test d'intégration a laissé des lignes dans la base partagée et fait échouer en CI un autre test qui vide `paie`. | Tout test sur la base partagée supprime en finalisation de fixture (`yield`) ce qu'il a créé (hors des tables d'audit) ; vérifier en lançant le test avec ses voisins, pas seul. |
| Monter une sous-application ASGI (serveur MCP) à la racine de FastAPI a transformé les 405 des routes REST en 404 : le montage capte tous les chemins. | Ajouter une sous-application comme une `Route` sur son seul chemin, pas par `mount("/")` ; la suite de tests des routes existantes le détecte, la lancer en entier après tout montage. |
| Le client envoyait la période multipart alors que FastAPI la déclarait en query string, et les corrections n'étaient pas liées au classeur analysé. | Pour un wizard multipart, déclarer explicitement fichier, période et données de correction en champs `File`/`Form`, puis recalculer côté serveur les propositions depuis le même fichier avant toute écriture. Vérifier les trois requêtes par test HTTP et contrat Angular. Source : [FastAPI — Request Forms and Files](https://fastapi.tiangolo.com/tutorial/request-forms-and-files/). |

## Documentation

| Constat | Règle |
|---|---|
| Des nombres écrits en dur dans la documentation (versions, nombre d'outils MCP, seuils) devenaient faux. | Les faits vérifiables sont dans `scripts/ia/verrous.txt` ; `scripts/ia/check-docs-code.mjs` les compare au code en CI. Un nouveau fait de ce type y est ajouté. |
| Des fichiers supprimés ont perdu des informations utiles. | Avant de supprimer un document, vérifier que chacune de ses informations durables figure ailleurs ; indiquer le commit qui le conserve (`git show <commit>:<chemin>`). |
| De la documentation de chantier était dans un dossier parallèle au site de documentation. | Toute documentation vit dans `site/docs/` (Docusaurus, `npm run build` sans lien cassé), jamais dans un dossier parallèle. |
| Le banc d'évaluation réel contournait le routage (aucune compétence épinglée) : il mesurait le seul repli, +1 tour de modèle presque partout. | Tout banc doit construire l'état d'entrée comme le service (`pinned_skills` calculé par `Routeur`) ; vérifier qu'un changement de chemin d'exécution est bien celui que mesure le banc. |
| Un cas ajouté au banc Python utilisait un marqueur absent des données de l'un des fournisseurs du banc, ce qui cassait le jeu partagé. | Pour tout nouveau marqueur, adapter chaque fournisseur de données du banc et lancer le contrôle de cohérence avant le banc réel. |
| Une URL PostgreSQL construite par interpolation échouait avec un caractère réservé dans le mot de passe. | Construire un objet `URL.create` SQLAlchemy avec les champs séparés et le transmettre au moteur ; tester des secrets contenant `@`, `/`, `:` et `%`. Source : https://docs.sqlalchemy.org/en/21/core/engines.html#creating-urls-programmatically. |
| Le banc déclarait inventées les secondes d'un horodatage ISO parce que la source contenait aussi des fractions de seconde. | Analyser les horodatages JSON avec `datetime.fromisoformat` et tester séparément une décimale métier qui ne doit pas être assimilée à une heure : https://docs.python.org/3/library/datetime.html#datetime.datetime.fromisoformat. |
| Deux exports `pg_dump` de données inchangées avaient des empreintes différentes à cause de leur clé `\restrict` aléatoire. | Pour comparer des dumps en lecture seule, fixer `--restrict-key` avec une valeur de test puis calculer l'empreinte ; ne jamais fixer cette clé pour une sauvegarde destinée à être restaurée. Source : https://www.postgresql.org/docs/18/app-pgdump.html. |
| Au premier démarrage PostgreSQL, `pg_isready` par socket a déclaré le service sain pendant le serveur temporaire d'`initdb`, juste avant son arrêt ; le job d'initialisation des bases a reçu `connection refused` en TCP. | Le healthcheck Compose de PostgreSQL teste explicitement `-h 127.0.0.1` : il ne passe qu'après le démarrage TCP du serveur final. |
| Importer le module IA à l'import de l'API chargeait le `.env` local par effet de bord d'une dépendance IA et modifiait des paramètres de configuration API. | Charger les modules IA uniquement à l'activation explicite dans la fabrique de l'application API ; vérifier qu'un simple import ne modifie pas l'environnement. |
| L'image API a copié le venv `uv` construit sous `/app/api/.venv` vers `/app/.venv` : les scripts gardaient le shebang du chemin initial et ne démarraient plus. | Garder le même chemin absolu du venv entre les étapes de build et d'exécution, puis exécuter réellement l'`ENTRYPOINT` dans l'image avant de déclarer sa construction prouvée. |
| Sur une base LiteLLM neuve, les 224 migrations Prisma ont pris près de quatre minutes ; le healthcheck de l'image a épuisé sa période de démarrage de 90 secondes et Compose a déclaré le service malsain juste avant qu'il soit prêt. | Dimensionner `HEALTHCHECK --start-period` sur un premier démarrage réellement mesuré, avec marge ; retester le parcours Compose sur volume neuf. |
| Un critère « l'outil exact attendu doit être appelé » faisait échouer des réponses justes par un autre chemin et bridait l'agent. | Le jeu juge le résultat (valeurs, fondement, sécurité, juge) ; la trajectoire est rapportée seulement. Un banc d'un seul passage de 24 cas cachait l'instabilité et les failles (injection, noms d'outils, premier homonyme pris au hasard) : 60 cas jouées 3 fois les ont révélées. |
| Le test de rendu WeasyPrint a été lancé sur Windows sans la bibliothèque native Pango, puis a échoué avant de tester le PDF. | Garder les tests de calcul et de HTML exécutables localement ; effectuer la vérification du rendu PDF dans l'image Linux qui embarque les bibliothèques natives, et rapporter séparément ces deux preuves. |
| La sélection existante des équipes à détailler a d'abord été interprétée comme une demande de fusionner ces équipes dans le rapport. | Conserver la sélection et le regroupement comme deux choix distincts ; une fusion n'a lieu que lorsque l'utilisateur la demande explicitement dans l'export. |
| Le prototype Excel comparait les codes d'équipe aux libellés envoyés par l'assistant et comparait une feuille équipe à tout le mois précédent. | Résoudre les libellés à la frontière du contrat, puis appliquer exactement le même périmètre au mois précédent ; vérifier par un classeur qui contient plusieurs équipes. Source métier : `site/docs/domaines/rapport/index.md` et `PaiePerimetreService`. |
| L'option d'import « Ignorer et conserver 0 » ignorait tous les avertissements, y compris un changement de salaire qui doit passer par le wizard. | Associer chaque confirmation à son avertissement précis ; un accord sur un salaire nul ne vaut jamais accord pour modifier le salaire d'un employé. Source métier : décision du propriétaire consignée dans `site/docs/domaines/paie/index.md`. |
| Le lecteur Python comptait les lignes Excel entièrement vides après l'en-tête, alors que ces lignes doivent être ignorées ; l'import pouvait ensuite lire un CIN absent. | Partager une lecture des seules lignes utiles entre analyse et import, avec numéro de ligne d'origine, et tester un trou entre deux employés. Source métier : `api/src/staport/domains/paie/import_service.py` et `site/docs/domaines/rapport/index.md`. |
| L'analyse Python ne signalait ni bulletin déjà présent, ni CIN en doublon, ni champs obligatoires absents ; l'import échouait plus tard ou tentait un écrasement. | Vérifier ces conflits pendant l'analyse, avant toute écriture, puis conserver le refus dans la transaction d'import. Source métier : `api/src/staport/domains/paie/import_service.py` et décision du propriétaire dans `site/docs/domaines/paie/index.md`. |
| L'analyse utilisait `elif` pour le salaire nul puis le salaire différent : un fichier à 0 sur une fiche à 1 000 ne montrait que le premier avertissement, et « Ignorer 0 » aurait contourné le wizard. | Émettre les deux avertissements avec des codes métier distincts et limiter chaque confirmation à son code ; tester explicitement le cumul sur la même ligne. Source métier : décision du propriétaire dans `site/docs/domaines/paie/contrats.md`. |
| L'import Paie mettait à jour l'employé, mais l'historique d'audit déclarait `date_naissance` et `date_embauche` en `texte` malgré leurs colonnes PostgreSQL `DATE` ; l'insertion de révision échouait et annulait tout l'import. | Déclarer dans la table d'audit SQLAlchemy le type réel de chaque colonne et éprouver une modification d'employé dans une transaction PostgreSQL avec les écouteurs d'audit installés. Source : https://docs.sqlalchemy.org/en/21/core/type_basics.html#sqlalchemy.types.Date. |

| Un `ValueError` levé par le service Paie sortait en HTTP 500 alors que le contrat veut 400 ou 404. | Lever une `ErreurMetier` dédiée (statut explicite) pour tout refus métier ; un test d'API vérifie le code et le message. |
| J'ai affirmé qu'une entrée de journal distincte était écrite pour la synchronisation d'équipe ; seule l'action la plus externe est écrite. | Lire `api/src/staport/domains/audit/` avant d'affirmer un comportement d'audit et ajouter un test qui compte les entrées du journal. |
| Un test Angular ciblé échouait (`jsdom` introuvable) : `ng test` seul n'utilise pas le navigateur du projet. | Lancer `ng test --watch=false --browsers=ChromiumHeadless --include=...` (script `npm test`). |
| Pydantic sérialise `Decimal` en chaîne JSON (`"600.00"`) alors que le contrat attend un nombre ; les écrans Angular typés `number` recevaient des chaînes. | Annoter tout montant ou mesure de réponse avec `Nombre` (`PlainSerializer(float, when_used="json")`, Decimal conservé en Python) ; comparer la forme JSON des réponses, pas seulement les valeurs. Source : https://docs.pydantic.dev/latest/api/standard_library_types/ (Decimals, Serialization). |
| Un contrôle de style a remplacé les signes × et − dans des textes de définition renvoyés par l'API, ce qui changeait le contrat de l'API. | Les chaînes d'un contrat HTTP se conservent à l'identique, avec `# noqa: RUF001` ; comparer le texte, pas seulement la structure. |
| Un commit de route basé sur un ancêtre commun a retiré silencieusement `DELETE /employees/{id}` lors de son intégration. | Après toute intégration de changements de route, vérifier le diff final contre les matrices RBAC/audit et comparer les routes OpenAPI, pas seulement les fichiers modifiés par le commit. |
| Un même fichier de paie a été importé trois fois sous trois mois successifs, parce que le seul garde-fou était « dernier mois + 1 » et que rien ne comparait le contenu ni la date réelle (KAN-231). | Le mois est libre ; le serveur compare le contenu du fichier aux derniers mois et la période au mois civil, et exige une confirmation explicite côté serveur, pas seulement dans l'interface. |
| Des montants à plus de deux décimales (totaux proratisés) étaient refusés à l'import, alors que le métier veut un arrondi (KAN-228). | Tout montant est arrondi automatiquement par le type partagé `Montant`, dans tous les domaines (conventions/architecture.md) ; la précision a ensuite été fixée à l'entier de dirham sur décision du propriétaire (KAN-239). |
| Le profil de performance a mesuré une recherche à 4 s de p95 : l'export Excel (openpyxl, un style par cellule) et la lecture des fichiers saturaient le GIL et affamaient la boucle asyncio, et le serveur lancé dans le processus du test faussait la mesure (KAN-233). | Mesurer l'API dans son propre processus ; construire les classeurs dans un fil (`asyncio.to_thread`) en copiant un style par colonne (`cellule._style = copy(modele)`), lire avec lxml, réduire `sys.setswitchinterval`. Le travail CPU ne tourne jamais sur la boucle. |
| Un test d'API passait seul et échouait dans la suite (`/docs` en 200) : la configuration de test héritait du fichier `.env` local (KAN-233). | Fixer dans `conftest.py` toute valeur sur laquelle un test s'appuie, indépendamment de l'environnement. |
| Le test de fumée du service IA arrêtait `uv run` mais pas son processus enfant `uvicorn` : sous Windows, chaque test laissait un service de 370 Mo orphelin ; la mémoire s'est épuisée, 58 connexions ont échoué en 401 (erreur d'allocation argon2) et trois pushs ont été refusés par les hooks (KAN-234). | Tout test qui lance un service arrête l'arbre de processus entier (`psutil`, enfants puis racine) et vérifie qu'aucun processus ne subsiste. Devant un échec en masse sans rapport avec le code, regarder la mémoire et les processus orphelins avant le code. |
| Une règle de précision des montants a été changée domaine par domaine (heures supplémentaires à deux décimales), puis le propriétaire a voulu des entiers partout ; les attentes des tests e2e en entiers ont aussi cassé la CI (KAN-239). | Une règle de précision se décide pour tout le projet d'abord (colonnes, schémas, calculs, affichages Angular, tests, e2e, documentation) ; `grep` des formats `1.2-2`, `toFixed`, `NUMERIC(.,2)` et des textes `DH` dans `e2e/` avant de pousser. |
| Les montées de version se faisaient par morceaux (une bibliothèque, un trimestre) : le frontend, les images et le site de documentation prenaient du retard, et une montée de Python 3.15 est impossible tant qu'`onnxruntime` (via `fastembed`) n'a pas de wheel `cp315` (2026-11-09). | Monter toutes les couches ensemble, chaque mois : Dependabot est mensuel pour tous les écosystèmes ; avant une montée de langage, vérifier que chaque dépendance publie des wheels pour la nouvelle version (`uv lock` le dit) ; tout blocage amont s'inscrit dans `scripts/ia/verrous.txt` avec la clé du ticket. |
| Un graphique A2UI était refusé (« Cette présentation n'a pas pu être affichée ») : le sous-agent écrivait `format: "number"` au lieu de `nombre`. Le validateur officiel de `generate_a2ui` (`ag_ui_a2ui_toolkit.validate`) ne contrôle ni les valeurs ni les énumérations (composants connus, propriétés requises, références seulement), donc aucune reprise ; et web_core 0.14 plante sous zod 4 en formatant l'erreur (`error.errors`), ce qui masque la raison. Deux builds `docker compose build` ne reconstruisaient rien (« No services to build ») : l'essai a tourné sur l'ancienne image. | Lister dans le guide du sous-agent les valeurs admises des propriétés imbriquées ; rendre tolérante toute propriété de simple présentation (`format` du graphique retombe sur « nombre ») plutôt que d'attendre une validation que l'amont ne fournit pas. Reconstruire les images locales avec `docker build -t …` (compose n'a pas de section build) puis vérifier la date de l'image avant de conclure. |

## Pygal : sur un graphique horizontal, les axes sont échangés

- `pygal.HorizontalBar` inverse les options : `show_y_labels=False` masque les **noms** (axe vertical), `show_x_labels=False` masque l'échelle des **valeurs**. Vérifié en rendu WeasyPrint (Docker), pas dans la documentation.
- `print_values` dessine la valeur au centre de la barre, illisible sur une petite barre : la valeur exacte et le pourcentage sont écrits dans l'étiquette du nom.
- Pygal n'a pas d'annotations : une façade `Any` (`rapport_graphique.py`) garde le typage strict ailleurs. Le rendu PDF se contrôle dans l'image Linux (Pango absent sous Windows).

## 2026-11-15 — Relire la doc de la version installée avant de coder une protection (KAN-79)

J'ai écrit une table de propriété des fils en suivant la doc indexée et le ticket (« `identifyUser` est réservé à Intelligence »), alors que le runtime 1.88 que je venais d'installer fournit la propriété des fils avec `identifyUser` et le `SqliteAgentRunner`. Ma table portait en plus le même nom (`thread_owners`) que celle du runner : elle aurait cassé le premier run en production, et les tests n'ouvraient pas de base fichier pour le voir.
**À faire :** après chaque montée de version, lire les `.d.mts` et le code de la version installée (pas seulement la doc en ligne) avant d'écrire du code de sécurité, et tester avec le même stockage que la production (base fichier, pas mémoire).

## 2026-11-15 — Mesurer le comportement natif avant de supprimer un contournement (KAN-77)

Le script `filtrer_config.py` contournait le fait que LiteLLM ne bascule pas sur une 401. La documentation proposait deux mécanismes natifs, dont l'un (`allowed_fails_policy`) désactive précisément le filtre de santé dont on avait besoin : seule une mesure dans Docker avec un faux fournisseur (un déploiement sans clé, un avec) a montré lequel marche (0 échec sur 95 requêtes sans `allowed_fails_policy`). Le CLI officiel, lui, ne couvre pas la mise à jour d'une clé virtuelle : on vérifie `--help` avant de promettre un remplacement.
**À faire :** avant de retirer un contournement, reproduire le défaut puis la solution native sur un banc local (conteneur et faux fournisseur) ; ne pas déduire un remplacement du seul nom d'une commande.

## 2026-11-15 — Un état mis en cache dans le fil survit à la suppression de sa source (KAN-84)

Le `MemoryMiddleware` officiel de Deep Agents charge `AGENTS.md` une seule fois par conversation et le garde dans l'état du fil. Un « tout oublier » aurait donc laissé la mémoire visible dans toutes les conversations déjà commencées : un oubli qui n'oublie pas. Le test d'une seule conversation ne l'aurait pas montré ; il a fallu un test sur trois tours d'un même fil (correction, puis oubli entre deux tours).
**À faire :** pour toute donnée copiée dans l'état d'un fil (mémoire, droits, contexte), se demander qui la met à jour quand sa source change ; tester le changement de la source entre deux tours d'un même fil, pas seulement au premier tour.

## 2026-11-16 — Un fichier joint se vérifie à trois niveaux, et un contrôle indisponible refuse (KAN-93)

Le type annoncé par le navigateur et le filtre `accept` de la discussion ne protègent de rien : le serveur doit revérifier la déclaration (types, taille, données en ligne), le contenu réel (signature des octets, UTF-8 pour le texte) et l'antivirus, et refuser quand l'antivirus est injoignable ou pas encore prêt (échec fermé). Le protocole AG-UI renvoie tout l'historique à chaque question : sans cache par empreinte, chaque tour réanalyserait chaque fichier. Les tests ont été écrits avec de vrais octets (en-têtes PNG, PDF) et non des zéros, qui n'auraient pas passé le contrôle du contenu.

**À faire :** pour toute nouvelle entrée de fichier, écrire d'abord les tests de déguisement (PDF annoncé en image, exécutable annoncé en texte) et d'antivirus indisponible ; garder le test contre un vrai démon, ignoré sans variable d'environnement, pour le prouver sur la pile réelle.

## 2026-11-16 — Barres obliques inverses doublées dans les scripts du terminal (outillage)

Dans un script Python passé par l'outil Bash, `\x00` ou `\n` arrive au script comme `\x00` ou un saut de ligne réels : les littéraux d'octets d'un fichier de test se sont retrouvés avec de vrais caractères de contrôle et un octet nul, et le fichier ne se compilait plus. **À faire :** écrire les fichiers contenant des échappements avec l'outil d'écriture (Write), ou construire le caractère avec `chr(92)` ; vérifier avec `python -m pytest --collect-only` avant d'enchaîner les corrections.

## 2026-11-16 — Un conteneur ponctuel par besoin d'initialisation (déploiement)

Trois conteneurs ponctuels (`phoenix-db-init`, `litellm-cles`) et deux instances PostgreSQL de plus (`litellm-db`, `ia-db`) alourdissaient la pile
d'un déploiement client. **À faire :** initialiser dans le conteneur qui détient déjà le droit nécessaire : l'entrée de l'image
PostgreSQL crée les comptes et bases de service (idempotent, `CONNECT` retiré à `PUBLIC`), l'entrée de l'image LiteLLM enregistre
ses clés ; l'API migre elle-même au démarrage (`api/entrypoint.sh`), comme Flyway dans Spring Boot, et retire les identifiants propriétaire de l'environnement avant le serveur. Plus aucun conteneur ponctuel.

## 2026-11-16 — Deux `location = /health` dans nginx (déploiement)

Le renommage `/actuator/health` → `/health` (KAN-269) a créé un doublon : nginx refusait de démarrer (`duplicate location`) et le conteneur `frontend` redémarrait en boucle, sans que la CI le voie. **À faire :** valider `frontend/nginx.conf` avec `nginx -t` (image `nginx`) après toute modification, et regarder `docker compose ps` après le premier `up -d` d'une version.

## Délai de connexion du navigateur de test en CI (2026-11-16)

Le contrôle frontend a échoué avec « Failed to connect to the browser session » alors que les 1088 tests passent en local : Chromium met parfois plus de 60 s (défaut de Vitest) à se connecter sur les machines partagées. Un échec de ce type, sans test en cause, se corrige en laissant plus de temps (`test.browser.connectTimeout` dans `frontend/vitest-base.config.mts`), pas en relançant à l aveugle.

## La politique de contenu d'une iframe ne ferme pas sa propre navigation (2026-11-16)

Le jeu adverse des vues libres (KAN-284) a montré qu'un `<meta http-equiv="refresh">` ou un `location.href` dans l'iframe faisait sortir des données dans l'adresse d'une page externe, malgré `connect-src 'none'` et `default-src 'none'` : ces directives ne gouvernent pas la navigation du cadre lui-même. **À faire :** poser `frame-src 'self'` sur le document hôte (`frontend/nginx.conf`), qui s'applique à chaque navigation de ses cadres, et juger les tentatives par un point d'interception réseau (`page.route`) plutôt que par les événements `request`, qui voient aussi les requêtes arrêtées par la politique.

## Repli SPA et dossier du build (2026-11-16)

Un rechargement direct de `/carte` renvoyait « Ce site est inaccessible » : le dossier `carte/` du build (MapLibre) existe sur le disque, et `try_files $uri $uri/ /index.html` répondait par une redirection absolue vers le port interne (`http://localhost:8080/carte/`). Aucun test ne rechargeait une route de premier niveau portant le nom d'un dossier. Règle : le repli SPA de nginx est `try_files $uri /index.html` (jamais `$uri/`), et toute route Angular dont le nom est aussi un dossier du build se vérifie par un accès direct (`curl -I`) sur la pile déployée.

## Contrôles locaux complets avant push (2026-11-16)

La PR #195 a échoué en CI sur trois points que les contrôles ciblés ne voyaient pas : un import `of` inutilisé (ESLint du runtime), la nouvelle route `POST /parametres/vues-libres/ouvertures` absente de `AUDITEES` (test_audit) et le nombre de paramètres attendu (test_mcp, 6 devenu 11). Règle : une nouvelle route d'écriture ou un nouveau paramètre du catalogue se déclare dans `test_audit.py` et `test_mcp.py` dans le même commit, et `eslint . --max-warnings 0` se lance dans chaque module touché.

## Un identifiant de révision Alembic tient en 32 caractères (2026-11-16)

La révision `0008_retrait_parametres_vues_libres` (35 caractères) a fait échouer toutes les bases de test : la colonne `alembic_version.version_num` est un `VARCHAR(32)`. **À faire :** nommer une révision en 32 caractères au plus (`0008_retrait_vues_libres`) ; le test de migration le révèle immédiatement, mais seulement si on le lance avant de continuer.

## Un test ignoré faute d'environnement est un test que personne ne lance (2026-11-16)

Quatre-vingt-deux tests du service IA étaient ignorés (base de test, ClamAV, banc d'évaluation) parce qu'ils attendaient une variable d'environnement qu'aucun poste ni la CI ne fournissait : leur état « vert » ne prouvait rien. **À faire :** un test qui a besoin d'un service le démarre lui-même (fixture testcontainers, `ia/tests/conftest.py`) ; un test qui exige l'application complète n'est collecté que par son lanceur (`pytest_ignore_collect`), jamais ignoré avec une raison ; ne pas écrire `skipif` pour une dépendance que l'on peut démarrer.

## Une adresse d'API saisie dans le navigateur sert l'API, pas l'application (2026-11-16)

Ouvrir `/parametres` (alors que l'écran est `/admin/parametres`) renvoyait le JSON `401` de l'API : nginx relaie sans condition les préfixes d'API sans route Angular de même nom. **À faire :** sur ces préfixes aussi, une navigation (`Accept: text/html`) sert l'application (`rewrite ^ /__spa_fallback last`), qui répond « page introuvable » ou renvoie à la connexion ; les appels `HttpClient` n'envoient jamais `text/html`.

## Refus du garde-fou : le test doit renvoyer tout l'historique (2026-11-16)

KAN-280 était vert en test et faux en déploiement : le test ne renvoyait que la nouvelle question, alors que le navigateur renvoie toute la conversation. Avec `RemoveMessage`, `ag_ui_langgraph` rajoutait la question refusée (identifiant absent du fil) ; avec un simple remplacement de texte, il y voyait une modification et rétablissait le texte d'origine. Chaque message suivant du fil était refusé. Règle : tout test de reprise de fil rejoue la requête comme le client la fait (historique complet, mêmes identifiants), et un correctif de comportement de conversation se constate dans le navigateur après déploiement avant de se déclarer terminé.

## Routes de l'assistant lues par le navigateur et limite de question (2026-11-16)

Trois routes du service IA (`/ia/outils`, `/ia/memoire`, `/ia/fichiers`) étaient envoyées par nginx à l'API, qui répondait 404 : le service IA n'est pas joignable du navigateur (`assistant-net`), et le commentaire « servi par le routeur IA de l'API » datait de l'époque où le routeur y était intégré. Elles passent désormais par le runtime CopilotKit (`relais-ia.mjs`, proxy officiel `http-proxy-middleware`, authentification comme les autres routes). Règle : toute route que le navigateur appelle se vérifie de bout en bout dans les conteneurs (une requête réelle par nginx), pas seulement par un test du service qui la porte. Autre surprise : une limite de 2 000 caractères posée au premier jet du point d'entrée contredisait la décision « aucun plafond » et faisait refuser la requête de suggestions de CopilotKit (plus de 3 000 caractères), donc aucune suggestion ne venait : plus aucune longueur maximale, et tout seuil exige une source.

## Un avis de sécurité sans correctif ne doit pas bloquer la production (2026-11-17)

La CI de `main` est passée au rouge une heure après une fusion sans rapport (`npm audit` : `picomatch` ≤ 4.0.7, ReDoS, haute gravité, aucune version corrigée ; `katex` avec correctif), et `publish-images` est resté bloqué. Le code livré n'était pas en cause : `npm audit --omit=dev` donnait 0 vulnérabilité, `picomatch` n'étant tiré que par les outils de build. **À faire :** l'audit bloquant porte sur ce qui est livré (`--omit=dev`) et les outils de build sont audités à part, sans bloquer (`audit:outils`, étape `continue-on-error`) ; un avis avec correctif se corrige tout de suite par `overrides` (`katex` 0.19.1) ; un avis sans correctif se documente avec une date de réexamen dans `site/docs/frontend/index.md`, jamais par un `--force` ni une exception silencieuse. Une CI verte sur la PR ne garantit pas une CI verte sur `main` : la base d'avis npm change entre les deux.

## Un type de salaire saisi contredit le montant : il se déduit (2026-11-16)

Un salaire mensuel de 5 500 DH était enregistré « JOURNALIER » : le salaire horaire des heures supplémentaires valait 5 500 ÷ 10 = 550 DH/h au lieu de 5 500 ÷ 260 = 21 DH/h (15 h : 8 250 DH au lieu de 315). Le calcul était juste ; le défaut était la donnée, car l'assistant d'import de paie, le formulaire Employé et l'import des heures supplémentaires laissaient l'utilisateur choisir un type que le montant détermine. **À faire :** une valeur dérivée d'une autre ne se saisit jamais ; elle se calcule à chaque écriture (ici `type_pour`, appliqué par le modèle `Employee` : ≤ 500 DH journalier, sinon mensuel). Une règle unique vit à un seul endroit (le seuil existait trois fois : 200 dans la reprise V30, 500 dans l'assistant, aucun contrôle ailleurs), et la correction des données existantes passe par une migration auditée (0009), pas par une consigne à l'utilisateur.

## Documents générés et voix : ce que seul un essai dans l'application a révélé (2026-11-17)

Les tests unitaires passaient, mais l'essai réel a trouvé six défauts : le bouton d'export de paie restait vide (l'enveloppe `{a2ui_operations, resultat}` n'était plus lue), les fichiers créés n'avaient aucun bouton de téléchargement, l'audit refusait l'écriture (schéma trop strict : taille et noms d'outils), les fichiers texte joints étaient supprimés par le middleware Deep Agents (seuls les PDF passent en bloc `file`), aucun outil PDF n'existait, et la dictée mettait ~35 s à répondre (rechargement du modèle Whisper après 300 s d'inactivité, `float16` sur processeur). **À faire :** toute fonction qui franchit plusieurs services se recette dans la pile réelle (navigateur, logs, base Phoenix) avant la livraison ; un schéma de validation se met à jour avec chaque nouvel outil ; le service de transcription garde son modèle en mémoire (`WHISPER__TTL=-1`, préchargement) et calcule en `int8` sur CPU. WeasyPrint exige les bibliothèques Pango : import paresseux et test ignoré là où elles manquent (Windows). Trois compléments de la même recette : une donnée convertie pour le modèle ne doit pas remplacer l'original dans l'état du fil (la bulle de l'utilisateur affichait le contenu du fichier : la conversion se fait à l'appel du modèle, comme `SurfacesResultats`) ; le réglage de threads d'un moteur CPU se mesure (8 threads : 2,0 s, 16 threads : 7,5 s pour la même dictée, au-delà des cœurs physiques tout ralentit) ; un lockfile `uv` dont le paquet local change se régénère aussi dans les projets qui en dépendent (`api/uv.lock`), sinon la CI échoue sur `--locked`.

- **Recette sur images publiées (2026-11-18).** Le résumé de conversation du `SummarizationMiddleware` est un message utilisateur anglais que `ag-ui-langgraph` laisse passer dans le fil (comme les skills épinglés) : filtré dans `copilot-runtime` (`estMessageInterne`). Une réflexion vide terminée n'est plus affichée. Un outil MCP à `additionalProperties: false` (`create_word_from_markdown`) échoue sur un argument inventé : la fiche de compétence doit nommer les arguments exacts. Sans `OTEL_ATTRIBUTE_COUNT_LIMIT`, les spans de l'agent saturent la limite de 128 attributs et inondent le journal.

- **La dictée exige HTTPS, et un service sain ne le prouve pas (2026-11-19).** En recette sur `http://staport.dyndns.org:650`, le micro s'affichait mais ne faisait rien : `navigator.mediaDevices` n'existe pas hors contexte sécurisé, alors que `stt` et `/transcribe` fonctionnaient. Les logs du serveur ne montraient rien, seule la console du navigateur donnait l'erreur (`getUserMedia`). **À faire :** tester la dictée sur une adresse HTTPS ou `localhost`, lire la console du navigateur avant d'accuser le service, et ne pas annoncer la voix comme livrée en production tant que KAN-162 (HTTPS) n'est pas fait.

## Une attente sans fin n'est pas une panne : tout run a une borne qui parle (2026-11-21, KAN-301)

Après un redéploiement, la première question posée à l'assistant est restée plus de 5 minutes sans réponse ni erreur ; le modèle (LiteLLM) n'avait reçu aucune requête et la même question aboutit en moins de 30 s après rechargement. L'IA avait échangé le jeton puis n'avait rien envoyé à l'API pendant 3 à 4 minutes : un blocage sans requête passe sous tous les délais HTTP (30 s), et l'IA n'écrivait aucun journal sur cette phase. **Cause non établie, non reproduite.** **À faire :** borner la préparation d'un run dans son ensemble (`DELAI_PREPARATION_SECONDES`, 503 au-delà) et consigner la durée de chaque étape quand elle est lente ; un délai par appel ne remplace pas une borne sur l'enchaînement. Si le défaut revient, le journal « Préparation du run abandonnée … à l'étape » nomme l'étape à instruire.

## Le Store refuse le point : la clé d'un espace est un identifiant, jamais un nom (2026-11-21, KAN-303)

Un compte nommé `test.sanspaie` recevait « service momentanément indisponible » à toute question : l'espace des fichiers et de la mémoire longue était rangé sous le nom d'utilisateur, et le Store de LangGraph refuse le point dans une étiquette d'espace de noms (`InvalidNamespaceError`, volontairement, pour éviter les collisions). Les comptes de production (sans point) n'étaient pas touchés ; l'essai de droits de la revue KAN-273 l'a révélé. **À faire :** ranger les données d'un utilisateur sous son identifiant interne stable (champ `uid` du jeton), jamais sous un nom saisi et renommable ; lire la documentation officielle avant de contourner une validation ; un changement de clé de stockage s'accompagne d'un déplacement des données existantes (`rapatrier`), sinon elles disparaissent pour l'utilisateur. Et une revue qui trouve un défaut ne se ferme pas : le défaut se corrige dans le même ticket (règle « un ticket à 100 % », `conventions/workflow.md`).

## Ajouter un outil MCP change le compte à quatre endroits : les chercher tous avant le push (2026-11-21, KAN-307)

L'ajout de `paie_afficher_vue` a fait échouer le job `api` de la CI alors que les tests locaux ciblés passaient : le nombre d'outils (32) était aussi codé dans `ia/tests/integration/test_mcp_staport.py` et `scripts/ia/mcp-compatibility/src/interop.test.ts`, exécutés par `api/tests/test_mcp_clients_externes.py`, en plus de `api/tests/test_mcp.py`, `test_mcp_outils_metier.py` et `scripts/ia/verrous.txt`. Avant de pousser un changement du catalogue d'outils, lancer `grep -rnE "== 32|, 32\)"` sur `api/tests`, `ia/tests` et `scripts/ia`, et exécuter `api/tests/test_mcp_clients_externes.py` en plus des tests MCP.


## Une fenêtre CDK est dans la couche supérieure : ni z-index ni ordre du DOM ne la dépassent (2026-11-22, KAN-310)

Le formulaire de paie ouvert en fenêtre (`stp-dialog`, CDK Overlay) a caché la confirmation « Fermer sans enregistrer ? » : l'overlay CDK est un `popover="manual"` placé dans la couche supérieure du navigateur, qu'aucun `z-index` ne dépasse ; seul un popover affiché plus tard passe dessus. Le service de confirmation et les notifications (`FeedbackViewportComponent`) sont donc des popovers manuels, re-affichés (`hidePopover` puis `showPopover`) à chaque nouvelle confirmation ou notification, avec la réinitialisation des styles par défaut du navigateur pour popover. Deux autres pièges du même ticket : une largeur en `%` dans un volet CDK à largeur ajustée au contenu est cyclique (la fenêtre restait collée à gauche), d'où `min(64rem, calc(100vw - 2rem))` ; et la fenêtre qui réutilise le formulaire de la page ne doit pas porter la classe de page (`app-page`), sinon double cadre. **À faire :** tester toute superposition (fenêtre + confirmation + notification) dans le vrai navigateur, pas seulement en test unitaire, et vérifier avec `document.elementFromPoint` que le bouton visé est bien au sommet.

## Les compétences épinglées sont des messages « humains » : une garde qui lit « la dernière question » les prend pour elle (2026-11-23, KAN-312)

Le garde de sortie de KAN-305 (réponse qui dit avoir réglé un filtre sans outil de page) cherchait la dernière `HumanMessage` du fil. Or le routage ajoute les compétences épinglées au fil sous cette forme, après la question (`additional_kwargs.lc_source == "pinned_skill"`) : leur texte parle de « filtres », et la réponse à « Prépare-moi le rapport de la paie d'octobre 2026 » (« l'assistant d'export est réglé sur ce mois ») était remplacée par « Je n'ai pas modifié les filtres de la page… ». Trouvé en navigateur réel pendant la revue de KAN-277, jamais par les tests (qui n'avaient qu'une question sans compétence). **À faire :** toute règle qui lit la question de l'utilisateur ignore les messages marqués `pinned_skill`, et ses tests incluent un fil avec compétences épinglées ; les traces Phoenix (table `spans`) donnent le fil exact reçu par le modèle.

## Téléchargement de documents officiels : `curl` rejeté par le pare-feu, Playwright par ancre de même origine (KAN-289, 2026-11-23)

Le site de la CNSS renvoie une page « Request Rejected » (245 octets, enregistrée sous le nom `.pdf`) à `curl`, et Chrome piloté par l'extension ne sait ni enregistrer un clic « Télécharger » ni envoyer le fichier vers un serveur local (silencieusement bloqué). **Ce qui marche :** Playwright, en se plaçant d'abord sur une page du même site, puis en créant une ancre `<a href="…" download>` de même origine et en attendant l'événement `download` suivi de `saveAs(chemin)` ; `page.goto` direct sur le PDF ne déclenche pas de téléchargement (le PDF s'ouvre dans la visionneuse). **À faire :** vérifier chaque fichier téléchargé (`%PDF-`, taille, texte extractible) avant de le consigner ; ne jamais imiter un navigateur pour franchir une détection de robots.

## Une identité « sans casse ni espaces aux bouts » laisse passer les doublons : forme canonique partout, garantie en base (2026-11-25, KAN-319)

L'import de la paie du 06/11 a créé 4 employés et 1 fonction en double. Le fichier écrivait `XY100200` là où la fiche portait `XY 100200`, et `OP.  COMPACTEUR` avec deux espaces. Excel avait aussi transformé un CIN étranger en `9.00000E+11`. L'unicité (V27) ne neutralisait que la casse et les espaces aux extrémités : l'étape de correction a donc cru à de nouveaux employés, et les anciennes fiches sont passées « Sortie sans motif ». **À faire :** un identifiant métier a une seule forme canonique (`domains/common/cles.py`), appliquée à chaque entrée, à l'API comme dans les imports Excel, avant toute comparaison. Une contrainte CHECK en base refuse toute autre écriture ; une valeur qui ne peut pas être un identifiant (ponctuation, notation scientifique) est rejetée en erreur de ligne, jamais créée. Chercher les doublons par une clé plus forte (sans espaces ni ponctuation, même nom et mêmes dates) à chaque audit de données.

## Toutes les révisions Alembic s'enchaînent dans une seule transaction : une table temporaire `ON COMMIT DROP` vit jusqu'à la fin (2026-11-26, KAN-320)

La révision `0012` recopiait le gabarit de `0005` (`CREATE TEMPORARY TABLE roles_concernes ON COMMIT DROP`). Sur une base neuve, `alembic upgrade head` joue toutes les révisions dans une transaction : la table de `0005` existait encore, et `0012` échouait (`relation "roles_concernes" already exists`). Les tests ciblés passaient ; tous les tests qui montent une base neuve tombaient. **À faire :** donner à chaque table temporaire d'une migration un nom propre à la révision (`roles_documents_admin`, `fusion_employe`…), ou la supprimer explicitement à la fin du bloc ; tester une révision en montant la base de zéro jusqu'à `head`.

## Le dépôt est public : sauvegardes, rapports de paie et vrais CIN publiés pendant deux mois, historique purgé (2026-11-26, KAN-321)

En relisant tout l'historique contre la base de production, on a trouvé dans le dépôt public : deux rapports de paie PDF (environ 940 employés : nom, CIN), deux sauvegardes `pg_dump` non chiffrées (encore présentes sur `main`), une archive `.age`, un `backend.zip` contenant un `.env` (mot de passe de base et `JWT_SECRET` toujours en service) et une douzaine de vrais CIN et noms dans des tests, commentaires et messages de commit. Ils avaient été ajoutés avec `git add .` ou recopiés d'un cas réel. L'historique a été réécrit avec `git filter-repo` (`--invert-paths` et `--replace-text`), puis poussé en force sur décision du propriétaire, avec la protection de `main` levée puis rétablie aussitôt. Une réécriture ne dépublie pas : GitHub garde les anciens commits accessibles par leur SHA jusqu'à une demande de purge à son support, et un secret exposé doit être changé. **À faire :** n'écrire que des valeurs fictives dans le code, les tests, la doc et les messages ; ne jamais déposer de fichier de données à la racine ou dans `backup/` (`.gitignore` les refuse désormais) ; relire `git diff --cached --stat` avant chaque commit ; pour un audit, croiser `git log --all -p` avec les CIN, les matricules et les noms de la base, puis lister les binaires jamais ajoutés (`git log --all --diff-filter=A --name-only`).

## Une ressource Angular qui lit tout le modèle du formulaire se recharge à chaque saisie (2026-11-27, KAN-322)

Sur l'écran Documents, la civilité choisie ne restait pas. La fiche de l'employé venait d'un `rxResource` dont les `params` lisaient `this.modele().employeeId` : changer la civilité remplaçait le modèle, la ressource repartait (troisième `GET /employees/9`), puis l'`effect` qui propose la civilité de la fiche remettait la valeur enregistrée, vide, par-dessus le choix. Les tests unitaires posaient la valeur sans observer les appels et ne l'ont pas vu ; un E2E qui clique comme l'utilisateur l'a reproduit aussitôt. **À faire :** isoler dans un `computed` la seule donnée dont dépend une ressource (`computed(() => this.modele().employeeId)`) ; tester un formulaire par un E2E qui choisit chaque champ à la souris et compte les appels d'API.

## Une même adresse sert la page et l'API selon `Accept` : la réponse doit le déclarer (2026-11-27, KAN-323)

Après une navigation directe vers `/parametres`, le navigateur gardait la page Angular en cache et la resservait à l'appel HttpClient de l'écran Paramètres (« Impossible de charger les paramètres »), car nginx choisit entre la page et l'API selon l'en-tête `Accept` sans le déclarer. La page de repli des préfixes d'API part désormais avec `Cache-Control: no-store` et `Vary: Accept`. **À faire :** toute réponse qui dépend d'un en-tête de requête le déclare dans `Vary` ; un `add_header` placé dans une location retire ceux du serveur, il faut y reprendre les en-têtes de sécurité.

## Un conteneur flex réduit à rien cache le recouvrement de ses enfants (2026-11-28, KAN-323)

Sur l'écran Employés, entre téléphone et bureau, les actions recouvraient les onglets de vue : l'en-tête ne passait pas à la ligne, les actions refusaient de rétrécir (`flex: none`) et le sélecteur d'onglets se réduisait à 0 px pendant que ses onglets débordaient par-dessus. Le premier test E2E comparait les boîtes des conteneurs et passait même sur l'ancien CSS. **À faire :** un test de recouvrement compare les éléments visibles eux-mêmes (chaque bouton contre chaque onglet), et on le fait échouer une fois sur l'ancien code avant de lui faire confiance.

## Playwright réutilise le serveur d'un autre projet déjà ouvert sur son port (2026-12-03, KAN-326)

Onze tests de bout en bout échouaient, y compris sur des écrans non touchés : le port 4300 était occupé par le `ng serve` d'un autre projet, que `reuseExistingServer` a repris sans rien dire. **À faire :** quand des E2E sans rapport échouent ensemble, regarder qui écoute sur le port et relancer avec `E2E_PORT=<port libre>`, sans arrêter le processus d'autrui.

## Un test qui déclare l'audit sans le vérifier laisse une opération non journalisée (2026-12-04, KAN-331)

L'import des fiches employés n'écrivait rien au journal des opérations, alors que `test_audit.py` déclarait `EMPLOYE_IMPORT` pour sa route : ce test compare seulement la liste des routes déclarées à celle des routes exposées. **À faire :** pour toute route déclarée auditée, un test lit la ligne écrite dans `audit_journal` (action, résultat, nombre d'éléments).

## Un nouvel écran livré avec sa seule vue tableau (2026-12-07, KAN-339)

L'écran « Cycles d'emploi » a été construit avec un tableau seul, sans Cartes ni Analytique, et la question posée au propriétaire ne portait que sur les colonnes. La convention existait (`conventions/frontend.md`, « Pattern des trois vues métier ») mais n'avait pas été relue après le changement de session. **À faire :** avant tout écran de collection, relire cette section, partir d'un écran à trois vues, et compter les trois vues (avec leurs tests) dans le plan de la tâche.

## Un nouveau dossier de domaine refusé par la CI (2026-12-07, KAN-339)

`scripts/check-frontend-domain-coverage.mjs` refuse tout dossier de `portail/` sans domaine déclaré. Les tests locaux
passaient, la CI a échoué après le push. **Règle** : à la création d'un dossier de domaine, l'ajouter au script et lancer
`npm run test:coverage` puis la porte avant de pousser.

## Un test ajouté refusé par pyright en CI (2026-12-07, KAN-335)

La CI lance `uv run pyright` sur `src` **et** `tests`. Le contrôle avait été annoncé propre avant l'ajout du dernier
fichier de test. **Règle** : relancer `uv run pyright` (sans argument) après la dernière modification, tests compris.

## Le routage mesuré sans les outils de fichiers (2026-12-07, KAN-337)

En conversation réelle, « un graphique de l'effectif par fonction » était refusé (« je n'ai pas l'outil ») trois fois sur
quatre, alors que le banc réussissait : le service ajoute au catalogue les outils bureautiques, dont « créer un
graphique » d'un classeur, qui faisaient sortir le domaine Employés des meilleurs outils. **Règle** : mesurer le routage
sur le catalogue que voit le service (métier **et** bureautique), et vérifier dans les traces les outils réellement
offerts au modèle avant d'accuser le modèle.

- **Un outil du navigateur relance l'agent, et le modèle peut livrer ses arguments d'un bloc** (KAN-341, 2026-12-08).
  La vue libre finissait en « service indisponible » : CopilotKit relance l'agent avec le résultat de l'outil, et notre
  contrôle « le dernier message vient de l'utilisateur » refusait cette relance. Derrière, la vue restait vide :
  `ag-ui-langgraph` (0.0.47 comme 0.1.0) n'émet pas `TOOL_CALL_ARGS` quand le nom et les arguments arrivent dans le même
  fragment. À retenir : essayer tout outil du navigateur **en réel, jusqu'à l'écran**, et retirer le complément
  `arguments_livres_d_un_bloc` dès que la bibliothèque émet ces arguments.

- **Un fait écrit à deux endroits se défait par l'un des deux** (KAN-346, 2026-12-09). La sortie d'un employé existe dans
  `employe_sortie` et dans l'observation « STC » / « Abandon » du bulletin ; la paie recalcule la fiche depuis ses
  bulletins. Une sortie posée côté Employé (à la main ou par l'import des statuts) sans marqueur sur le bulletin était
  **supprimée** à la première modification de ce bulletin, et la règle « marqueur de sortie » était répétée à six endroits
  (SQL, export, rapport). **Règle** : un seul fichier porte le vocabulaire (`paie/observation.py`), un seul point
  propage une sortie (`employee/propagation.py`), et tout nouveau chemin qui crée, corrige ou annule une sortie l'appelle.
  Prouver la cohérence par un test qui modifie le bulletin après coup, pas seulement par l'écran de l'import.

- **Un audit se vérifie avant d'être annoncé, et un statut ne se change qu'à un endroit** (KAN-346, 2026-12-10). Mon
  premier audit de la prod annonçait 9 employés « payés après leur sortie » : la requête comptait les bulletins après la
  **première** sortie de chaque employé, alors que ce sont des cycles sortie → retour → sortie légitimes. **Règle** :
  compter les bulletins après la **dernière** sortie seulement, et relire un résultat surprenant avant de l'annoncer. Le
  vrai défaut était ailleurs : la date de la fiche restée sur le premier cycle, et un employé INACTIF sans sortie, produits
  vraisemblablement par l'ancien formulaire « Modifier » qui changeait le statut (non vérifié). `modifier()` refuse
  désormais tout changement de statut (test `test_modifier_la_fiche_ne_change_pas_le_statut`) ; la migration 0024 corrige
  les données existantes.
- **Un bouton ajouté peut rendre ambigu un sélecteur E2E existant (KAN-348).** Les boutons « Exporter en Excel » / « Exporter en PDF » de l'analytique des heures sup ont fait échouer `getByRole('button', { name: 'Exporter' })` (3 résultats). Avant d'ajouter un bouton dont le libellé contient celui d'un autre, chercher les sélecteurs de `frontend/e2e` et lancer le spec concerné en local (`ARCGIS_API_KEY=… npx playwright test e2e/<spec>`), pas seulement les tests unitaires.
- **Le premier push vers un nouveau paquet ghcr.io est refusé (KAN-347, 2026-12-10).** `publish-images` échouait sur
  « error from registry: denied » avec connexion réussie et `packages: write` : postgres à 11 h 44, frontend à 12 h 04,
  litellm à 14 h 37, ia à 15 h 56, chaque fois sur le premier paquet encore inexistant (couches poussées, manifeste
  refusé), puis accepté au run suivant, le paquet ayant été créé et rattaché à Rh-ERP entre-temps. J'avais d'abord accusé
  l'étiquette source héritée de l'image litellm : faux, litellm est passé parce que le paquet existait déjà. **Règle** :
  comparer plusieurs runs en échec avant de conclure ; la CI réessaie chaque push (5 essais, attente croissante) et impose
  `org.opencontainers.image.source` = Rh-ERP. Cause exacte du refus côté ghcr.io : non vérifiée.

## 2026-12-16 : `npm audit fix` réécrit le lockfile au-delà du correctif

Un avis moderate sur `semver` (transitif de `@copilotkit/angular`) a fait échouer l'étape « Audit dependencies and licences » de la CI. `npm audit fix` et `npm update --package-lock-only` supprimaient en plus 317 lignes du lockfile (binaires optionnels de `vite`). Une édition à la main de l'entrée `node_modules/semver` a cassé `npm ci` en CI (« Missing: semver@7.8.5 », des paquets Angular l'exigent exact). Correctif retenu : un `overrides` ciblé sur `@copilotkit/web-inspector` dans `package.json`, lockfile régénéré par `npm install --package-lock-only`, puis vérifié par `npm ci` et `npm audit --omit=dev` avant le push.

Même piège le 2026-12-22 avec `parse5` (GHSA-wp8c-jm64-5g84) : `npm update parse5 --package-lock-only` retirait 17 entrées de `vite`. La plage `^8.0.0` acceptait déjà la version corrigée, donc sans `overrides` : seules les entrées `parse5` et `entities` du lockfile régénéré ont été reprises, puis vérifiées par `npm ci` et `npm audit --omit=dev`.

## 2026-12-17 : une migration publiée puis supprimée arrête la production

`0027_salaire_nul_a_completer` a été retirée du code avec la mention « jamais appliquée en production », non vérifiée : elle
l'était. Au déploiement suivant, Alembic ne trouvait plus la révision de la base et l'API redémarrait en boucle. **Règle** :
un fichier de migration poussé sur `main` ne se supprime jamais (l'image `latest` a pu être déployée). Pour abandonner son
effet, le vider, et corriger les bases qui l'ont exécuté par une nouvelle révision (fusion Alembic si une autre révision a
pris sa suite).

## 2026-12-17 : un nouveau préfixe d'API absent du proxy laisse l'écran vide en production

`/banks` n'a été ajouté ni à `frontend/nginx.conf` ni à `frontend/proxy.conf.js` : l'écran Banques et le filtre restaient vides,
alors que l'import des domiciliations (sous `/employees`) réussissait. Les tests simulent l'API et ne passent pas par le proxy.
**Règle** : tout nouveau préfixe `APIRouter` se déclare dans les deux fichiers ; `api/tests/test_proxy_frontend.py` le vérifie.

## 2026-12-18 : une règle bloquante sur une donnée facultative casse la fonctionnalité en production

La lettre de domiciliation exigeait le genre du directeur de la banque, champ facultatif que la migration n'avait rempli
que pour une banque sur dix : en production, 272 des 332 domiciliés n'avaient pas de lettre, et l'écran ne le disait qu'après
le clic, par deux messages (un générique, un deviné), en renvoyant vers l'écran Banques. Les tests créaient toujours une
banque avec genre. Le même jour, l'Analytique des banques annonçait « employés domiciliés » mais comptait les 1 297 fiches.
**Règle** : rejouer chaque nouvelle fonctionnalité sur une copie de la base de production avant de la clore (ici
`prod_20261218`, fichier réel de l'import) ; une donnée facultative ne bloque pas une action, elle se complète sur place
(`conventions/frontend.md`, « L'action se termine là où elle commence ») ; un téléchargement (Blob) en erreur doit montrer la
raison du serveur (`error.interceptor.ts` relit le Blob).

## 2026-12-18 : une règle métier absente de l'écriture laisse des centaines de fiches incohérentes

« On recrute d'abord, on déclare ensuite » n'était vérifiée nulle part : en production, 424 fiches sur 1 297 portaient une
déclaration CNSS antérieure à leur date d'embauche (écart médian de 12 jours, jusqu'à plusieurs années), entrées par le
formulaire, la réembauche et l'import CNSS. L'audit dans l'application ne l'a montré qu'en saisissant exprès une date fausse.
**Règle** : une règle entre deux champs se pose à chaque écriture (création, modification, action métier, chaque import),
se teste par un refus, et sa première mise en place vient avec la reprise auditée des données existantes, rejouée sur une
copie de la production (KAN-351, révision `0029`).

## 2026-12-22 : une CI rouge dont aucun job n'a démarré ne vient pas du code

Deux runs de `main` (KAN-349, KAN-360) étaient rouges en 7 secondes, tous les jobs en échec et sans aucune étape : GitHub
refusait de les démarrer (paiement ou limite de dépenses du compte). **Règle** : quand un job n'a aucune étape, lire
l'annotation du contrôle (`gh api repos/{depot}/check-runs/{job}/annotations`) avant de chercher dans le code, puis rejouer
les contrôles en local, car un avis de sécurité publié entre-temps peut encore bloquer la CI une fois le compte rétabli.

## 2026-12-23 : un même événement métier avait deux chemins, et un seul portait tous les effets

Une sortie saisie sur la fiche coupait les accès ; la même sortie constatée par un bulletin saisi à la main ne le faisait
pas. Et saisir le dernier bulletin après la sortie l'effaçait (KAN-369). **Règle** : pour chaque événement (sortie, retour),
lister tous les chemins qui l'écrivent (`grep` sur la table et sur le champ), et tester que chacun produit les mêmes effets.

## 2026-12-25 : une adresse de documentation donnée sans « / » final renvoyait vers le port interne du conteneur

Le site `docs` a été vérifié avec le serveur de Docusaurus, pas avec le nginx de l'image : `/processus/embaucher` y était
redirigé vers `localhost:8080`, fermé (KAN-370). **Règle** : vérifier une page servie par conteneur à travers son nginx et son
port publié, avec et sans « / » final ; un nginx derrière un autre port émet des redirections relatives (`absolute_redirect off`).

Une correction d'import a créé une seconde fiche pour la même personne : le CIN du fichier avait un chiffre faux, et le
rapprochement exact n'a rien signalé (KAN-372). **Règle** : une clé saisie à la main qui ne correspond à rien se compare aux
clés connues à un caractère près avant toute création, sur tous les chemins qui créent (`cins_proches`).


`publish-images` a échoué alors que tous les contrôles étaient verts : ghcr.io répondait « not found » pour un manifeste poussé
six minutes plus tôt, lisible peu après (KAN-372, 2026-12-31). **Règle** : une étape qui lit ou écrit dans un registre distant
réessaie avec une attente croissante, comme `build-images`, puis échoue clairement.
