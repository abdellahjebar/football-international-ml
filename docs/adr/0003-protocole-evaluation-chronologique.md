# ADR 0003 : Protocole d'évaluation chronologique

- **Statut** : acceptée
- **Date** : 10 décembre 2026

## Contexte

L'énoncé impose de séparer les données chronologiquement. Il faut aussi des données distinctes pour régler les hyperparamètres et calibrer les probabilités, sans jamais regarder le jeu de test.

Le football international a changé au fil du temps. D'après les données, le nombre moyen de buts par match passe de 4 à 5,5 avant 1950 à environ 2,75 depuis 1990, la part de matchs nuls de 9 à 18 % à 23 à 24 %, et le nombre d'équipes actives de 106 à plus de 300.

La littérature ne fixe pas de date de départ universelle. La pratique reconnue est de comparer plusieurs fenêtres d'entraînement sur une période d'évaluation fixe, ou de donner moins de poids aux matchs anciens (Dixon et Coles, 1997). Une première mesure, avec un modèle simple (Elo, terrain neutre, match amical), sur cinq périodes de validation entre 2013 et 2024 :

- entraîner sur tout l'historique depuis 1872 donne toujours la moins bonne log loss ;
- les fenêtres récentes (2000, 2010) font un peu mieux ; l'écart est faible, mais significatif ;
- donner moins de poids aux matchs anciens donne des résultats intermédiaires.

## Décision

- Les variables, dont l'Elo, sont calculées sur **tout l'historique** depuis 1872 : l'Elo a besoin du passé pour se stabiliser.
- Le découpage :

  | Jeu | Période | Usage |
  |---|---|---|
  | Entraînement | jusqu'au 31 décembre 2022 | apprentissage et validation croisée temporelle |
  | Validation | 2023 et 2024 | choix du modèle, de ses réglages et calibration |
  | Test | depuis le 1er janvier 2025, Coupe du monde 2026 comprise | une seule mesure, à la fin |

- **Le début de l'entraînement est un réglage**, pas une date fixée à la main : 1990, 2000 ou 2010, ou une pondération par ancienneté. Il est retenu sur la validation, modèle par modèle, et le notebook montre la comparaison.
- Trois références à battre : toujours « victoire à domicile », les fréquences historiques, et l'Elo seul.

## Conséquences

- Aucun modèle ne voit le futur pendant son réglage. Le score de test mesure ce que le modèle vaudrait sur des matchs à venir.
- Le jeu de test n'est utilisé qu'une fois : s'en servir pour choisir entre des modèles fausserait la mesure.
