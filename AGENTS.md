# Staport Intelligence

> Staport Intelligence est le système de gestion du personelle poitange est paie de  **Staport**,
> une entreprise du BTP (bâtiment et travaux publics).
>
> Ce document est la porte d'entrée du projet.
>
> Les conventions détaillées sont définies dans `conventions`.
> Elles constituent la source de vérité et doivent être respectées lors de toute modification.

---

# Principes

Avant toute modification :

- comprendre le besoin ;
- identifier le ou les modules concernés ;
- respecter les conventions existantes ;
- privilégier la cohérence de l'architecture.

Après toute modification :

- vérifier que le projet compile ;
- supprimer le dead code ;
- mettre à jour la documentation concernée (la page du domaine dans `site/docs/domaines/`, ses droits (`droits.md`) si une permission change,
  `site/docs/architecture/modele-de-donnees.md` si le schéma change, et Jira (projet `KAN`) si un sujet est traité ou découvert).

Une tâche n'est terminée que lorsque le code, la documentation et les conventions sont synchronisés.

**Boucle Ralph — persister jusqu'au résultat demandé.** Pour toute réalisation, Claude et Codex
répètent : constater l'état réel, choisir la prochaine étape autorisée, agir, vérifier, corriger et
recommencer jusqu'à satisfaire tous les critères demandés et leurs preuves. Un progrès partiel,
un test vert, un commit, une limite de contexte ou un changement de session ne justifient pas de
rendre la main. Reprendre depuis le code, Git et Jira sans refaire le travail déjà prouvé ; donner
des nouvelles pendant le travail et actualiser Jira avant toute interruption.

S'arrêter seulement si une action indispensable exige une autorisation encore absente, une règle
métier ou un choix d'architecture réservé au propriétaire, ou si un blocage concret demeure après
les vérifications et solutions sûres dans le périmètre. Expliquer les faits, les essais et la décision
attendue. La persistance ne permet pas de contourner les protections ni n'étend les autorisations
de push, CI, fusion, données ou production ; les autorisations déjà données restent valables.

Deux règles imposées par le propriétaire, sans exception :

- **Tout écran de collection naît avec ses trois vues (rappel du propriétaire, 2026-12-07)** : **Tabulaire**, **Cartes** et
  **Analytique**, livrées ensemble, jamais le tableau seul. Avant d'écrire un écran, lire « Pattern des trois vues métier »
  dans [`conventions/frontend.md`](conventions/frontend.md) et partir d'un écran existant qui les a.
- **Frameworks d'abord.** Tout est bâti sur les frameworks et bibliothèques retenus (FastAPI, Angular, **Deep Agents**,
  LangChain, LangGraph, CopilotKit, AG-UI, A2UI, LiteLLM…) et sur leurs composants et points d'extension officiels. Ne jamais
  réécrire ce qu'un framework fournit déjà, même partiellement, ni copier le comportement d'un de ses composants.
  Seuls restent écrits par nous les règles métier de Staport Intelligence, la configuration et le raccordement entre briques, chacun
  branché sur un point d'extension officiel. Si un besoin semble exiger du code maison, présenter d'abord au
  propriétaire l'option framework, ou l'absence d'option, avant d'écrire quoi que ce soit.
