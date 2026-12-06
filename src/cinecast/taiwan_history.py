"""Build the local Taiwan published-week dataset from already archived files."""

import argparse
import csv
import hashlib
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict, deque
from datetime import date, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

VERSION = "v1"
SELECTION_PROTOCOL = "docs/TAIWAN_M13.md"
WEEK = timedelta(days=7)
DAY = timedelta(days=1)
METRICS = ("admissions", "ticket_sales_amount")
CUMULATIVE = tuple(f"cumulative_{metric}" for metric in METRICS)
WINDOW = 12
TARGET = 50
MINIMUM = 30


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def release_key(title, released):
    normalized = "".join(unicodedata.normalize("NFKC", title).split()).casefold()
    return normalized, released


def release_id(key):
    return "tw-" + hashlib.sha256(f"{key[0]}\0{key[1]}".encode()).hexdigest()


def day(value):
    return date(*map(int, re.split(r"[-/]", value.strip())))


def monday(value):
    return value - value.weekday() * DAY


def number(value):
    return int(value.strip().replace(",", ""))


def read_rows(path):
    if path.suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            for row in reader:
                yield reader.line_num, row
        return
    with zipfile.ZipFile(path) as workbook:
        strings = [
            "".join(text.text or "" for text in node.findall(".//{*}t"))
            for node in ET.fromstring(workbook.read("xl/sharedStrings.xml"))
        ]
        sheet = ET.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
    rows = sheet.findall(".//{*}sheetData/{*}row")

    def cells(row):
        values = {}
        for cell in row:
            column = re.match("[A-Z]+", cell.attrib["r"]).group()
            value = cell.findtext("{*}v", "")
            values[column] = strings[int(value)] if cell.get("t") == "s" else value
        return values

    header = cells(rows[0])
    for row in rows[1:]:
        values = cells(row)
        yield (
            int(row.attrib["r"]),
            {name: values.get(col, "") for col, name in header.items()},
        )


def load_archive(root):
    weekly_manifest = root / "weekly-provenance.json"
    companion_manifest = root / "archive-provenance.json"
    reports = json.loads(weekly_manifest.read_bytes())["records"]
    companion = {r["file"]: r for r in json.loads(companion_manifest.read_bytes())}
    primary, mirror, issues, periods = [], [], [], set()

    def load(path, start, end, expected, target):
        if sha256(root / path) != expected:
            raise ValueError(f"Raw archive hash mismatch: {path}")
        for line, fields in read_rows(root / path):
            title = (fields.get("中文片名") or "").strip()
            try:
                if not title:
                    raise ValueError("missing_title")
                released = day(fields["上映日期"])
                period_start = start or day(fields["統計起始日"])
                if period_start.weekday():
                    raise ValueError("non_monday_start")
                row = dict(
                    key=release_key(title, released),
                    source_title=title,
                    production_country=(fields.get("國別地區") or "").strip(),
                    period_start=period_start,
                    period_end=end or period_start + 6 * DAY,
                    source_file=path,
                    source_line=line,
                    cumulative_admissions=number(
                        fields.get("累計銷售票數", fields.get("累計票數"))
                    ),
                    cumulative_ticket_sales_amount=number(
                        fields.get("累計銷售金額", fields.get("累計金額"))
                    ),
                )
                if start:
                    row.update(
                        admissions=number(fields["銷售票數"]),
                        ticket_sales_amount=number(fields["銷售金額"]),
                    )
                target.append(row)
            except (ValueError, TypeError, AttributeError) as error:
                issues.append(
                    dict(source_file=path, source_line=line, reason=str(error))
                )

    for report in reports:
        left, right = report["period"].split("-")
        start, end = (date.fromisoformat(value) for value in (left, right))
        if start.weekday() or end - start != 6 * DAY or not report["original_url"]:
            issues.append(
                dict(source_file=report["file"], reason="invalid_period_or_origin")
            )
            continue
        periods.add(start)
        load(report["file"], start, end, report["sha256"], primary)
    load("emma.csv", None, None, companion["emma.csv"]["sha256"], mirror)
    return primary, mirror, issues, periods, reports


def observation_key(row):
    return row["key"], row["period_start"]


