import json
from datetime import date

import pytest

from race_tracker.config import PROFILE_PATH
from race_tracker.profile import (
    age_group, age_on, bmi, default_profile, effective_max_hr, hr_zones, is_blank, load_profile,
    save_profile, validate_profile,
)
from tests.conftest import TODAY


def test_sample_profile_is_valid():
    profile, warnings = load_profile(PROFILE_PATH, TODAY)
    assert warnings == [] and not is_blank(profile)


def test_missing_profile_is_created(tmp_path):
    path = tmp_path / "data" / "profile.json"
    profile, warnings = load_profile(path, TODAY)
    assert is_blank(profile) and warnings == [] and json.loads(path.read_text()) == profile


def test_partial_profile_is_filled(tmp_path):
    path = tmp_path / "profile.json"
    path.write_text(json.dumps({"name": "Sam", "goal_times": {"5K": "0:20:00"}}))
    profile, warnings = load_profile(path, TODAY)
    assert (profile["name"], profile["units"], warnings) == ("Sam", "miles", [])
    assert profile["goal_times"]["5K"] == "0:20:00" and profile["goal_times"]["10K"] is None


def test_bad_values_are_reset(tmp_path):
    path = tmp_path / "profile.json"
    path.write_text(json.dumps({
        "name": 5, "units": "furlongs", "weight_lb": "heavy", "date_of_birth": "never",
        "preferred_states": ["CA", "ZZ", ["x"]], "preferred_distances": None,
        "goal_times": {"5K": 1200, "10K": "fast"},
    }))
    profile, warnings = load_profile(path, TODAY)
    assert profile == {**default_profile(), "preferred_states": ["CA"]}
    assert len(warnings) == 5


@pytest.mark.parametrize("content", ["{oops", "[]", ""])
def test_corrupt_profile_is_backed_up(tmp_path, content):
    path = tmp_path / "profile.json"
    path.write_text(content)
    profile, warnings = load_profile(path, TODAY)
    [backup] = tmp_path.glob("profile.corrupt-*.json")
    assert is_blank(profile) and backup.read_text() == content and backup.name in warnings[0]


def test_save_round_trip(tmp_path):
    profile = {**default_profile(), "name": "Zoë", "weight_lb": 150.5}
    save_profile(tmp_path / "profile.json", profile)
    assert load_profile(tmp_path / "profile.json", TODAY) == (profile, [])


@pytest.mark.parametrize(
    ("field", "value", "valid"),
    [
        ("date_of_birth", "2016-12-13", True), ("date_of_birth", "2016-12-14", False),
        ("date_of_birth", "1926-12-13", True), ("date_of_birth", "1925-12-13", False),
        ("date_of_birth", "2027-01-01", False),
        ("weight_lb", 60, True), ("weight_lb", 59.9, False), ("weight_lb", 501, False),
        ("resting_hr", 30, True), ("resting_hr", 29, False), ("resting_hr", 121, False),
        ("max_hr", 230, True), ("max_hr", 119, False), ("max_hr", 231, False),
        ("height_in", 12, False),
    ],
)
def test_ranges(field, value, valid):
    assert (field not in validate_profile({**default_profile(), field: value}, TODAY)) == valid


def test_goal_and_heart_rate_rules():
    profile = default_profile()
    profile["goal_times"]["5K"] = "24:30"
    assert "h:mm:ss" in validate_profile(profile, TODAY)["goal_times.5K"]
    profile = {**default_profile(), "resting_hr": 120, "max_hr": 120}
    assert "resting_hr" in validate_profile(profile, TODAY)


def test_computed_values():
    profile = {**default_profile(), "date_of_birth": "1986-12-14", "sex": "Male",
               "height_ft": 5, "height_in": 10, "weight_lb": 168}
    assert age_on(date(1986, 12, 14), TODAY) == 39 and age_group(profile, TODAY) == "M35-39"
    assert age_group({**profile, "sex": "Prefer not to say"}, TODAY) == "35-39"
    assert bmi(profile) == pytest.approx(24.1, abs=0.05)
    assert effective_max_hr(profile, TODAY) == 181
    assert effective_max_hr({**profile, "max_hr": 190}, TODAY) == 190
    assert hr_zones(180)[0]["Beats per minute"] == "90-108"
    assert bmi(default_profile()) is None and age_group(default_profile(), TODAY) is None