- **Ingénierie agentique et objectif permanent de 0 % de code fait maison (décision du 2026-11-03).** Quatre principes
  s'appliquent à toute tâche, avant d'écrire du code ; le détail et le registre sont dans
  [`conventions/ingenierie-agentique.md`](conventions/ingenierie-agentique.md).
  1. *Abstraction à sa place* : à l'assistant de **proposer** l'abstraction officielle de chaque cas d'usage (registre cas
     d'usage → framework → code maison restant), au propriétaire de la valider ; une abstraction maison exige deux usages
     réels ou une frontière ; une règle ne vit que dans une couche.
  2. *Bon framework* : choisi par le besoin, documentation lue en entier, intégration de première classe (sinon ADR).
  3. *Bon outillage* : contrôles locaux avant la CI, un outil officiel par tâche, un test instable est une défaillance
     d'outillage traitée par ticket.
  4. *Transfert technologique voulu* : toute pratique reprise d'un autre domaine écrit sa source, ce qui se transfère, ce
     qui ne se transfère pas, et sa preuve. **A2UI** est le transfert retenu pour l'interface agentique et s'utilise à
     pleine capacité ; il se superpose à AG-UI (qui reste la couche de connexion) et ne le remplace pas.
  Le code maison restant est une dette déclarée au registre, suivie dans l'épopée E10 (KAN-23), jusqu'à ce qu'il n'en
  reste plus. **L'application est agentique de bout en bout, au niveau de la page** : chaque page livre ses actions et son
  état à l'agent ; l'agent ne navigue pas entre pages ni vues. **Le site de documentation (`site/`) reflète l'état réel à
  la fin de chaque épopée** : une épopée ne passe à « Terminé(e) » qu'avec ses pages à jour et publiées.
- **Un seul `docker compose pull` puis `docker compose up -d` suffit à tout lancer.** Toute nouvelle brique (service,
  image, réseau, migration, clé générée) est intégrée à `docker-compose.yml` et aux images publiées par la CI ; aucune
  étape manuelle, aucun script à lancer à part, aucun profil à activer pour le fonctionnement normal. Les variables
  obligatoires sont documentées dans `.env.example`.

- **Maîtrise module par module : audit, correction jusqu'à zéro, documentation (décision du propriétaire, 2026-12-11).**
  Tous les modules passent l'un après l'autre par le même parcours, en commençant par Employés :
  1. *Audit* : la dernière sauvegarde de production (archive `age`, lecture seule) est restaurée dans une base jetable
     et contrôlée contre toutes les règles métier du module. Les contrôles ne renvoient que des nombres : aucune donnée
     personnelle ne sort de la base jetable (ni Jira, ni code, ni commit, ni message).
  2. *Effets des autres modules* : on recense chaque module qui crée, modifie ou supprime les données du module audité
     (quoi, quand, par quel code), et on contrôle aussi ces effets dans la base.
  3. *Correction point par point*, jusqu'à zéro incohérence : pour chaque écart, la cause dans le code, le correctif
     (code, ou migration auditée qui ne fait rien sur une base saine), un garde-fou pour qu'il ne revienne pas
     (contrainte, validation ou test), la CI verte et la preuve dans la tâche Jira. Un écart dont la correction est une
     règle métier non écrite attend la décision du propriétaire ; on avance sur les autres en attendant. Pas de rapport
     à la place d'une correction.
  4. *Documentation client* du module, une fois l'audit à zéro : simple, fluide et exhaustive, avec un BPMN par
     processus et une section « Ce que les autres modules changent ici ».
- **Avertir le propriétaire avant chaque push vers `main` de ce qui change en production.** La production n'est pilotée
  que par deux fichiers, `docker-compose.yml` et le fichier `.env` du serveur. Avant tout push vers `main`, comparer le diff
  à `docker-compose.yml` et `.env.example`, et donner au propriétaire, avant le push : les variables à
  **ajouter**, **modifier** ou **retirer** dans le `.env` de production, les changements de ports, volumes, réseaux, images
  ou tags du compose, et les étapes de migration. S'il n'y a rien à changer, le dire explicitement (« aucun changement de
  compose ni de `.env` »). Tout nouveau paramètre est ajouté à `.env.example` avec son commentaire dans le même commit.
- **Tout nouveau domaine est intégré à l'IA Staport Intelligence.** Dès sa conception, documenter ses cas d'usage IA et ses
  données autorisées dans `site/docs/ia`, puis exposer par MCP les capacités métier pertinentes à travers les façades
  publiques du domaine. Les outils respectent le RBAC, le périmètre, l'audit et les conventions MCP ; ils ne donnent
  pas d'accès direct aux repositories ni de CRUD générique. L'intégration et ses contrôles sont livrés avec le domaine.

