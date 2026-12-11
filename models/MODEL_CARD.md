# Fiche du modèle

Générée par le pipeline (`python -m football_ml.pipeline`, ou `python -m football_ml.report` sans la recherche
d'hyperparamètres) à partir de `model.json`, du rapport par sous-groupe et du modèle lui-même. Ne pas la modifier à
la main : un test vérifie qu'elle correspond au modèle enregistré. Plan de Mitchell et al. (2019), *Model Cards for
Model Reporting*.

## Détails du modèle

- **Type** : régression logistique (scikit-learn 1.10.0), réglages : `alpha` = 24,66.
- **Version** : `daaa9aa869bf`, empreinte SHA-256 de `model.skops`. L'API la renvoie dans chaque prédiction et dans
  `GET /model`.
- **Entraînement** : matchs de 2010 au 2024-12-31 ; forme récente sur les
  20 derniers matchs de chaque équipe.
- **Calibration** : non retenue. Sur la validation, elle change la log loss de
  −0,0008, intervalle [−0,0025 ; +0,0010] :
  un gain qui n'est pas sûr.
- **Données** : *International Football Results* (Mart Jürisoo, CC0), commit `ca84241`, empreintes
  vérifiées au chargement (ADR 0001).
- **Choix** : log loss sur une validation chronologique (ADR 0003, ADR 0004). Le choix est expliqué dans le notebook
  `04_machine_learning.ipynb`.

## Usage prévu

- **Usage principal** : les probabilités de victoire à domicile, de nul et de victoire à l'extérieur d'un match
  international masculin à venir, avec l'état des équipes au lendemain du dernier match connu.
- **Utilisateurs** : analystes et curieux, par l'API, le tableau de bord ou le code.
- **Hors champ** :
  - les paris d'argent : le modèle n'a pas été comparé aux cotes des bookmakers ;
  - le football féminin et le football de clubs, absents des données ;
  - un match lointain : l'état des équipes est figé au dernier match connu ;
  - le score exact, ou le vainqueur d'une séance de tirs au but.

## Facteurs

Les facteurs qui peuvent changer la qualité des prédictions, mesurés plus bas :

- **Expérience** : le World Football Elo tient pour provisoire la note d'une équipe de moins de
  30 matchs ;
- **Confédération**, déduite des compétitions continentales jouées avant le test ;
- **Type de compétition** : tournoi, qualifications ou amical ;
- **Année** : plus on s'éloigne de la fin de l'entraînement, plus les équipes ont changé ;
- **Terrain** : à domicile ou neutre (voir les limites).

## Mesures

- **Log loss**, le critère de choix (ADR 0004) : elle punit une probabilité trop sûre d'elle et tient compte des
  trois issues, match nul compris.
- **RPS** et **Brier**, en contrôle ; **part d'issues trouvées**, pour la lecture.
- **Variation** : intervalle de confiance à 95 % par bootstrap apparié sur les matchs, les deux modèles étant
  évalués sur les mêmes tirages.
- **Barrière de qualité** : le pipeline n'enregistre le modèle que s'il bat l'Elo seul sur la validation, avec une
  borne haute sous zéro. Résultat : −0,0094,
  intervalle [−0,0146 ; −0,0040].

## Données d'évaluation

Les 1 981 matchs joués du 2025-01-02 au 2026-11-17. Ce jeu de test a été mesuré une seule fois,
après tous les choix, et n'a servi à aucun d'eux (ADR 0003).

## Données d'entraînement

Les 14 531 matchs de 2010 au 2024-12-31. Les variables (Elo,
forme, buts, expérience) sont calculées sur tout l'historique depuis 1872, avec les seuls matchs antérieurs (ADR 0005).

## Analyses quantitatives

Sur le test :

| Modèle | Log loss | RPS | Brier | Issues trouvées |
|---|---:|---:|---:|---:|
| Régression logistique | 0,836 | 0,163 | 0,489 | 62,6 % |
| Elo seul | 0,844 | 0,165 | 0,494 | 61,9 % |
| Fréquences | 1,044 | 0,229 | 0,629 | 48,5 % |

Écart de log loss avec l'Elo seul : −0,0077, intervalle
[−0,0133 ; −0,0023]. Le gain est faible mais sûr. Le groupe de variables le plus utile est
« Elo » (importance par permutation sur la validation).

Par sous-groupe :

| Découpage | Groupe | Matchs | Log loss | Écart avec l'Elo seul | Intervalle à 95 % |
|---|---|---:|---:|---:|---|
| Ensemble | Tous les matchs | 1 981 | 0,836 | −0,0077 | [−0,0133 ; −0,0023] |
| Expérience | Deux équipes établies | 1 958 | 0,836 | −0,0065 | [−0,0123 ; −0,0010] |
| Expérience | Au moins une équipe provisoire | 23 | 0,899 | −0,1083 | [−0,2420 ; +0,0254] |
| Confédération | UEFA | 499 | 0,783 | −0,0045 | [−0,0144 ; +0,0053] |
| Confédération | Intercontinental | 420 | 0,886 | −0,0086 | [−0,0208 ; +0,0041] |
| Confédération | CAF | 395 | 0,827 | −0,0039 | [−0,0148 ; +0,0070] |
| Confédération | AFC | 280 | 0,836 | −0,0042 | [−0,0186 ; +0,0096] |
| Confédération | CONCACAF | 276 | 0,832 | −0,0181 | [−0,0321 ; −0,0030] |
| Confédération | Hors confédérations | 44 | 0,907 | −0,0619 | [−0,1463 ; +0,0240] |
| Confédération | CONMEBOL | 43 | 0,894 | +0,0247 | [−0,0209 ; +0,0707] |
| Confédération | OFC | 24 | 1,070 | +0,0005 | [−0,0469 ; +0,0540] |
| Compétition | Tournois | 766 | 0,871 | −0,0143 | [−0,0248 ; −0,0039] |
| Compétition | Qualifications | 696 | 0,777 | +0,0014 | [−0,0062 ; +0,0091] |
| Compétition | Amicaux | 519 | 0,865 | −0,0101 | [−0,0204 ; +0,0012] |
| Année | 2025 | 1 001 | 0,821 | −0,0017 | [−0,0098 ; +0,0061] |
| Année | 2026 | 980 | 0,852 | −0,0138 | [−0,0219 ; −0,0060] |

Le modèle fait un peu moins bien que l'Elo seul sur CONMEBOL (43 matchs, +0,0247), OFC (24 matchs, +0,0005), Qualifications (696 matchs, +0,0014). Aucun de ces écarts n'est sûr : tous leurs intervalles contiennent zéro.

Figures : [matrice de confusion](../reports/figures/modele_matrice_de_confusion.png),
[calibration](../reports/figures/modele_calibration.png), [sous-groupes](../reports/figures/modele_sous_groupes.png),
[variables influentes](../reports/figures/modele_variables_influentes.png).

## Considérations éthiques

- Les données sont publiques (CC0) et ne contiennent aucune donnée personnelle sensible : des résultats de matchs et
  les noms des buteurs, publics.
- Les petites sélections sont moins bien servies. Quand une équipe a moins de 30 matchs,
  la log loss vaut 0,899, contre 0,836 pour deux équipes
  établies (sur 23 matchs seulement). L'API et le tableau de bord le signalent.
- Une probabilité n'est pas une certitude : un usage pour parier engage celui qui parie.

## Limites et recommandations

- **Forme récente lue à l'envers.** À Elo égal, une série de victoires fait baisser un peu les chances de
  gagner. Coefficients sur la victoire de l'équipe qui reçoit (variables standardisées) : sa part de victoires
  −0,081, la part de victoires de l'autre +0,122. L'explication la plus
  probable est un retour à la moyenne : ces victoires ont déjà fait monter l'Elo. Il ne faut pas lire ces
  coefficients comme des causes. Les buts encaissés, eux, jouent dans le sens attendu : quand l'autre équipe encaisse
  plus, la victoire de l'équipe qui reçoit a un coefficient de +0,180.
- **Terrain neutre.** Sur les 4 404 matchs neutres de l'entraînement, l'équipe nommée en
  premier gagne 41,1 % des matchs, contre 34,3 % pour l'autre.
  L'essentiel vient de l'Elo, car elle est en moyenne plus forte de 19 points. Mais elle
  obtient 53,4 % des points, quand l'Elo en prévoit 52,4 %, et le modèle a
  appris ce surplus. Pour un match à venir, l'ordre saisi est arbitraire : l'API fait la moyenne des deux ordres
  (ADR 0007).
- **Pas de calibration** : voir la [courbe de calibration](../reports/figures/modele_calibration.png) avant d'utiliser une
  probabilité comme une fréquence.
- **Matchs nuls presque jamais annoncés** : le nul est l'issue la plus probable pour 15 matchs du test
  sur 1 981, alors que 21,8 % des matchs finissent nuls. Le modèle donne
  bien une probabilité au nul, mais il ne le désigne presque jamais. D'où un rappel moyen de
  51,8 % sur les trois issues, malgré 62,6 % d'issues trouvées.
- **Vieillissement** : au-delà de 120 jours sans nouveaux matchs, `GET /health` signale des
  données anciennes. Il faut alors mettre à jour les données (ADR 0001) et relancer le pipeline.
