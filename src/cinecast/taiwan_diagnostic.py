"""Run the bounded M3.1 diagnostic on the locked M3 validation cases."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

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
    write_json,
)
from cinecast.taiwan_backtest import (
    OUTPUT as ORIGINAL,
)
from cinecast.taiwan_baselines import (
    CUTOFFS,
    WEEKS,
    eligible_training,
    fit_curve,
    forecast,
    metrics,
    observed_prefix,
)
from cinecast.taiwan_history import revenue_band, sha256

REFERENCE = "geometric"
ADAPTIVE = ("adaptive_geometric", "shrinkage", "nearest_neighbour")
METHODS = ("persistence", REFERENCE, *ADAPTIVE, "pooled_last_anchor")
SPEC = Path("docs/TAIWAN_BASELINE_DIAGNOSTIC.md")
OUTPUT = Path("reports/taiwan_m3_1/v1")


def prefix_decay(admissions):
    time = np.arange(len(admissions), dtype=float)
    centered = time - time.mean()
    return float(
        np.clip(
            -np.dot(centered, np.log1p(admissions)) / np.dot(centered, centered), 0, 8
        )
    )


def neighbours(admissions, training):
    weeks = len(admissions)
    shape = admissions / admissions.sum()
    candidates = []
    for release in training:
        observed = release.admissions[:weeks]
        if observed.sum() > 0:
            distance = float(np.linalg.norm(observed / observed.sum() - shape))
            candidates.append(
                (
                    distance,
                    release.release_id,
                    release.admissions[weeks:] / observed.sum(),
                )
            )
    nearest = sorted(candidates, key=lambda entry: (entry[0], entry[1]))[:3]
    if len(nearest) < 3:
        raise ValueError(
            "Fewer than three eligible neighbours with positive prefix admissions"
        )
    return np.median([item[2] for item in nearest], axis=0) * admissions.sum(), [
        n[1] for n in nearest
    ]


def candidate_forecasts(prefix, training, pooled):
    admissions = prefix.admissions
    if admissions.sum() <= 0:
        raise ValueError("Positive observed admissions are required")
    horizons = np.arange(1, WEEKS - len(admissions) + 1)
    last = admissions[-1]
    film_rate = prefix_decay(admissions)
    (pooled_rate,) = pooled.parameters
    transitions = len(admissions) - 1
    shrink_rate = (transitions * film_rate + 2 * pooled_rate) / (transitions + 2)
    nearby, ids = neighbours(admissions, training)
    reference, _ = forecast(pooled, prefix)
    return {
        "persistence": np.full(len(horizons), last),
        REFERENCE: reference,
        "adaptive_geometric": last * np.exp(-film_rate * horizons),
        "shrinkage": last * np.exp(-shrink_rate * horizons),
        "nearest_neighbour": nearby,
        "pooled_last_anchor": last * np.exp(-pooled_rate * horizons),
    }, dict(
        pooled_rate=pooled_rate,
        film_rate=film_rate,
        shrinkage_rate=shrink_rate,
        neighbour_ids=ids,
    )


def decline_band(admissions):
    if admissions[-1] >= admissions[0]:
        return "flat_or_growing"
    return (
        "down_at_least_half"
        if 2 * admissions[-1] <= admissions[0]
        else "down_under_half"
    )


def collect(releases, groups, frozen):
    by_id = {r.release_id: r for r in releases}
    fits, weekly, totals, rates = {}, [], [], []
    for case in frozen["cases"]:
        release = by_id[case["release_id"]]
        weeks = case["observed_weeks"]
        cutoff = release.dates[weeks - 1]
        if release.split != "validation":
            raise ValueError("M3.1 only evaluates the original validation releases")
        training = eligible_training(releases, cutoff)
        ids = tuple(r.release_id for r in training)
        if list(ids) != case["eligible_training_ids"] or not case["ready"]:
            raise ValueError("The frozen training embargo changed")
        if ids not in fits:
            fits[ids] = fit_curve(REFERENCE, training)
        prefix = observed_prefix(release, weeks)
        predictions, diagnostic = candidate_forecasts(prefix, training, fits[ids])
        unit_price = prefix.sales.sum() / prefix.admissions.sum()
        rows = groups[release.release_id]
        keys = dict(
            release_id=release.release_id,
            source_title=rows[0]["source_title"],
            observed_weeks=weeks,
            cutoff_period_end=cutoff,
            revenue_band=revenue_band(rows[0]["ticket_sales_amount"]),
            decline_band=decline_band(prefix.admissions),
        )
        actual_admissions, actual_sales = (
            release.admissions[weeks:],
            release.sales[weeks:],
        )
        rates.append(
            dict(
                **keys,
                **diagnostic,
                eligible_train_ids=ids,
                operational_cutoff_at=None,
                prefix_admissions=float(prefix.admissions.sum()),
                prefix_value_per_admission=float(unit_price),
                preceding_admissions=rows[0]["preceding_selected_admissions"],
                preceding_sales=rows[0]["preceding_selected_ticket_sales_amount"],
                first_observed_admissions=float(prefix.admissions[0]),
                last_observed_admissions=float(prefix.admissions[-1]),
                first_unseen_admissions=float(actual_admissions[0]),
                first_unseen_original_forecast=float(predictions[REFERENCE][0]),
                sales_bias_from_price=float(
                    unit_price * actual_admissions.sum() - actual_sales.sum()
                ),
                sales_bias_from_admissions=float(
                    unit_price
                    * (predictions[REFERENCE].sum() - actual_admissions.sum())
                ),
            )
        )
        for model, admissions in predictions.items():
            predictions_by_measure = (admissions, admissions * unit_price)
            for measure, estimates, truth in zip(
                MEASURES,
                predictions_by_measure,
                (actual_admissions, actual_sales),
                strict=True,
            ):
                total_forecast, actual = float(estimates.sum()), float(truth.sum())
                totals.append(
                    dict(
                        **keys,
                        model=model,
                        measure=measure,
                        forecast=total_forecast,
                        actual=actual,
                        signed_error=total_forecast - actual,
                    )
                )
                for horizon, (point, observed, row) in enumerate(
                    zip(estimates, truth, rows[weeks:], strict=True), 1
                ):
                    weekly.append(
                        dict(
                            **keys,
                            model=model,
                            measure=measure,
                            horizon=horizon,
                            period_start=row["period_start"],
                            period_end=row["period_end"],
                            selected_week_index=row["selected_week_index"],
                            published_week_index=row["published_week_index"],
                            release_week_index=row["release_week_index"],
                            forecast=float(point),
                            actual=float(observed),
                            signed_error=float(point - observed),
                        )
                    )
    return weekly, totals, rates


def audit_original(weekly, totals):
    manifest = json.loads((ORIGINAL / "artifact_manifest.json").read_bytes())
    for name, expected in manifest["outputs"].items():
        if sha256(ORIGINAL / name) != expected:
            raise ValueError(f"Original M3 artifact failed integrity check: {name}")
    checked = {}
    for name, rows, extra in (
        (
            "validation_weekly.parquet",
            weekly,
            (
                "horizon",
                "period_start",
                "period_end",
                "selected_week_index",
                "published_week_index",
                "release_week_index",
            ),
        ),
        ("validation_per_film.parquet", totals, ()),
    ):
        fields = ("release_id", "observed_weeks", "measure", *extra)
        archived = pq.read_table(
            ORIGINAL / name, filters=[("model", "=", REFERENCE)]
        ).to_pylist()
        original = {tuple(r[k] for k in fields): r for r in archived}
        reproduced = [r for r in rows if r["model"] == REFERENCE]
        if (
            len(original) != len(archived)
            or len(reproduced) != len(original)
            or not original
        ):
            raise ValueError(f"Geometric comparison row-count mismatch: {name}")
        for row in reproduced:
            prior = original.pop(tuple(row[k] for k in fields))
            if not all(
                np.isclose(row[k], prior[k], rtol=1e-12, atol=1e-8)
                for k in ("forecast", "actual", "signed_error")
            ):
                raise ValueError(f"Geometric comparison values changed: {name}")
        checked[name] = len(archived)
    return checked


def aggregate(rows):
    return dict(
        count=len(rows),
        actual_sum=sum(r["actual"] for r in rows),
        absolute_error_sum=sum(abs(r["signed_error"]) for r in rows),
        **metrics([r["forecast"] for r in rows], [r["actual"] for r in rows]),
    )


def group_scores(rows):
    groups = defaultdict(list)
    for row in rows:
        for field in (
            "pooled",
            "release_id",
            "observed_weeks",
            "revenue_band",
            "decline_band",
        ):
            groups[row["model"], row["measure"], field, row.get(field)].append(row)
    return [
        dict(model=model, measure=measure, group=field, level=level, **aggregate(group))
        for (model, measure, field, level), group in groups.items()
    ]


def concentration(totals, measure):
    errors, actuals, titles = defaultdict(float), defaultdict(float), {}
    for row in totals:
        if row["model"] == REFERENCE and row["measure"] == measure:
            film = row["release_id"]
            errors[film] += abs(row["signed_error"])
            actuals[film] += row["actual"]
            titles[film] = row["source_title"]
    total_error, total_actual = sum(errors.values()), sum(actuals.values())
    return [
        dict(
            release_id=film,
            source_title=titles[film],
            absolute_error=errors[film],
            absolute_error_share=errors[film] / total_error,
            actual_share=actuals[film] / total_actual,
        )
        for film in sorted(errors, key=lambda key: (-errors[key], key))
    ]


def decision(totals):
    expected = 7 * len(CUTOFFS)
    admissions, sales = MEASURES
    ranked = concentration(totals, admissions)

    def values(model, measure=admissions, cutoff=None, exclude=()):
        return [
            r
            for r in totals
            if r["model"] == model
            and r["measure"] == measure
            and (cutoff is None or r["observed_weeks"] == cutoff)
            and r["release_id"] not in exclude
        ]

    reference = aggregate(values(REFERENCE))
    persistence = aggregate(values("persistence"))
    sensitivity = []
    for omit in (0, 1, 2):
        excluded = [r["release_id"] for r in ranked[:omit]]
        for model in METHODS:
            for measure in MEASURES:
                sensitivity.append(
                    dict(
                        model=model,
                        measure=measure,
                        removed_original_top_films=omit,
                        **aggregate(values(model, measure, exclude=excluded)),
                    )
                )

    def by_film(model):
        rows = defaultdict(list)
        for r in values(model):
            rows[r["release_id"]].append(r)
        return {film: aggregate(group)["mae"] for film, group in rows.items()}

    original_films = by_film(REFERENCE)
    candidates = {}
    for model in ADAPTIVE:
        stats = aggregate(values(model))
        films = by_film(model)
        excluded = [r["release_id"] for r in ranked[:2]]
        checks = dict(
            complete=stats["count"] == expected
            and aggregate(values(model, sales))["count"] == expected,
            improves_admissions_20_percent=stats["mae"] <= 0.8 * reference["mae"],
            improves_all_cutoffs=all(
                aggregate(values(model, cutoff=n))["mae"]
                < aggregate(values(REFERENCE, cutoff=n))["mae"]
                for n in CUTOFFS
            ),
            improves_at_least_five_films=sum(
                films.get(film, float("inf")) < value
                for film, value in original_films.items()
            )
            >= 5,
            improves_without_top_two=aggregate(values(model, exclude=excluded))["mae"]
            < aggregate(values(REFERENCE, exclude=excluded))["mae"],
            improves_remaining_sales=aggregate(values(model, sales))["mae"]
            < aggregate(values(REFERENCE, sales))["mae"],
            beats_persistence=stats["mae"] < persistence["mae"],
        )
        candidates[model] = dict(
            passed=all(checks.values()),
            checks=checks,
            relative_admissions_mae_reduction=1 - stats["mae"] / reference["mae"],
            improved_films=sum(
                films.get(film, float("inf")) < value
                for film, value in original_films.items()
            ),
        )
    return candidates, sensitivity


def comparison_report(output, weekly, totals, rates, audit):
    whole = group_scores(totals)
    weekly_scores = group_scores(weekly)
    candidates, sensitivity = decision(totals)
    leaders = {measure: concentration(totals, measure) for measure in MEASURES}
    advances = [model for model in ADAPTIVE if candidates[model]["passed"]]
    write_json(
        output / "comparison.json",
        dict(
            original_audit=audit,
            weekly_scores=weekly_scores,
            remaining_scores=whole,
            concentration=leaders,
            sensitivity=sensitivity,
            candidates=candidates,
            advancing_candidates=advances,
            cutoff_diagnostics=rates,
            test_evaluation="locked",
        ),
    )
    for name, rows in (("weekly_forecasts", weekly), ("per_film_errors", totals)):
        pq.write_table(pa.Table.from_pylist(rows), output / f"{name}.parquet")
    score = {(r["model"], r["measure"], r["group"], r["level"]): r for r in whole}
    admission, sales = MEASURES
    lines = [
        "# M3.1 final baseline diagnostic",
        "",
        "**Second-round exploratory validation.** This comparison reuses the seven original "
        "validation releases. The frozen M3 results and model selection are preserved. The test "
        "set remained locked and the cutoff dates describe period ends. The actual historical "
        "publication timestamps and revision history remain unknown.",
        "",
        "## Calculation audit",
        "",
        f"All {audit['validation_weekly.parquet']} original geometric weekly measure rows and "
        f"{audit['validation_per_film.parquet']} remaining measure rows matched the recomputation. "
        "The horizons were 10, 9 and 8 weeks after the two-, three- and four-week cutoffs. "
        "Remaining outcomes sum only those weeks. The selected-window starting balance plus "
        "reported weekly demand reconciles to the archived cumulative values. The geometric "
        "baseline scales to observed admissions and leaves that starting balance outside both "
        "its scale and target. All models price forecast admissions using the observed prefix's "
        "total sales divided by total admissions.",
        "",
    ]
    for measure in MEASURES:
        original = score[REFERENCE, measure, "pooled", None]
        lines.append(
            f"- Remaining {measure.replace('_', ' ')} WAPE divides {original['absolute_error_sum']:,.0f} "
            f"absolute error by {original['actual_sum']:,.0f} actual volume across 21 cases. "
            "The pooled statistic repeats overlapping future windows for the same film."
        )
    over = sum(
        r["first_unseen_original_forecast"] > r["first_unseen_admissions"]
        for r in rates
    )
    _, price, volume = (
        len(rates),
        np.mean([r["sales_bias_from_price"] for r in rates]),
        np.mean([r["sales_bias_from_admissions"] for r in rates]),
    )
    lines.extend(
        [
            "",
            f"The original model overpredicted the first unseen week in {over} of 21 cases. "
            f"Mean remaining sales bias decomposed into {volume:+,.0f} from admissions error at the "
            f"prefix ticket value and {price:+,.0f} from the realized difference between prefix and "
            "future value per admission. Future actuals were used for this accounting after forecasting.",
            "",
            "## Comparison",
            "",
            "| Model | Remaining admissions MAE | WAPE | Signed bias | Remaining sales MAE | WAPE | Signed bias |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for model in METHODS:
        a, s = (score[model, measure, "pooled", None] for measure in MEASURES)
        lines.append(
            f"| {model} | {a['mae']:,.0f} | {a['wape']:.1%} | {a['signed_bias']:+,.0f} | "
            f"{s['mae']:,.0f} | {s['wape']:.1%} | {s['signed_bias']:+,.0f} |"
        )
    lines.extend(
        [
            "",
            "## Remaining-admissions MAE by cutoff",
            "",
            "| Model | 2 observed weeks | 3 observed weeks | 4 observed weeks |",
            "|---|---:|---:|---:|",
        ]
    )
    for model in METHODS:
        values = [score[model, admission, "observed_weeks", n]["mae"] for n in CUTOFFS]
        lines.append(f"| {model} | " + " | ".join(f"{x:,.0f}" for x in values) + " |")
    lines.extend(
        [
            "",
            "## Concentration and subgroup checks",
            "",
            "| Outcome | Largest contributor | Share | Second contributor | Combined share |",
            "|---|---|---:|---|---:|",
        ]
    )
    for measure, ranked in leaders.items():
        first, second = ranked[:2]
        lines.append(
            f"| {measure.replace('_', ' ')} | {first['source_title']} | "
            f"{first['absolute_error_share']:.1%} | {second['source_title']} | "
            f"{first['absolute_error_share'] + second['absolute_error_share']:.1%} |"
        )
    best = min(
        ADAPTIVE, key=lambda model: score[model, admission, "pooled", None]["mae"]
    )
    lines.extend(
        [
            "",
            f"The lowest adaptive pooled admissions MAE came from `{best}`.",
            "",
            "| Group | Cases | Original admissions MAE | Adaptive admissions MAE |",
            "|---|---:|---:|---:|",
        ]
    )
    for group in ("revenue_band", "decline_band"):
        levels = sorted({r["level"] for r in whole if r["group"] == group})
        for level in levels:
            original, adaptive = (
                score[model, admission, group, level] for model in (REFERENCE, best)
            )
            lines.append(
                f"| {level} | {original['count']} | {original['mae']:,.0f} | {adaptive['mae']:,.0f} |"
            )
    lines.extend(
        [
            "",
            "### Per-film remaining-admissions MAE over the three cutoffs",
            "",
            "| Film | Original geometric | Persistence | Adaptive | Shrinkage | Neighbours |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for film in leaders[admission]:
        values = [
            score[model, admission, "release_id", film["release_id"]]["mae"]
            for model in (REFERENCE, "persistence", *ADAPTIVE)
        ]
        lines.append(
            f"| {film['source_title']} | "
            + " | ".join(f"{x:,.0f}" for x in values)
            + " |"
        )
    lines.extend(
        [
            "",
            "### Sensitivity to the largest original contributors",
            "",
            "| Excluded films | Original admissions MAE | Best adaptive admissions MAE |",
            "|---|---:|---:|",
        ]
    )
    for removed in (0, 1, 2):
        values = {
            r["model"]: r["mae"]
            for r in sensitivity
            if r["measure"] == admission and r["removed_original_top_films"] == removed
        }
        lines.append(f"| {removed} | {values[REFERENCE]:,.0f} | {values[best]:,.0f} |")
    lines.extend(["", "## Decision", ""])
    for model, result in candidates.items():
        unmet = [key for key, passed in result["checks"].items() if not passed]
        disposition = (
            ", ".join(key.replace("_", " ") for key in unmet) if unmet else "none"
        )
        lines.append(
            f"- `{model}` reduced pooled remaining-admissions MAE by "
            f"{result['relative_admissions_mae_reduction']:.1%}, "
            f"and improved {result['improved_films']} of seven films. Unmet screens are {disposition}."
        )
    lines.extend(
        [
            "",
            (
                "**Recommend advancing to a separately authorized Bayesian feasibility study.** "
                "The adaptive signal passed the predefined screen and still needs independent confirmation."
                if advances
                else "**Recommend closing the forecasting feasibility sprint with negative findings.** "
                "Bayesian modelling remains NO-GO under the predefined screen."
            ),
            "",
            "The pooled last-week anchor isolates the effect of using the most recent level while "
            "holding the historical decay rate fixed. It was excluded from advancement screening. "
            "The grouped metrics, signed errors and cutoff diagnostics are available locally. "
            "No operational or independent test accuracy is established.",
            "",
            "[Grouped metrics and diagnostics](comparison.json) · [Per-film signed errors](per_film_errors.parquet)",
        ]
    )
    (output / "diagnostic_report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return advances


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    spec_hash = sha256(SPEC)
    releases, groups, integrity = load_partitions(DATASET, ARCHIVE)
    frozen = json.loads((ORIGINAL / "frozen_gate.json").read_bytes())
    recomputed = gate(releases, integrity, sha256(PROTOCOL))
    if (
        frozen != json.loads(json.dumps(recomputed, default=str))
        or frozen["decision"] != "GO"
    ):
        raise ValueError("The original frozen protocol or validation partition changed")
    weekly, totals, rates = collect(releases, groups, frozen)
    audit = audit_original(weekly, totals)
    args.output.mkdir(parents=True, exist_ok=False)
    advances = comparison_report(args.output, weekly, totals, rates, audit)
    write_json(
        args.output / "artifact_manifest.json",
        dict(
            experiment_spec_sha256=spec_hash,
            implementation_sha256=sha256(Path(__file__)),
            original_m3_manifest_sha256=sha256(ORIGINAL / "artifact_manifest.json"),
            input=integrity,
            outputs={p.name: sha256(p) for p in sorted(args.output.iterdir())},
        ),
    )
    print(
        f"M3.1 complete. Adaptive methods passing the screen: {advances}. Test locked."
    )


if __name__ == "__main__":
    main()
