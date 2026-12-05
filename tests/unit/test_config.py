from pathlib import Path

import pytest
from pydantic import ValidationError

from cinecast.config import load_config


@pytest.mark.parametrize("horizons", ["[7, 1]", "[1, 1]", "[0]", "[]"])
def test_rejects_invalid_horizons(tmp_path: Path, horizons: str) -> None:
    config = tmp_path / "research.toml"
    config.write_text(
        'case_study = "Example"\nmarket = "IN"\ncurrency = "INR"\n'
        f'gross_basis = "Gross"\nhorizons_days = {horizons}\n',
        encoding="utf-8",
    )

    with pytest.raises(ValidationError, match="horizons_days"):
        load_config(config)
