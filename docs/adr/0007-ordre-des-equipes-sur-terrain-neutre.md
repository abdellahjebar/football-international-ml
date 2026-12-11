# ADR 0007 : Ordre des équipes sur terrain neutre

- **Statut** : acceptée
- **Date** : 11 décembre 2026

## Contexte

Les tests comportementaux vérifient que le modèle fait ce qu'on attend de lui, quels que soient ses scores. L'un d'eux demande que, sur terrain neutre, inverser les deux équipes inverse les probabilités. Le modèle ne le respecte pas : sur 400 paires d'équipes établies, l'écart moyen est de 2,4 points, et il monte jusqu'à 10,6 points.

La cause est en partie dans les données. Sur terrain neutre, l'équipe nommée en premier gagne 41 % des matchs depuis 2010, contre 34 % pour l'autre. L'essentiel de cet écart vient de l'Elo : elle est en moyenne plus forte de 19 points. Mais il reste un surplus : elle obtient 53,4 % des points quand l'Elo en prévoit 52,4 % (51,8 % contre 50,4 % sur la validation, où l'écart d'Elo n'est que d'un point). L'ordre porte donc un peu d'information (pays organisateur, convention d'écriture), et le modèle l'a apprise. Pour un match à venir saisi par un utilisateur, en revanche, cet ordre est arbitraire.

## Décision

- Sur terrain neutre, l'API et le tableau de bord donnent la moyenne des deux ordres : A contre B, et B contre A inversé.
- La décision est prise sur la validation : sur les 775 matchs neutres de 2023 et 2024, la moyenne donne une log loss de 0,9087 contre 0,9099, soit un écart de −0,0011, d'intervalle [−0,0062 ; +0,0039]. Elle ne dégrade pas les prédictions.
- Le modèle évalué ne change pas, et le jeu de test n'est pas réutilisé (ADR 0003).

## Conséquences

- Les prédictions servies diffèrent des prédictions évaluées, mais seulement sur terrain neutre. Cet écart est voulu et documenté. Les chiffres du test restent ceux du modèle sans moyenne.
- Un test vérifie l'invariance côté service. Le test de cohérence entre l'API et le pipeline porte sur un match joué à domicile.
- Option écartée : appliquer la moyenne partout, puis mesurer le test une deuxième fois. On aurait utilisé le test pour une décision.
- Pour une prochaine version du modèle, la moyenne pourra faire partie de l'évaluation, mesurée sur une nouvelle période de test.
