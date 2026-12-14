"""Calculations on past races: PRs, improvement, insights and predictions."""

from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from race_tracker.config import COURSE_TYPES, DISTANCE_MILES, DISTANCES
from race_tracker.formatting import format_time, join_words, to_unit_pace, unit_label

TEMP_BANDS = ["Under 50°F", "50 to 60°F", "Over 60°F"]


@dataclass(frozen=True)
class PersonalRecord:
    index: int  # row in the races table
    distance: str
    seconds: int
    pace: float  # seconds per mile
    race_name: str
    date: date
    age_months: int
    improvement: int | None  # None when there was no earlier race


def months_between(start: date, end: date) -> int:
    """Whole calendar months from start to end."""
    return (end.year - start.year) * 12 + end.month - start.month - (end.day < start.day)


def personal_records(races: pd.DataFrame, today: date) -> dict[str, PersonalRecord]:
    """Fastest race per distance. A tied time counts from the first time it was run."""
    records = {}
    for distance in DISTANCES:
        runs = races[races["distance"] == distance]
        if runs.empty:
            continue
        best = runs.sort_values(["finish_seconds", "date"], kind="stable").iloc[0]
        earlier = runs.loc[runs["date"] < best["date"], "finish_seconds"]
        records[distance] = PersonalRecord(
            index=int(best.name),
            distance=distance,
            seconds=int(best["finish_seconds"]),
            pace=float(best["pace"]),
            race_name=best["race_name"],
            date=best["date"].date(),
            age_months=months_between(best["date"].date(), today),
            improvement=None if earlier.empty else int(earlier.min() - best["finish_seconds"]),
        )
    return records


def rank_by_age(records: dict[str, PersonalRecord]) -> list[str]:
    """Distances ordered from the oldest PR to the newest."""
    return sorted(records, key=lambda distance: records[distance].date)


def next_race(events: pd.DataFrame, today: date) -> pd.Series | None:
    """The earliest event the runner has signed up for, including one today."""
    if events.empty:
        return None
    booked = events[events["registered"].astype(bool) & (events["date"] >= pd.Timestamp(today))]
    return None if booked.empty else booked.sort_values("date").iloc[0]


def riegel(seconds: float, from_distance: str, to_distance: str) -> float:
    """Riegel's formula: T2 = T1 x (D2 / D1) ^ 1.06."""
    return seconds * (DISTANCE_MILES[to_distance] / DISTANCE_MILES[from_distance]) ** 1.06


def predict_finish(
    distance: str, records: dict[str, PersonalRecord]
) -> tuple[float, PersonalRecord] | None:
    """Predict from the PR at the other distance closest in miles."""
    others = [other for other in records if other != distance]
    if not others:
        return None
    closest = min(others, key=lambda d: abs(DISTANCE_MILES[d] - DISTANCE_MILES[distance]))
    return riegel(records[closest].seconds, closest, distance), records[closest]


# --- Progress page -----------------------------------------------------------


def pace_vs_average(races: pd.DataFrame) -> pd.DataFrame:
    """Add each race's pace minus the runner's average at that distance.

    A distance with one race is left out: it always equals its own average, which
    would pull every comparison toward zero.
    """
    groups = races.groupby("distance")["pace"]
    result = races[groups.transform("size") >= 2].copy()
    result["vs_average"] = result["pace"] - groups.transform("mean")
    return result


def pace_by_course(races: pd.DataFrame, distance: str) -> pd.DataFrame:
    runs = races[races["distance"] == distance]
    table = runs.groupby("course_type")["pace"].agg(pace="mean", races="size")
    return table.reindex([course for course in COURSE_TYPES if course in table.index])


def pace_by_temperature(races: pd.DataFrame) -> pd.DataFrame:
    """Average seconds per mile versus the runner's average, for each temperature band."""
    runs = pace_vs_average(races).dropna(subset=["temp_f"])
    temp = runs["temp_f"].astype(float)
    band = np.select([temp < 50, temp <= 60], TEMP_BANDS[:2], default=TEMP_BANDS[2])
    table = runs.groupby(band)["vs_average"].agg(difference="mean", races="size")
    return table.reindex([name for name in TEMP_BANDS if name in table.index])


def insights(races: pd.DataFrame, units: str) -> list[str]:
    """One or two plain sentences about the races given."""
    unit = unit_label(units)
    sentences = []

    changes = {"improved": [], "slowed": []}
    for distance in DISTANCES:
        runs = races[races["distance"] == distance].sort_values("date", kind="stable")
        if len(runs) < 2:
            continue
        change = to_unit_pace(runs["pace"].iloc[0] - runs["pace"].iloc[-1], units)
        if round(change):
            kind = "improved" if change > 0 else "slowed"
            changes[kind].append(f"{format_time(change)} /{unit} at {distance}")
    clauses = [f"{verb} by {join_words(parts)}" for verb, parts in changes.items() if parts]
    if clauses:
        sentences.append(
            f"From your first race to your latest, your pace {', but '.join(clauses)}."
        )

    compared = pace_vs_average(races)
    by_course = compared.groupby("course_type")["vs_average"].mean()
    if len(by_course) >= 2:
        gap = to_unit_pace(by_course.max(), units)
        if round(gap) > 0:
            sentences.append(
                f"{by_course.idxmax()} courses were your slowest, averaging {format_time(gap)} "
                f"/{unit} slower than your average at the same distance."
            )
    return sentences
