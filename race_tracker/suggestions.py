"""Event filtering and rule-based suggestions."""

from collections import Counter
from dataclasses import dataclass
from datetime import date

import pandas as pd

from race_tracker.config import FAST_COURSES, OPEN_STATUSES, US_STATES
from race_tracker.formatting import format_months, join_words
from race_tracker.metrics import PersonalRecord, predict_finish, rank_by_age


@dataclass(frozen=True)
class Suggestion:
    event: pd.Series
    score: int
    reason: str
    current_pr: PersonalRecord | None
    prediction: tuple[float, PersonalRecord] | None  # seconds, and the PR it came from


def visible_events(events: pd.DataFrame, today: date) -> pd.DataFrame:
    """Future events whose deadline has not passed, plus any the runner has entered."""
    if events.empty:
        return events
    now = pd.Timestamp(today)
    can_run = events["registered"].astype(bool) | (events["registration_deadline"] >= now)
    return events[(events["date"] > now) & can_run]


def filter_events(
    events: pd.DataFrame,
    today: date,
    distances: list[str],
    months_ahead: int,
    max_fee: float | None,
    open_only: bool,
    states: list[str] | None,
) -> pd.DataFrame:
    """Apply the sidebar filters. An event with no listed fee passes the fee filter."""
    if events.empty:
        return events
    keep = events["distance"].isin(distances)
    keep &= events["date"] <= pd.Timestamp(today) + pd.DateOffset(months=months_ahead)
    if max_fee is not None:
        keep &= ~(events["price"] > max_fee)
    if open_only:
        keep &= events["registration_status"].isin(OPEN_STATUSES)
    if states is not None:
        keep &= events["state"].isin(states)
    return events[keep].sort_values("date", kind="stable")


def score_event(
    event: pd.Series, records: dict[str, PersonalRecord], profile: dict
) -> tuple[int, str]:
    """Score one event and explain the rules that fired."""
    score, reasons = 0, []
    distance, course = event["distance"], event["course_type"]
    ranked = rank_by_age(records)

    for points, label, position in ((3, "oldest", 0), (2, "second oldest", 1)):
        if len(ranked) > position and ranked[position] == distance:
            score += points
            age = format_months(records[distance].age_months).lower()
            reasons.append(f"your {distance} PR is your {label} ({age})")
    if course in FAST_COURSES:
        score += 2
        reasons.append(f"the {course.lower()} course suits a fast time")
    if event["state"] in profile["preferred_states"]:
        score += 1
        reasons.append(f"{US_STATES.get(event['state'], event['state'])} is on your travel list")
    if distance in profile["preferred_distances"]:
        score += 1
        reasons.append(f"you like racing the {distance}")

    sentence = join_words(reasons)
    return score, f"{sentence[:1].upper()}{sentence[1:]}." if sentence else ""


def suggest_events(
    events: pd.DataFrame,
    records: dict[str, PersonalRecord],
    profile: dict,
    limit: int = 3,
    per_distance: int = 2,
) -> list[Suggestion]:
    """Pick the best-scoring events the runner could still enter.

    Ties go to the earlier race. At most `per_distance` picks share a distance, so one
    old PR cannot fill every card, unless there is nothing else to suggest.
    """
    if events.empty:
        return []
    eligible = events[
        events["registration_status"].isin(OPEN_STATUSES) & ~events["registered"].astype(bool)
    ]
    if profile["max_entry_fee"] is not None:
        eligible = eligible[~(eligible["price"] > profile["max_entry_fee"])]

    scored = [(event, *score_event(event, records, profile)) for _, event in eligible.iterrows()]
    scored = sorted((s for s in scored if s[1] > 0), key=lambda s: (-s[1], s[0]["date"]))

    picks, extras, used = [], [], Counter()
    for item in scored:
        distance = item[0]["distance"]
        (picks if used[distance] < per_distance else extras).append(item)
        used[distance] += 1
    chosen = (picks + extras)[:limit]

    return [
        Suggestion(
            event, score, reason,
            current_pr=records.get(event["distance"]),
            prediction=predict_finish(event["distance"], records),
        )
        for event, score, reason in sorted(chosen, key=lambda s: (-s[1], s[0]["date"]))
    ]
