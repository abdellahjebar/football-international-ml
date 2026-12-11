-- Requêtes d'analyse sur la base construite par `python -m football_ml.database` (SQLite 3.25 ou plus,
-- pour les fonctions de fenêtre). Chaque requête commence par une ligne `-- name:` : les tests les exécutent
-- toutes. Pour en lancer une à la main : sqlite3 data/football.sqlite, puis copier la requête.


-- name: plus_de_victoires
-- Les dix équipes qui ont gagné le plus de matchs depuis 1872, avec leur taux de victoire et son intervalle
-- de confiance à 95 % (Wilson).
SELECT team,
       matches,
       wins,
       draws,
       losses,
       ROUND(100.0 * win_rate, 1)      AS win_rate_pct,
       ROUND(100.0 * win_rate_low, 1)  AS win_rate_low_pct,
       ROUND(100.0 * win_rate_high, 1) AS win_rate_high_pct
FROM teams
ORDER BY wins DESC
LIMIT 10;


-- name: avantage_domicile_par_decennie
-- Part des victoires à domicile, des nuls et des victoires à l'extérieur par décennie, hors terrain neutre.
SELECT (year / 10) * 10                                         AS decade,
       COUNT(*)                                                 AS matches,
       ROUND(100.0 * AVG(result = 'H'), 1)                      AS home_win_pct,
       ROUND(100.0 * AVG(result = 'D'), 1)                      AS draw_pct,
       ROUND(100.0 * AVG(result = 'A'), 1)                      AS away_win_pct
FROM matches
WHERE neutral = 0
GROUP BY decade
ORDER BY decade;


-- name: buts_par_type_de_competition
-- Nombre moyen de buts par match selon le type de compétition et son niveau (poids de l'Elo, ADR 0005).
SELECT competition,
       level,
       COUNT(*)                                       AS matches,
       ROUND(AVG(home_score + away_score), 2)         AS goals_per_match,
       ROUND(100.0 * AVG(extreme_score), 1)           AS extreme_score_pct
FROM matches
GROUP BY competition, level
ORDER BY goals_per_match DESC;


-- name: plus_larges_victoires
-- Les dix plus grands écarts de buts de l'histoire.
SELECT date,
       home_team,
       away_team,
       home_score,
       away_score,
       ABS(home_score - away_score) AS margin,
       tournament
FROM matches
ORDER BY margin DESC, date
LIMIT 10;


-- name: classement_elo
-- Classement Elo des équipes encore actives (au moins un match depuis le 1er janvier 2025), après le dernier
-- match des données. RANK() donne le même rang aux égalités.
SELECT RANK() OVER (ORDER BY elo DESC) AS rank,
       team,
       ROUND(elo) AS elo,
       matches,
       last_match
FROM teams
WHERE last_match >= '2025-01-01'
ORDER BY rank
LIMIT 20;


-- name: meilleure_equipe_par_decennie
-- Pour chaque décennie, l'équipe qui a atteint l'Elo d'avant-match le plus haut, et à quelle date.
WITH appearances AS (
    SELECT year, date, home_team AS team, home_elo AS elo FROM matches
    UNION ALL
    SELECT year, date, away_team AS team, away_elo AS elo FROM matches
),
ranked AS (
    SELECT (year / 10) * 10 AS decade,
           team,
           elo,
           date,
           ROW_NUMBER() OVER (PARTITION BY (year / 10) * 10 ORDER BY elo DESC, date) AS position
    FROM appearances
)
SELECT decade, team, ROUND(elo) AS peak_elo, date
FROM ranked
WHERE position = 1
ORDER BY decade;


-- name: precision_du_modele_par_competition
-- Sur le test (depuis 2025), part des matchs dont l'issue la plus probable selon le modèle est la bonne,
-- par type de compétition, avec la probabilité moyenne donnée à l'issue réelle.
SELECT m.competition,
       COUNT(*)                                                  AS matches,
       ROUND(100.0 * AVG(p.predicted = m.result), 1)             AS accuracy_pct,
       ROUND(100.0 * AVG(CASE m.result WHEN 'H' THEN p.proba_h
                                       WHEN 'D' THEN p.proba_d
                                       ELSE p.proba_a END), 1)   AS mean_proba_of_outcome_pct
FROM predictions AS p
JOIN matches AS m USING (match_id)
GROUP BY m.competition
ORDER BY accuracy_pct DESC;


-- name: plus_grandes_surprises
-- Les dix matchs du test où le modèle donnait le moins de chances au résultat qui s'est produit.
SELECT m.date,
       m.home_team,
       m.away_team,
       m.home_score,
       m.away_score,
       m.tournament,
       ROUND(100.0 * CASE m.result WHEN 'H' THEN p.proba_h
                                   WHEN 'D' THEN p.proba_d
                                   ELSE p.proba_a END, 1) AS proba_of_outcome_pct
FROM predictions AS p
JOIN matches AS m USING (match_id)
ORDER BY proba_of_outcome_pct
LIMIT 10;
