from datetime import date

import pytest

from cinecast.taiwan_history import (
    CUMULATIVE,
    METRICS,
    WEEK,
    crosscheck,
    cutoff_tables,
    deduplicate,
    earliest_window,
    observation_key,
    release_id,
    release_key,
    split_by_release,
)


def observation(index, *, key=None, total=None):
    start = date(2019, 1, 7) + index * WEEK
    key = key or release_key("Local title", date(2019, 1, 4))
    return dict(
        key=key,
        release_id=release_id(key),
        split="train",
        period_start=start,
        period_end=start + WEEK - WEEK / 7,
        published_week_index=index + 1,
        release_week_index=index + 2,
        admissions=10,
        ticket_sales_amount=100,
        cumulative_admissions=total if total is not None else 30 + 10 * index,
        cumulative_ticket_sales_amount=300 + 100 * index,
        source_file="week.csv",
        source_line=index + 2,
    )


def test_unresolved_adjacent_changes_are_quarantined_and_not_corrected():
    rows = [observation(index) for index in range(15)]
    rows[1]["cumulative_admissions"] += 1
    main, _, disputed, failures, quality = crosscheck(rows, [])
    assert quality["reconciled_pairs"] == 12
    assert [failure["admissions_residual"] for failure in failures] == [1, -1]
    assert main[observation_key(rows[1])]["cumulative_admissions"] == 41
    assert set(disputed) == {observation_key(rows[1]), observation_key(rows[2])}
    assert earliest_window(rows, disputed) == rows[3:]
    assert earliest_window(rows[:8] + rows[9:], disputed) == []


def test_archive_conflict_rejects_the_week_even_when_both_series_parse():
    row = observation(0)
    mirror = dict(row, cumulative_ticket_sales_amount=999, source_file="mirror.csv")
    _, _, disputed, _, quality = crosscheck([row], [mirror])
    assert disputed[observation_key(row)] == {"mirror_cumulative_conflict"}
    assert quality["conflicting_mirror_totals"] == 1


def test_deduplication_keeps_different_release_dates_and_flags_conflicting_values():
    original = observation(0, key=release_key("Ａ Title", date(2018, 1, 4)))
    duplicate = dict(
        original, key=release_key("a title", date(2018, 1, 4)), source_line=3
    )
    reissue = observation(0, key=release_key("A title", date(2019, 1, 4)))
    accepted, conflicts, exact = deduplicate(
        [original, duplicate, reissue], METRICS + CUMULATIVE
    )
    assert len(accepted) == 2
    assert not conflicts
    assert exact == 1
    assert original["release_id"] != reissue["release_id"]
    duplicate["admissions"] += 1
    accepted, conflicts, _ = deduplicate(
        [original, duplicate, reissue], METRICS + CUMULATIVE
    )
    assert list(accepted.values()) == [reissue]
    assert conflicts[observation_key(original)] == [original, duplicate]


@pytest.mark.parametrize("observed", [2, 3, 4])
def test_future_rows_cannot_change_cutoff_predictors(observed):
    panel = [observation(index) for index in range(12)]
    features, labels = cutoff_tables(panel)
    changed = [dict(row) for row in panel]
    for row in changed[observed:]:
        row["admissions"] = 999
        row["ticket_sales_amount"] = 9999
        row["cumulative_ticket_sales_amount"] = 999999
    changed_features, changed_labels = cutoff_tables(changed)
    index = observed - 2
    assert changed_features[index] == features[index]
    assert changed_labels[index] != labels[index]
    assert features[index]["operational_cutoff_at"] is None
    assert (
        features[index]["observation_period_end"] == panel[observed - 1]["period_end"]
    )
    assert labels[index]["target_start"] == panel[observed]["period_start"]
    assert not any(
        "cumulative" in field or "remaining" in field for field in features[index]
    )


def test_chronological_splits_keep_release_date_ties_together():
    keys = [
        release_key(f"Title {index}", date(2019, 1, day))
        for index, day in enumerate([7, 1, 9, 2, 3, 4, 5, 6, 7, 8])
    ]
    splits = split_by_release(keys)
    assert splits[keys[0]] == splits[keys[8]]
    for earlier, later in (("train", "validation"), ("validation", "test")):
        assert max(key[1] for key in keys if splits[key] == earlier) < min(
            key[1] for key in keys if splits[key] == later
        )
