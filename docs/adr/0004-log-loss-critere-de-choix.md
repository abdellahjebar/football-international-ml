# ADR 0004 : La log loss comme critère de choix

- **Statut** : acceptée
- **Date** : 10 décembre 2026

## Contexte

L'API demandée renvoie les probabilités des trois issues. Le match nul représente 22,7 % des matchs et reste l'issue la plus difficile à prévoir, y compris pour les bookmakers : un modèle peut obtenir une bonne accuracy sans presque jamais le prédire.

Plusieurs règles de score jugent des probabilités. La log loss est strictement propre : le meilleur score s'obtient seulement en annonçant ses vraies probabilités (Gneiting et Raftery, 2007). Pour le football, Wheatcroft (2021) montre qu'elle distingue les bonnes prévisions plus vite que le RPS et le score de Brier. Le RPS, qui tient compte de l'ordre des issues, reste très utilisé dans la littérature sur le football (Constantinou et Fenton, 2012). Il a servi de critère au 2017 Soccer Prediction Challenge. Walsh et Joshi (2024) montrent enfin que choisir un modèle sur la qualité de ses probabilités plutôt que sur son accuracy donne de meilleures décisions.

## Décision

- Les modèles sont choisis et réglés sur la **log loss**.
- Le **RPS** et le **score de Brier** sont affichés en contrôle.
- Les métriques de l'énoncé sont toutes présentées : accuracy, précision, rappel, F1 par classe et F1 macro, matrice de confusion.
- Si la log loss et le RPS ne classent pas les modèles dans le même ordre, on le montre et on l'explique.

## Conséquences

- Le choix récompense des probabilités justes, y compris pour le match nul.
- La log loss punit fortement une erreur commise avec beaucoup d'assurance : c'est voulu, et le notebook l'explique.
- Toutes les métriques étant calculées, changer de critère ne demande aucun recalcul.
