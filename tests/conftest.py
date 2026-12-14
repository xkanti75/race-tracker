import csv
from datetime import date

import pytest

from race_tracker.config import DISTANCE_MILES, EVENT_COLUMNS, RACE_COLUMNS

TODAY = date(2026, 12, 13)

RACE = {
    "date": "2025-01-05", "race_name": "Test 5K", "distance": "5K", "location": "Oakland CA",
    "finish_time": "25:00", "overall_place": "10", "age_group_place": "2", "weather": "Cool",
    "temp_f": "50", "course_type": "Flat", "notes": "Fine",
}
EVENT = {
    "event_name": "Test Event", "date": "2027-03-07", "distance": "5K", "city": "Oakland",
    "state": "CA", "registration_deadline": "2027-03-01", "price": "40", "course_type": "Flat",
    "elevation_gain_ft": "10", "registration_status": "Open", "registered": "No",
    "url": "https://example.com", "description": "Nice",
}
assert list(RACE) == RACE_COLUMNS and list(EVENT) == EVENT_COLUMNS and len(DISTANCE_MILES) == 4


@pytest.fixture
def write_csv(tmp_path):
    """Write rows built from a template, with per-row overrides."""

    def write(template, *overrides, name="my_races.csv"):
        path = tmp_path / name
        with path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(template))
            writer.writeheader()
            writer.writerows({**template, **override} for override in overrides)
        return path

    return write


@pytest.fixture
def races(write_csv):
    from race_tracker.data_loader import load_races

    def build(*overrides):
        result = load_races(write_csv(RACE, *overrides), TODAY)
        assert not result.errors and not result.warnings, result
        return result.df

    return build


@pytest.fixture
def events(write_csv):
    from race_tracker.data_loader import load_events

    def build(*overrides):
        result = load_events(write_csv(EVENT, *overrides, name="upcoming_events.csv"), TODAY)
        assert not result.errors and not result.warnings, result
        return result.df

    return build
