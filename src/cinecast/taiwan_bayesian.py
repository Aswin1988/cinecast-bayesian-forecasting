"""Hierarchical conditional Negative Binomial model for published-week admissions."""

from dataclasses import dataclass
from time import perf_counter

import numpy as np
from scipy.special import gammaln, logsumexp, ndtri, xlogy

SEED = 87103
LEVELS = (0.50, 0.80, 0.95)
NODES = ndtri((np.arange(201) + 0.5) / 201)
LATENTS = ("log_decline_center", "decline_spread", "dispersion", "film_effect")
BUDGETS = ((350, 450, 0.93), (700, 900, 0.96))


@dataclass(frozen=True)
class Population:
    center: np.ndarray
    spread: np.ndarray
    dispersion: np.ndarray


def transitions(releases):
    previous, current, film = [], [], []
    for index, release in enumerate(releases):
        anchor = release.admissions[:-1]
        keep = anchor > 0
        previous.extend(anchor[keep])
        current.extend(release.admissions[1:][keep])
        film.extend(np.full(keep.sum(), index, dtype=int))
    return (
        np.asarray(previous),
        np.asarray(current, dtype=int),
        np.asarray(film, dtype=int),
    )


def negative_binomial(rng, mean, alpha):
    return rng.negative_binomial(alpha, alpha / (alpha + mean))


def prior_check(rng):
    center = rng.normal(np.log(0.35), 0.8, 400)
    spread = np.abs(rng.normal(0, 0.6, 400))
    dispersion = rng.lognormal(np.log(10), 0.8, 400)
    retention = np.exp(-np.exp(center + spread * rng.standard_normal(400)))
    anchors = np.array([100, 10_000])
    simulated = negative_binomial(
        rng, retention[:, None] * anchors, dispersion[:, None]
    )
    return {
        "passed": bool(
            np.isfinite(simulated).all()
            and (simulated >= 0).all()
            and (np.ptp(simulated, axis=0) > 0).all()
        ),
        "anchors": anchors.tolist(),
        "retention_p05_p50_p95": np.quantile(retention, [0.05, 0.50, 0.95]).tolist(),
        "dispersion_p05_p50_p95": np.quantile(dispersion, [0.05, 0.50, 0.95]).tolist(),
        "count_p05_p50_p95": np.quantile(
            simulated, [0.05, 0.50, 0.95], axis=0
        ).tolist(),
        "zero_frequency": (simulated == 0).mean(axis=0).tolist(),
        "growth_frequency": (simulated > anchors).mean(axis=0).tolist(),
    }


def conditional_weights(population, observed):
    decline = np.exp(population.center[:, None] + population.spread[:, None] * NODES)
    alpha = population.dispersion[:, None]
    log_weight = np.zeros_like(decline)
    for prior, count in zip(observed[:-1], observed[1:], strict=True):
        if prior > 0:
            mean = prior * np.exp(-decline)
            log_weight += (
                xlogy(count, mean)
                - count * np.log(alpha + mean)
                - alpha * np.log1p(mean / alpha)
                + gammaln(count + alpha)
                - gammaln(alpha)
                - gammaln(count + 1)
            )
    weights = np.exp(log_weight - logsumexp(log_weight, axis=1, keepdims=True))
    if not np.isfinite(weights).all():
        raise ValueError("Conditional quadrature could not normalize")
    return decline, weights


def simulate(population, observed, horizon, rng):
    decline, weights = conditional_weights(population, observed)
    cdf = weights.cumsum(axis=1)
    cdf[:, -1] = 1
    index = (cdf < rng.random(len(decline))[:, None]).sum(axis=1)
    retention = np.exp(-decline[np.arange(len(decline)), index])
    anchor = np.full(len(decline), observed[-1])
    values = []
    for _ in range(horizon):
        anchor = negative_binomial(rng, anchor * retention, population.dispersion)
        values.append(anchor)
    return np.column_stack(values), dict(
        mean_edge_mass=float(weights[:, [0, -1]].sum(axis=1).mean()),
        max_edge_mass=float(weights[:, [0, -1]].sum(axis=1).max()),
        median_effective_nodes=float(np.median(1 / np.square(weights).sum(axis=1))),
        retention_p05_p50_p95=np.quantile(retention, [0.05, 0.50, 0.95]).tolist(),
    )


def predictive_score(draws, actual):
    median = float(np.median(draws))
    row = {"predictive_median": median}
    score = 0.5 * abs(actual - median)
    for level in LEVELS:
        alpha = 1 - level
        lower, upper = np.quantile(draws, [alpha / 2, 1 - alpha / 2])
        width = upper - lower
        score += alpha / 2 * width + max(lower - actual, actual - upper, 0)
        suffix = int(round(level * 100))
        row.update(
            {
                f"lower_{suffix}": float(lower),
                f"upper_{suffix}": float(upper),
                f"width_{suffix}": float(width),
                f"covered_{suffix}": bool(lower <= actual <= upper),
            }
        )
    row["wis"] = float(score / (len(LEVELS) + 0.5))
    return row


