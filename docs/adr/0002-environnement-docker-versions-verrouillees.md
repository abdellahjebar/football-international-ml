# ADR 0002 : Environnement dans Docker, versions verrouillées

- **Statut** : acceptée
- **Date** : 10 décembre 2026

## Contexte

L'énoncé demande Python 3.9 ou plus et un fichier `requirements.txt`. Sur le poste de développement, le contrôle d'applications de Windows bloque les bibliothèques compilées de pandas : le projet ne peut pas y tourner directement. Il faut aussi que les correcteurs obtiennent exactement le même environnement.

## Décision

- **Python 3.12**, le même que le test Dev. pandas 3.1, NumPy 2.5 et scikit-learn 1.10 le prennent en charge.
- Les dépendances directes sont déclarées avec des plages bornées dans `requirements/base.in` (exécution) et `requirements/dev.in` (outils). **uv** les compile en `requirements.txt` et `requirements-dev.txt`, avec versions exactes et empreintes (`--generate-hashes`).
- Le code vit dans un package installable (`src/football_ml`). Les notebooks l'importent au lieu de recopier des fonctions.
- Une seule image Docker sert partout : JupyterLab, tests, pipeline, et la CI.

## Conséquences

- Le même environnement sert en local, en CI et chez les correcteurs.
- L'installation sans Docker reste possible : `pip install -r requirements.txt` puis `pip install --no-deps --editable .`.
- Un paquet altéré sur PyPI est refusé, puisque les empreintes ne correspondraient plus.
- Mettre à jour une dépendance revient à modifier son fichier `.in`, puis à recompiler.
