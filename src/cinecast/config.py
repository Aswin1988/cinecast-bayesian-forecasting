"""Load and validate the repository research configuration."""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, field_validator


class ResearchConfig(BaseModel):
    """Settings shared across the proposed forecasting tracks."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_study: str = Field(min_length=1)
    market: str = Field(pattern=r"^[A-Z]{2}$")
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    gross_basis: str = Field(min_length=1)
    horizons_days: tuple[PositiveInt, ...] = Field(min_length=1)

    @field_validator("horizons_days")
    @classmethod
    def validate_horizons(cls, days: tuple[int, ...]) -> tuple[int, ...]:
        if tuple(sorted(set(days))) != days:
            raise ValueError("horizons_days must be unique and increasing")
        return days


def load_config(path: Path) -> ResearchConfig:
    """Read a TOML configuration from the provided path."""
    with path.open("rb") as config_file:
        return ResearchConfig.model_validate(tomllib.load(config_file))
