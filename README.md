# Football international : analyse et prédiction

Analyse des résultats des matchs internationaux de football depuis 1872 et modèle de prédiction de l'issue d'un match : victoire à domicile, match nul ou victoire à l'extérieur.

> Projet en cours de construction. Ce README sera complété à chaque étape.

## Démarrage

Prérequis : Docker et Docker Compose.

```bash
docker compose build lab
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

La CI réexécute chaque notebook de haut en bas sur les données figées.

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

## Contribuer

Voir [CONTRIBUTING.md](CONTRIBUTING.md). Les failles de sécurité se signalent en privé : voir [SECURITY.md](SECURITY.md).

## Licence

Code sous licence [MIT](LICENSE). Données : [International Football Results](https://github.com/martj42/international_results) de Mart Jürisoo, sous licence CC0.
