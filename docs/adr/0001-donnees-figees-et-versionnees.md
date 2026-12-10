# ADR 0001 : Données figées et versionnées

- **Statut** : acceptée
- **Date** : 10 décembre 2026

## Contexte

L'énoncé impose le jeu de données *International Football Results* de Mart Jürisoo, publié sous licence CC0 (domaine public). Kaggle demande un compte pour le télécharger. L'auteur publie les mêmes fichiers sur GitHub ([martj42/international_results](https://github.com/martj42/international_results)), où chaque mise à jour est un commit : on peut donc désigner une version précise.

Le jeu de données est mis à jour régulièrement. Sans version figée, deux exécutions à quelques semaines d'écart ne donneraient pas les mêmes résultats.

## Décision

- Les quatre fichiers (`results.csv`, `goalscorers.csv`, `shootouts.csv`, `former_names.csv`) viennent du commit `ca84241` du 23 novembre 2026. Les matchs vont du 30 novembre 1872 au 17 novembre 2026.
- Ils sont versionnés dans `data/raw/`, octet pour octet, avec leur empreinte SHA-256.
- Un script retélécharge cette version et vérifie les empreintes.

## Conséquences

- Le projet se rejoue à l'identique, sans compte Kaggle ni accès réseau.
- Les fichiers pèsent environ 7 Mo, ce qui reste raisonnable pour un dépôt Git.
- Suivre une version plus récente revient à changer le commit et les empreintes, puis à relancer le pipeline : c'est une nouvelle version du projet, avec ses nouveaux résultats.
