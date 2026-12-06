from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest
from scipy.special import softmax
from scipy.stats import nbinom

from cinecast.taiwan_baselines import Release, observed_prefix
from cinecast.taiwan_bayesian import (
    Population,
    conditional_weights,
    predictive_score,
    simulate,
)
from cinecast.taiwan_m4 import score_trajectory, shrinkage


def population(size=512):
    return Population(
        np.full(size, np.log(0.35)), np.full(size, 0.6), np.full(size, 8.0)
    )


def test_nb_prefix_quadrature_matches_reference_and_updates_film_decline():
    pop = population(1)
    decline, weights = conditional_weights(pop, np.array([1000, 450, 170]))
    mu = np.array([1000, 450])[:, None] * np.exp(-decline[0])
    reference = softmax(
        nbinom.logpmf(np.array([450, 170])[:, None], 8, 8 / (8 + mu)).sum(axis=0)
    )
    np.testing.assert_allclose(weights[0], reference)
    _, rising = conditional_weights(pop, np.array([1000, 1200, 1350]))
    assert np.dot(weights[0], decline[0]) > np.dot(rising[0], decline[0])


def test_future_outcomes_cannot_change_seeded_posterior_predictions():
    values = np.arange(12, 0, -1, dtype=float) * 100
    release = Release(
        "validation",
        "validation",
        tuple(date(2019, 1, 6) + timedelta(weeks=i) for i in range(12)),
        values,
        values * 200,
        1500,
    )
    changed = replace(
        release, admissions=np.r_[values[:3], np.ones(9)], sales=np.ones(12)
    )
    draws, _ = simulate(
        population(),
        observed_prefix(release, 3).admissions,
        9,
        np.random.default_rng(99),
    )
    changed_draws, _ = simulate(
        population(),
        observed_prefix(changed, 3).admissions,
        9,
        np.random.default_rng(99),
    )
    np.testing.assert_array_equal(draws, changed_draws)
    assert draws.shape == (512, 9)
    assert np.issubdtype(draws.dtype, np.integer)


def test_last_observed_zero_is_an_absorbing_anchor():
    draws, _ = simulate(population(), np.array([200, 0]), 10, np.random.default_rng(4))
    assert not np.any(draws)


def test_wis_reduces_to_absolute_error_for_a_degenerate_forecast():
    result = predictive_score(np.repeat(10, 20), 16)
    assert result["wis"] == pytest.approx(6)
    assert result["width_80"] == 0
    assert not result["covered_80"]


def test_remaining_point_keeps_frozen_benchmark_and_sums_joint_draws():
    draws = np.array([[1, 20], [10, 5], [40, 1]])
    points = np.array([3, 7])
    actual = np.array([8, 11])
    shrink = score_trajectory({}, "shrinkage", actual, draws, points)[-1]
    bayes = score_trajectory({}, "bayesian", actual, draws, np.median(draws, axis=0))[
        -1
    ]
    assert shrink["point_forecast"] == 10
    assert bayes["point_forecast"] == 21
    assert shrink["wis"] == bayes["wis"]
    assert shrinkage(np.array([100, 50]), 0.3).shape == (10,)
