from datetime import date, timedelta

import numpy as np
import pytest

from cinecast.taiwan_baselines import Fit, Prefix, Release, eligible_training
from cinecast.taiwan_diagnostic import (
    aggregate,
    candidate_forecasts,
    decline_band,
    neighbours,
    prefix_decay,
)


def historical(release_id, prefix, tail, *, split="train", end=date(2020, 1, 5)):
    admissions = np.r_[prefix, np.repeat(tail, 12 - len(prefix))].astype(float)
    return Release(
        release_id,
        split,
        tuple(end - timedelta(weeks=11 - i) for i in range(12)),
        admissions,
        admissions * 200,
        0,
    )


def test_adaptive_and_shrinkage_are_last_week_anchored_with_fixed_weights():
    admissions = np.array([99.0, 49.0, 24.0])
    prefix = Prefix(admissions, admissions * 120, 5000)
    training = tuple(historical(str(i), admissions, i) for i in range(1, 4))
    predictions, diagnostic = candidate_forecasts(
        prefix, training, Fit("geometric", (0.3,))
    )
    assert prefix_decay(admissions) == pytest.approx(np.log(2))
    assert prefix_decay(admissions[::-1]) == 0
    assert predictions["persistence"] == pytest.approx([24] * 9)
    assert predictions["adaptive_geometric"][0] == pytest.approx(12)
    assert predictions["pooled_last_anchor"][0] == pytest.approx(24 * np.exp(-0.3))
    expected_rate = (np.log(2) + 0.3) / 2
    assert diagnostic["shrinkage_rate"] == pytest.approx(expected_rate)
    assert predictions["shrinkage"][0] == pytest.approx(24 * np.exp(-expected_rate))
    assert decline_band(admissions) == "down_at_least_half"


def test_neighbours_use_normalized_prefix_and_eligible_tails_only():
    training = [
        historical("c", [20, 10], 10),
        historical("a", [200, 100], 50),
        historical("b", [2, 1], 3),
        historical("far", [10, 20], 1000),
        historical("early-validation", [20, 10], 1000, split="validation"),
        historical("equal-cutoff", [20, 10], 1000, end=date(2020, 1, 12)),
    ]
    eligible = eligible_training(training, date(2020, 1, 12))
    projected, ids = neighbours(np.array([20.0, 10.0]), eligible)
    assert ids == ["a", "b", "c"]
    np.testing.assert_allclose(projected, np.full(10, 10))


def test_weighted_error_uses_total_actual_volume_and_signed_bias():
    values = [
        dict(forecast=200, actual=100, signed_error=100),
        dict(forecast=1, actual=2, signed_error=-1),
    ]
    result = aggregate(values)
    assert result["absolute_error_sum"] == 101
    assert result["actual_sum"] == 102
    assert result["mae"] == 50.5
    assert result["wape"] == pytest.approx(101 / 102)
    assert result["signed_bias"] == 49.5
