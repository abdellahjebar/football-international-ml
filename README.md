# Football international : analyse et prédiction

Analyse des résultats des matchs internationaux de football depuis 1872 et modèle de prédiction de l'issue d'un match : victoire à domicile, match nul ou victoire à l'extérieur.

> Projet en cours de construction. Ce README sera complété à chaque étape.

## Démarrage

Prérequis : Docker et Docker Compose.

```bash
docker compose up --build
```

Cette commande lance tout le projet :

1. un service de préparation vérifie les données brutes et construit la base SQLite, puis s'arrête ;
2. l'API démarre sur http://localhost:8000/docs ;
3. le tableau de bord démarre sur http://localhost:8501.

Les ports ne sont ouverts que sur la machine locale. Pour les notebooks et les tests :

```bash
docker compose up lab                       # JupyterLab sur http://localhost:8888
docker compose run --rm lab pytest --cov    # tests
```

## Données

Les fichiers de [International Football Results](https://github.com/martj42/international_results) sont versionnés dans [data/raw](data/raw), figés sur le commit `ca84241` du 23 novembre 2026 : 50 093 matchs du 30 novembre 1872 au 17 novembre 2026.

```bash
docker compose run --rm lab python -m football_ml.data   # vérifie les empreintes, télécharge un fichier manquant
```

Au chargement, chaque fichier est contrôlé par un schéma [pandera](https://pandera.readthedocs.io/) ([schemas.py](src/football_ml/schemas.py)) : colonnes, types, scores positifs, dates possibles, deux équipes différentes.

## Notebooks

| Notebook | Contenu |
|---|---|
| [01_exploration](notebooks/01_exploration.ipynb) | Importation, structure, équipes, compétitions et périodes |
| [02_preprocessing](notebooks/02_preprocessing.ipynb) | Valeurs manquantes, doublons, types, scores extrêmes, colonnes `result` et `total_goals` |
| [03_analysis](notebooks/03_analysis.ipynb) | Équipes qui gagnent le plus, buts par match, avantage du terrain, compétitions, évolution, corrélations, tendances et limites |
| [04_machine_learning](notebooks/04_machine_learning.ipynb) | Variables, références à battre, trois modèles, métriques, optimisation, calibration, variables influentes, mesure sur le test, exemples et limites |

La CI réexécute chaque notebook de haut en bas sur les données figées.

## Modèle

Sur les matchs de 2025 et 2026 (Coupe du monde 2026 comprise), jamais utilisés pour les choix :

| Modèle | Log loss | Issues trouvées |
|---|---|---|
| **Régression logistique (modèle retenu)** | **0,837** | **62,6 %** |
| Elo seul | 0,844 | 61,9 % |
| Fréquences historiques | 1,044 | 48,5 % |

Le modèle et sa fiche (réglages, métriques, version des données et des bibliothèques) sont dans [models](models). Une commande refait toute la modélisation à partir des données brutes : réglages, recherche d'hyperparamètres, calibration, modèle final et mesure de test.

```bash
docker compose run --rm lab python -m football_ml.pipeline
```

## Base SQL

Les données nettoyées sont aussi stockées dans une base SQLite, `data/football.sqlite`, avec trois tables :

- `matches` : les matchs nettoyés, avec l'Elo de chaque équipe avant le match ;
- `teams` : le bilan de chaque équipe et son Elo actuel ;
- `predictions` : les probabilités du modèle pour chaque match du test.

Le schéma est déclaré explicitement : clés primaires, clé étrangère, contraintes et index. La base se reconstruit avec :

```bash
docker compose run --rm lab python -m football_ml.database
```

[sql/requetes.sql](sql/requetes.sql) contient huit requêtes commentées : équipes qui gagnent le plus, avantage du terrain par décennie, buts par type de compétition, plus larges victoires, classement Elo actuel, meilleure équipe de chaque décennie, précision du modèle par type de compétition, plus grandes surprises du test. Les tests les exécutent toutes et comparent leurs résultats à ceux de pandas.

## API

Une API FastAPI prédit l'issue d'un match à venir avec le modèle sauvegardé. Elle démarre avec `docker compose up --build`, et sa documentation interactive est sur http://localhost:8000/docs.

| Route | Rôle |
|---|---|
| `POST /predictions` | Probabilités de victoire à domicile, de nul et de victoire à l'extérieur, avec leur explication |
| `GET /teams` | Toutes les équipes, de la mieux classée à la moins bien classée (Elo) |
| `GET /teams/{team}` | Elo et forme récente d'une équipe |
| `GET /model` | Fiche du modèle qui sert les prédictions, et sa version |
| `GET /health` | Modèle chargé, date du dernier match connu, âge des données |

```bash
curl -X POST localhost:8000/predictions -H "Content-Type: application/json" \
  -d '{"home_team": "Spain", "away_team": "France", "neutral": true, "tournament": "FIFA World Cup"}'
```

```json
{"probabilities": {"home_win": 0.563, "draw": 0.232, "away_win": 0.205}, "most_likely": "home_win", "home_elo": 2327.6, "away_elo": 2141.1, "level": "world_cup", "data_until": "2026-11-17", "...": "..."}
```

Le modèle et l'état des équipes sont chargés une seule fois, au démarrage. L'état est celui du lendemain du dernier match connu. Un nom absent des données est refusé, avec les noms les plus proches (« Brasil » → « Brazil ») :

- une équipe dans le chemin renvoie une erreur 404 ;
- une équipe ou une compétition dans une prédiction renvoie une erreur 422, comme tout autre champ invalide.

Chaque prédiction est expliquée et traçable :

- `explanation` donne, pour chaque groupe de variables, l'écart de probabilité dû à ce groupe : la prédiction moins la prédiction où ce groupe prend sa valeur d'un match moyen de l'entraînement ;
- `warnings` signale un Elo provisoire, quand une équipe a joué moins de 30 matchs ;
- `model_version` est l'empreinte du fichier du modèle, la même que dans `GET /model` et `GET /health`.

`GET /health` signale des données de plus de 120 jours (`data_stale`). C'est le plus long écart entre deux fenêtres internationales de la FIFA, de novembre à mars : au-delà, l'Elo des équipes ne compte plus tous leurs matchs.

Un test vérifie la cohérence avec le pipeline. On arrête les données la veille d'un match du test : l'API doit alors redonner exactement les probabilités que le pipeline a enregistrées pour ce match.

## Tableau de bord

Un tableau de bord Streamlit, sur http://localhost:8501 après `docker compose up --build`, compte quatre onglets :

| Onglet | Contenu |
|---|---|
| Une équipe | Elo actuel et rang, bilan avec intervalle de confiance, courbe Elo interactive depuis le premier match, derniers matchs |
| Comparer | Jusqu'à cinq équipes sur la même courbe Elo, et leurs bilans côte à côte |
| Prédire un match | Les trois probabilités pour deux équipes, une compétition et un terrain au choix, et ce qui pèse dans la prédiction |
| Le modèle | Résultats sur le test face aux références, précision par type de compétition, plus grandes surprises |

Il lit la base SQLite, et deux de ses tableaux sont des requêtes de [sql/requetes.sql](sql/requetes.sql). Il prédit avec le même code que l'API ([prediction.py](src/football_ml/prediction.py)). Les tables sont mises en cache (`st.cache_data`) et le modèle n'est chargé qu'une fois (`st.cache_resource`).

Les courbes reprennent la palette des figures du projet, validée pour les daltoniens. Chaque équipe garde sa couleur quand on en ajoute ou en retire une autre. Les tests exécutent le tableau de bord avec le testeur de Streamlit (`AppTest`) : chaque onglet, un changement d'équipe, une prédiction et le message d'erreur.

## Graphiques

Les graphiques de l'analyse sont dans [reports/figures](reports/figures). Ils sont produits par le code ([plots.py](src/football_ml/plots.py)) et se régénèrent en une commande :

```bash
docker compose run --rm lab python -m football_ml.plots
```

| | |
|---|---|
| ![Issue des matchs selon le terrain](reports/figures/issues_selon_le_terrain.png) | ![Buts par match au fil des années](reports/figures/buts_par_match.png) |

## Décisions

Les choix de conception sont expliqués dans les [ADR](docs/adr) :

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

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md). Les failles de sécurité se signalent en privé : voir [SECURITY.md](SECURITY.md).

## Licence

Code sous licence [MIT](LICENSE). Données : [International Football Results](https://github.com/martj42/international_results) de Mart Jürisoo, sous licence CC0.
