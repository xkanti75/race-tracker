"""AI tests use a fake client, so they need no key and cost nothing."""

import json
from types import SimpleNamespace

import httpx2
import openai
import pytest

from race_tracker import ai, config
from race_tracker.ai import (
    AIError, EventAdvice, EventPick, Pattern, RaceAnalysis, advise_events, analyze_races,
    event_payload, race_names, race_payload,
)
from race_tracker.metrics import personal_records
from race_tracker.profile import default_profile
from race_tracker.suggestions import suggest_events
from tests.conftest import TODAY

PROFILE = {
    **default_profile(), "name": "Secret Name", "date_of_birth": "1986-06-14", "sex": "Male",
    "weight_lb": 168, "resting_hr": 56, "weekly_mileage": 20, "preferred_distances": ["5K"],
}


def fake_client(answer=None, error=None):
    calls = []

    def parse(**request):
        calls.append(request)
        if error:
            raise error
        return SimpleNamespace(output_parsed=answer)

    return SimpleNamespace(responses=SimpleNamespace(parse=parse), calls=calls)


def status_error(kind, status):
    response = httpx2.Response(status, request=httpx2.Request("POST", "https://example.com"))
    return kind("Incorrect key sk-secret", response=response, body=None)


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


def test_request_is_not_stored(races):
    answer = RaceAnalysis(summary="s", patterns=[], next_step="n")
    client = fake_client(answer)
    assert analyze_races(race_payload(races({}), PROFILE, TODAY), client) is answer
    [request] = client.calls
    assert request["store"] is False and request["text_format"] is RaceAnalysis


def test_unknown_and_repeated_picks_are_dropped(two_events):
    picks = [EventPick(event_id=n, why="w", watch_out="o") for n in (2, 99, 2, 1)]
    advice = advise_events(two_events, fake_client(EventAdvice(summary="s", picks=picks)))
    assert [pick.event_id for pick in advice.picks] == [2, 1]
    with pytest.raises(AIError, match="did not pick"):
        advise_events(two_events, fake_client(EventAdvice(summary="s", picks=picks[1:2])))


def test_race_names_ignore_unknown_ids(races):
    payload = race_payload(races({}), PROFILE, TODAY)
    assert race_names(Pattern(title="t", detail="d", race_ids=[1, 7, 1]), payload) == ["Test 5K (2025)"]


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (status_error(openai.AuthenticationError, 401), "did not accept the API key"),
        (status_error(openai.RateLimitError, 429), "out of credit"),
        (status_error(openai.NotFoundError, 404), "OPENAI_MODEL"),
        (status_error(openai.InternalServerError, 500), "could not complete"),
        (openai.APITimeoutError(request=httpx2.Request("POST", "https://example.com")), "Could not reach"),
        (None, "usable answer"),
    ],
)
def test_errors_are_friendly_and_hide_the_key(two_events, error, message):
    with pytest.raises(AIError, match=message) as caught:
        advise_events(two_events, fake_client(error=error))
    assert "sk-secret" not in str(caught.value)


def test_settings_come_from_environment_then_dotenv(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ENV_PATH", tmp_path / ".env")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    assert not ai.has_api_key() and ai.ai_model() == config.DEFAULT_AI_MODEL
    (tmp_path / ".env").write_text("OPENAI_API_KEY=from-file\nOPENAI_MODEL=\n")
    assert config.setting("OPENAI_API_KEY") == "from-file"
    assert ai.ai_model() == config.DEFAULT_AI_MODEL
    monkeypatch.setenv("OPENAI_API_KEY", "from-shell")
    assert config.setting("OPENAI_API_KEY") == "from-shell"
