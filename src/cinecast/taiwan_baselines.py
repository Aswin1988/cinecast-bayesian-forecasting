"""Retrospective Taiwan curve fitting and release-level scoring."""

from dataclasses import dataclass
from datetime import date

import numpy as np
from scipy.optimize import brentq, least_squares

WEEKS = 12
CUTOFFS = (2, 3, 4)
MODELS = ("median_ratio", "geometric", "weibull", "bass")
BOUNDS = {
    "geometric": ([0.0], [8.0]),
    "weibull": ([0.1, 0.25], [8.0, 144.0]),
    "bass": ([0.0001, 0.000001], [2.0, 4.0]),
}
STARTS = {
    "geometric": ([0.3],),
    "weibull": ([0.7, 2.5], [1.4, 4.0], [2.5, 6.0]),
    "bass": ([0.12, 0.04], [0.3, 0.3], [0.05, 0.8]),
}


@dataclass(frozen=True)
class Release:
    release_id: str
    split: str
    dates: tuple[date, ...]
    admissions: np.ndarray
    sales: np.ndarray
    preceding_admissions: int


@dataclass(frozen=True)
class Prefix:
    admissions: np.ndarray
    sales: np.ndarray
    preceding_admissions: int


@dataclass(frozen=True)
class Fit:
    model: str
    parameters: tuple[float, ...]
    tail: np.ndarray | None = None
    accepted: bool = True
    status: str = "ok"
    jacobian_ratio: float | None = None


def observed_prefix(release, weeks):
    if weeks not in CUTOFFS:
        raise ValueError("Unsupported retrospective cutoff")
    return Prefix(
        release.admissions[:weeks], release.sales[:weeks], release.preceding_admissions
    )


def eligible_training(releases, cutoff):
    return tuple(r for r in releases if r.split == "train" and r.dates[-1] < cutoff)


def unit_total(values):
    return values / values.sum()


def geometric_profile(rate):
    return np.exp(-rate * np.arange(WEEKS))


def weibull_profile(shape, scale):
    return -np.diff(np.exp(-((np.arange(WEEKS + 1) / scale) ** shape)))


def bass_increments(p, q, potential, preceding, weeks):
    """Weekly increments of classical Bass with a nonzero cumulative start."""
    if not 0 <= preceding <= potential or potential <= 0:
        raise ValueError(
            "Bass requires a positive capacity at least as large as the balance"
        )
    f0 = preceding / potential
    decay = np.exp(-(p + q) * np.arange(weeks + 1))
    force = p + q * f0
    gained = (
        (potential - preceding) * force * (1 - decay) / (force + q * (1 - f0) * decay)
    )
    return np.diff(gained)


def bass_potential(p, q, preceding, total, weeks):
    if total <= 0:
        raise ValueError("Bass capacity is unidentifiable with zero observed demand")

    def residual(additional_capacity):
        values = bass_increments(
            p, q, preceding + additional_capacity, preceding, weeks
        )
        return values.sum() - total

    lower = float(total)
    upper = 2 * lower
    while residual(upper) < 0:
        upper *= 2
    if residual(lower) >= 0:
        return preceding + lower
    return preceding + brentq(residual, lower, upper)


def fit_median_ratio(training, observed):
    ratios, shares = [], []
    for release in training:
        prefix = release.admissions[:observed].sum()
        tail = release.admissions[observed:]
        if prefix > 0:
            ratios.append(tail.sum() / prefix)
            if tail.sum() > 0:
                shares.append(unit_total(tail))
    if not ratios:
        return Fit(
            "median_ratio", (), accepted=False, status="no_positive_training_prefix"
        )
    allocation = np.median(shares, axis=0) if shares else np.zeros(WEEKS - observed)
    if allocation.sum() == 0:
        allocation = np.ones(WEEKS - observed)
    return Fit("median_ratio", (float(np.median(ratios)),), tail=unit_total(allocation))


def fit_curve(model, training):
    positive = tuple(r for r in training if r.admissions.sum() > 0)
    if not positive:
        return Fit(model, (), accepted=False, status="no_positive_training_releases")
    profiles = np.array([unit_total(r.admissions) for r in positive])
    mean_profile = profiles.mean(axis=0)

    def residual(params):
        if model == "geometric":
            return unit_total(geometric_profile(*params)) - mean_profile
        if model == "weibull":
            return unit_total(weibull_profile(*params)) - mean_profile
        p, q = params
        expected = []
        for release in positive:
            balance = release.preceding_admissions
            capacity = bass_potential(p, q, balance, release.admissions.sum(), WEEKS)
            expected.append(unit_total(bass_increments(p, q, capacity, balance, WEEKS)))
        return (np.array(expected) - profiles).ravel()

    lower, upper = map(np.array, BOUNDS[model])
    try:
        candidates = [
            least_squares(
                residual, start, bounds=(lower, upper), x_scale="jac", max_nfev=220
            )
            for start in STARTS[model]
        ]
    except (ValueError, RuntimeError, FloatingPointError) as error:
        return Fit(model, (), accepted=False, status=f"numerical_failure: {error}")
    converged = [fit for fit in candidates if fit.success]
    best = min(converged or candidates, key=lambda fit: fit.cost)
    singular = np.linalg.svd(best.jac, compute_uv=False)
    ratio = float(singular[-1] / singular[0]) if singular[0] else 0.0
    near_edge = np.any(
        np.minimum(best.x - lower, upper - best.x) <= 1e-6 * (upper - lower)
    )
    status = "ok"
    if not converged:
        status = "optimizer_did_not_converge"
    elif len(best.x) > 1 and near_edge:
        status = "parameter_at_search_boundary"
    elif len(best.x) > 1 and ratio <= 1e-6:
        status = "jacobian_rank_deficient"
    return Fit(
        model,
        tuple(map(float, best.x)),
        accepted=status == "ok",
        status=status,
        jacobian_ratio=ratio,
    )


def forecast(fit, prefix):
    """Return future admissions and sales using only data available in the prefix."""
    if not fit.accepted:
        raise ValueError(fit.status)
    weeks = len(prefix.admissions)
    total = prefix.admissions.sum()
    if total <= 0:
        raise ValueError("No observed admissions for prefix scale or ticket value")
    if fit.model == "median_ratio":
        expected = total * fit.parameters[0] * fit.tail
    elif fit.model == "bass":
        p, q = fit.parameters
        balance = prefix.preceding_admissions
        capacity = bass_potential(p, q, balance, total, weeks)
        expected = bass_increments(p, q, capacity, balance, WEEKS)[weeks:]
    else:
        profile = (
            geometric_profile(*fit.parameters)
            if fit.model == "geometric"
            else weibull_profile(*fit.parameters)
        )
        expected = profile[weeks:] * (total / profile[:weeks].sum())
    sales = expected * (prefix.sales.sum() / total)
    if not np.isfinite(expected).all() or not np.isfinite(sales).all():
        raise ValueError("Nonfinite forecasts")
    return expected, sales


def metrics(predicted, actual):
    error = np.asarray(predicted) - np.asarray(actual)
    if not error.size:
        return dict(mae=None, rmse=None, wape=None, signed_bias=None)
    volume = np.abs(actual).sum()
    return dict(
        mae=float(np.abs(error).mean()),
        rmse=float(np.sqrt(np.square(error).mean())),
        wape=float(np.abs(error).sum() / volume) if volume else None,
        signed_bias=float(error.mean()),
    )
