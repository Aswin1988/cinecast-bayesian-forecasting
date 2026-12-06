from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest

from cinecast.taiwan_backtest import summarize
from cinecast.taiwan_baselines import (
    Fit,
    Release,
    bass_increments,
    bass_potential,
    eligible_training,
    fit_curve,
    forecast,
    geometric_profile,
    metrics,
    observed_prefix,
    weibull_profile,
)


def release(last, *, split="train", release_id="film", admissions=None):
    values = np.arange(12, 0, -1, dtype=float) if admissions is None else admissions
    return Release(
        release_id,
        split,
        tuple(last - timedelta(weeks=11 - i) for i in range(12)),
        values,
        values * 200,
        500,
    )


def test_strict_period_end_embargo_and_partition_isolation():
    cutoff = date(2020, 2, 2)
    prior = release(cutoff - timedelta(days=7), release_id="prior")
    equal = release(cutoff, release_id="equal")
    later = release(cutoff + timedelta(days=7), release_id="later")
    validation = replace(prior, split="validation")
    test = replace(prior, split="test")
    assert eligible_training([equal, validation, prior, later, test], cutoff) == (
        prior,
    )


@pytest.mark.parametrize("weeks", [2, 3, 4])
def test_forecast_cannot_use_future_admissions_or_ticket_values(weeks):
    original = release(date(2020, 2, 2))
    changed = replace(
        original,
        admissions=np.r_[original.admissions[:weeks], np.full(12 - weeks, 100_000)],
        sales=np.r_[original.sales[:weeks], np.full(12 - weeks, 1)],
    )
    fit = Fit("geometric", (0.3,))
    expected, expected_sales = forecast(fit, observed_prefix(original, weeks))
    actual, actual_sales = forecast(fit, observed_prefix(changed, weeks))
    np.testing.assert_array_equal(actual, expected)
    np.testing.assert_array_equal(actual_sales, expected_sales)
    np.testing.assert_allclose(actual_sales, actual * 200)


def test_bass_carries_in_prior_admissions_and_recovers_known_capacity():
    p, q, capacity, balance = 0.09, 0.42, 1200, 510
    simulated = bass_increments(p, q, capacity, balance, 12)
    assert not np.allclose(simulated, bass_increments(p, q, capacity, 0, 12))
    assert np.all(simulated >= 0)
    assert simulated.sum() < capacity - balance
    inferred_capacity = bass_potential(p, q, balance, simulated[:3].sum(), 3)
    assert inferred_capacity == pytest.approx(capacity)
    fixture = release(date(2020, 2, 2), admissions=simulated)
    fixture = replace(fixture, preceding_admissions=balance)
    expected, _ = forecast(Fit("bass", (p, q)), observed_prefix(fixture, 3))
    np.testing.assert_allclose(expected, simulated[3:])


def test_curve_fits_report_interior_weibull_and_boundary_bass():
    end = date(2020, 2, 2)
    planted = (1.35, 3.8)
    weibull = fit_curve("weibull", [release(end, admissions=weibull_profile(*planted))])
    assert weibull.accepted
    assert weibull.parameters == pytest.approx(planted, rel=1e-4)
    rates = fit_curve("bass", [release(end, admissions=geometric_profile(0.3) * 1000)])
    assert not rates.accepted
    assert rates.status == "parameter_at_search_boundary"


def test_bias_direction_and_wape_denominator():
    assert metrics([3, 9], [1, 10]) == pytest.approx(
        dict(mae=1.5, rmse=np.sqrt(2.5), wape=3 / 11, signed_bias=0.5)
    )
    assert metrics([2], [0])["wape"] is None


def test_model_selection_requires_all_validation_cutoffs():
    complete = [
        dict(
            model="geometric",
            measure="admissions",
            observed_weeks=cutoff,
            forecast=2,
            actual=1,
        )
        for cutoff in (2, 3, 4)
        for _ in range(7)
    ]
    incomplete = [dict(row, model="bass", forecast=1) for row in complete[:-1]]
    _, winner = summarize([], complete + incomplete)
    assert winner == "geometric"