def deduplicate(rows, metrics):
    groups = defaultdict(list)
    for row in rows:
        groups[observation_key(row)].append(row)
    accepted, conflicts, exact = {}, {}, 0
    for key, group in groups.items():
        distinct = {tuple(row[metric] for metric in metrics) for row in group}
        if len(distinct) > 1:
            conflicts[key] = group
        else:
            accepted[key] = min(
                group, key=lambda row: (row["source_file"], row["source_line"])
            )
            exact += len(group) - 1
    return accepted, conflicts, exact


def reconciliation_delta(previous, current):
    return tuple(
        current[total] - previous[total] - current[metric]
        for metric, total in zip(METRICS, CUMULATIVE, strict=True)
    )


def balance(row):
    return {
        metric: row[total] - row[metric]
        for metric, total in zip(METRICS, CUMULATIVE, strict=True)
    }


def crosscheck(primary, mirror):
    main, main_conflicts, main_exact = deduplicate(primary, METRICS + CUMULATIVE)
    companion, companion_conflicts, mirror_exact = deduplicate(mirror, CUMULATIVE)
    disputed = defaultdict(set)
    failures = []
    adjacent = matches = overlap = overlap_conflicts = 0
    for key in main_conflicts:
        disputed[key].add("conflicting_weekly_duplicates")
    for key, row in main.items():
        if (
            row["period_end"] < row["key"][1]
            or min(*(row[m] for m in METRICS), *balance(row).values()) < 0
        ):
            disputed[key].add("invalid_dates_or_negative_measures")
        mirror_row = companion.get(key)
        if key in companion_conflicts:
            disputed[key].add("conflicting_mirror_duplicates")
        if mirror_row:
            overlap += 1
            if any(mirror_row[m] != row[m] for m in CUMULATIVE):
                overlap_conflicts += 1
                disputed[key].add("mirror_cumulative_conflict")
        previous_key = key[0], key[1] - WEEK
        previous = main.get(previous_key)
        if previous is None:
            continue
        adjacent += 1
        delta = reconciliation_delta(previous, row)
        if delta == (0, 0):
            matches += 1
            continue
        disputed[key].add("adjacent_cumulative_mismatch")
        previous_mirror = companion.get(previous_key)
        mirror_agreement = all(
            reference and all(reference[m] == source[m] for m in CUMULATIVE)
            for reference, source in ((previous_mirror, previous), (mirror_row, row))
        )
        failures.append(
            dict(
                release_id=release_id(key[0]),
                period_start=key[1],
                previous_period_start=previous_key[1],
                source_file=row["source_file"],
                source_line=row["source_line"],
                previous_source_file=previous["source_file"],
                previous_source_line=previous["source_line"],
                admissions_residual=delta[0],
                sales_residual=delta[1],
                admissions_declined=row[CUMULATIVE[0]] < previous[CUMULATIVE[0]],
                sales_declined=row[CUMULATIVE[1]] < previous[CUMULATIVE[1]],
                both_totals_match_mirror=mirror_agreement,
            )
        )
    quality = dict(
        adjacent_pairs=adjacent,
        reconciled_pairs=matches,
        failed_pairs=len(failures),
        failed_admissions_only=sum(f["sales_residual"] == 0 for f in failures),
        failed_sales_only=sum(f["admissions_residual"] == 0 for f in failures),
        failed_both=sum(
            all(f[m] for m in ("admissions_residual", "sales_residual"))
            for f in failures
        ),
        failed_with_cumulative_decline=sum(
            f["sales_declined"] or f["admissions_declined"] for f in failures
        ),
        failed_both_totals_match_mirror=sum(
            f["both_totals_match_mirror"] for f in failures
        ),
        matched_mirror_keys=overlap,
        conflicting_mirror_totals=overlap_conflicts,
        exact_weekly_duplicate_rows=main_exact,
        exact_mirror_duplicate_rows=mirror_exact,
        conflicting_weekly_duplicate_keys=len(main_conflicts),
        conflicting_mirror_duplicate_keys=len(companion_conflicts),
    )
    return main, companion, disputed, failures, quality


def earliest_window(rows, prohibited):
    run = []
    for row in rows:
        if observation_key(row) in prohibited:
            run = []
            continue
        if run and row["period_start"] - run[-1]["period_start"] != WEEK:
            run = []
        run.append(row)
        if len(run) == WINDOW:
            return run
    return []


