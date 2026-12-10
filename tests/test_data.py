import io
import re
import shutil

import pandas as pd
import pytest

from football_ml import data


@pytest.fixture
def raw_copy(tmp_path):
    """A copy of the versioned raw files, safe to alter."""
    for name in data.FILES:
        shutil.copy(data.RAW_DIR / name, tmp_path / name)
    return tmp_path


def test_versioned_files_match_their_digests():
    data.verify()


def test_an_altered_file_is_refused(raw_copy):
    with (raw_copy / "shootouts.csv").open("a", encoding="utf-8") as file:
        file.write("2026-11-18,A,B,A,A\n")

    with pytest.raises(data.IntegrityError, match=re.escape("shootouts.csv : empreinte")):
        data.verify(raw_copy)


def test_a_missing_file_is_refused(raw_copy):
    (raw_copy / "former_names.csv").unlink()

    with pytest.raises(data.IntegrityError, match=re.escape("former_names.csv : absent")):
        data.verify(raw_copy)


def serve(contents: dict[str, bytes], requested: list[str]):
    """Stands in for urllib.request.urlopen, serving the given bytes by file name."""

    def urlopen(url, timeout):
        name = url.rsplit("/", 1)[-1]
        requested.append(url)
        return io.BytesIO(contents[name])

    return urlopen


def test_download_fetches_only_missing_files_from_the_pinned_commit(raw_copy, monkeypatch):
    original = (raw_copy / "former_names.csv").read_bytes()
    (raw_copy / "former_names.csv").unlink()
    requested = []
    monkeypatch.setattr(data.urllib.request, "urlopen", serve({"former_names.csv": original}, requested))

    fetched = data.download(raw_copy)

    assert fetched == ["former_names.csv"]
    assert requested == ["https://raw.githubusercontent.com/martj42/international_results/ca84241/former_names.csv"]
    data.verify(raw_copy)


def test_a_tampered_download_never_replaces_the_file(raw_copy, monkeypatch):
    (raw_copy / "shootouts.csv").write_bytes(b"altered")
    monkeypatch.setattr(data.urllib.request, "urlopen", serve({"shootouts.csv": b"tampered"}, []))

    with pytest.raises(data.IntegrityError, match=re.escape("shootouts.csv téléchargé")):
        data.download(raw_copy)

    assert (raw_copy / "shootouts.csv").read_bytes() == b"altered"
    assert sorted(p.name for p in raw_copy.iterdir()) == sorted(data.FILES)


def test_main_reports_conformity(raw_copy, capsys):
    assert data.main(raw_copy) == 0

    assert "conformes au commit ca84241" in capsys.readouterr().out


def test_results_load_with_proper_types():
    results = data.load_results()

    assert len(results) == 50_093
    assert pd.api.types.is_datetime64_any_dtype(results["date"])
    assert results["neutral"].dtype == bool
    assert results["home_score"].dtype == "int64"


@pytest.mark.parametrize(
    ("loader", "rows"),
    [(data.load_goalscorers, 47_914), (data.load_shootouts, 734), (data.load_former_names, 36)],
)
def test_companion_files_load(loader, rows):
    assert len(loader()) == rows
