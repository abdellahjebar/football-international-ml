# Changelog

## 1.0.0 (2026-12-11)


### Fonctionnalités

* API de prédiction d'un match à venir ([9e00260](https://github.com/abdellahjebar/football-international-ml/commit/9e002609dad2c22d19ae7ef79ae0decfc4aedd16))
* barrière de qualité avant l'enregistrement du modèle et test de reproductibilité ([c624f29](https://github.com/abdellahjebar/football-international-ml/commit/c624f294d4d88b29499ad92d3d1dd39e6aff446c))
* base SQLite des données nettoyées et requêtes SQL ([98d0531](https://github.com/abdellahjebar/football-international-ml/commit/98d0531a3ecca8130d7967e87f33734c5d3c7994))
* composants GradientDeck adaptés au Prédicteur ([920a1e9](https://github.com/abdellahjebar/football-international-ml/commit/920a1e92bd5778c1341c071de087860159e2e557))
* découpage chronologique et pipelines des modèles ([683a91e](https://github.com/abdellahjebar/football-international-ml/commit/683a91e24b57332729d4f9dbe08c07e05f0b2e80)), closes [#10](https://github.com/abdellahjebar/football-international-ml/issues/10)
* données figées, vérifiées par empreinte et contrôlées par schéma ([3a5a416](https://github.com/abdellahjebar/football-international-ml/commit/3a5a416e69c629a540242358dc8c19b745dbfa50)), closes [#3](https://github.com/abdellahjebar/football-international-ml/issues/3)
* écran Prédicteur, de l'exemple à l'explication ([e10a48c](https://github.com/abdellahjebar/football-international-ml/commit/e10a48ce06c64a2adac46c4b090c97b2e2c8719a))
* explication de chaque prédiction, Elo provisoire et version du modèle ([bd451db](https://github.com/abdellahjebar/football-international-ml/commit/bd451db764379b96e825374a074bf2717c6c8f7b))
* explication et avertissements dans le tableau de bord ([6495ad8](https://github.com/abdellahjebar/football-international-ml/commit/6495ad86e7763bf0745c21b59547d60f9748fc21))
* fiche du modèle générée par le pipeline ([3877da6](https://github.com/abdellahjebar/football-international-ml/commit/3877da64fe50439beac03bf49edcd4d9996db163))
* graphique de calibration des probabilités ([2771a9f](https://github.com/abdellahjebar/football-international-ml/commit/2771a9f90e5f7adb0607ffff1b100ffbe2835abc)), closes [#12](https://github.com/abdellahjebar/football-international-ml/issues/12)
* graphiques de l'analyse, régénérables par une commande ([117d6f3](https://github.com/abdellahjebar/football-international-ml/commit/117d6f3c244069e7e33f0853364a791831f89bc7)), closes [#6](https://github.com/abdellahjebar/football-international-ml/issues/6)
* graphiques des variables et matrices de confusion ([e820565](https://github.com/abdellahjebar/football-international-ml/commit/e8205658f945695318365b5a5204111281aaf77c)), closes [#10](https://github.com/abdellahjebar/football-international-ml/issues/10)
* importance des variables par permutation de groupes ([163366e](https://github.com/abdellahjebar/football-international-ml/commit/163366e42a7cb0ad05b7700fe9470f319c319a06)), closes [#12](https://github.com/abdellahjebar/football-international-ml/issues/12)
* lancement de tout le projet avec docker compose up ([54ad4ad](https://github.com/abdellahjebar/football-international-ml/commit/54ad4ad4aa8ceebf7e08678e72a3d34df8417a02))
* métriques d'évaluation des probabilités H, D, A ([5c90bf0](https://github.com/abdellahjebar/football-international-ml/commit/5c90bf03d9fcd21002c930325e633bf1b1127a30)), closes [#10](https://github.com/abdellahjebar/football-international-ml/issues/10)
* modèle final et résultats de la modélisation ([35edc34](https://github.com/abdellahjebar/football-international-ml/commit/35edc34f9a6a5b58df15d17a3b19474a95efb48e)), closes [#12](https://github.com/abdellahjebar/football-international-ml/issues/12)
* nettoyage des résultats et colonnes result et total_goals ([8d4b3ad](https://github.com/abdellahjebar/football-international-ml/commit/8d4b3ad746617999495fbe1dbf1b51ca06b92915)), closes [#3](https://github.com/abdellahjebar/football-international-ml/issues/3)
* prédiction indépendante de l'ordre des équipes sur terrain neutre ([3bcc748](https://github.com/abdellahjebar/football-international-ml/commit/3bcc748dc6bdc38d3e7e579cc9e2a576dfc81afc))
* qualité du modèle par sous-groupe et graphiques du modèle ([c26bbab](https://github.com/abdellahjebar/football-international-ml/commit/c26bbab1ff9f4e26b4fea635505ed56ef85f83fe))
* rapport par sous-groupe et figures du modèle sur le test ([ab80b8d](https://github.com/abdellahjebar/football-international-ml/commit/ab80b8d950ad5170bad8cd97523bd5939a8c44de))
* route GET /model et âge des données dans /health ([633d95f](https://github.com/abdellahjebar/football-international-ml/commit/633d95fa3bb635a40639fda1b8442d3896e84872))
* route GET /tournaments et contrat OpenAPI de l'API ([62ed404](https://github.com/abdellahjebar/football-international-ml/commit/62ed40411ca85fcdf1aa8466ad25d450be25e034))
* script qui reproduit toute la modélisation ([d1a0d8c](https://github.com/abdellahjebar/football-international-ml/commit/d1a0d8c6fa69e9ecde1dc7529af2e2f55c6b3091)), closes [#12](https://github.com/abdellahjebar/football-international-ml/issues/12)
* socle de l'interface React, types générés depuis l'OpenAPI ([ab12486](https://github.com/abdellahjebar/football-international-ml/commit/ab124868ec236d3f7a9ec22eb445cf43073e3360))
* statistiques descriptives avec intervalles de confiance ([83e63a8](https://github.com/abdellahjebar/football-international-ml/commit/83e63a8918e8fadb1393649e1471c1c0b53e85af)), closes [#6](https://github.com/abdellahjebar/football-international-ml/issues/6)
* tableau de bord Streamlit ([9b4ff2b](https://github.com/abdellahjebar/football-international-ml/commit/9b4ff2b2bd00083dd89cb1d7198b078873a79bba))
* type de compétition des matchs (amical, qualification, tournoi) ([92ad949](https://github.com/abdellahjebar/football-international-ml/commit/92ad949fd0369f83b0de988e883856fde2c56507)), closes [#6](https://github.com/abdellahjebar/football-international-ml/issues/6)
* variables avant match sans fuite (Elo, expérience, forme, contexte) ([f077ad1](https://github.com/abdellahjebar/football-international-ml/commit/f077ad1a568b212589551a09007cd98a462ebc57)), closes [#8](https://github.com/abdellahjebar/football-international-ml/issues/8)


### Corrections

* contrat OpenAPI écrit comme JavaScript l'écrit, pour que release-please n'y change que la version ([6c85e52](https://github.com/abdellahjebar/football-international-ml/commit/6c85e527cc2dfce5a28ebe4e78fc1d6d77c6000b))
* l'API annonce la version du projet, et non une version écrite à la main ([78959df](https://github.com/abdellahjebar/football-international-ml/commit/78959dfef6aa8ae85261e5bcf50681154483fcd3))


### Maintenance

* publier la version 1.0.0 ([bbd2494](https://github.com/abdellahjebar/football-international-ml/commit/bbd24949641e4015321b2da753919bc1d3e168a9))