def revenue_band(amount):
    if amount < 1_000_000:
        return "under_1m"
    if amount < 10_000_000:
        return "1m_to_under_10m"
    return "10m_or_more"


def select(windows):
    strata = defaultdict(deque)
    for key in sorted(windows, key=lambda key: (key[1], release_id(key))):
        band = revenue_band(windows[key][0]["ticket_sales_amount"])
        strata[key[1].year, band].append(key)
    selected = []
    while len(selected) < TARGET and strata:
        for stratum in sorted(strata):
            selected.append(strata[stratum].popleft())
            if not strata[stratum]:
                del strata[stratum]
            if len(selected) == TARGET:
                break
    return selected


def split_by_release(keys):
    ordered = sorted(keys, key=lambda key: (key[1], release_id(key)))
    if len(ordered) < 5:
        return dict.fromkeys(ordered, "train")
    validation = ordered[len(ordered) * 3 // 5][1]
    test = ordered[len(ordered) * 4 // 5][1]
    if validation >= test:
        raise ValueError("Release-date ties prevent three chronological splits")
    return {
        key: "train"
        if key[1] < validation
        else "validation"
        if key[1] < test
        else "test"
        for key in ordered
    }


def cutoff_tables(panel):
    """Isolate outcomes from predictors and use only admitted prefixes."""
    if len(panel) != WINDOW:
        raise ValueError("Cutoff scenarios require a complete 12-week selected window")
    features, labels = [], []
    for observed in (2, 3, 4):
        prior, future = panel[:observed], panel[observed:]
        last = prior[-1]
        keys = dict(
            release_id=last["release_id"], split=last["split"], observed_weeks=observed
        )
        features.append(
            dict(
                **keys,
                observation_period_end=last["period_end"],
                operational_cutoff_at=None,
                last_published_week_index=last["published_week_index"],
                last_release_week_index=last["release_week_index"],
                **{f"observed_{m}": sum(row[m] for row in prior) for m in METRICS},
                **{f"last_week_{m}": last[m] for m in METRICS},
            )
        )
        labels.append(
            dict(
                **keys,
                target_start=future[0]["period_start"],
                target_end=future[-1]["period_end"],
                **{f"remaining_{m}": sum(row[m] for row in future) for m in METRICS},
            )
        )
    return features, labels


def candidate_windows(primary, mirror, main, disputed):
    countries = defaultdict(set)
    for row in primary + mirror:
        countries[row["key"]].add(row["production_country"])
    series = defaultdict(list)
    for row in sorted(main.values(), key=lambda row: row["period_start"]):
        series[row["key"]].append(row)
    windows, decisions, missing = {}, {}, []
    for key, country_tags in sorted(countries.items()):
        rows = series[key]
        periods = {row["period_start"] for row in rows}
        gaps = []
        if rows:
            first, last = min(periods), max(periods)
            gaps = [
                first + offset * WEEK
                for offset in range((last - first) // WEEK)
                if first + offset * WEEK not in periods
            ]
            missing.extend(
                dict(release_id=release_id(key), period_start=period) for period in gaps
            )
        reasons = []
        # Source report country tags provide the production-country proxy.
        primary_tags = {row["production_country"] for row in rows}
        tags = primary_tags or country_tags
        if not all("美國" in tag for tag in tags):
            reasons.append("outside_consistent_us_production_scope")
        if not rows:
            reasons.append("no_reported_weekly_observations")
        elif len(rows) < WINDOW:
            reasons.append("fewer_than_12_reported_rows")
        window = earliest_window(rows, disputed)
        if len(rows) >= WINDOW and not window:
            reasons.append("no_12_week_clean_contiguous_block")
        if not reasons:
            windows[key] = window
        decisions[key] = dict(
            release_id=release_id(key),
            normalized_local_title=key[0],
            taiwan_release_date=key[1],
            country_tags=sorted(tags),
            weekly_rows=len(rows),
            missing_internal_periods=len(gaps),
            quarantined_periods=sum(observation_key(row) in disputed for row in rows),
            reasons=reasons,
        )
    return windows, series, decisions, missing


def selected_panel(key, window, series, split, disputed, mirror):
    first = series[0]
    first_balance = balance(first) if observation_key(first) not in disputed else None
    positions = {
        row["period_start"]: position for position, row in enumerate(series, 1)
    }
    selected_balance = balance(window[0])
    baseline_key = key, window[0]["period_start"] - WEEK
    return [
        dict(
            **{name: value for name, value in row.items() if name != "key"},
            release_id=release_id(key),
            taiwan_release_date=key[1],
            split=split,
            published_week_index=positions[row["period_start"]],
            selected_week_index=index,
            release_week_index=(row["period_start"] - monday(key[1])) // WEEK + 1,
            first_archived_period_start=first["period_start"],
            first_archived_period_source_file=first["source_file"],
            first_archived_period_source_line=first["source_line"],
            mirror_source_line=mirror.get(observation_key(row), {}).get("source_line"),
            preceding_selected_balance_observed=(
                baseline_key[1] in positions and baseline_key not in disputed
            ),
            **{f"preceding_selected_{m}": selected_balance[m] for m in METRICS},
            **{
                f"preceding_first_archived_{m}": first_balance[m]
                if first_balance
                else None
                for m in METRICS
            },
        )
        for index, row in enumerate(window, 1)
    ]


def write_json(path, value):
    path.write_text(
        json.dumps(value, default=str, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def write_parquet(path, rows):
    table = pa.Table.from_pylist(rows)
    if "operational_cutoff_at" in table.column_names:
        column = table.column_names.index("operational_cutoff_at")
        table = table.set_column(
            column,
            "operational_cutoff_at",
            pa.nulls(len(table), pa.timestamp("us", tz="Asia/Taipei")),
        )
    if "release_id" in table.column_names:
        table = table.replace_schema_metadata(
            {
                "cinecast_version": VERSION,
                "market": "TW",
                "period_timezone": "Asia/Taipei",
            }
        )
    pq.write_table(table, path)
    if not pq.read_table(path).equals(table, check_metadata=True):
        raise ValueError(f"Parquet round-trip mismatch: {path}")


def build(root, output):
    primary, mirror, issues, periods, reports = load_archive(root)
    main, companion, disputed, failures, quality = crosscheck(primary, mirror)
    windows, series, decisions, missing = candidate_windows(
        primary, mirror, main, disputed
    )
    selected = select(windows)
    splits = split_by_release(selected)
    panel, features, labels = [], [], []
    for key in sorted(selected, key=lambda key: (key[1], release_id(key))):
        block = selected_panel(
            key, windows[key], series[key], splits[key], disputed, companion
        )
        panel.extend(block)
        observations, outcomes = cutoff_tables(block)
        features.extend(observations)
        labels.extend(outcomes)
        decisions[key].update(
            split=splits[key],
            band=revenue_band(block[0]["ticket_sales_amount"]),
            selected_start=block[0]["period_start"],
            selected_end=block[-1]["period_end"],
        )
    if len({(row["release_id"], row["period_start"]) for row in panel}) != len(panel):
        raise ValueError("Duplicate release-period in selected panel")
    for key, decision in decisions.items():
        if key in windows and key not in splits:
            decision["reasons"].append("eligible_outside_50_release_limit")
    release_summary = dict(
        eligible_releases=len(windows),
        selected_releases=len(selected),
        accepted_observations=len(panel),
        acceptance="GO" if len(selected) >= MINIMUM else "NO-GO",
        modelling="NO-GO",
        release_year=dict(sorted(Counter(key[1].year for key in selected).items())),
        revenue_bands=dict(Counter(decisions[key]["band"] for key in selected)),
        split_counts=dict(Counter(splits.values())),
        split_release_ranges={
            split: [min(released), max(released)]
            for split in ("train", "validation", "test")
            if (released := [key[1] for key in selected if splits[key] == split])
        },
        exclusion_reasons=dict(
            Counter(reason for row in decisions.values() for reason in row["reasons"])
        ),
        excluded_release_keys=len(decisions) - len(selected),
        us_scope_exclusion_reasons=dict(
            Counter(
                reason
                for row in decisions.values()
                if "outside_consistent_us_production_scope" not in row["reasons"]
                for reason in row["reasons"]
            )
        ),
        genre="unknown",
    )
    quality.update(
        parsed_weekly_rows=len(primary),
        parsed_mirror_rows=len(mirror),
        parse_or_source_issues=len(issues),
        source_report_weeks=len(periods),
        missing_source_report_periods=[
            min(periods) + index * WEEK
            for index in range((max(periods) - min(periods)) // WEEK + 1)
            if min(periods) + index * WEEK not in periods
        ],
        missing_internal_release_periods=len(missing),
        quarantined_keys=len(disputed),
        accepted_adjacent_pairs=len(panel) - len(selected),
        accepted_missing_periods=0,
        selected_first_archived_blocks=sum(
            windows[key][0]["period_start"] == series[key][0]["period_start"]
            for key in selected
        ),
        accepted_with_observed_baseline=sum(
            row["selected_week_index"] == 1
            and row["preceding_selected_balance_observed"]
            for row in panel
        ),
        selected_first_archived_balance_unknown=sum(
            row["selected_week_index"] == 1
            and row["preceding_first_archived_admissions"] is None
            for row in panel
        ),
        failure_residual_signs=dict(
            Counter(
                f"admissions_{sign(f['admissions_residual'])}_sales_{sign(f['sales_residual'])}"
                for f in failures
            )
        ),
        failure_source_formats=dict(
            Counter(Path(f["source_file"]).suffix.lstrip(".") for f in failures)
        ),
    )
    primary_by_key, mirror_by_key = group_sources(primary, mirror)
    quarantine = [
        dict(
            release_id=release_id(key[0]),
            period_start=key[1],
            reasons=sorted(reasons),
            weekly_source_refs=[
                [row["source_file"], row["source_line"]] for row in primary_by_key[key]
            ],
            mirror_source_refs=[
                [row["source_file"], row["source_line"]] for row in mirror_by_key[key]
            ],
        )
        for key, reasons in sorted(disputed.items())
    ]
    output.mkdir(parents=True, exist_ok=False)
    write_parquet(output / "weekly_outcomes.parquet", panel)
    write_parquet(output / "cutoff_predictors.parquet", features)
    write_parquet(output / "cutoff_labels.parquet", labels)
    write_json(
        output / "cohort_selection.json",
        dict(summary=release_summary, releases=list(decisions.values())),
    )
    write_json(
        output / "data_quality.json",
        dict(
            summary=quality,
            failures=failures,
            quarantine=quarantine,
            parse_issues=issues,
            missing_internal_periods=missing,
        ),
    )
    manifest = dict(
        version=VERSION,
        dataset="National box office statistics (94224)",
        providers=["Taiwan Ministry of Culture", "Taiwan Film Institute / TFAI"],
        license="https://data.gov.tw/en/license",
        catalogue="https://data.gov.tw/en/datasets/94224",
        market="TW",
        timezone="Asia/Taipei",
        monetary_basis="Reported theatrical ticket sales in local currency; tax basis unverified",
        origin_server_bytes_verified=False,
        historical_availability_verified=False,
        selection_protocol=SELECTION_PROTOCOL,
        builder_sha256=sha256(Path(__file__)),
        input_manifests={
            name: sha256(root / name)
            for name in ("weekly-provenance.json", "archive-provenance.json")
        },
        source_reports=reports,
        cumulative_mirror=next(
            row
            for row in json.loads((root / "archive-provenance.json").read_bytes())
            if row["file"] == "emma.csv"
        ),
        outputs={path.name: sha256(path) for path in sorted(output.iterdir())},
    )
    write_json(output / "provenance.json", manifest)
    return dict(cohort=release_summary, quality=quality)


def group_sources(primary, mirror):
    weekly, cumulative = defaultdict(list), defaultdict(list)
    for rows, groups in ((primary, weekly), (mirror, cumulative)):
        for row in rows:
            groups[observation_key(row)].append(row)
    return weekly, cumulative


def sign(value):
    return {1: "positive", 0: "zero", -1: "negative"}[(value > 0) - (value < 0)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive", type=Path, default=Path("data/raw/taiwan_m12_archives")
    )
    parser.add_argument(
        "--output", type=Path, default=Path(f"data/processed/taiwan_m13/{VERSION}")
    )
    args = parser.parse_args()
    print(json.dumps(build(args.archive, args.output), default=str, indent=2))


if __name__ == "__main__":
    main()
