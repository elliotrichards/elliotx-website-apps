from datetime import UTC, date, datetime

import pytest

from activity import activity_export
from sheet import SheetError, parse_rows

HEADER = ["DATE", "ACTIVITY", "DURATION (HH:MM:SS)", "DISTANCE (KM)"]


def test_parses_text_and_serial_cells():
    sessions, warnings = parse_rows(
        [HEADER, ["2026-12-05", "Walking", "00:39:47", 3.7], [46361, "strength training", 600 / 86400, "n/a"]]
    )
    assert warnings == []
    assert [(s.date, s.activity, s.seconds, s.distance_km) for s in sessions] == [
        (date(2026, 12, 5), "walking", 2387, 3.7),
        (date(2026, 12, 5), "strength training", 600, None),
    ]


def test_bad_rows_warn_and_blank_rows_are_quiet():
    sessions, warnings = parse_rows(
        [
            HEADER,
            [],
            ["soon", "walking", "00:10:00"],
            ["2027-01-01", "walking", ""],
            ["2027-01-01", "yoga", "00:10:00", "x"],
        ]
    )
    assert [s.activity for s in sessions] == ["yoga"]
    assert [w["row"] for w in warnings] == [3, 4, 5]


def test_missing_header_fails():
    with pytest.raises(SheetError):
        parse_rows([["DATE", "ACTIVITY"]])


def test_other_columns_are_never_published():
    sessions, _ = parse_rows([[*HEADER, "WEIGHT (KG)"], ["2027-01-01", "meditation", "00:15:00", "n/a", "99"]])
    export = activity_export(sessions, datetime(2027, 1, 1, tzinfo=UTC))
    assert set(export["sessions"][0]) == {"date", "activity", "seconds", "distanceKm"}
