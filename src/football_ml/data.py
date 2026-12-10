"""Raw data: download from the pinned source, integrity check and loading (ADR 0001).

The four files of International Football Results (Mart Jürisoo, CC0) come from one commit of the
author's repository. Their SHA-256 digests are fixed here: a file that does not match is refused.

    python -m football_ml.data            # checks data/raw, downloads what is missing or altered
"""

import hashlib
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

import pandas as pd

from football_ml import schemas

SOURCE_REPOSITORY = "martj42/international_results"
SOURCE_COMMIT = "ca84241"
SOURCE_URL = f"https://raw.githubusercontent.com/{SOURCE_REPOSITORY}/{SOURCE_COMMIT}"

FILES = {
    "results.csv": "c1773d3e75629ceaa8215f09173f00a9053c04ecfb6bd1beb0b76080b1528dfb",
    "goalscorers.csv": "e02b25cfcad3fca9af79a5cf075c33a6875416d6d80e5ab42514535cb0d639fe",
    "shootouts.csv": "15b2015cbdf8c4cb35f1a529e7769ee8ef2314ba575cb036512a3f49e993d23e",
    "former_names.csv": "2d57f59a3ac13b24c2fcf208ced5a38710529d122da38929838d0980b002677e",
}

# data/raw at the root of the project; FOOTBALL_ML_RAW_DIR points elsewhere if needed.
RAW_DIR = Path(os.environ.get("FOOTBALL_ML_RAW_DIR", Path(__file__).resolve().parents[2] / "data" / "raw"))


class IntegrityError(Exception):
    """A raw file is missing or does not match its expected SHA-256 digest."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(raw_dir: Path = RAW_DIR) -> None:
    """Raises IntegrityError unless every file is present with its expected digest."""
    problems = []
    for name, expected in FILES.items():
        path = raw_dir / name
        if not path.is_file():
            problems.append(f"{name} : absent")
        elif (actual := sha256(path)) != expected:
            problems.append(f"{name} : empreinte {actual[:12]}… au lieu de {expected[:12]}…")
    if problems:
        raise IntegrityError("Données brutes non conformes :\n- " + "\n- ".join(problems))


def download(raw_dir: Path = RAW_DIR, timeout: float = 60) -> list[str]:
    """Downloads the files that are missing or altered, and returns their names.

    Each file is written to a temporary file first and only moved into place once its digest matches,
    so an interrupted or tampered download never replaces good data.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    fetched = []
    for name, expected in FILES.items():
        path = raw_dir / name
        if path.is_file() and sha256(path) == expected:
            continue
        # Fixed https URL built from constants above, not from user input.
        with (
            tempfile.NamedTemporaryFile(dir=raw_dir, delete=False) as temporary,
            urllib.request.urlopen(f"{SOURCE_URL}/{name}", timeout=timeout) as response,  # noqa: S310
        ):
            temporary.write(response.read())
        temporary_path = Path(temporary.name)
        if (actual := sha256(temporary_path)) != expected:
            temporary_path.unlink()
            raise IntegrityError(f"{name} téléchargé : empreinte {actual[:12]}… au lieu de {expected[:12]}…")
        temporary_path.replace(path)
        fetched.append(name)
    return fetched


def load_results(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """results.csv with proper types, validated against the schema (one row per match, file order)."""
    results = pd.read_csv(
        raw_dir / "results.csv",
        parse_dates=["date"],
        dtype={"home_score": "int64", "away_score": "int64", "neutral": "bool"},
    )
    return schemas.Results.validate(results)


def load_goalscorers(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    goalscorers = pd.read_csv(raw_dir / "goalscorers.csv", parse_dates=["date"])
    return schemas.Goalscorers.validate(goalscorers)


def load_shootouts(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    shootouts = pd.read_csv(raw_dir / "shootouts.csv", parse_dates=["date"])
    return schemas.Shootouts.validate(shootouts)


def load_former_names(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    former_names = pd.read_csv(raw_dir / "former_names.csv", parse_dates=["start_date", "end_date"])
    return schemas.FormerNames.validate(former_names)


def main(raw_dir: Path = RAW_DIR) -> int:
    fetched = download(raw_dir)
    verify(raw_dir)
    downloaded = f" ; téléchargés : {', '.join(fetched)}" if fetched else ""
    print(f"Données conformes au commit {SOURCE_COMMIT}{downloaded}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
