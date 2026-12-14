"""Read and validate the two CSV files.

Invalid rows are skipped and reported, never raised, so one typo cannot take the
app down. Row numbers in messages match what a spreadsheet shows (the header is row 1).
"""

import csv
import io
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from race_tracker.config import (
    COURSE_TYPES, DISTANCE_MILES, DISTANCES, EVENT_COLUMNS, MAX_PACE_PER_MILE,
    MIN_PACE_PER_MILE, RACE_COLUMNS, STATUSES, US_STATES,
)
from race_tracker.formatting import format_time, parse_finish_time

_STATE_CODES = {name.lower(): code for code, name in US_STATES.items()}

RACE_OUTPUT_COLUMNS = [*RACE_COLUMNS, "finish_seconds", "miles", "pace"]


@dataclass
class LoadResult:
    """Valid rows plus anything the user should know about the file."""

    df: pd.DataFrame
    errors: list[str] = field(default_factory=list)  # the file could not be used
    warnings: list[str] = field(default_factory=list)  # some rows were skipped or changed


class RowError(ValueError):
    """A problem that makes one row unusable."""


# --- Field parsers -----------------------------------------------------------


def _text(row: dict, column: str) -> str:
    if not row[column]:
        raise RowError(f"{column} is blank")
    return row[column]


def _date(row: dict, column: str) -> date:
    value = _text(row, column)
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise RowError(f"{column} '{value}' is not a valid date (use YYYY-MM-DD)") from None


def _choice(row: dict, column: str, allowed: list[str]) -> str:
    value = " ".join(_text(row, column).split())
    for option in allowed:
        if value.lower() == option.lower():
            return option
    raise RowError(f"{column} '{value}' is not one of {', '.join(allowed)}")


def _number(row: dict, column: str, minimum: float | None = None) -> float:
    """Parse an optional number. Blank becomes NaN."""
    value = row[column]
    if not value:
        return math.nan
    try:
        number = float(value.replace("$", "").replace(",", ""))
    except ValueError:
        number = math.nan
    if not math.isfinite(number):
        raise RowError(f"{column} '{value}' is not a number")
    if minimum is not None and number < minimum:
        raise RowError(f"{column} '{value}' cannot be below {minimum:g}")
    return number


# --- Row parsers -------------------------------------------------------------


def _parse_race(row: dict, today: date) -> tuple[dict, list[str]]:
    race_date = _date(row, "date")
    if race_date > today:
        raise RowError(f"date {race_date} is in the future, so it is not a past result")
    distance = _choice(row, "distance", DISTANCES)
    finish = _text(row, "finish_time")
    seconds = parse_finish_time(finish)
    if seconds is None:
        raise RowError(f"finish_time '{finish}' is not valid (use h:mm:ss or mm:ss)")
    pace = seconds / DISTANCE_MILES[distance]
    if not MIN_PACE_PER_MILE <= pace <= MAX_PACE_PER_MILE:
        raise RowError(
            f"finish_time '{finish}' is a pace of {format_time(pace)} per mile for a "
            f"{distance}, which looks like a typo (use h:mm:ss or mm:ss)"
        )

    parsed = {
        **row,
        "date": race_date,
        "race_name": _text(row, "race_name"),
        "distance": distance,
        "course_type": _choice(row, "course_type", COURSE_TYPES),
        "temp_f": _number(row, "temp_f"),
        "finish_seconds": seconds,
        "miles": DISTANCE_MILES[distance],
        "pace": pace,
    }
    # A bad placing does not affect any calculation, so keep the race without it.
    notes = []
    for column in ("overall_place", "age_group_place"):
        try:
            number = _number(row, column, minimum=1)
            if not math.isnan(number) and number != int(number):
                raise RowError(f"{column} '{row[column]}' is not a whole number")
        except RowError as error:
            number = math.nan
            notes.append(f"{error}. The race was kept without it.")
        parsed[column] = number
    return parsed, notes


