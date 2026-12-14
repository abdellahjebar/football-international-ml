# Football international : analyse et prédiction

[![CI](https://github.com/abdellahjebar/football-international-ml/actions/workflows/ci.yml/badge.svg)](https://github.com/abdellahjebar/football-international-ml/actions/workflows/ci.yml)
[![CodeQL](https://github.com/abdellahjebar/football-international-ml/actions/workflows/codeql.yml/badge.svg)](https://github.com/abdellahjebar/football-international-ml/actions/workflows/codeql.yml)
[![Version](https://img.shields.io/github/v/release/abdellahjebar/football-international-ml?label=version)](https://github.com/abdellahjebar/football-international-ml/releases)
[![Licence](https://img.shields.io/github/license/abdellahjebar/football-international-ml?label=licence)](LICENSE)

Analyse des 50 093 matchs internationaux joués depuis 1872, et modèle qui prédit l'issue d'un match à venir : victoire à domicile, match nul ou victoire à l'extérieur. Le projet compte quatre notebooks, une API FastAPI, un tableau de bord Streamlit et un écran Prédicteur en React.

**Résultat** : sur les 1 981 matchs de 2025 et 2026, jamais vus pendant les choix, la régression logistique retenue bat l'Elo seul. Sa log loss est de 0,836 contre 0,844, et l'intervalle de confiance du gain exclut zéro. Elle trouve l'issue de 62,6 % des matchs.

**Visite guidée (35 s)** : un seul match, Espagne – France, du Prédicteur jusqu'à l'API, en passant par la mesure du modèle.



https://github.com/user-attachments/assets/db036082-877e-47a2-ba6d-7a19bd9a1d37



[Démarrage rapide](#démarrage-rapide) · [Résultats](#résultats) · [Livrables](#livrables) · [Architecture](#architecture) · [Interprétation de l'énoncé](#interprétation-de-lénoncé) · [Qualité](#qualité) · [Limites et pistes](#limites-et-pistes) · [Référence](#référence)

Les changements de chaque version sont dans le [CHANGELOG](CHANGELOG.md).

## Démarrage rapide

Prérequis : Docker et Docker Compose.

```bash
docker compose up --build
```

| Service | Adresse |
|---|---|
| Prédicteur (React) | http://localhost:8080 |
| Tableau de bord (Streamlit) | http://localhost:8501 |
| API et sa documentation | http://localhost:8000/docs |

Un service de préparation vérifie d'abord les empreintes des données brutes et construit la base SQLite, puis s'arrête. L'API démarre ensuite avec le modèle sauvegardé, puis le tableau de bord et le Prédicteur. Les ports ne sont ouverts que sur la machine locale. Aucun réentraînement n'a lieu au démarrage : le modèle entraîné est versionné dans [models](models).

<details>
<summary><b>Notebooks, tests et pipeline</b></summary>

```bash
docker compose up lab                                       # JupyterLab sur http://localhost:8888
docker compose run --rm lab pytest --cov                    # tests et couverture
docker compose run --rm lab python -m football_ml.pipeline  # refait toute la modélisation
```

Le pipeline part des données brutes. Il compare les réglages, recherche les hyperparamètres, teste la calibration et vérifie la porte de qualité. Il entraîne ensuite le modèle final, le mesure une seule fois sur le test et écrit la fiche du modèle.

</details>

<details>
<summary><b>Lancer le projet sans Docker</b></summary>

Prérequis : Python 3.12 et, pour le Prédicteur, Node 24.

```bash
python -m venv .venv
source .venv/bin/activate                     # Windows : .venv\Scripts\activate
pip install --require-hashes -r requirements-dev.txt
pip install --no-deps --editable .

python -m football_ml.data                    # vérifie les données brutes
python -m football_ml.database                # construit data/football.sqlite
uvicorn football_ml.api:app --port 8000       # API
streamlit run src/football_ml/dashboard.py    # tableau de bord

cd web && npm ci && npm run dev               # Prédicteur, qui relaie /api vers le port 8000
```

</details>

## Résultats

Le jeu de test couvre les matchs du 2 janvier 2025 au 17 novembre 2026, Coupe du monde 2026 comprise. Il n'a servi qu'une fois, à la fin :

| Modèle | Log loss | RPS | Issues trouvées | F1 moyen |
|---|---:|---:|---:|---:|
| **Régression logistique (retenue)** | **0,836** | **0,163** | **62,6 %** | **0,466** |
| Elo seul | 0,844 | 0,165 | 61,9 % | 0,451 |
| Fréquences historiques | 1,044 | 0,229 | 48,5 % | 0,218 |

L'écart de log loss avec l'Elo seul est de −0,0077. Son intervalle de confiance à 95 %, obtenu par bootstrap apparié sur les mêmes matchs, va de −0,0133 à −0,0023.

Trois algorithmes ont été comparés sur la validation (2023 et 2024). Pour chacun, la fenêtre de forme, le début de l'entraînement et les hyperparamètres ont été réglés :

| Modèle | Log loss avant optimisation | Log loss après optimisation | Issues trouvées |
|---|---:|---:|---:|
| **Régression logistique** | 0,875 | **0,873** | 60,2 % |
| Gradient boosting | 0,885 | 0,877 | 59,9 % |
| Forêt aléatoire | 0,894 | 0,879 | 59,8 % |

Le choix se fait sur la log loss, qui juge les probabilités et pas seulement l'issue la plus probable ([ADR 0004](docs/adr/0004-log-loss-critere-de-choix.md)). Accuracy, précision, rappel, F1 et matrices de confusion sont aussi calculés. La classe la plus difficile est le match nul : il n'est l'issue la plus probable que pour 15 matchs du test, alors que 21,8 % des matchs finissent nuls.

La [fiche du modèle](models/MODEL_CARD.md) reprend le format de Mitchell et al. (2019) : usage prévu, données, résultats par sous-groupe, considérations éthiques et limites.

## Livrables

| Étape de l'énoncé | Où la trouver | Contenu |
|---|---|---|
| 1. Importation et exploration | [01_exploration](notebooks/01_exploration.ipynb) | Structure, types, statistiques descriptives, équipes, compétitions et périodes, matchs par année et par compétition |
| 2. Nettoyage et préparation | [02_preprocessing](notebooks/02_preprocessing.ipynb), [cleaning.py](src/football_ml/cleaning.py) | Valeurs manquantes, doublons, types, scores extrêmes, colonnes `result` et `total_goals` |
| 3. Analyse et visualisation | [03_analysis](notebooks/03_analysis.ipynb), [reports/figures](reports/figures) | Équipes qui gagnent et marquent le plus, buts par match, domicile et terrain neutre, compétitions, évolution, corrélations, tendances |
| 4. Variables et modèles | [04_machine_learning](notebooks/04_machine_learning.ipynb), [features.py](src/football_ml/features.py) | Elo, forme et buts sur les derniers matchs, terrain, niveau de la compétition ; références à battre ; trois algorithmes |
| 5. Évaluation et optimisation | [04_machine_learning](notebooks/04_machine_learning.ipynb), [reports](reports) | Métriques, matrices de confusion, recherche d'hyperparamètres avant et après, calibration, variables influentes, exemples confrontés aux résultats réels, limites |
| Bonus : tableau de bord | [dashboard.py](src/football_ml/dashboard.py) | Une équipe, comparaison de cinq équipes au plus, prédiction, résultats du modèle |
| Bonus : API | [api.py](src/football_ml/api.py) | Probabilités des trois issues, explication de la prédiction, noms proches en cas de faute |
| Bonus : base SQL | [database.py](src/football_ml/database.py), [sql/requetes.sql](sql/requetes.sql) | Base SQLite avec schéma déclaré, huit requêtes commentées et testées |
| Bonus : déploiement | [docker-compose.yml](docker-compose.yml), [Dockerfile](Dockerfile) | Tous les services en une commande, vérifiés par la CI |
| Bonus : automatisation | [pipeline.py](src/football_ml/pipeline.py), [models](models) | Une commande des données brutes au modèle sauvegardé (skops), avec sa fiche |
| Au-delà de l'énoncé | [web](web) | Le Prédicteur, un écran React qui passe par l'API |

| Prédicteur | Tableau de bord | Documentation de l'API |
|---|---|---|
| ![Le Prédicteur sur Espagne – France en Coupe du monde, terrain neutre : 60 % de victoire de l'Espagne, 22 % de nul, 18 % de victoire de la France, et ce qui pèse dans la prédiction](docs/images/predicteur.png) | ![Onglet « Une équipe » du tableau de bord : Elo, bilan et courbe Elo de la France depuis 1904](docs/images/tableau-de-bord.png) | ![Documentation interactive de l'API : santé, modèle, équipes, compétitions et prédictions](docs/images/api.png) |

Les noms d'équipes et de compétitions restent ceux des données, en anglais (« Spain », « FIFA World Cup ») : c'est sous ces noms que l'API les reconnaît. Le Prédicteur ajoute un libellé français aux compétitions et propose des exemples en français.

## Architecture

```mermaid
flowchart LR
    brut[("data/raw<br/>CSV figés")] --> nettoyage["cleaning<br/>schemas"]
    nettoyage --> variables["features<br/>Elo, forme, buts"]
    variables --> pipeline["pipeline<br/>choix, porte de qualité, test"]
    pipeline --> modele[("models<br/>model.skops et sa fiche")]
    nettoyage --> base[("SQLite")]
    modele --> prediction["prediction<br/>état des équipes, explication"]
    prediction --> api["API FastAPI"]
    prediction --> dashboard["Tableau de bord<br/>Streamlit"]
    base --> dashboard
    web["Prédicteur React<br/>servi par nginx"] -- "/api" --> api
```

- **Stack** : Python 3.12, pandas, scikit-learn, pandera, FastAPI, Streamlit, SQLite, Jupyter ; React 19, TypeScript, Tailwind 4 et Vite pour le Prédicteur, servi par nginx ; Docker et Docker Compose.
- **Un seul code de prédiction** ([prediction.py](src/football_ml/prediction.py)), partagé par l'API et le tableau de bord.
- **Variables sans fuite** : pour prédire un match, on n'utilise que les matchs des jours précédents ([ADR 0005](docs/adr/0005-variables-sans-fuite.md)).
- **Contrat d'API typé** : les types TypeScript du Prédicteur sont générés depuis le schéma OpenAPI de l'API, et la CI vérifie qu'ils sont à jour.

```
data/raw/          données brutes figées, avec leurs empreintes
notebooks/         les quatre notebooks de l'énoncé, réexécutés par la CI
src/football_ml/   données, nettoyage, variables, modèles, pipeline, évaluation, prédiction, API, tableau de bord
models/            modèle sauvegardé, sa fiche (model.json) et MODEL_CARD.md
reports/           réglages, optimisation, prédictions du test, résultats par sous-groupe, figures
sql/               requêtes SQL commentées
tests/             tests unitaires, d'intégration et de comportement du modèle
web/               le Prédicteur : React, TypeScript, Tailwind, nginx
docs/              décisions d'architecture (adr/), auto-évaluation ML Test Score, captures d'écran
```

### Décisions d'architecture

| ADR | Décision |
|---|---|
| [0001](docs/adr/0001-donnees-figees-et-versionnees.md) | Données figées sur une version précise et versionnées |
| [0002](docs/adr/0002-environnement-docker-versions-verrouillees.md) | Environnement dans Docker, versions verrouillées |
| [0003](docs/adr/0003-protocole-evaluation-chronologique.md) | Protocole d'évaluation chronologique |
| [0004](docs/adr/0004-log-loss-critere-de-choix.md) | La log loss comme critère de choix |
| [0005](docs/adr/0005-variables-sans-fuite.md) | Variables calculées sans fuite |
| [0006](docs/adr/0006-sauvegarde-du-modele-et-services.md) | Sauvegarde du modèle et services bonus |
| [0007](docs/adr/0007-ordre-des-equipes-sur-terrain-neutre.md) | Ordre des équipes sans effet sur terrain neutre |
| [0008](docs/adr/0008-interface-react-servie-par-nginx.md) | Interface React servie par nginx |

## Interprétation de l'énoncé

Les points que l'énoncé laisse ouverts, et le choix retenu :

| Point | Choix | Raison |
|---|---|---|
| Version du jeu de données | Fichiers figés sur le commit `ca84241` (23 novembre 2026) et contrôlés par empreinte | Le jeu de données change à chaque nouveau match : sans version figée, les résultats ne se reproduisent pas ([ADR 0001](docs/adr/0001-donnees-figees-et-versionnees.md)) |
| Valeurs aberrantes dans les scores | Signalées, jamais supprimées | Les scores extrêmes sont de vrais matchs, comme Australie 31-0 Samoa américaines en 2001 |
| Match décidé aux tirs au but | Compté comme un nul (`D`) | La colonne `result` se déduit du score, et les tirs au but n'y entrent pas |
| Séparation chronologique | Entraînement jusqu'à 2022, validation en 2023 et 2024, test depuis 2025 | Chaque choix se fait sur la validation, et le test ne sert qu'une fois ([ADR 0003](docs/adr/0003-protocole-evaluation-chronologique.md)) |
| Historique de l'entraînement | Début réglé sur la validation : 1990, 2000, 2010 ou pondération par ancienneté | Les matchs anciens peuvent aider ou nuire : c'est la validation qui tranche, pas une date choisie à la main |
| « Performances historiques des équipes » | Elo calculé selon la formule publique du World Football Elo Ratings, plus forme et buts sur les derniers matchs | L'Elo résume tout le passé d'une équipe et tient compte de la force de ses adversaires |
| « Prendre en compte la compétition » | Cinq niveaux : Coupe du monde, championnat continental, qualifications, autre tournoi, amical | 227 compétitions dans les données ; le niveau porte l'enjeu du match |
| Critère de comparaison des modèles | Log loss, avec accuracy, précision, rappel et F1 aussi calculés | Le but est une probabilité pour chaque issue, pas seulement l'issue la plus probable ([ADR 0004](docs/adr/0004-log-loss-critere-de-choix.md)) |
| Domicile et extérieur sur terrain neutre | Moyenne des deux ordres des équipes | Sur terrain neutre, l'ordre saisi est arbitraire et ne doit rien changer ([ADR 0007](docs/adr/0007-ordre-des-equipes-sur-terrain-neutre.md)) |
| « Informations nécessaires à la prédiction » | Deux équipes, la compétition et le terrain ; l'API calcule elle-même l'état des équipes | L'utilisateur n'a pas à fournir l'Elo ni la forme, qui viennent des données |
| PostgreSQL ou SQLite | SQLite | Un fichier, aucun service à faire tourner ; PostgreSQL est déjà démontré dans le test Dev ([ADR 0006](docs/adr/0006-sauvegarde-du-modele-et-services.md)) |

## Qualité

- **Tests** : 168 tests Python et 7 tests du Prédicteur. La couverture doit rester d'au moins 90 %, sinon la CI échoue. Les tests de comportement du modèle suivent CheckList (Ribeiro et al., 2020) : plus d'Elo augmente les chances de gagner, jouer à domicile aussi, et l'ordre des équipes ne change rien sur terrain neutre.
- **Porte de qualité** : le pipeline refuse un modèle qui ne bat pas l'Elo seul sur la validation, avec un intervalle de confiance qui exclut zéro.
- **Cohérence** : un test arrête les données la veille d'un match du test, et l'API doit redonner exactement les probabilités enregistrées par le pipeline pour ce match.
- **Intégration continue**, à chaque pull request, avec six contrôles obligatoires avant de fusionner dans `main` :
  - lint (ruff, pre-commit, recherche de secrets) ;
  - tests et couverture ;
  - image Docker construite, et tests exécutés dedans ;
  - notebooks réexécutés de haut en bas ;
  - interface : types de l'API à jour, lint, types, tests et compilation du Prédicteur ;
  - lancement : `docker compose up`, puis chaque service vérifié par une vraie requête.
- **Auto-évaluation** : score de 4 au [ML Test Score](docs/ml-test-score.md) (Breck et al., 2017), une grille de 28 tests pour un système de machine learning en production.
- **Sécurité** : analyse CodeQL (Python, TypeScript, GitHub Actions), dépendances installées par empreintes, Dependabot sur pip, npm, Docker et GitHub Actions, conteneurs sans privilèges.
- **Versions** : historique par merge commits, numéros et CHANGELOG produits par release-please à partir des messages de commit.

## Limites et pistes

- **Matchs nuls presque jamais annoncés** : le modèle donne bien une probabilité au nul, mais celui-ci n'est presque jamais l'issue la plus probable. Pour annoncer des nuls, il faudrait une règle de décision à part, réglée sur la validation.
- **Pas de calibration** : testée sur la validation, elle n'apportait pas de gain significatif et a été écartée. La [courbe de calibration](reports/figures/modele_calibration.png) est à lire avant d'utiliser une probabilité comme une fréquence.
- **Forme récente lue à l'envers** : à Elo égal, une série de victoires fait un peu baisser les chances de gagner, sans doute parce que ces victoires ont déjà fait monter l'Elo. Les coefficients ne sont pas des causes.
- **Données à mettre à jour** : au-delà de 120 jours sans nouveaux matchs, `GET /health` signale des données anciennes. Il faut alors mettre à jour les données et relancer le pipeline ; la piste naturelle est de l'automatiser après chaque fenêtre internationale de la FIFA.
- **Variables absentes** : les données ne disent rien des joueurs alignés, des blessures ni des cotes. Ce sont les informations qui manquent le plus pour dépasser nettement l'Elo.

## Référence

<details>
<summary><b>API</b></summary>

| Route | Rôle |
|---|---|
| `POST /predictions` | Probabilités de victoire à domicile, de nul et de victoire à l'extérieur, avec leur explication |
| `GET /teams` | Toutes les équipes, de la mieux classée à la moins bien classée (Elo) |
| `GET /teams/{team}` | Elo et forme récente d'une équipe |
| `GET /tournaments` | Toutes les compétitions, telles qu'elles sont nommées dans les données |
| `GET /model` | Fiche du modèle qui sert les prédictions, et sa version |
| `GET /health` | Modèle chargé, date du dernier match connu, âge des données |

```bash
curl -X POST localhost:8000/predictions -H "Content-Type: application/json" \
  -d '{"home_team": "Spain", "away_team": "France", "neutral": true, "tournament": "FIFA World Cup"}'
```

```json
{"probabilities": {"home_win": 0.601, "draw": 0.217, "away_win": 0.182}, "most_likely": "home_win", "home_elo": 2327.6, "away_elo": 2141.1, "level": "world_cup", "data_until": "2026-11-17", "model_version": "daaa9aa869bf", "...": "..."}
```

Le modèle et l'état des équipes sont chargés une seule fois, au démarrage. L'état est celui du lendemain du dernier match connu. Chaque prédiction est expliquée et traçable :

- `explanation` donne, pour chaque groupe de variables, l'écart de probabilité dû à ce groupe : la prédiction moins la prédiction où ce groupe prend sa valeur d'un match moyen de l'entraînement ;
- `warnings` signale un Elo provisoire, quand une équipe a joué moins de 30 matchs ;
- `model_version` est l'empreinte du fichier du modèle, la même que dans `GET /model` et `GET /health`.

`GET /health` signale des données de plus de 120 jours (`data_stale`). C'est le plus long écart entre deux fenêtres internationales de la FIFA, de novembre à mars : au-delà, l'Elo des équipes ne compte plus tous leurs matchs.

</details>

<details>
<summary><b>Format des erreurs de l'API</b></summary>

Un nom absent des données est refusé, avec les noms les plus proches :

```json
{"detail": [{"loc": ["body", "home_team"], "msg": "Équipe inconnue : 'Brasil'. Vouliez-vous dire : Brazil, Bahrain ?", "type": "unknown_name", "input": "Brasil", "suggestions": ["Brazil", "Bahrain"]}]}
```

- une équipe dans le chemin (`GET /teams/{team}`) renvoie une erreur 404 ;
- une équipe ou une compétition dans une prédiction renvoie une erreur 422, au format des autres erreurs de validation de FastAPI.

</details>

<details>
<summary><b>Tableau de bord</b></summary>

| Onglet | Contenu |
|---|---|
| Une équipe | Elo actuel et rang, bilan avec intervalle de confiance, courbe Elo interactive depuis le premier match, derniers matchs |
| Comparer | Jusqu'à cinq équipes sur la même courbe Elo, et leurs bilans côte à côte |
| Prédire un match | Les trois probabilités pour deux équipes, une compétition et un terrain au choix, et ce qui pèse dans la prédiction |
| Le modèle | Résultats sur le test face aux références, précision par type de compétition, plus grandes surprises |

Il lit la base SQLite, et deux de ses tableaux sont des requêtes de [sql/requetes.sql](sql/requetes.sql). Les tables sont mises en cache (`st.cache_data`) et le modèle n'est chargé qu'une fois (`st.cache_resource`). Les courbes reprennent la palette des figures du projet, validée pour les daltoniens : chaque équipe garde sa couleur quand on en ajoute ou en retire une autre.

</details>

<details>
<summary><b>Base SQL</b></summary>

`data/football.sqlite` compte trois tables, avec clés primaires, clé étrangère, contraintes et index :

- `matches` : les matchs nettoyés, avec l'Elo de chaque équipe avant le match ;
- `teams` : le bilan de chaque équipe et son Elo actuel ;
- `predictions` : les probabilités du modèle pour chaque match du test.

[sql/requetes.sql](sql/requetes.sql) contient huit requêtes commentées : équipes qui gagnent le plus, avantage du terrain par décennie, buts par type de compétition, plus larges victoires, classement Elo actuel, meilleure équipe de chaque décennie, précision du modèle par type de compétition, plus grandes surprises du test. Les tests les exécutent toutes et comparent leurs résultats à ceux de pandas.

</details>

<details>
<summary><b>Commandes</b></summary>

```bash
docker compose run --rm lab python -m football_ml.data      # vérifie les empreintes, télécharge un fichier manquant
docker compose run --rm lab python -m football_ml.database  # reconstruit la base SQLite
docker compose run --rm lab python -m football_ml.pipeline  # refait toute la modélisation
docker compose run --rm lab python -m football_ml.plots     # régénère les figures
docker compose run --rm lab python -m football_ml.api web/openapi.json  # écrit le contrat de l'API
```

</details>

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md). Pour signaler une faille de sécurité, voir [SECURITY.md](SECURITY.md).

## Licence

Code sous licence [MIT](LICENSE).

## Crédits

- [International Football Results](https://github.com/martj42/international_results) de Mart Jürisoo : les données, licence CC0
- [World Football Elo Ratings](https://www.eloratings.net/) : la formule de l'Elo
- [GradientDeck](https://gradientdeck.com/ai-components/) : composants du Prédicteur, copiés et adaptés dans [web/src/components/ai](web/src/components/ai)
- [Lucide](https://lucide.dev/) : icônes, licence ISC
- [Motion](https://motion.dev/) : animations, licence MIT
- [Tailwind CSS](https://tailwindcss.com/) : licence MIT
- [HyperFrames](https://github.com/heygen-com/hyperframes) : outil de la visite guidée en vidéo ([sources](docs/demo)), licence Apache 2.0
