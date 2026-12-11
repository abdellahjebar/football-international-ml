# Auto-évaluation : ML Test Score

La grille *ML Test Score* (Breck, Cai, Nielsen, Salib et Sculley, Google, IEEE Big Data 2017) compte 28 tests en
quatre sections : données, modèle, infrastructure et suivi. Chaque test est une affirmation sur le système.

Notation de l'article :

- un demi-point si le test est fait à la main, avec un résultat documenté ;
- un point s'il est automatisé et repasse à chaque fois ;
- le score final est le **minimum** des quatre sections : aucune ne peut compenser une autre.

C'est une auto-évaluation, pas une certification. Chaque point renvoie à sa preuve dans le dépôt. Trois tests visent
un service en production avec du trafic réel (Modèle 2, Suivi 6 et 7) : ici, ils valent zéro.

## Données

| N° | Test | Points | Preuve |
|---|---|---:|---|
| 1 | Les attentes sur les variables sont écrites dans un schéma | 1 | Schémas pandera ([schemas.py](../src/football_ml/schemas.py)) appliqués à chaque chargement : un fichier non conforme est refusé ([test_schemas.py](../tests/test_schemas.py)). |
| 2 | Toutes les variables sont utiles | 0,5 | L'importance par permutation de chaque groupe est recalculée à chaque passage du pipeline ([figure](../reports/figures/modele_variables_influentes.png)), mais aucun seuil n'est imposé. Le niveau de la compétition n'apporte rien de mesurable sur la validation (−0,0002 ± 0,0007) : à retirer dans la prochaine version, mesurée sur une nouvelle période de test (ADR 0003). |
| 3 | Aucune variable ne coûte trop cher | 0,5 | Toutes les variables viennent du seul fichier des résultats, en un passage chronologique ([features.py](../src/football_ml/features.py)) : pas de source externe, pas de coût de service. Constat manuel. |
| 4 | Les variables respectent les règles du projet | 1 | La règle « aucune fuite » (ADR 0005) est testée : un match ne voit jamais son score ni un match du même jour, et ajouter des matchs futurs ne change rien au passé, sur les vraies données ([test_features.py](../tests/test_features.py)). |
| 5 | Les données sont protégées comme il faut | 0,5 | Données publiques sous licence CC0, sans donnée personnelle sensible, figées par commit et empreintes (ADR 0001). Constat manuel, noté dans la [fiche du modèle](../models/MODEL_CARD.md). |
| 6 | Une nouvelle variable s'ajoute vite | 0,5 | Une variable s'ajoute dans `FeatureBuilder.variables`, puis dans les listes de variables de [models.py](../src/football_ml/models.py) et le pipeline refait tout en une commande. Constat manuel. |
| 7 | Le code des variables est testé | 1 | Elo, poids des compétitions, fenêtre de forme et ordre des jours testés à la main et sur les vraies données ([test_features.py](../tests/test_features.py)). |
| | **Total** | **5** | |

## Modèle

| N° | Test | Points | Preuve |
|---|---|---:|---|
| 1 | Chaque modèle est relu et versionné | 0,5 | Tout changement passe par une pull request sur `main` protégée, avec les contrôles CI obligatoires. Le modèle et sa fiche sont versionnés dans `models/`. Projet en solo : la relecture humaine est celle de l'auteur. |
| 2 | Les mesures hors ligne suivent l'effet réel | 0 | Pas d'usage réel à mesurer : aucune expérience A/B possible. |
| 3 | Tous les hyperparamètres sont réglés | 1 | Recherche automatique par validation croisée chronologique, à chaque passage du pipeline ([pipeline.py](../src/football_ml/pipeline.py), [optimisation.csv](../reports/optimisation.csv)). |
| 4 | L'effet du vieillissement du modèle est connu | 0,5 | Le rapport mesure le test année par année (2025, puis 2026, plus loin de l'entraînement) à chaque passage ([sous_groupes.csv](../reports/sous_groupes.csv)). Deux points seulement, sans seuil. |
| 5 | Un modèle plus simple ne fait pas mieux | 1 | Barrière de qualité : le pipeline refuse d'enregistrer un modèle qui ne bat pas l'Elo seul sur la validation, avec une borne haute de l'intervalle sous zéro ([test_pipeline.py](../tests/test_pipeline.py)). |
| 6 | La qualité suffit sur chaque sous-groupe important | 0,5 | Log loss et écart avec l'Elo seul par expérience, confédération, compétition et année, recalculés à chaque passage ([figure](../reports/figures/modele_sous_groupes.png)). Aucun seuil n'est imposé : un seuil fixé sur le test reviendrait à utiliser le test pour décider (ADR 0003). |
| 7 | Le modèle sert bien tous les publics | 0,5 | Les petites sélections (Elo provisoire) sont mesurées à part et signalées dans chaque prédiction. Analyse documentée dans la [fiche du modèle](../models/MODEL_CARD.md). |
| | **Total** | **4** | |

