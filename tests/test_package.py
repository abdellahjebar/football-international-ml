import tomllib
from pathlib import Path

import football_ml


def test_version_comes_from_the_project_metadata():
    projet = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8"))

    assert football_ml.__version__ == projet["project"]["version"]
