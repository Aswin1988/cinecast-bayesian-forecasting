from importlib import import_module
from pathlib import Path

import pytest

from cinecast.config import load_config

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("module", ["cinecast", "pymc", "pymc_marketing", "arviz"])
def test_package_import(module: str) -> None:
    assert import_module(module).__name__ == module


def test_research_config() -> None:
    config = load_config(ROOT / "configs" / "research.toml")

    assert config.case_study == "Avengers: Doomsday"
    assert (config.market, config.currency) == ("IN", "INR")
    assert config.horizons_days == (1, 7, 14, 30, 60)


@pytest.mark.parametrize(
    "relative_path",
    [
        "data/raw",
        "data/interim",
        "data/processed",
        "data/external",
        "notebooks",
        "forecasts",
        "reports",
        "tests/fixtures",
    ],
)
def test_repository_directories(relative_path: str) -> None:
    assert (ROOT / relative_path).is_dir()
