# SPEC : visite guidée du projet

GOAL: en un visionnage sans son, le relecteur suit une seule question, Espagne – France, du Prédicteur jusqu'à l'API : qui gagne, pourquoi, et comment le modèle a été mesuré.
OUTPUT: HyperFrames, 1920 × 1080, 60 images par seconde, racine `index.html`. Captures réelles dans `assets/film/` (`node capture/*.mjs`), positions dans `assets/film/rects.js`, réponse de l'API dans `assets/film/api.js`.
TIME: 35 s ; pas de musique.

LOOK: celui de la visite du test Dev : fond #E9E9EB, fenêtre de navigateur blanche, captures à 2x, accent #124BFF sur un seul élément à la fois.
- Légendes : cartouche encre #18181B en bas à gauche, Inter 700, 46 px, blanc ; six mots au plus, quatre légendes dans tout le film.
- Code : carte blanche, JetBrains Mono 28 px, réponse réelle de l'API, nombres arrondis à trois décimales.

KIT: `film/film.js` construit la fenêtre, la caméra (qui fait aussi défiler la page), le curseur, les révélations, le surlignage, la carte et les légendes de chaque plan ; `film/film.css` les habille.

MOTION: une seule caméra continue par plan, power2.inOut en 1,2 à 1,3 s, puis une avancée lente (power1.inOut) tant que l'état est lu ; coupe franche seulement quand l'application réagit ; curseur sur une trajectoire courbe (x et y suivent des courbes différentes) qui ralentit avant de cliquer ; barre des probabilités dessinée de gauche à droite, comme dans l'application.

SHOTS:
0. 0 à 3 s : accroche. Gros plan sur la carte des probabilités, vide ; la barre se dessine : 60 / 22 / 18 %. « Espagne – France : qui gagne ? ».
1. 3 à 14 s : Prédicteur. L'écran à l'ouverture, clic sur l'exemple Espagne – France, la prédiction ; la caméra descend sur les probabilités, puis sur le graphique des effets, où le curseur survole l'Elo. « Trois issues, trois probabilités », puis « Et ce qui pèse dans la prédiction ».
2. 14 à 22 s : mesure. Le tableau de bord, clic sur l'onglet Le modèle ; la ligne de la régression logistique est surlignée face à l'Elo seul et aux fréquences. « Testé sur 1 981 matchs jamais vus ».
3. 22 à 29 s : API. La documentation, clic sur `POST /predictions` ; une carte s'ouvre depuis la route avec la réponse réelle pour le même match, probabilités surlignées. « La même prédiction, par l'API ».
4. 29 à 35 s : fin. « Football international », « v1.0.0 », la stack en une ligne, puis `docker compose up --build`, tenue jusqu'au bout.

BANNED: fond sombre ou dégradé, lueurs, particules, anneaux de clic, logo dans un coin, plusieurs types de transition, plus d'une légende à la fois ; jamais de donnée inventée : chaque image et chaque réponse vient du projet.

QA: une image par plan, au moment où son état final et sa légende sont à l'écran ; la version compressée est relue sur le texte le plus fin (le tableau du modèle).