- **Deep Agents est le point d'entrée de tout agent (décision du 2026-11-03).** Tout agent se construit avec `create_deep_agent` et ses paramètres
  documentés (`tools`, `middleware`, `subagents`, `backend`, profils d'harnais) ; `create_agent` de LangChain n'est plus utilisé directement
  pour un nouvel agent, et le service existant migre (tâche T33 de `site/docs/ia`). Les composants LangChain et LangGraph servent à travers lui.
- **Catalogue d'outils : sélection juste-à-temps bornée, jamais de chargement global.** Aucun agent (Deep Agents, sous-agent,
  sous-graphe LangGraph) ne reçoit le catalogue MCP entier : 5 à 7 schémas métier hydratés par tour, choisis hors modèle après
  le filtre d'accès, sans tour de modèle supplémentaire pour le routage de base. Mécanisme officiel Deep Agents : outils de compétence
  protégés (`SkillsMiddleware`, `metadata.include_tools`, résolveur lié à l'identité) et épinglage (`pinned_skills`) ; repli par lecture du
  `SKILL.md` par le modèle. Aucun outil métier n'est passé directement à `tools=`. **Aucun plafond de domaines épinglés par tour, aucun
  ordre ni étape imposés** : le routage ne fait que rendre des outils visibles, l'agent choisit seul ses appels et leur enchaînement.
  L'espace de fichiers d'un agent est propre à l'identité de l'utilisateur (`backend_par_identite`), l'écriture ne s'ouvre que par l'épopée d'écriture.
  **Toute fonctionnalité et toute capacité de Deep Agents, LangGraph et LangChain s'utilise, strictement** (registre des capacités
  dans `site/docs/ia`, aucune écartée sans décision écrite du propriétaire ou interdiction de la documentation officielle), par ses primitives documentées (voir
  [`conventions/agents-ia.md`](conventions/agents-ia.md), « Catalogue d'outils à grande échelle ») ; tout changement d'outil,
  de catalogue, de graphe, de prompt ou de modèle déroule son protocole d'évaluation en quatre dimensions (contexte, latence,
  sûreté des schémas, visibilité du plan) avant le code. **L'évaluation juge le résultat, jamais le chemin** : aucun cas ne
  impose un outil, un ordre ou un nombre d'appels (la trajectoire n'est que rapportée) ; critères bloquants, répétitions
  (`pass^3`) et juge LLM dans [`conventions/agents-ia.md`](conventions/agents-ia.md), « Critères d'évaluation de l'agent ».
- **Documentation officielle lue, jamais supposée.** Aucune affirmation sur le comportement, la version, la
  compatibilité ou la gratuité d'un framework ou d'une bibliothèque sans lecture, en entier, de sa page officielle ou de
  son code source (une lecture tronquée se poursuit ; Context7 et le dépôt de l'éditeur sont admis). Ce qui n'a pas pu être
  lu est écrit « non vérifié » ; la mémoire du modèle n'est pas une source.
  **Accès à la documentation officielle : Context7 en premier.** Pour toute bibliothèque, tout framework, SDK, API ou outil
  en ligne de commande (Angular, Next.js, FastAPI, LangChain, LangGraph, CopilotKit, AG Grid, Mintlify…), appeler le
  serveur MCP Context7 : `resolve-library-id` pour trouver la bibliothèque, puis `query-docs` pour lire la documentation à
  jour, avant d'écrire ou d'affirmer quoi que ce soit, même pour une bibliothèque connue. Les serveurs de documentation
  dédiés (LangChain, CopilotKit, AG Grid, Angular CLI : décision Q16 de `site/docs/ia/principes-et-decisions.md`) complètent Context7 ; ils ne
  le remplacent pas pour le reste.
- **Aucun choix arbitraire : tout style, format, nom, structure ou réglage se justifie par la source officielle (décision du
  2026-11-03).** Style de code, format d'un fichier, forme d'une définition d'outil (nom, titre, description, schémas
  d'entrée et de sortie, annotations, messages d'erreur, forme des réponses), seuil, paramètre ou bibliothèque : chacun cite la
  page officielle du framework ou le guide de l'éditeur qui le recommande (style de code : le guide du langage ou de
  l'outil de formatage officiel ; outils d'agents : spécification MCP, documentation LangChain / Deep Agents, guides
  Anthropic). Sans source, le choix n'est pas fait : on le propose au propriétaire avec l'option officielle ou l'absence
  d'option. Une règle de convention porte sa source ; une règle sans source est une dette inscrite dans
  `conventions/lecons.md` jusqu'à ce qu'elle en ait une. Cette règle s'applique à tous les outils existants, qui sont audités
  contre elle (voir `conventions/agents-ia.md`, « Définition des outils »).