## Infrastructure

| N° | Test | Points | Preuve |
|---|---|---:|---|
| 1 | L'entraînement est reproductible | 1 | Le test du pipeline l'exécute deux fois et compare réglages et prédictions ([test_pipeline.py](../tests/test_pipeline.py)). |
| 2 | Le code des modèles est testé | 1 | Chaque modèle donne des probabilités sur des matchs nouveaux et gère une équipe sans historique ([test_models.py](../tests/test_models.py)). Tests comportementaux du modèle retenu ([test_behaviour.py](../tests/test_behaviour.py)). |
| 3 | Tout le pipeline est testé de bout en bout | 1 | Le pipeline complet tourne en CI sur une configuration réduite, du fichier brut aux figures et à la fiche ([test_pipeline.py](../tests/test_pipeline.py)). |
| 4 | La qualité du modèle est validée avant le service | 1 | Barrière de qualité et contrôle des probabilités avant l'enregistrement. Le rapport vérifie aussi que le modèle enregistré redonne les prédictions du test ([report.py](../src/football_ml/report.py)). |
| 5 | On peut suivre une prédiction pas à pas | 1 | Chaque prédiction de l'API donne l'effet de chaque groupe de variables, et ses avertissements ([prediction.py](../src/football_ml/prediction.py)). |
| 6 | Le modèle est essayé avant le service | 1 | Le job CI « Lancement » démarre le projet avec la commande du README et interroge l'API et le tableau de bord : le modèle se charge dans l'image de service et répond à de vraies requêtes. Un test vérifie que l'API redonne exactement les prédictions du pipeline. Pas de déploiement progressif : il n'y a pas de trafic. |
| 7 | On peut revenir au modèle précédent | 0,5 | Le modèle, sa fiche et ses rapports sont versionnés ensemble : revenir en arrière, c'est restaurer `models/` d'une version précédente et redémarrer. Procédure manuelle, jamais répétée. |
| | **Total** | **6,5** | |

## Suivi

| N° | Test | Points | Preuve |
|---|---|---:|---|
| 1 | Un changement de dépendance prévient l'équipe | 1 | Dependabot chaque semaine (Python, Docker, GitHub Actions). Les données sont figées par commit et empreintes : un changement de la source est refusé, pas subi (ADR 0001). |
| 2 | Les entrées respectent leurs règles, à l'entraînement comme au service | 1 | Schémas pandera à l'entraînement. Au service, l'API valide chaque requête (Pydantic) et refuse une équipe ou une compétition inconnue, en proposant les noms proches. |
| 3 | L'entraînement et le service calculent les mêmes valeurs | 1 | Le service utilise le même code de variables que l'entraînement (`FeatureBuilder`). Un test arrête les données la veille d'un match du test et retrouve exactement la prédiction du pipeline ([test_prediction.py](../tests/test_prediction.py)). |
| 4 | Le modèle n'est pas trop vieux | 0,5 | `GET /health` donne l'âge des données et les signale au-delà de 120 jours, le plus long écart entre deux fenêtres internationales de la FIFA. Le tableau de bord affiche un bandeau. Aucune alerte n'est envoyée. |
| 5 | Le modèle est numériquement stable | 1 | Le pipeline refuse des probabilités manquantes, infinies, hors de [0, 1] ou de somme différente de 1 ([pipeline.py](../src/football_ml/pipeline.py)). |
| 6 | Les performances de calcul ne régressent pas | 0 | Ni temps de réponse ni mémoire suivis : il n'y a pas de trafic à mesurer. |
| 7 | La qualité des prédictions servies ne régresse pas | 0 | Les prédictions servies ne sont pas comparées aux résultats qui suivent. C'est la prochaine étape naturelle : à chaque mise à jour des données, mesurer la log loss des matchs joués depuis l'entraînement. |
| | **Total** | **4,5** | |

## Score

| Données | Modèle | Infrastructure | Suivi | **Score final (minimum)** |
|---:|---:|---:|---:|---:|
| 5 | 4 | 6,5 | 4,5 | **4** |

Lecture de l'article pour un score entre 3 et 5 : *« Strong levels of automated testing and monitoring, appropriate
for mission-critical systems »*, soit des tests et un suivi automatisés solides.

La section la plus faible est le modèle. Les pistes, dans l'ordre de leur rapport effort sur gain :

1. **Suivi 7** : mesurer la qualité des prédictions servies sur les matchs joués après l'entraînement, à chaque mise à
   jour des données.
2. **Modèle 4 et 6** : fixer des seuils par sous-groupe sur une validation glissante, jamais sur le test.
3. **Données 2** : retirer le niveau de la compétition à la prochaine version du modèle.
4. **Modèle 1** : une relecture par une deuxième personne avant chaque fusion.
