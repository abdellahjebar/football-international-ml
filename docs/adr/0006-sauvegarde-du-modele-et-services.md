# ADR 0006 : Sauvegarde du modèle et services bonus

- **Statut** : acceptée
- **Date** : 10 décembre 2026

## Contexte

L'énoncé demande de sauvegarder le modèle pour le réutiliser sans réentraînement, de stocker les données nettoyées dans une base PostgreSQL ou SQLite, et de fournir une API, un tableau de bord, un `Dockerfile` et un `docker-compose.yml`.

La documentation de scikit-learn signale que pickle et joblib peuvent exécuter du code arbitraire au chargement, et conseille le format skops quand c'est un risque. Aucun format ne permet de recharger un modèle avec une autre version de scikit-learn.

## Décision

- Le modèle est sauvegardé au format **skops**. Une fiche l'accompagne : version des données, métriques, versions des bibliothèques.
- Les données nettoyées sont stockées dans **SQLite** : un fichier, aucun service à faire tourner. PostgreSQL est déjà démontré dans le test Dev.
- Le fichier Compose s'appelle **`docker-compose.yml`**, le nom donné par l'énoncé. Il lance l'API FastAPI et le tableau de bord Streamlit avec une seule commande.
- Au démarrage, `docker compose up` lance une seule fois un service de préparation : il vérifie les données et construit la base SQLite. Le modèle entraîné est versionné dans `models/` : la recherche d'hyperparamètres ne se relance pas à chaque démarrage, mais à la demande, avec `python -m football_ml.pipeline`.

## Conséquences

- On n'ajoute aucun service de base de données.
- scikit-learn est épinglé à une version exacte : le mettre à jour impose de réentraîner le modèle. La fiche du modèle le rend visible.