def memory_mib():
    import psutil

    info = psutil.Process().memory_info()
    peak = getattr(info, "peak_wset", None)
    return dict(
        rss_mib=info.rss / 2**20,
        lifetime_peak_working_set_mib=peak / 2**20 if peak else None,
    )


def _diagnose(idata):
    import arviz as az

    groups = {
        "rhat": az.rhat(idata, var_names=list(LATENTS)),
        "bulk_ess": az.ess(idata, var_names=list(LATENTS), method="bulk"),
        "tail_ess": az.ess(idata, var_names=list(LATENTS), method="tail"),
    }
    values = {
        statistic: {
            parameter: data[parameter].values.ravel().tolist() for parameter in LATENTS
        }
        for statistic, data in groups.items()
    }
    flat = {
        name: np.concatenate(list(parameters.values()))
        for name, parameters in values.items()
    }
    finite = all(np.isfinite(numbers).all() for numbers in flat.values())
    divergences = int(idata.sample_stats["diverging"].sum().item())
    stats = idata.sample_stats
    depth = stats.get("reached_max_treedepth")
    max_rhat = float(flat["rhat"].max()) if finite else None
    min_bulk = float(flat["bulk_ess"].min()) if finite else None
    min_tail = float(flat["tail_ess"].min()) if finite else None
    return dict(
        passed=bool(
            finite
            and max_rhat <= 1.01
            and min_bulk >= 100
            and min_tail >= 100
            and not divergences
        ),
        max_rhat=max_rhat,
        min_bulk_ess=min_bulk,
        min_tail_ess=min_tail,
        divergences=divergences,
        max_tree_depth_hits=int(depth.sum().item()) if depth is not None else None,
        parameters=values,
    )


def fit_population(training, seed):
    import pymc as pm
    import pytensor

    pytensor.config.cxx = ""
    rng = np.random.default_rng(seed + 170)
    prior = prior_check(rng)
    previous, current, film = transitions(training)
    report = dict(prior=prior, positive_anchor_transitions=len(current), attempts=[])
    if not prior["passed"] or not len(current):
        return None, report
    coords = {"training_film": [r.release_id for r in training]}
    with pm.Model(coords=coords):
        center = pm.Normal("log_decline_center", np.log(0.35), 0.8)
        spread = pm.HalfNormal("decline_spread", 0.6)
        effect = pm.Normal("film_effect", 0, 1, dims="training_film")
        alpha = pm.LogNormal("dispersion", np.log(10), 0.8)
        decline = pm.math.exp(center + spread * effect[film])
        pm.NegativeBinomial(
            "next_admissions",
            mu=previous * pm.math.exp(-decline),
            alpha=alpha,
            observed=current,
        )
        for index, (draws, tune, accept) in enumerate(BUDGETS):
            started = perf_counter()
            attempt = dict(
                draws=draws, tune=tune, target_accept=accept, chains=4, cores=1
            )
            try:
                idata = pm.sample(
                    draws=draws,
                    tune=tune,
                    chains=4,
                    cores=1,
                    blas_cores=1,
                    target_accept=accept,
                    random_seed=seed + index,
                    progressbar=False,
                    compute_convergence_checks=False,
                )
                attempt.update(_diagnose(idata))
            except (ValueError, RuntimeError, FloatingPointError) as error:
                attempt.update(passed=False, error=f"{type(error).__name__}: {error}")
            attempt.update(
                runtime_seconds=perf_counter() - started, memory=memory_mib()
            )
            report["attempts"].append(attempt)
            if attempt["passed"]:
                break
        else:
            return None, report
    posterior = idata.posterior.stack(sample=("chain", "draw"))
    population = Population(*(posterior[name].values for name in LATENTS[:3]))
    subset = np.linspace(0, len(population.center) - 1, 512, dtype=int)
    effects = posterior["film_effect"].values[:, subset].T
    retention = np.exp(
        -np.exp(
            population.center[subset, None] + population.spread[subset, None] * effects
        )
    )
    draws = negative_binomial(
        rng, previous * retention[:, film], population.dispersion[subset, None]
    )
    lower, upper = np.quantile(draws, [0.10, 0.90], axis=0)
    report["posterior_predictive"] = dict(
        conditional_coverage_80=float(np.mean((lower <= current) & (current <= upper))),
        observed_growth=float(np.mean(current > previous)),
        replicated_growth=float(np.mean(draws > previous)),
        observed_zero=float(np.mean(current == 0)),
        replicated_zero=float(np.mean(draws == 0)),
    )
    report["posterior_p05_p50_p95"] = {
        name: np.quantile(getattr(population, field), [0.05, 0.5, 0.95]).tolist()
        for name, field in zip(
            LATENTS[:3], ("center", "spread", "dispersion"), strict=True
        )
    }
    return population, report
