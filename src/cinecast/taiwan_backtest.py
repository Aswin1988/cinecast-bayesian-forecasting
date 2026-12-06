"""Produce the local, test-locked Taiwan exploratory and baseline reports."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from cinecast.taiwan_baselines import (
    CUTOFFS,
    MODELS,
    WEEKS,
    Release,
    eligible_training,
    fit_curve,
    fit_median_ratio,
    forecast,
    metrics,
    observed_prefix,
)
from cinecast.taiwan_history import sha256

DATASET = Path("data/processed/taiwan_m13/v1")
ARCHIVE = Path("data/raw/taiwan_m12_archives")
PROTOCOL = Path("docs/TAIWAN_BACKTEST_PROTOCOL.md")
OUTPUT = Path("reports/taiwan_m2_m3/v1")
MEASURES = ("admissions", "ticket_sales_amount")


def load_partitions(dataset, archive):
    manifest_path = dataset / "provenance.json"
    manifest = json.loads(manifest_path.read_bytes())
    if manifest["version"] != "v1" or manifest["historical_availability_verified"]:
        raise ValueError("Unexpected dataset version or availability contract")
    for directory, files in (
        (dataset, manifest["outputs"]),
        (archive, manifest["input_manifests"]),
    ):
        for name, digest in files.items():
            if sha256(directory / name) != digest:
                raise ValueError(f"M1.3 provenance mismatch for {name}")
    for item in manifest["source_reports"] + [manifest["cumulative_mirror"]]:
        if sha256(archive / item["file"]) != item["sha256"]:
            raise ValueError(f"Archive content changed: {item['file']}")

    path = dataset / "weekly_outcomes.parquet"
    # The Parquet footer count and hashes cover the snapshot without exposing test outcomes.
    if pq.read_metadata(path).num_rows != 408:
        raise ValueError("Unexpected accepted dataset row count")
    groups = defaultdict(list)
    for split in ("train", "validation"):
        rows = pq.read_table(path, filters=[("split", "=", split)]).to_pylist()
        for row in rows:
            groups[row["release_id"]].append(row)
    releases, ordered_groups = [], {}
    for release_id, group in sorted(groups.items()):
        rows = sorted(group, key=lambda row: row["selected_week_index"])
        if (
            [r["selected_week_index"] for r in rows] != list(range(1, WEEKS + 1))
            or len({r["split"] for r in rows}) != 1
            or len({r["taiwan_release_date"] for r in rows}) != 1
            or len({r["preceding_selected_admissions"] for r in rows}) != 1
            or len({r["preceding_selected_ticket_sales_amount"] for r in rows}) != 1
        ):
            raise ValueError(f"Invalid release layout: {release_id}")
        for index, row in enumerate(rows):
            if (
                row["period_start"].weekday() != 0
                or (row["period_end"] - row["period_start"]).days != 6
                or row["period_end"] < row["taiwan_release_date"]
                or min(row[m] for m in MEASURES) < 0
            ):
                raise ValueError(f"Invalid report period or measure: {release_id}")
            if index and (
                (row["period_end"] - rows[index - 1]["period_end"]).days != 7
                or any(
                    row[k] != rows[index - 1][k] + 1
                    for k in ("published_week_index", "release_week_index")
                )
            ):
                raise ValueError(f"Discontinuous report sequence: {release_id}")
        for measure in MEASURES:
            balance = rows[0][f"preceding_selected_{measure}"]
            if balance < 0:
                raise ValueError(f"Invalid preceding cumulative balance: {release_id}")
            for row in rows:
                balance += row[measure]
                if balance != row[f"cumulative_{measure}"]:
                    raise ValueError(f"Unreconciled cumulative series: {release_id}")
        releases.append(
            Release(
                release_id,
                rows[0]["split"],
                tuple(row["period_end"] for row in rows),
                np.array([row["admissions"] for row in rows], dtype=float),
                np.array([row["ticket_sales_amount"] for row in rows], dtype=float),
                rows[0]["preceding_selected_admissions"],
            )
        )
        ordered_groups[release_id] = rows
    if Counter(r.split for r in releases) != {"train": 20, "validation": 7}:
        raise ValueError("Unexpected development partition membership")
    dates = {
        split: [
            rows[0]["taiwan_release_date"]
            for rows in groups.values()
            if rows[0]["split"] == split
        ]
        for split in ("train", "validation")
    }
    if max(dates["train"]) >= min(dates["validation"]):
        raise ValueError("Development release-date boundaries overlap")
    return (
        releases,
        ordered_groups,
        dict(
            provenance_sha256=sha256(manifest_path),
            weekly_outcomes_sha256=manifest["outputs"]["weekly_outcomes.parquet"],
            weekly_sources_verified=len(manifest["source_reports"]),
            archive_input_manifests_verified=len(manifest["input_manifests"]),
            test_rows_read=0,
            historical_availability_verified=False,
            original_server_bytes_verified=manifest["origin_server_bytes_verified"],
        ),
    )


def quantiles(values):
    return dict(
        zip(
            ("min", "p25", "median", "p75", "max"),
            map(float, np.quantile(values, [0, 0.25, 0.5, 0.75, 1])),
            strict=True,
        )
    )


def explore(training, groups, output, integrity):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    results = {}
    plot_weeks = np.arange(1, WEEKS + 1)
    selected_groups = [groups[r.release_id] for r in training]
    tail_first = 8
    for row_index, (field, title) in enumerate(
        zip(MEASURES, ("Admissions", "Ticket sales"), strict=True)
    ):
        data = np.array([[row[field] for row in group] for group in selected_groups])
        totals = data.sum(axis=1)
        shares = data[totals > 0] / totals[totals > 0, None]
        earlier = data[:, :-1]
        changes = (data[:, 1:][earlier > 0] - earlier[earlier > 0]) / earlier[
            earlier > 0
        ]
        peaks = np.argmax(data, axis=1) + 1
        level = axes[row_index, 0]
        norm = axes[row_index, 1]
        level.plot(plot_weeks, data.T, color="#245170", alpha=0.30)
        level.set_yscale("symlog", linthresh=1)
        level.set_ylabel(title)
        level.set_title(f"Individual {title.lower()}")
        norm.plot(plot_weeks, shares.T * 100, color="#245170", alpha=0.22)
        q25, median, q75 = np.quantile(shares * 100, [0.25, 0.5, 0.75], axis=0)
        norm.fill_between(
            plot_weeks,
            q25,
            q75,
            color="#8AB7CF",
            alpha=0.45,
            label="Interquartile range",
        )
        norm.plot(plot_weeks, median, color="#103C55", linewidth=2, label="Median")
        norm.set_ylabel("Share of selected-window total (%)")
        norm.set_title(f"Normalized {title.lower()}")
        for axis in (level, norm):
            axis.set_xlabel("Selected reporting week")
            axis.set_xticks(plot_weeks)
            axis.grid(axis="y", alpha=0.2)
        if row_index == 0:
            norm.legend(frameon=False)
        results[field] = dict(
            weekly=quantiles(data),
            preceding_selected_balance=quantiles(
                [g[0][f"preceding_selected_{field}"] for g in selected_groups]
            ),
            cumulative_at_selected_end=quantiles(
                [g[-1][f"cumulative_{field}"] for g in selected_groups]
            ),
            consecutive_fractional_change=quantiles(changes),
            fraction_increasing=float(np.mean(changes > 0)),
            peak_selected_week=dict(sorted(Counter(map(int, peaks)).items())),
            peak_published_week=dict(
                sorted(
                    Counter(
                        g[i - 1]["published_week_index"]
                        for g, i in zip(selected_groups, peaks, strict=True)
                    ).items()
                )
            ),
            peak_release_week=dict(
                sorted(
                    Counter(
                        g[i - 1]["release_week_index"]
                        for g, i in zip(selected_groups, peaks, strict=True)
                    ).items()
                )
            ),
            tail_share_weeks_9_to_12=quantiles(shares[:, tail_first:].sum(axis=1)),
            median_weekly_share=list(map(float, median / 100)),
        )
    fig.savefig(output / "training_demand_curves.png", dpi=160)
    plt.close(fig)
    training_rows = [row for group in selected_groups for row in group]
    positive = [row for row in training_rows if row["admissions"] > 0]
    values = [r["ticket_sales_amount"] / r["admissions"] for r in positive]
    log_sales = np.log1p([r["ticket_sales_amount"] for r in training_rows])
    low, high = np.quantile(log_sales, [0.25, 0.75])
    spread = high - low
    flagged = [
        {
            k: row[k]
            for k in (
                "release_id",
                "source_title",
                "period_start",
                "selected_week_index",
                *MEASURES,
            )
        }
        for row, value in zip(training_rows, log_sales, strict=True)
        if value < low - 1.5 * spread or value > high + 1.5 * spread
    ]
    ratios = quantiles(values)
    summary = dict(
        integrity=integrity,
        releases=len(training),
        rows=len(training_rows),
        measures=results,
        sales_per_admission=ratios,
        sales_outliers=flagged,
        sales_per_admission_by_selected_week={
            week: quantiles(
                [
                    r["ticket_sales_amount"] / r["admissions"]
                    for r in positive
                    if r["selected_week_index"] == week
                ]
            )
            for week in range(1, WEEKS + 1)
        },
        zero_admission_weeks=len(training_rows) - len(positive),
        nonzero_sales_with_zero_admissions=sum(
            r["admissions"] == 0 and r["ticket_sales_amount"] > 0 for r in training_rows
        ),
        starts_after_first_published=sum(
            g[0]["published_week_index"] > 1 for g in selected_groups
        ),
    )
    write_json(output / "exploratory_summary.json", summary)
    lines = [
        "# M2 training-cohort exploratory report",
        "",
        f"**M2 GO.** This report covers {len(training)} training releases and "
        f"{len(training_rows)} published weekly rows. The M1.3 snapshot and local source hashes matched.",
        "",
        "| Measure | Weekly median (IQR) | Median preceding balance | Median cumulative at block end | "
        "Median adjacent change | Median weeks 9–12 share |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for field, item in results.items():
        weekly = item["weekly"]
        lines.append(
            f"| {field.replace('_', ' ')} | {weekly['median']:,.0f} "
            f"({weekly['p25']:,.0f}–{weekly['p75']:,.0f}) | "
            f"{item['preceding_selected_balance']['median']:,.0f} | "
            f"{item['cumulative_at_selected_end']['median']:,.0f} | "
            f"{item['consecutive_fractional_change']['median']:.1%} | "
            f"{item['tail_share_weeks_9_to_12']['median']:.1%} |"
        )
    for field, item in results.items():
        first = item["peak_selected_week"].get(1, 0)
        lines.extend(
            [
                "",
                f"{first} of {len(training)} training releases peaked in selected week 1 for "
                f"{field.replace('_', ' ')}. "
                f"{item['fraction_increasing']:.1%} of defined adjacent changes were increases. "
                "Tied peaks use the earliest occurrence.",
            ]
        )
    lines.extend(
        [
            "",
            f"Weekly sales per admission had a median of {ratios['median']:,.2f} source-currency "
            f"units (IQR {ratios['p25']:,.2f}–{ratios['p75']:,.2f}). "
            f"{len(training_rows) - len(positive)} zero-admission rows were excluded from that ratio. "
            f"A log-sales Tukey screen flagged {len(flagged)} weekly rows. "
            "The screen retains flagged values and reports their source titles in the local summary.",
            "",
            f"{summary['starts_after_first_published']} training blocks begin after the first archived "
            "published week. These blocks can miss earlier peaks and exclude releases without a sustained "
            "clean run. Later weeks and endpoint cumulative balances describe the selected cohort and "
            "window. Original published and release-week positions are retained in the summary. "
            "Full-window normalization is descriptive and is isolated from validation predictors.",
            "",
            "[Training demand curves](training_demand_curves.png) · [Detailed summary](exploratory_summary.json)",
        ]
    )
    (output / "exploratory_report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def write_json(path, value):
    path.write_text(
        json.dumps(value, default=str, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def gate(releases, integrity, protocol_hash):
    training = [r for r in releases if r.split == "train"]
    validation = [r for r in releases if r.split == "validation"]
    cases = []
    for release in validation:
        for weeks in CUTOFFS:
            cutoff = release.dates[weeks - 1]
            allowed = eligible_training(training, cutoff)
            prefix = observed_prefix(release, weeks)
            cases.append(
                dict(
                    release_id=release.release_id,
                    observed_weeks=weeks,
                    observation_period_end=cutoff,
                    operational_cutoff_at=None,
                    eligible_training_ids=[r.release_id for r in allowed],
                    latest_eligible_training_outcome_end=max(
                        (r.dates[-1] for r in allowed), default=None
                    ),
                    ready=bool(
                        allowed
                        and prefix.admissions.sum() > 0
                        and any(r.admissions[:weeks].sum() > 0 for r in allowed)
                    ),
                )
            )
    accepted = len(cases) == 21 and all(case["ready"] for case in cases)
    return dict(
        decision="GO" if accepted else "NO-GO",
        scope="retrospective_period_end_ordering",
        protocol_sha256=protocol_hash,
        integrity=integrity,
        cases=cases,
    )


def evaluate(releases, groups, frozen):
    by_id = {r.release_id: r for r in releases}
    cache, diagnostics, weekly, remaining, failures = {}, [], [], [], []
    for case in frozen["cases"]:
        release = by_id[case["release_id"]]
        observed = case["observed_weeks"]
        prefix = observed_prefix(release, observed)
        train_ids = tuple(case["eligible_training_ids"])
        training = tuple(by_id[release_id] for release_id in train_ids)
        if release.split != "validation" or any(
            r.split != "train" or r.dates[-1] >= release.dates[observed - 1]
            for r in training
        ):
            raise ValueError(
                "Fitting requires a validation prefix and strictly earlier train outcomes"
            )
        actuals = (release.admissions[observed:], release.sales[observed:])
        for model in MODELS:
            cache_key = model, train_ids, observed if model == "median_ratio" else None
            if cache_key not in cache:
                fit = (
                    fit_median_ratio(training, observed)
                    if model == "median_ratio"
                    else fit_curve(model, training)
                )
                index = len(diagnostics) + 1
                diagnostics.append(
                    dict(
                        fit_id=index,
                        model=model,
                        eligible_train_ids=train_ids,
                        observed_weeks=cache_key[2],
                        status=fit.status,
                        accepted=fit.accepted,
                        parameters=fit.parameters,
                        jacobian_ratio=fit.jacobian_ratio,
                    )
                )
                cache[cache_key] = fit, index
            fit, index = cache[cache_key]
            keys = dict(
                release_id=release.release_id,
                observed_weeks=observed,
                model=model,
                fit_id=index,
                observation_period_end=release.dates[observed - 1],
                operational_cutoff_at=None,
            )
            try:
                predictions = forecast(fit, prefix)
            except (ValueError, RuntimeError, FloatingPointError) as error:
                failures.append(dict(**keys, reason=str(error)))
                continue
            for measure, predicted, actual in zip(
                MEASURES, predictions, actuals, strict=True
            ):
                remaining.append(
                    dict(
                        **keys,
                        measure=measure,
                        actual=float(actual.sum()),
                        forecast=float(predicted.sum()),
                        signed_error=float((predicted - actual).sum()),
                        **{
                            f"weekly_{key}": value
                            for key, value in metrics(predicted, actual).items()
                        },
                    )
                )
                for horizon, (estimate, truth, row) in enumerate(
                    zip(
                        predicted,
                        actual,
                        groups[release.release_id][observed:],
                        strict=True,
                    ),
                    1,
                ):
                    weekly.append(
                        dict(
                            **keys,
                            measure=measure,
                            horizon=horizon,
                            period_start=row["period_start"],
                            period_end=row["period_end"],
                            selected_week_index=row["selected_week_index"],
                            published_week_index=row["published_week_index"],
                            release_week_index=row["release_week_index"],
                            forecast=float(estimate),
                            actual=float(truth),
                            signed_error=float(estimate - truth),
                        )
                    )
    return weekly, remaining, diagnostics, failures


def summarize(weekly, remaining):
    summary = []
    for model in MODELS:
        for cutoff in (*CUTOFFS, None):
            for target, rows in (("weekly", weekly), ("remaining", remaining)):
                for measure in MEASURES:
                    matching = [
                        row
                        for row in rows
                        if row["model"] == model
                        and row["measure"] == measure
                        and (cutoff is None or row["observed_weeks"] == cutoff)
                    ]
                    summary.append(
                        dict(
                            model=model,
                            observed_weeks=cutoff,
                            target=target,
                            measure=measure,
                            count=len(matching),
                            **metrics(
                                [r["forecast"] for r in matching],
                                [r["actual"] for r in matching],
                            ),
                        )
                    )
    primary = [
        row
        for row in summary
        if row["observed_weeks"] is None
        and row["target"] == "remaining"
        and row["measure"] == "admissions"
        and row["count"] == 21
    ]
    winner = min(primary, key=lambda row: row["mae"])["model"] if primary else None
    return summary, winner


def report_validation(output, frozen, results):
    import pyarrow as pa

    weekly, remaining, diagnostics, failures = results
    summary, winner = summarize(weekly, remaining)
    write_json(
        output / "validation_summary.json",
        dict(
            m3_decision="GO" if winner else "NO-GO",
            selected_baseline=winner,
            test_evaluation="locked",
            m4_bayesian_modelling="NO-GO",
            metrics=summary,
        ),
    )
    write_json(
        output / "fit_diagnostics.json",
        dict(fits=diagnostics, unavailable_forecasts=failures),
    )
    for name, rows in (
        ("validation_weekly", weekly),
        ("validation_per_film", remaining),
    ):
        if rows:
            table = pa.Table.from_pylist(rows)
            index = table.column_names.index("operational_cutoff_at")
            table = table.set_column(
                index,
                "operational_cutoff_at",
                pa.nulls(len(table), pa.timestamp("us", tz="Asia/Taipei")),
            )
            pq.write_table(table, output / f"{name}.parquet")
    counts = [len(case["eligible_training_ids"]) for case in frozen["cases"]]
    lines = [
        "# M3 statistical baseline validation",
        "",
        f"**Retrospective fitting GO.** Eligible training sets ranged from {min(counts)} to "
        f"{max(counts)} releases across {len(counts)} validation cases. "
        "Every eligible outcome window ended strictly before the corresponding period-end cutoff.",
        "",
        f"**M3 {'GO' if winner else 'NO-GO'}.** "
        + (
            f"The frozen selection rule chose `{winner}` on remaining admissions MAE."
            if winner
            else "No candidate covered every validation case."
        ),
        "",
        "| Model | Target | Measure | Count | MAE | RMSE | WAPE | Signed bias |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in summary:
        if row["observed_weeks"] is not None:
            continue
        values = [
            ("—" if row[key] is None else format(row[key], spec))
            for key, spec in (
                ("mae", ",.2f"),
                ("rmse", ",.2f"),
                ("wape", ".1%"),
                ("signed_bias", "+,.2f"),
            )
        ]
        lines.append(
            f"| {row['model']} | {row['target']} | {row['measure'].replace('_', ' ')} | "
            f"{row['count']} | " + " | ".join(values) + " |"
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
    for model in MODELS:
        by_cutoff = [
            row
            for row in summary
            if row["model"] == model
            and row["observed_weeks"] is not None
            and row["target"] == "remaining"
            and row["measure"] == "admissions"
        ]
        cells = [
            f"{row['mae']:,.2f} ({row['count']}/7)" if row["count"] else "—"
            for row in by_cutoff
        ]
        lines.append(f"| {model} | " + " | ".join(cells) + " |")
    failed_fits = Counter(
        (item["model"], item["status"]) for item in diagnostics if not item["accepted"]
    )
    lines.extend(
        [
            "",
            "## Diagnostics",
            "",
            f"{len(diagnostics)} distinct fits were attempted and {len(failures)} "
            "validation forecasts were unavailable.",
        ]
    )
    for (model, reason), count in sorted(failed_fits.items()):
        lines.append(f"- {model} had {count} fits with status `{reason}`.")
    lines.extend(
        [
            "",
            "The JSON comparison includes both targets and measures at each cutoff. The forecast files "
            "contain weekly and per-film errors. Pooled metrics reuse releases across cutoff scenarios. "
            "Model-family selection used validation outcomes only. M4 remains NO-GO and the test "
            "partition stays locked. These results measure retrospective period-end scenarios.",
            "",
            "[Full cutoff metrics](validation_summary.json) · [Fit diagnostics](fit_diagnostics.json)",
        ]
    )
    (output / "validation_report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return winner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("explore", "validate"))
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    releases, groups, integrity = load_partitions(DATASET, ARCHIVE)
    frozen = gate(releases, integrity, sha256(PROTOCOL))
    gate_path = args.output / "frozen_gate.json"
    if args.phase == "explore":
        args.output.mkdir(parents=True, exist_ok=False)
        explore(
            [r for r in releases if r.split == "train"], groups, args.output, integrity
        )
        write_json(gate_path, frozen)
        print(f"M2 GO. Retrospective fitting {frozen['decision']}. Test locked.")
        return
    if json.loads(gate_path.read_bytes()) != json.loads(
        json.dumps(frozen, default=str)
    ):
        raise ValueError("The frozen protocol, eligibility or inputs changed")
    if frozen["decision"] != "GO":
        raise ValueError("Retrospective fitting gate is closed")
    if (args.output / "validation_summary.json").exists():
        raise FileExistsError(
            "Validation artifacts already exist. Use a fresh output directory."
        )
    winner = report_validation(args.output, frozen, evaluate(releases, groups, frozen))
    write_json(
        args.output / "artifact_manifest.json",
        dict(
            version="v1",
            input=integrity,
            protocol_sha256=frozen["protocol_sha256"],
            implementation_sha256={
                path.name: sha256(path)
                for path in (
                    Path(__file__),
                    Path(__file__).with_name("taiwan_baselines.py"),
                )
            },
            outputs={p.name: sha256(p) for p in sorted(args.output.iterdir())},
        ),
    )
    print(f"M3 {'GO' if winner else 'NO-GO'}. Selected {winner}. Test locked.")


if __name__ == "__main__":
    main()
