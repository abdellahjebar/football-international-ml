# ADR 0005 : Variables calculées sans fuite

- **Statut** : acceptée
- **Date** : 10 décembre 2026

## Contexte

L'énoncé interdit d'utiliser les scores finaux comme variables explicatives et exige que les statistiques historiques ne viennent que des matchs précédents. Une variable qui contient, même indirectement, le résultat du match à prédire fausse toute l'évaluation.

Le classement Elo est la variable de référence pour prédire un match de football (Hvattum et Arntzen, 2010).

## Décision

- **Elo** selon la formule publique du classement Elo mondial du football (World Football Elo Ratings). Le poids du match dépend de la compétition, l'écart de buts compte, et l'équipe qui reçoit gagne 100 points. On utilise la valeur **avant** le match.
- **Forme et buts** : victoires, nuls et défaites sur les derniers matchs, buts marqués et encaissés en moyenne.
- **Contexte** : terrain neutre, équipe qui joue chez elle (la colonne `country` donne le nom du pays à la date du match, rapproché grâce à `former_names.csv`), catégorie de la compétition.
- Seuls les matchs de **dates strictement antérieures** comptent. Deux matchs d'une même équipe le même jour ne se voient pas.
- Des **tests** prouvent l'absence de fuite : modifier le score d'un match ne change aucune de ses propres variables.

## Conséquences

- Le calcul parcourt les matchs dans l'ordre chronologique. Il est un peu plus lent qu'un calcul vectorisé, mais sûr.
- L'API réutilise le même code pour connaître l'état actuel de chaque équipe.
