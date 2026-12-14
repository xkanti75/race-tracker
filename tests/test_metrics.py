from datetime import date

import pytest

from race_tracker.formatting import format_pace, format_time, parse_finish_time, parse_hms, plain_text
from race_tracker.metrics import (
    insights, months_between, next_race, pace_by_course, pace_by_temperature, personal_records,
    predict_finish, rank_by_age,
)
from tests.conftest import TODAY


def test_time_formats():
    assert parse_finish_time("25:00") == 1500 == parse_hms("0:25:00")
    assert parse_hms("25:00") is None and parse_finish_time("0:00") is None
    assert format_time(1500) == "25:00" and format_time(3661) == "1:01:01"
    assert format_time(59.7) == "1:00"
    assert format_pace(480, "miles") == "8:00 /mi" and format_pace(480, "kilometers") == "4:58 /km"


def test_months_between():
    assert months_between(date(2025, 1, 31), date(2025, 2, 28)) == 0
    assert months_between(date(2024, 3, 10), TODAY) == 33


def test_personal_records(races):
    df = races(
        {"date": "2024-01-07", "finish_time": "28:00"},
        {"date": "2024-06-02", "finish_time": "26:00"},
        {"date": "2025-06-01", "finish_time": "25:00", "race_name": "Best"},
        {"date": "2026-01-04", "finish_time": "25:00", "race_name": "Tied later"},
        {"date": "2025-01-05", "distance": "10K", "finish_time": "52:00"},
    )
    records = personal_records(df, TODAY)
    assert set(records) == {"5K", "10K"}
    best = records["5K"]
    assert (best.race_name, best.improvement, best.age_months) == ("Best", 60, 18)
    assert best.pace == pytest.approx(1500 / 3.10686)
    assert records["10K"].improvement is None
    assert rank_by_age(records) == ["10K", "5K"]


def test_empty_data(write_csv):
    from race_tracker.data_loader import load_events, load_races

    races = load_races(write_csv({"date": ""}), TODAY).df
    events = load_events(write_csv({"date": ""}), TODAY).df
    assert personal_records(races, TODAY) == {} and next_race(events, TODAY) is None


def test_next_race(events):
    df = events(
        {"event_name": "Past", "date": "2026-11-01", "registered": "Yes"},
        {"event_name": "Not entered", "date": "2027-01-03"},
        {"event_name": "Later", "date": "2027-05-02", "registered": "Yes"},
        {"event_name": "Next", "date": "2027-02-07", "registered": "Yes"},
    )
    assert next_race(df, TODAY)["event_name"] == "Next"


def test_prediction_uses_closest_distance_in_miles(races):
    df = races(
        {"finish_time": "25:00"},
        {"distance": "10K", "finish_time": "50:00"},
        {"distance": "Marathon", "finish_time": "4:00:00"},
    )
    records = personal_records(df, TODAY)
    seconds, source = predict_finish("Half Marathon", records)
    assert source.distance == "10K"
    assert seconds == pytest.approx(3000 * (13.1094 / 6.21371) ** 1.06)
    assert predict_finish("10K", records)[1].distance == "5K"
    assert predict_finish("5K", {"5K": records["5K"]}) is None


def test_temperature_bands_include_edges_and_skip_blanks(races):
    df = races(
        {"temp_f": "49.9", "finish_time": "24:00"}, {"temp_f": "50", "finish_time": "25:00"},
        {"temp_f": "60", "finish_time": "25:00"}, {"temp_f": "60.1", "finish_time": "26:00"},
        {"temp_f": "", "finish_time": "25:00"},
        {"temp_f": "40", "distance": "10K", "finish_time": "52:00"},  # only race: left out
    )
    table = pace_by_temperature(df)
    assert table["races"].tolist() == [1, 2, 1]
    assert table["difference"].tolist() == pytest.approx([-60 / 3.10686, 0, 60 / 3.10686])


def test_slowest_course_is_relative_to_distance(races):
    # The marathons are slower in raw pace, but Trail is slower for its distance.
    df = races(
        {"finish_time": "25:00"}, {"finish_time": "30:00", "course_type": "Trail", "date": "2025-02-02"},
        {"distance": "Marathon", "finish_time": "4:30:00", "course_type": "Flat"},
        {"distance": "Marathon", "finish_time": "4:20:00", "course_type": "Flat", "date": "2025-03-02"},
    )
    trend, course = insights(df, "miles")
    assert "improved by 0:23 /mi at Marathon, but slowed by 1:37 /mi at 5K" in trend
    assert course.startswith("Trail courses were your slowest, averaging 0:48 /mi")
    assert list(pace_by_course(df, "5K").index) == ["Flat", "Trail"]


def test_single_race_has_no_insights(races):
    assert insights(races({}), "miles") == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("## Title\n\n1. One\n2. Two", "Title One Two"),
        ("Run `easy` and __slow__", "Run easy and slow"),
        ("*Really* good, _truly_", "Really good, truly"),
        ("Ran 2 * 3 miles in 1:51:00 (-0:30) for $40", "Ran 2 * 3 miles in 1:51:00 (-0:30) for $40"),
        ("2025 was your best year. 10K pace held.", "2025 was your best year. 10K pace held."),
    ],
)
def test_plain_text(text, expected):
    assert plain_text(text) == expected
