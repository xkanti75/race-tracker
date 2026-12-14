import pytest

from race_tracker.config import DISTANCES
from race_tracker.metrics import personal_records
from race_tracker.profile import default_profile
from race_tracker.suggestions import filter_events, score_event, suggest_events, visible_events
from tests.conftest import TODAY


@pytest.fixture
def records(races):
    return personal_records(
        races(
            {"date": "2023-01-08", "distance": "10K", "finish_time": "50:00"},
            {"date": "2024-01-07", "distance": "Marathon", "finish_time": "4:00:00"},
            {"date": "2025-01-05"},
        ),
        TODAY,
    )


@pytest.fixture
def profile():
    return {**default_profile(), "preferred_states": ["CA"], "preferred_distances": ["10K"],
            "max_entry_fee": 100}


def names(suggestions):
    return [suggestion.event["event_name"] for suggestion in suggestions]


def test_visible_events(events):
    df = events(
        {"event_name": "Past", "date": "2026-12-01"},
        {"event_name": "Today", "date": "2026-12-13"},
        {"event_name": "Deadline passed", "registration_deadline": "2026-12-12"},
        {"event_name": "Entered", "registration_deadline": "2026-12-12", "registered": "Yes"},
        {"event_name": "Deadline today", "registration_deadline": "2026-12-13"},
    )
    assert visible_events(df, TODAY)["event_name"].tolist() == ["Entered", "Deadline today"]


def test_filters(events):
    df = events(
        {"event_name": "Keep"}, {"event_name": "No fee", "price": ""},
        {"event_name": "Closing", "registration_status": "Closing soon"},
        {"event_name": "Pricey", "price": "101"}, {"event_name": "Far", "date": "2027-06-14"},
        {"event_name": "Waitlist", "registration_status": "Waitlist"},
        {"event_name": "Nevada", "state": "NV"}, {"event_name": "Marathon", "distance": "Marathon"},
    )
    kept = filter_events(df, TODAY, ["5K"], 6, 100, True, ["CA"])
    assert kept["event_name"].tolist() == ["Keep", "No fee", "Closing"]
    assert len(filter_events(df, TODAY, DISTANCES, 12, None, False, None)) == 8


def test_scoring_rules(events, records, profile):
    df = events(
        {"distance": "10K"}, {"distance": "Marathon", "course_type": "Net downhill", "state": "NV"},
        {"distance": "Half Marathon", "course_type": "Hilly", "state": "NV"},
    )
    scores = {row["distance"]: score_event(row, records, profile) for _, row in df.iterrows()}
    assert scores["10K"][0] == 7
    assert scores["10K"][1] == (
        "Your 10K PR is your oldest (47 months), the flat course suits a fast time, "
        "California is on your travel list and you like racing the 10K."
    )
    assert scores["Marathon"][0] == 4
    assert scores["Half Marathon"] == (0, "")


def test_exclusions(events, records, profile):
    df = events(
        {"event_name": "Closed", "registration_status": "Closed"},
        {"event_name": "Waitlist", "registration_status": "Waitlist"},
        {"event_name": "Pricey", "price": "101"}, {"event_name": "Entered", "registered": "Yes"},
        {"event_name": "Good"},
    )
    assert names(suggest_events(df, records, profile)) == ["Good"]


def test_at_most_two_per_distance_and_ties_go_to_the_earlier_race(events, records, profile):
    tens = [{"event_name": f"10K {day}", "distance": "10K", "date": f"2027-04-{day}"}
            for day in (25, 11, 18)]
    df = events(*tens, {"event_name": "5K"})
    assert names(suggest_events(df, records, profile)) == ["10K 11", "10K 18", "5K"]
    only_tens = df[df["distance"] == "10K"]
    assert names(suggest_events(only_tens, records, profile)) == ["10K 11", "10K 18", "10K 25"]


def test_no_prs_yet(events, profile):
    [suggestion] = suggest_events(events({}), {}, profile)
    assert suggestion.current_pr is None and suggestion.prediction is None
