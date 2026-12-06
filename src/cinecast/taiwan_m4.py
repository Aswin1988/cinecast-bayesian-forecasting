"""Run and evaluate the single frozen Taiwan M4 experiment."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from time import perf_counter

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from cinecast.taiwan_backtest import (
    ARCHIVE,
    DATASET,
    MEASURES,
    PROTOCOL,
    gate,
    load_partitions,
)
from cinecast.taiwan_backtest import OUTPUT as FROZEN_M3
from cinecast.taiwan_baselines import (
    CUTOFFS,
    WEEKS,
    fit_curve,
    metrics,
    observed_prefix,
)
from cinecast.taiwan_bayesian import (
    LEVELS,
    SEED,
    Population,
    fit_population,
    memory_mib,
    predictive_score,
    simulate,
)
from cinecast.taiwan_diagnostic import OUTPUT as M31
from cinecast.taiwan_diagnostic import prefix_decay
from cinecast.taiwan_history import sha256, write_json

SPEC = Path("docs/TAIWAN_BAYESIAN_PROTOCOL.md")
OUTPUT = Path("reports/taiwan_m4/v1")


def load_experiment():
    releases, groups, integrity = load_partitions(DATASET, ARCHIVE)
    frozen = json.loads((FROZEN_M3 / "frozen_gate.json").read_bytes())
    verified = gate(releases, integrity, sha256(PROTOCOL))
    if (
        frozen != json.loads(json.dumps(verified, default=str))
        or frozen["decision"] != "GO"
    ):
        raise ValueError("M3 frozen validation cases or period-end eligibility changed")
    by_id = {r.release_id: r for r in releases}
    groups_by_eligibility = {}
    for case in frozen["cases"]:
        release = by_id[case["release_id"]]
        cutoff = release.dates[case["observed_weeks"] - 1]
        ids = tuple(case["eligible_training_ids"])
        if release.split != "validation" or any(
            by_id[key].split != "train" or by_id[key].dates[-1] >= cutoff for key in ids
        ):
            raise ValueError(
                "M4 requires temporally eligible training-only population inputs"
            )
        groups_by_eligibility.setdefault(ids, len(groups_by_eligibility) + 1)
    experiment = dict(
        protocol_sha256=sha256(SPEC),
        model_sha256=sha256(Path(__file__).with_name("taiwan_bayesian.py")),
        original_gate_sha256=sha256(FROZEN_M3 / "frozen_gate.json"),
        benchmark_manifest_sha256=sha256(M31 / "artifact_manifest.json"),
        integrity=integrity,
        seed=SEED,
        folds=[
            dict(fold=fold, eligible_train_ids=list(ids))
            for ids, fold in groups_by_eligibility.items()
        ],
    )
    return experiment, frozen, by_id, groups, groups_by_eligibility


def fit(output, experiment, by_id):
    import platform

    import pymc as pm

    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "frozen_experiment.json", experiment)
    started = perf_counter()
    diagnostics = dict(
        pymc_version=pm.__version__,
        python_version=platform.python_version(),
        start_memory=memory_mib(),
        folds=[],
    )
    for plan in experiment["folds"]:
        fold = plan["fold"]
        print(f"Fitting fold {fold}/{len(experiment['folds'])}", flush=True)
        training = [by_id[key] for key in plan["eligible_train_ids"]]
        population, report = fit_population(training, SEED + 100 * fold)
        report.update(**plan, accepted=population is not None)
        if population is not None:
            np.savez_compressed(
                output / f"population_{fold}.npz",
                center=population.center,
                spread=population.spread,
                dispersion=population.dispersion,
            )
        diagnostics["folds"].append(report)
        diagnostics.update(
            fit_runtime_seconds=perf_counter() - started, end_memory=memory_mib()
        )
        write_json(output / "sampling_diagnostics.json", diagnostics)
        print(
            f"Fold {fold} {'passed' if population else 'failed'} diagnostics",
            flush=True,
        )


def shrinkage(admissions, pooled_rate):
    weeks = len(admissions)
    rate = ((weeks - 1) * prefix_decay(admissions) + 2 * pooled_rate) / (weeks + 1)
    return admissions[-1] * np.exp(-rate * np.arange(1, WEEKS - weeks + 1))


def residual_trajectories(training, weights, observed, cache):
    key = tuple(r.release_id for r in training), observed
    if key not in cache:
        trajectories = []
        for held_out in training:
            others = tuple(r for r in training if r.release_id != held_out.release_id)
            estimate = weights.get(tuple(r.release_id for r in others))
            if estimate is None:
                estimate = fit_curve("geometric", others)
                weights[tuple(r.release_id for r in others)] = estimate
            if not estimate.accepted:
                raise ValueError("Training-only shrinkage calibration failed")
            forecast = shrinkage(held_out.admissions[:observed], estimate.parameters[0])
            trajectories.append((held_out.admissions[observed:] + 1) / (forecast + 1))
        cache[key] = np.array(trajectories)
    return cache[key]


def frozen_shrinkage():
    manifest = json.loads((M31 / "artifact_manifest.json").read_bytes())
    path = M31 / "weekly_forecasts.parquet"
    if sha256(path) != manifest["outputs"][path.name]:
        raise ValueError("M3.1 frozen weekly benchmark hash mismatch")
    columns = ("release_id", "observed_weeks", "horizon", "forecast", "actual")
    rows = pq.read_table(
        path,
        columns=list(columns),
        filters=[("model", "=", "shrinkage"), ("measure", "=", "admissions")],
    ).to_pylist()
    benchmark = defaultdict(list)
    for row in rows:
        benchmark[row["release_id"], row["observed_weeks"]].append(row)
    if len(benchmark) != 21 or any(
        [r["horizon"] for r in sorted(items, key=lambda r: r["horizon"])]
        != list(range(1, WEEKS - key[1] + 1))
        for key, items in benchmark.items()
    ):
        raise ValueError("Frozen shrinkage does not cover the validation horizons")
    return {
        key: sorted(items, key=lambda r: r["horizon"])
        for key, items in benchmark.items()
    }


def score_trajectory(keys, model, actual, draws, point):
    weekly = [
        dict(
            **keys,
            model=model,
            target="weekly",
            horizon=index + 1,
            actual=float(value),
            point_forecast=float(point[index]),
            **predictive_score(draws[:, index], value),
        )
        for index, value in enumerate(actual)
    ]
    remaining_point = (
        point.sum() if model == "shrinkage" else np.median(draws.sum(axis=1))
    )
    remaining = dict(
        **keys,
        model=model,
        target="remaining",
        horizon=None,
        actual=float(actual.sum()),
        point_forecast=float(remaining_point),
        **predictive_score(draws.sum(axis=1), actual.sum()),
    )
    return [*weekly, remaining]


def evaluate(output, frozen, by_id, groups, folds, diagnostics):
    benchmark = frozen_shrinkage()
    populations = {}
    for row in diagnostics["folds"]:
        if row["accepted"]:
            with np.load(output / f"population_{row['fold']}.npz") as array:
                populations[row["fold"]] = Population(
                    array["center"], array["spread"], array["dispersion"]
                )
    scored, metadata, failures, posterior_draws, benchmark_ensemble = [], [], [], {}, {}
    training_fits, residual_cache = {}, {}
    for index, case in enumerate(frozen["cases"], 1):
        release = by_id[case["release_id"]]
        weeks = case["observed_weeks"]
        ids = tuple(case["eligible_training_ids"])
        fold = folds[ids]
        key = dict(
            case_id=index,
            release_id=release.release_id,
            observed_weeks=weeks,
            source_title=groups[release.release_id][0]["source_title"],
        )
        prefix = observed_prefix(release, weeks)
        training = tuple(by_id[train_id] for train_id in ids)
        saved = benchmark[release.release_id, weeks]
        point = np.array([r["forecast"] for r in saved])
        try:
            residuals = residual_trajectories(
                training, training_fits, weeks, residual_cache
            )
            calibrated = np.maximum((point + 1) * residuals - 1, 0)
        except (ValueError, RuntimeError, FloatingPointError) as error:
            failures.append(
                dict(**key, reason=f"{type(error).__name__}: {error}", fold=fold)
            )
            continue
        if not np.array_equal(release.admissions[weeks:], [r["actual"] for r in saved]):
            raise ValueError("Frozen shrinkage targets differ from M1.3")
        ticket_value = prefix.sales.sum() / prefix.admissions.sum()
        targets = tuple(
            zip(
                MEASURES,
                (release.admissions[weeks:], release.sales[weeks:]),
                (1, ticket_value),
                strict=True,
            )
        )
        for measure, actual, factor in targets:
            benchmark_draws = calibrated * factor
            benchmark_ensemble[f"case_{index:02d}_{measure}"] = benchmark_draws
            scored.extend(
                score_trajectory(
                    dict(**key, measure=measure),
                    "shrinkage",
                    actual,
                    benchmark_draws,
                    point * factor,
                )
            )
        if fold not in populations:
            failures.append(dict(**key, reason="population_fold_failed", fold=fold))
            continue
        try:
            predicted, quadrature = simulate(
                populations[fold],
                prefix.admissions,
                WEEKS - weeks,
                np.random.default_rng(SEED + 10_000 + index),
            )
        except (ValueError, RuntimeError, FloatingPointError) as error:
            failures.append(
                dict(**key, reason=f"{type(error).__name__}: {error}", fold=fold)
            )
            continue
        metadata.append(
            dict(
                **key,
                fold=fold,
                eligible_training_ids=ids,
                cutoff_period_end=case["observation_period_end"],
                operational_cutoff_at=None,
                last_selected_week=weeks,
                last_published_week=groups[release.release_id][weeks - 1][
                    "published_week_index"
                ],
                last_release_week=groups[release.release_id][weeks - 1][
                    "release_week_index"
                ],
                preceding_admissions=prefix.preceding_admissions,
                preceding_sales=groups[release.release_id][0][
                    "preceding_selected_ticket_sales_amount"
                ],
                last_observed_admissions=int(prefix.admissions[-1]),
                observed_value_per_admission=float(ticket_value),
                **quadrature,
            )
        )
        for measure, actual, factor in targets:
            keys = dict(**key, measure=measure)
            bayes = predicted * factor
            posterior_draws[f"case_{index:02d}_{measure}"] = bayes
            scored.extend(
                score_trajectory(
                    keys, "bayesian", actual, bayes, np.median(bayes, axis=0)
                )
            )
    if scored:
        pq.write_table(
            pa.Table.from_pylist(scored), output / "validation_scores.parquet"
        )
    if benchmark_ensemble:
        np.savez_compressed(output / "shrinkage_predictive.npz", **benchmark_ensemble)
    if posterior_draws:
        np.savez_compressed(output / "posterior_predictive.npz", **posterior_draws)
    write_json(output / "forecast_cases.json", dict(cases=metadata, failures=failures))
    return scored, metadata, failures


def aggregate(rows):
    if not rows:
        return dict(count=0, **metrics([], []), wis=None)
    result = metrics([r["point_forecast"] for r in rows], [r["actual"] for r in rows])
    for level in LEVELS:
        n = round(level * 100)
        for source, target in (("covered", "coverage"), ("width", "mean_width")):
            result[f"{target}_{n}"] = float(np.mean([r[f"{source}_{n}"] for r in rows]))
    return dict(count=len(rows), **result, wis=float(np.mean([r["wis"] for r in rows])))


def groups_for_report(scored):
    groups = defaultdict(list)
    for row in scored:
        for group in ("pooled", "observed_weeks", "release_id"):
            groups[
                row["model"], row["target"], row["measure"], group, row.get(group)
            ].append(row)
    return [
        dict(
            model=model,
            target=target,
            measure=measure,
            group=group,
            level=level,
            **aggregate(rows),
        )
        for (model, target, measure, group, level), rows in groups.items()
    ]


def decide(scored, feasible):
    if not feasible:
        return dict(final_test=False, reason="incomplete_or_failed_diagnostics")
    remaining = [r for r in scored if r["target"] == "remaining"]
    admission, sales = MEASURES
    reference_errors = defaultdict(float)
    for row in remaining:
        if row["model"] == "shrinkage" and row["measure"] == admission:
            reference_errors[row["release_id"]] += abs(
                row["point_forecast"] - row["actual"]
            )
    exclude = sorted(reference_errors, key=lambda key: (-reference_errors[key], key))[
        :2
    ]

    def statistic(model, metric, measure=admission, cutoff=None, film=None, omit=()):
        matching = [
            r
            for r in remaining
            if r["model"] == model
            and r["measure"] == measure
            and (cutoff is None or r["observed_weeks"] == cutoff)
            and (film is None or r["release_id"] == film)
            and r["release_id"] not in omit
        ]
        return aggregate(matching)[metric]

    def improves(metric, **kwargs):
        return statistic("bayesian", metric, **kwargs) < statistic(
            "shrinkage", metric, **kwargs
        )

    paths = {}
    for metric in ("mae", "wis"):
        relative = 1 - statistic("bayesian", metric) / statistic("shrinkage", metric)
        cutoffs = sum(improves(metric, cutoff=weeks) for weeks in CUTOFFS)
        films = sum(improves(metric, film=film) for film in reference_errors)
        robust = improves(metric, omit=exclude)
        paths[metric] = dict(
            relative_improvement=relative,
            improved_cutoffs=cutoffs,
            improved_films=films,
            improves_without_top_two=robust,
            passed=bool(relative >= 0.1 and cutoffs >= 2 and films >= 5 and robust),
        )
    safeguards = dict(
        admissions_point_noninferiority=statistic("bayesian", "mae")
        <= 1.1 * statistic("shrinkage", "mae"),
        revenue_point_noninferiority=statistic("bayesian", "wape", sales)
        <= 1.1 * statistic("shrinkage", "wape", sales),
        admissions_coverage_80=statistic("bayesian", "coverage_80") >= 0.6,
    )
    return dict(
        final_test=bool(
            all(safeguards.values()) and any(r["passed"] for r in paths.values())
        ),
        paths=paths,
        safeguards=safeguards,
        excluded_largest_shrinkage_errors=exclude,
    )


def report(output, diagnostics, scored, cases, failures, elapsed):
    paired_ids = {r["case_id"] for r in cases}
    paired_scores = groups_for_report([r for r in scored if r["case_id"] in paired_ids])
    benchmark_scores = groups_for_report(
        [r for r in scored if r["model"] == "shrinkage"]
    )
    feasible = (
        all(
            fold["accepted"]
            and fold["prior"]["passed"]
            and "posterior_predictive" in fold
            for fold in diagnostics["folds"]
        )
        and len(cases) == 21
        and not failures
    )
    decision = decide(scored, feasible)
    summary = dict(
        bayesian_feasibility="GO" if feasible else "NO-GO",
        final_locked_test_evaluation="GO" if decision["final_test"] else "NO-GO",
        decision=decision,
        validation_cases=len(cases),
        evaluation_runtime_seconds=elapsed,
        test_evaluation="locked",
        metrics=paired_scores,
        full_shrinkage_metrics=benchmark_scores,
    )
    write_json(output / "validation_summary.json", summary)
    _write_reports(output, diagnostics, summary, cases, failures)
    return summary


def _write_reports(output, diagnostics, summary, cases, failures):
    # Markdown and machine-readable scores are generated from the same artifacts.
    lines = [
        "# M4 Bayesian sampling diagnostics",
        "",
        "| Fold | Training films | Attempts | Max R-hat | Min bulk ESS | Min tail ESS | Divergences | Result |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for fold in diagnostics["folds"]:
        last = fold["attempts"][-1] if fold["attempts"] else {}
        values = [
            last.get(k)
            for k in ("max_rhat", "min_bulk_ess", "min_tail_ess", "divergences")
        ]
        formatted = [
            "—" if value is None else format(value, spec)
            for value, spec in zip(values, (".4f", ".0f", ".0f", "d"), strict=True)
        ]
        lines.append(
            f"| {fold['fold']} | {len(fold['eligible_train_ids'])} | {len(fold['attempts'])} | "
            + " | ".join(formatted)
            + f" | {'Pass' if fold['accepted'] else 'Fail'} |"
        )
    peak = diagnostics["end_memory"]["lifetime_peak_working_set_mib"]
    peak_text = f"{peak:,.0f} MiB" if peak is not None else "unavailable"
    lines.extend(
        [
            "",
            f"Four sequential chains ran per attempt. Fitting took {diagnostics['fit_runtime_seconds']:.1f} s "
            f"and peak Windows process working set was {peak_text}. The evaluation phase took "
            f"{summary['evaluation_runtime_seconds']:.1f} s.",
            "",
            "## Prior and training posterior predictive checks",
            "",
            "| Fold | Prior median retention | Prior growth at anchors 100 / 10,000 | Training PPC 80% coverage | Observed / replicated growth | Observed / replicated zeros |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for fold in diagnostics["folds"]:
        prior = fold["prior"]
        ppc = fold.get("posterior_predictive")
        growth = " / ".join(f"{x:.1%}" for x in prior["growth_frequency"])
        pp = (
            [
                f"{ppc['conditional_coverage_80']:.1%}",
                f"{ppc['observed_growth']:.1%} / {ppc['replicated_growth']:.1%}",
                f"{ppc['observed_zero']:.1%} / {ppc['replicated_zero']:.1%}",
            ]
            if ppc
            else ["—"] * 3
        )
        lines.append(
            f"| {fold['fold']} | {prior['retention_p05_p50_p95'][1]:.2f} | {growth} | "
            + " | ".join(pp)
            + " |"
        )
    lines.extend(
        [
            "",
            f"Training posterior predictive checks were withheld for "
            f"{sum('posterior_predictive' not in fold for fold in diagnostics['folds'])} "
            "rejected folds. Rejected draws were excluded from predictive artifacts and scores.",
            "",
            "The prior simulations were finite and nondegenerate when the fold passed its prefit check. "
            "The posterior checks condition on observed one-step training anchors. They assess the model's "
            "noise and decline assumptions within the training windows. Each fold fits only one shared "
            "dispersion parameter. Successful MCMC diagnostics establish numerical mixing for this "
            "parameterization. Between-film decline heterogeneity and within-film variation remain only "
            "partially distinguishable in this small cohort. The prefix updates retain uncertainty in "
            "individual decline and hold the population posterior fixed.",
            "",
            f"Forecast or calibration failures covered {len(failures)} validation cases.",
        ]
    )
    for fold in diagnostics["folds"]:
        for index, attempt in enumerate(fold["attempts"], 1):
            if not attempt["passed"]:
                lines.append(
                    f"- Fold {fold['fold']} attempt {index} failed. "
                    f"{attempt.get('error', 'The predefined convergence gate was unmet.')}"
                )
    if cases:
        lines.append(
            f"Median effective quadrature support across cases ranged from "
            f"{min(r['median_effective_nodes'] for r in cases):.0f} to "
            f"{max(r['median_effective_nodes'] for r in cases):.0f} of 201 nodes. "
            f"The largest mean edge mass was {max(r['mean_edge_mass'] for r in cases):.1%}."
        )
    lines.extend(
        [
            "",
            "[Per-parameter diagnostics](sampling_diagnostics.json) · [Case diagnostics](forecast_cases.json)",
        ]
    )
    (output / "diagnostic_report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )

    lines = [
        "# M4 validation comparison",
        "",
        f"**Bayesian feasibility {summary['bayesian_feasibility']}. "
        f"Final locked-test evaluation {summary['final_locked_test_evaluation']}.** "
        f"Scored Bayesian predictions for {summary['validation_cases']} of 21 reused validation cases.",
        "",
        (
            "The rows below compare only cases from accepted Bayesian folds."
            if summary["metrics"]
            else "No Bayesian fold passed, so the rows below report the full shrinkage benchmark only."
        ),
        "",
        "| Model | Target | Measure | MAE | WAPE | Signed bias | 80% coverage | Mean 80% width | WIS |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    comparisons = summary["metrics"] or summary["full_shrinkage_metrics"]
    for row in comparisons:
        if row["group"] != "pooled":
            continue
        lines.append(
            f"| {row['model']} | {row['target']} | {row['measure']} | {row['mae']:,.0f} | "
            f"{row['wape']:.1%} | {row['signed_bias']:+,.0f} | {row['coverage_80']:.1%} | "
            f"{row['mean_width_80']:,.0f} | {row['wis']:,.0f} |"
        )
    lines.extend(
        [
            "",
            "## Remaining admissions by cutoff",
            "",
            "| Model | Observed weeks | Cases | MAE | WAPE | Bias | Coverage 80% | Width 80% | WIS |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in comparisons:
        if (row["group"], row["target"], row["measure"]) == (
            "observed_weeks",
            "remaining",
            "admissions",
        ):
            lines.append(
                f"| {row['model']} | {row['level']} | {row['count']} | {row['mae']:,.0f} | {row['wape']:.1%} | "
                f"{row['signed_bias']:+,.0f} | {row['coverage_80']:.1%} | {row['mean_width_80']:,.0f} | {row['wis']:,.0f} |"
            )
    lines.extend(["", "## Advancement screen", ""])
    if "paths" not in summary["decision"]:
        lines.append(
            "The incomplete Bayesian comparison closed the final-test gate before the performance screen. Retain pooled shrinkage."
        )
    for metric, result in summary["decision"].get("paths", {}).items():
        lines.append(
            f"- Remaining admissions {metric.upper()} changed by "
            f"{result['relative_improvement']:+.1%} in the improvement direction, with gains at "
            f"{result['improved_cutoffs']} cutoffs and for {result['improved_films']} films. "
            f"The path {'passed' if result['passed'] else 'failed'}."
        )
    for name, passed in summary["decision"].get("safeguards", {}).items():
        lines.append(f"- {name.replace('_', ' ')} {'passed' if passed else 'failed'}.")
    lines.extend(
        [
            "",
            "Shrinkage point scores use the frozen M3.1 forecasts. Its WIS and intervals use training-only "
            "leave-one-release-out residual trajectories. The small empirical ensemble limits tail "
            "resolution. Bayesian sales intervals carry admissions uncertainty through the cutoff ticket "
            "value. They exclude future realized ticket prices and price uncertainty. Coverage and WIS "
            "are descriptive because the same seven films recur across cutoffs. Exact historical "
            "publication timestamps remain unknown. The test outcomes remain locked.",
            "",
            "[All interval levels and film metrics](validation_summary.json) · [Case-level scores](validation_scores.parquet)",
        ]
    )
    (output / "validation_report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("fit", "validate"))
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    experiment, frozen, by_id, groups, folds = load_experiment()
    if args.phase == "fit":
        fit(args.output, experiment, by_id)
        return
    started = perf_counter()
    if json.loads((args.output / "frozen_experiment.json").read_bytes()) != experiment:
        raise ValueError("Frozen M4 inputs, prior model or protocol changed")
    diagnostics = json.loads((args.output / "sampling_diagnostics.json").read_bytes())
    if len(diagnostics["folds"]) != len(folds):
        raise ValueError("Sampling has not completed for the frozen folds")
    if (args.output / "validation_summary.json").exists():
        raise FileExistsError("Validation already completed for this experiment")
    scored, cases, failures = evaluate(
        args.output, frozen, by_id, groups, folds, diagnostics
    )
    summary = report(
        args.output, diagnostics, scored, cases, failures, perf_counter() - started
    )
    write_json(
        args.output / "artifact_manifest.json",
        dict(
            **experiment,
            evaluation_sha256=sha256(Path(__file__)),
            outputs={p.name: sha256(p) for p in sorted(args.output.iterdir())},
        ),
    )
    print(
        f"Bayesian feasibility {summary['bayesian_feasibility']}. "
        f"Final locked-test evaluation {summary['final_locked_test_evaluation']}. Test locked."
    )


if __name__ == "__main__":
    main()