- **Jira et le code, seules sources de suivi.** Le suivi des tâches (statut, preuve, historique) vit dans le projet Jira
  `KAN` (site `staport.atlassian.net`, cloudId `04f02d9f-c364-4998-ba63-8ea66be8ec2d`). Les épopées E0 à E19 y sont des
  epics et chaque tâche porte son préfixe (`E12.4 — …`) et sa « preuve de terminé ». **Aucun fichier markdown ne suit
  l'avancement** (plan, handoff, TODO d'état) : on n'en crée pas. Toute nouvelle tâche ou tout constat durable est créé
  dans Jira ; le statut passe À faire → En cours → Revue en cours → Terminé(e) avec la preuve en commentaire (test, trace,
  capture, lien de PR), jamais sans. L'état technique se lit dans le code, les tests et la CI. Les principes, décisions du
  propriétaire et sources officielles de l'IA sont dans [`site/docs/ia/principes-et-decisions.md`](site/docs/ia/principes-et-decisions.md) ; les versions
  verrouillées dans [`scripts/ia/verrous.txt`](scripts/ia/verrous.txt) (vérifiées en CI). Si le connecteur Jira est
  indisponible, le dire au propriétaire et reporter dans Jira dès son retour ; ne pas ouvrir de fichier de suivi.
- **Un commit sur `main`, une ou plusieurs tâches liées.** Un commit peut regrouper plusieurs tâches `KAN-n` d'un même lot
  cohérent : la clé de la tâche principale (et celles du lot) au début du message de commit. L'application gratuite
  « GitHub for Jira » relie alors les commits aux tâches. Chaque tâche du lot garde sa preuve en commentaire et passe en
  « Terminé(e) » quand la CI de `main` est verte sur le dernier commit.
- **Une tâche va jusqu'à « Terminé(e) » avant la suivante.** Le parcours complet est : commit, push sur `main`, les 4 contrôles
  requis verts sur le dernier commit, images publiées, redéploiement (`pull`, `down`, `up`) et vérification réelle, ticket
  en « Terminé(e) » avec la preuve en commentaire. Tant qu'il n'est pas achevé, on ne commence pas un autre ticket ; pendant
  l'attente de la CI, seules la lecture et les mesures sont permises. Un ticket clos reste rouvrable si sa preuve est incomplète.
- **Travail IA, épopée par épopée.** On avance dans l'ordre des épopées, on relit en entier la documentation officielle
  concernée à l'entrée de chaque épopée (§ 3 de `site/docs/ia/principes-et-decisions.md`), et on ne supprime ni fichier, ni branche, ni donnée
  en dehors du périmètre de la tâche en cours sans l'accord du propriétaire. Les versions IA suivent la dernière stable
  (veille : `scripts/ia/veille-versions.mjs`) ; une limite de version causée par une dépendance (par exemple `openai`
  bloqué par LiteLLM) est consignée dans `scripts/ia/verrous.txt`.
