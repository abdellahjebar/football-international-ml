# ADR 0005 : Variables calculées sans fuite

- **Statut** : acceptée
- **Date** : 10 décembre 2026

## Contexte

L'énoncé interdit d'utiliser les scores finaux comme variables explicatives et exige que les statistiques historiques ne viennent que des matchs précédents. Une variable qui contient, même indirectement, le résultat du match à prédire fausse toute l'évaluation.

Le classement Elo est la variable de référence pour prédire un match de football (Hvattum et Arntzen, 2010).

## Décision

- **Elo** selon la formule publique du classement Elo mondial du football (World Football Elo Ratings). Le poids du match dépend de la compétition, l'écart de buts compte, et l'équipe qui reçoit gagne 100 points. On utilise la valeur **avant** le match.
- **Poids de l'Elo** : 60 Coupe du monde et Jeux olympiques (1908-1928), 50 championnats continentaux et Coupe des confédérations, 40 qualifications et Ligues des nations, 30 autres tournois, 20 amicaux. La source ne classe pas les Ligues des nations : nous les comptons comme des matchs officiels, au même poids que les qualifications.
- **Nouvelle équipe** : 1 500 points, comme dans la plupart des mises en œuvre ; la source ne le précise pas. Le nombre de matchs joués est une variable : l'Elo n'est fiable qu'après une trentaine de matchs.
- **Forme et buts** : victoires, nuls et défaites sur les derniers matchs, buts marqués et encaissés en moyenne.
- **Forme** : la fenêtre (5, 10 ou 20 derniers matchs) est un réglage choisi sur la validation, 10 par défaut.
- **Contexte** : terrain neutre, équipe qui joue chez elle (la colonne `neutral` indique si l'équipe qui reçoit joue chez elle), catégorie de la compétition.
- Seuls les matchs de **dates strictement antérieures** comptent. Deux matchs d'une même équipe le même jour ne se voient pas.
- Des **tests** prouvent l'absence de fuite : modifier le score d'un match ne change aucune de ses propres variables.

## Conséquences

- Le calcul parcourt les matchs dans l'ordre chronologique. Il est un peu plus lent qu'un calcul vectorisé, mais sûr.
- L'API réutilise le même code pour connaître l'état actuel de chaque équipe.
