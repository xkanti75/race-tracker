"""Runner profile: storage, validation and values computed from it."""

import copy
import json
import math
import os
from datetime import date, datetime
from pathlib import Path

from race_tracker.config import DISTANCES, SEXES, UNITS, US_STATES
from race_tracker.formatting import parse_hms

DEFAULT_PROFILE = {
    "name": "",
    "date_of_birth": None,
    "sex": "Prefer not to say",
    "height_ft": None,
    "height_in": None,
    "weight_lb": None,
    "resting_hr": None,
    "max_hr": None,  # None means 220 minus age
    "weekly_mileage": None,
    "units": "miles",
    "preferred_distances": [],
    "preferred_states": [],
    "max_entry_fee": None,  # None means no limit
    "goal_times": {distance: None for distance in DISTANCES},
}

# field: (label, minimum, maximum, unit)
_RANGES = {
    "height_ft": ("Height (feet)", 3, 8, ""),
    "height_in": ("Height (inches)", 0, 11, ""),
    "weight_lb": ("Weight", 60, 500, " lb"),
    "resting_hr": ("Resting heart rate", 30, 120, " bpm"),
    "max_hr": ("Max heart rate", 120, 230, " bpm"),
    "weekly_mileage": ("Weekly mileage", 0, 300, " miles"),
    "max_entry_fee": ("Max entry fee", 0, 10000, " USD"),
}

HR_ZONES = [("Zone 1", 50, 60), ("Zone 2", 60, 70), ("Zone 3", 70, 80),
            ("Zone 4", 80, 90), ("Zone 5", 90, 100)]

_AGE_GROUP_PREFIX = {"Female": "F", "Male": "M", "Non-binary": "NB"}


def default_profile() -> dict:
    return copy.deepcopy(DEFAULT_PROFILE)


def is_blank(profile: dict) -> bool:
    return profile == DEFAULT_PROFILE


# --- Validation --------------------------------------------------------------


def validate_profile(profile: dict, today: date) -> dict[str, str]:
    """Return problems keyed by field. Every field is optional, so blanks are fine."""
    problems = {}

    birth = profile["date_of_birth"]
    if birth is not None:
        try:
            born = date.fromisoformat(birth)
        except (TypeError, ValueError):
            problems["date_of_birth"] = "Date of birth must be a valid date (YYYY-MM-DD)."
        else:
            if born >= today:
                problems["date_of_birth"] = "Date of birth must be in the past."
            elif not 10 <= age_on(born, today) <= 100:
                problems["date_of_birth"] = "Age must be between 10 and 100."

    for key, (label, low, high, unit) in _RANGES.items():
        value = profile[key]
        if value is None:
            continue
        is_number = isinstance(value, int | float) and not isinstance(value, bool)
        if not is_number or not math.isfinite(value) or not low <= value <= high:
            problems[key] = f"{label} must be between {low} and {high}{unit}."

    if profile["resting_hr"] is not None and not {"resting_hr", "max_hr", "date_of_birth"} & set(problems):
        max_hr = effective_max_hr(profile, today)
        if max_hr is not None and profile["resting_hr"] >= max_hr:
            problems["resting_hr"] = "Resting heart rate must be lower than max heart rate."

    for distance, goal in profile["goal_times"].items():
        if goal is not None and (not isinstance(goal, str) or parse_hms(goal) is None):
            problems[f"goal_times.{distance}"] = (
                f"{distance} goal time must be in h:mm:ss format, for example 0:24:30."
            )
    return problems


def _clean(raw: dict, today: date) -> tuple[dict, list[str]]:
    """Fill gaps in a stored profile with defaults and reset anything unusable."""
    profile = default_profile()
    warnings = []
    for key in profile:
        if key in raw and key != "goal_times":
            profile[key] = raw[key]
    goals = raw.get("goal_times")
    if isinstance(goals, dict):
        profile["goal_times"].update({d: goals[d] or None for d in DISTANCES if d in goals})

    if not isinstance(profile["name"], str):
        profile["name"] = ""
    for key, allowed in (("sex", SEXES), ("units", UNITS)):
        if profile[key] not in allowed:
            warnings.append(f"data/profile.json: {key} '{profile[key]}' is not recognized.")
            profile[key] = DEFAULT_PROFILE[key]
    for key, allowed in (("preferred_distances", DISTANCES), ("preferred_states", US_STATES)):
        values = profile[key] if isinstance(profile[key], list) else []
        profile[key] = [value for value in values if isinstance(value, str) and value in allowed]

    for key, message in validate_profile(profile, today).items():
        warnings.append(f"data/profile.json: {message} The saved value was ignored.")
        if key.startswith("goal_times."):
            profile["goal_times"][key.removeprefix("goal_times.")] = None
        else:
            profile[key] = None
    return profile, warnings


# --- Storage -----------------------------------------------------------------


def save_profile(path: Path, profile: dict) -> None:
    """Write through a temporary file so a crash cannot leave half a profile."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def load_profile(path: Path, today: date) -> tuple[dict, list[str]]:
    """Load the profile, creating it with empty defaults if it is missing."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("not a JSON object")
    except FileNotFoundError:
        save_profile(path, default_profile())
        return default_profile(), []
    except ValueError:  # includes JSONDecodeError and UnicodeDecodeError
        backup = path.with_name(f"profile.corrupt-{datetime.now():%Y%m%d%H%M%S}.json")
        os.replace(path, backup)
        save_profile(path, default_profile())
        return default_profile(), [
            f"data/profile.json was not valid JSON. It was kept as data/{backup.name} "
            "and a blank profile was created."
        ]
    return _clean(raw, today)


# --- Computed values ---------------------------------------------------------


def age_on(born: date, day: date) -> int:
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


def profile_age(profile: dict, today: date) -> int | None:
    birth = profile["date_of_birth"]
    return age_on(date.fromisoformat(birth), today) if birth else None


def age_group(profile: dict, today: date) -> str | None:
    """Race age group in 5-year bands, for example M40-44."""
    age = profile_age(profile, today)
    if age is None:
        return None
    start = age // 5 * 5
    return f"{_AGE_GROUP_PREFIX.get(profile['sex'], '')}{start}-{start + 4}"


def bmi(profile: dict) -> float | None:
    if not profile["height_ft"] or not profile["weight_lb"]:
        return None
    inches = profile["height_ft"] * 12 + (profile["height_in"] or 0)
    return 703 * profile["weight_lb"] / inches**2


def effective_max_hr(profile: dict, today: date) -> int | None:
    """The saved max heart rate, or 220 minus age when none is set."""
    if profile["max_hr"] is not None:
        return round(profile["max_hr"])
    age = profile_age(profile, today)
    return None if age is None else 220 - age


def hr_zones(max_hr: int) -> list[dict]:
    return [
        {
            "Zone": name,
            "Percent of max": f"{low}-{high}%",
            "Beats per minute": f"{round(max_hr * low / 100)}-{round(max_hr * high / 100)}",
        }
        for name, low, high in HR_ZONES
    ]
