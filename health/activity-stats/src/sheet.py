"""Reads the activity-log Google Sheet and validates it into Session rows."""

import math
import re
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import quote

import google.auth
from google.auth.transport.requests import AuthorizedSession

SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
VALUES_URL = "https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values/{a1}"

# Row 1 is headers; data starts on row 2.
FIRST_DATA_ROW = 2

# Columns are found by header name with any unit in brackets dropped, so
# "DURATION (HH:MM:SS)" is "duration". Only these are read: anything else on the
# tab is never published.
REQUIRED_HEADERS = {"date", "activity", "duration"}
OPTIONAL_HEADERS = {"distance"}

# Sheets' date serial epoch: serial 1 is 1899-12-31, so day 0 is the 30th.
SERIAL_EPOCH = date(1899, 12, 30)
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DURATION = re.compile(r"^(\d{1,2}):([0-5]\d):([0-5]\d)$")
SECONDS_PER_DAY = 86400


@dataclass(frozen=True)
class Session:
    row: int
    date: date
    # Lower-cased, as on the sheet's "activity types" tab.
    activity: str
    seconds: int
    distance_km: float | None = None


class SheetError(Exception):
    """The sheet's shape is wrong (not just a bad row), so the run should fail."""


def fetch_rows(sheet_id, tab, session=None):
    """
    Returns every row of the tab, header row first. Uses ADC with the read-only
    Sheets scope: the runtime SA only needs Viewer on the sheet itself.
    SERIAL_NUMBER so dates and durations don't depend on the sheet's locale.
    """
    if session is None:
        credentials, _ = google.auth.default(scopes=SCOPES)
        session = AuthorizedSession(credentials)

    a1 = "'{}'".format(tab.replace("'", "''"))
    r = session.get(
        VALUES_URL.format(sheet_id=sheet_id, a1=quote(a1, safe="")),
        params={"valueRenderOption": "UNFORMATTED_VALUE", "dateTimeRenderOption": "SERIAL_NUMBER"},
        timeout=30,
    )
    r.raise_for_status()
    return r.json().get("values", [])


def parse_rows(values):
    """
    Validates raw rows (header row first) into Sessions. A row with no date and
    no activity is skipped quietly; any other bad row is skipped and recorded in
    warnings. A bad header row raises SheetError.
    """
    if not values:
        raise SheetError("sheet is empty: expected a header row")
    columns = _header_columns(values[0])

    sessions, warnings = [], []
    for offset, raw in enumerate(values[1:]):
        row = FIRST_DATA_ROW + offset

        def cell(name, raw=raw):
            index = columns.get(name)
            return raw[index] if index is not None and index < len(raw) else ""

        raw_date, raw_activity = cell("date"), cell("activity")
        if _blank(raw_date) and _blank(raw_activity):
            continue

        day = _parse_date(raw_date)
        seconds = _parse_duration(cell("duration"))
        if day is None or _blank(raw_activity) or seconds is None:
            bad = "date" if day is None else "activity" if _blank(raw_activity) else "duration"
            warnings.append({"row": row, "reason": f"missing or invalid {bad}, row skipped"})
            continue

        distance = None
        raw_distance = cell("distance")
        if not _blank(raw_distance) and str(raw_distance).strip().lower() != "n/a":
            distance = _parse_distance(raw_distance)
            if distance is None:
                warnings.append({"row": row, "reason": f"invalid distance {raw_distance!r}, ignored"})

        activity = " ".join(str(raw_activity).split()).lower()
        sessions.append(Session(row, day, activity, seconds, distance))

    return sessions, warnings


def _header_columns(header_row):
    columns = {}
    for index, raw in enumerate(header_row):
        name = re.sub(r"\(.*?\)", "", str(raw)).strip().lower()
        if name not in REQUIRED_HEADERS | OPTIONAL_HEADERS:
            continue
        if name in columns:
            raise SheetError(f"duplicate {name!r} column in header row")
        columns[name] = index

    missing = REQUIRED_HEADERS - columns.keys()
    if missing:
        raise SheetError(f"header row is missing {sorted(missing)}")
    return columns


def _blank(value):
    return value is None or (isinstance(value, str) and not value.strip())


def _parse_date(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return SERIAL_EPOCH + timedelta(days=int(value)) if value >= 1 else None
    if isinstance(value, str) and ISO_DATE.match(value.strip()):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            return None
    return None


def _parse_duration(value):
    """Whole seconds, from a time cell (a fraction of a day) or "HH:MM:SS" text."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        seconds = round(value * SECONDS_PER_DAY) if 0 < value < 1 else 0
    else:
        match = DURATION.match(str(value).strip())
        if not match:
            return None
        hours, minutes, secs = (int(part) for part in match.groups())
        seconds = hours * 3600 + minutes * 60 + secs
    return seconds if 0 < seconds < SECONDS_PER_DAY else None


def _parse_distance(value):
    if isinstance(value, bool):
        return None
    try:
        km = float(value)
    except (TypeError, ValueError):
        return None
    return km if math.isfinite(km) and km > 0 else None