- **Technologie native, meilleur choix, dernière version, veille continue.** Pour chaque besoin, adopter la technologie native de l'écosystème (celle que le framework ou le langage fournit et documente) et, parmi les options, la meilleure par comparaison argumentée, jamais la première qui convient ni une solution maison. Toute dépendance (bibliothèque, framework, image, outil) s'adopte à sa **dernière version stable**, même sortie la veille. Avant de choisir, chercher aussi la dernière version de la couche au-dessus ou à côté (framework qui enveloppe un SDK, par exemple FastMCP 4 au-dessus du SDK MCP) et de ses alternatives officielles, pas seulement du paquet déjà en main. Une pré-version (alpha, bêta) n'est pas une version stable. **Veille continue** de tous les choix adoptés, pas seulement de l'IA : à l'ouverture de chaque tâche et à chaque épopée, comparer chaque manifeste (`uv lock --upgrade --dry-run`, `npm outdated`, `mvn versions:display-dependency-updates`, digests d'images) aux dernières stables, mettre à jour, et consigner en commentaire Jira ce qui change ; une limite causée par une dépendance se consigne dans `scripts/ia/verrous.txt`. Les versions IA suivent en plus la veille de `scripts/ia/veille-versions.mjs`.
- **Apprendre de ses erreurs.** [`conventions/lecons.md`](conventions/lecons.md) liste les erreurs déjà commises et la
  règle qui les évite : la lire à l'ouverture d'une tâche, et y ajouter une ligne, dans le commit qui la corrige, pour toute
  nouvelle erreur ou surprise coûteuse.
- **Veille mensuelle des modèles IA.** Pour toute tâche IA Staport Intelligence, Claude et Codex consultent la routine de
  `site/docs/ia` § 4.1 ; si la revue mensuelle est échue, ils la réalisent et consignent les candidats, les sources et la
  recommandation en commentaire de la tâche Jira du mois (label `veille-ia`), pas dans un fichier. Une version
  compatible est adoptée ; un problème donne un ticket et un signalement chez l'éditeur. Aucun modèle ni configuration ne change sans confirmation humaine du propriétaire.

La [routine de travail et de livraison](conventions/workflow.md) s'applique à chaque tâche : reprise du
contexte et de l'état Git, exécution du périmètre approuvé, vérifications, documentation, puis livraison
et revue. L'appliquer sans attendre que le propriétaire répète ces consignes. Les décisions et
autorisations déjà données restent valables dans leur périmètre ; une modification de convention
nouvellement proposée demande son accord avant application.

`CLAUDE.md` renvoie à cette même porte d'entrée : Claude et Codex appliquent les mêmes règles.
La CI n'est relancée que sur demande explicite du propriétaire. Le push direct sur `main` la lance une fois
(autorisé par la décision du 2026-11-21).

**Push direct sur `main`, sans pull request (décision du propriétaire, 2026-11-21).** Les changements se commitent sur
`main` et se poussent directement (`git push origin main`) ; aucune branche de travail ni PR. Aucune mise à jour forcée de
`main`. La CI tourne une fois, sur `main`, après le push ; un commit qui la casse se corrige par un nouveau commit. La
livraison suit [`conventions/workflow.md`](conventions/workflow.md).

---

# Ordre de lecture

Pour reprendre le travail en cours, consulter d'abord Jira (projet `KAN`) pour l'état et les tâches, puis
[`site/docs/exploitation/developpement-local.md`](site/docs/exploitation/developpement-local.md) pour l'environnement local et les décisions durables du
propriétaire, et [`conventions/lecons.md`](conventions/lecons.md) pour les erreurs à ne pas répéter.

Lire ensuite `conventions/workflow.md` pour la routine commune, puis les conventions applicables
dans l'ordre ci-dessous.

0. Les conventions de référence résident dans `conventions/` à la racine. Elles constituent le
   blueprint Staport Intelligence ; lire les documents applicables dans l'ordre ci-dessous.
