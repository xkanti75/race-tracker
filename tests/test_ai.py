"""Checks on what is sent to the AI and what is accepted back. No real requests."""

import json

import pytest

from race_tracker import ai
from race_tracker.ai import (
    AIError, EventAdvice, EventPick, Pattern, RaceAnalysis, advise_events, analyze_races,
    event_payload, race_payload, supporting_races,
)
from race_tracker.metrics import personal_records
from race_tracker.profile import default_profile
from race_tracker.suggestions import suggest_events
from tests.conftest import TODAY

PROFILE = {
    **default_profile(), "name": "Secret Name", "date_of_birth": "1986-06-14", "sex": "Male",
    "weight_lb": 168, "resting_hr": 56, "weekly_mileage": 20, "preferred_distances": ["5K"],
}


@pytest.fixture
def reply(monkeypatch):
    """Make the AI return a fixed answer, and record each request."""

    def set_reply(answer):
        calls = []
        monkeypatch.setattr(ai, "ask", lambda *request: calls.append(request) or answer)
        return calls

    return set_reply


@pytest.fixture
def two_events(events, races):
    records = personal_records(races({}), TODAY)
    df = events({"event_name": "A"}, {"event_name": "B", "price": "", "date": "2027-04-04"})
    return event_payload(suggest_events(df, records, PROFILE), PROFILE, TODAY)


def test_payload_leaves_out_private_details(races, two_events):
    payload = race_payload(races({"temp_f": ""}), PROFILE, TODAY)
    assert payload["runner"] == {"age": 40, "weekly_miles": 20, "goal_times": {}}
    assert payload["races"][0]["temp_f"] is None and payload["races"][0]["pace"] == "8:03 /mi"
    for sent in (json.dumps(payload, allow_nan=False), json.dumps(two_events, allow_nan=False)):
        for private in ("Secret Name", "1986", "Male", "168", "56"):
            assert private not in sent


def test_event_payload_uses_app_numbers(two_events):
    first, second = two_events["events"]
    assert (first["event_id"], first["name"], first["weeks_away"]) == (1, "A", 12)
    assert first["current_pr"] == "25:00" and second["fee_usd"] is None


def test_analysis_sends_the_payload(races, reply):
    answer = RaceAnalysis(summary="s", patterns=[], next_step="n")
    calls = reply(answer)
    payload = race_payload(races({}), PROFILE, TODAY)
    assert analyze_races(payload) is answer
    [(instructions, data, answer_type)] = calls
    assert "race log" in instructions and json.loads(data) == payload
    assert answer_type is RaceAnalysis


def test_unknown_and_repeated_picks_are_dropped(two_events, reply):
    picks = [EventPick(event_id=n, why="w", watch_out="o") for n in (2, 99, 2, 1)]
    reply(EventAdvice(summary="s", picks=picks))
    assert [pick.event_id for pick in advise_events(two_events).picks] == [2, 1]
    reply(EventAdvice(summary="s", picks=picks[1:2]))
    with pytest.raises(AIError, match="did not pick"):
        advise_events(two_events)


def test_supporting_races_ignore_unknown_ids(races):
    payload = race_payload(races({}), PROFILE, TODAY)
    found = supporting_races(Pattern(title="t", detail="d", race_ids=[1, 7, 1]), payload)
    assert [race["name"] for race in found] == ["Test 5K"]


def test_answers_are_cleaned_of_markdown():
    pattern = Pattern(title="**Heat** slows you", detail="- First\n- *Second*  point", race_ids=[])
    assert (pattern.title, pattern.detail) == ("Heat slows you", "First Second point")