def _parse_event(row: dict, today: date) -> tuple[dict, list[str]]:
    state = _text(row, "state")
    return {
        **row,
        "event_name": _text(row, "event_name"),
        "date": _date(row, "date"),
        "distance": _choice(row, "distance", DISTANCES),
        "state": _STATE_CODES.get(state.lower(), state.upper()),
        "registration_deadline": _date(row, "registration_deadline"),
        "price": _number(row, "price", minimum=0),
        "course_type": _choice(row, "course_type", COURSE_TYPES),
        "elevation_gain_ft": _number(row, "elevation_gain_ft"),
        "registration_status": _choice(row, "registration_status", STATUSES),
        "registered": bool(row["registered"])
        and _choice(row, "registered", ["Yes", "No"]) == "Yes",
    }, []


# --- File loading ------------------------------------------------------------


def _read_rows(path: Path) -> list[list[str]]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")  # older Excel exports
    return [[cell.strip() for cell in row] for row in csv.reader(io.StringIO(text, newline=""))]


def _load(
    path: Path,
    required: list[str],
    output_columns: list[str],
    parse_row: Callable[[dict, date], tuple[dict, list[str]]],
    today: date,
) -> LoadResult:
    name = f"data/{path.name}"
    result = LoadResult(pd.DataFrame(columns=output_columns))
    try:
        rows = _read_rows(path)
    except FileNotFoundError:
        result.errors.append(f"{name} was not found. Add the file, then choose Reload data.")
        return result
    except (OSError, csv.Error) as error:
        result.errors.append(f"{name} could not be read: {error}")
        return result

    if not any(any(row) for row in rows):
        result.errors.append(f"{name} is empty. It needs a header row and at least one row of data.")
        return result

    header = [column.lower() for column in rows[0]]
    missing = [column for column in required if column not in header]
    if missing:
        result.errors.append(
            f"{name}, row 1: missing required column{'s' if len(missing) > 1 else ''} "
            f"{', '.join(missing)}."
        )
        return result

    records, seen, duplicates = [], set(), []
    for number, cells in enumerate(rows[1:], start=2):
        if not any(cells):
            continue
        if any(cells[len(header):]):
            result.warnings.append(
                f"{name}, row {number}: has more values than the header has columns. Put "
                "double quotes around any text that contains a comma. Row skipped."
            )
            continue
        cells = (cells + [""] * len(header))[: len(header)]
        if tuple(cells) in seen:
            duplicates.append(number)
            continue
        seen.add(tuple(cells))
        values = dict(zip(header, cells))
        try:
            parsed, notes = parse_row({column: values[column] for column in required}, today)
        except RowError as error:
            result.warnings.append(f"{name}, row {number}: {error}. Row skipped.")
            continue
        records.append(parsed)
        result.warnings.extend(f"{name}, row {number}: {note}" for note in notes)

    if duplicates:
        count = len(duplicates)
        result.warnings.append(
            f"{name}: dropped {count} exact duplicate row{'' if count == 1 else 's'} "
            f"(row{'' if count == 1 else 's'} {', '.join(map(str, duplicates))})."
        )
    if records:
        df = pd.DataFrame(records, columns=output_columns)
        for column in ("date", "registration_deadline"):
            if column in df:
                df[column] = pd.to_datetime(df[column])
        result.df = df.sort_values("date", kind="stable").reset_index(drop=True)
    elif not result.warnings:
        result.warnings.append(f"{name} has a header but no rows yet.")
    return result


def load_races(path: Path, today: date) -> LoadResult:
    """Load past results, oldest first."""
    return _load(path, RACE_COLUMNS, RACE_OUTPUT_COLUMNS, _parse_race, today)


def load_events(path: Path, today: date) -> LoadResult:
    """Load events, earliest first. Past events are kept here and filtered later."""
    return _load(path, EVENT_COLUMNS, EVENT_COLUMNS, _parse_event, today)