1. `conventions/architecture.md`
2. conventions/design-patterns.md
3. conventions/configuration.md
4. site/docs/conventions/backend-python/persistance.md
5. conventions/database.md
6. conventions/testing.md
7. conventions/deployment.md
8. conventions/backup.md
9. conventions/security.md
10. conventions/audit.md
11. `conventions/agents-ia.md`
12. `conventions/agent-ui.md`
13. `conventions/mcp.md`
14. `conventions/rag.md`
15. conventions/logging.md
16. conventions/swagger.md
17. conventions/metrics.md
18. conventions/performance.md
19. conventions/frontend.md
20. conventions/design-system.md
21. `conventions/integrations.md` (choix des protocoles et intégrations selon le besoin)
22. `conventions/ingenierie-agentique.md` (abstraction à sa place, bon framework, bon outillage, transfert technologique,
    livraison agentique par page, documentation à jour en fin d'épopée ; **à lire à l'ouverture de toute tâche**)
23. `conventions/metaswarm.md` (greffon d'orchestration installé pour tout le compte : ce qu'il change au comportement
    des sessions et ce qu'il est interdit d'en faire ici ; **à lire à l'ouverture de toute session**)

Ensuite, la documentation propre au projet (ce que le projet fait, par opposition aux conventions qui disent
comment écrire le code) : le site de documentation `site/` (Docusaurus, pages dans `site/docs/`) est l'unique
source de cette documentation, avec Jira (projet `KAN`) pour le suivi et GitHub pour le code et les revues. Il n'existe
plus de dossier `docs/`. Le site couvre l'architecture, le modèle de données, les domaines, les imports, l'authentification,
les permissions (RBAC), le frontend, les tests, la configuration, le déploiement, l'IA et les décisions (ADR). Avant de
modifier un domaine, lire `site/docs/domaines/<domaine>/index.md` (règles, modèle, contrats, guide agent), `contrats.md`
et `droits.md` du même dossier. Une skill aide l'agent à appliquer le contexte documenté ; elle ne remplace pas ces
sources et ne confère aucun droit applicatif.

En cas de conflit entre plusieurs conventions :

- les conventions à la racine constituent la source normative et le blueprint de référence ;
- la documentation du projet précise le métier et les choix d'implémentation sans affaiblir les
  exigences des conventions ;
- `architecture.md` Staport Intelligence fait foi pour les choix d'architecture propres au projet ; toute
  contradiction entre les deux niveaux est résolue par un ADR et une mise à jour des documents avant
  le changement concerné.


# Décisions d'architecture

Les conventions définissent les principes généraux du projet, mais elles ne remplacent pas le jugement d'architecture.

Lorsqu'une évolution nécessite un choix d'architecture important (nouveau Design Pattern, refactoring majeur, changement de structure, introduction d'une nouvelle abstraction ou modification d'un composant transversal), ne jamais prendre cette décision seul.

Dans ce cas :

- expliquer brièvement le problème identifié ;
- proposer les différentes approches possibles ;
- recommander celle qui respecte le mieux les conventions du projet ;
- attendre la validation avant de modifier l'architecture.

Ne jamais introduire un Design Pattern, une abstraction ou une refonte importante sans nécessité clairement identifiée.

---
# En cas de doute

Ne jamais faire d'hypothèse sur :

- une règle métier ;
- une décision d'architecture ;
- une convention ;
- une valeur métier ;
- le comportement attendu.

Si une information est manquante ou ambiguë :

- poser une question avant de modifier le code ;
- ne jamais inventer un comportement ;
- ne jamais ajouter une fonctionnalité ou une abstraction non demandée.

Si plusieurs approches sont possibles :

- expliquer brièvement les différentes options ;
- proposer celle qui respecte le mieux les conventions du projet ;
- attendre validation avant de réaliser une modification importante.

Privilégier une question plutôt qu'une mauvaise hypothèse.

---

# Règles générales

Ne jamais :

- contourner une convention existante ;
- introduire de la dette technique ;
- dupliquer une logique métier ;
- laisser du dead code ;
- laisser une fonctionnalité ou une règle métier non documentée.

Toujours privilégier :

- un code simple ;
- une architecture cohérente ;
- une documentation complète ;
- la maintenabilité à long terme.

En cas de doute, les documents présents dans `conventions/` sont la source de vérité du projet.


