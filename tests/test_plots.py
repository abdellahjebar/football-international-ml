import matplotlib as mpl
import matplotlib.pyplot as plt
import pandas as pd

from football_ml import analysis, cleaning, plots


def test_percent_is_written_the_french_way():
    assert plots.percent(0.508) == "51 %"


def test_make_figures_writes_every_figure(tmp_path):
    paths = plots.make_figures(cleaning.load_clean_results(), tmp_path)

    assert [path.name for path in paths] == [
        "matchs_par_annee.png",
        "issues_selon_le_terrain.png",
        "equipes_qui_marquent_le_plus.png",
        "buts_par_match.png",
        "matrice_de_correlation.png",
    ]
    for path in paths:
        assert path.read_bytes().startswith(b"\x89PNG")
    assert plt.get_fignums() == []


def test_the_shared_style_does_not_change_global_settings():
    results = pd.DataFrame(
        {
            "date": pd.to_datetime(["2025-01-01", "2026-01-01"]),
            "home_team": ["A", "B"],
            "away_team": ["B", "A"],
            "home_score": [1, 2],
            "away_score": [0, 2],
            "tournament": ["Friendly", "Friendly"],
            "neutral": [False, False],
        }
    )
    before = mpl.rcParams.copy()

    plt.close(plots.goals_per_year(analysis.goals_per_year(cleaning.clean_results(results))))

    assert mpl.rcParams == before


def test_model_figures_are_drawn():
    from football_ml import evaluation, models

    data = models.dataset(cleaning.load_clean_results())
    train = data[data["year"] >= 2015]
    proba = models.baselines()["Elo seul"].fit(train[models.FEATURES], train[models.TARGET])
    confusion = evaluation.confusion(train[models.TARGET], evaluation.ordered_proba(proba, train))

    for figure in (
        plots.feature_correlation(train),
        plots.outcomes_by_elo(train),
        plots.confusion_matrices({"Elo seul": confusion, "Copie": confusion}),
    ):
        assert figure.axes
        plt.close(figure)


def test_reliability_figure_is_drawn():
    import numpy as np

    rng = np.random.default_rng(0)
    proba = rng.dirichlet([5, 2, 3], size=300)
    y = np.array([rng.choice(["H", "D", "A"], p=p) for p in proba])

    figure = plots.reliability(y, proba)

    assert len(figure.axes[0].lines) == 4
    plt.close(figure)
