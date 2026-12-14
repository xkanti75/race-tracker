import pytest

from race_tracker.config import EVENTS_PATH, RACE_COLUMNS, RACES_PATH
from race_tracker.data_loader import load_events, load_races
from tests.conftest import EVENT, RACE, TODAY


def test_sample_files_are_clean():
    races, events = load_races(RACES_PATH, TODAY), load_events(EVENTS_PATH, TODAY)
    assert (len(races.df), races.errors, races.warnings) == (20, [], [])
    assert (len(events.df), events.errors, events.warnings) == (30, [], [])


def test_missing_file(tmp_path):
    result = load_races(tmp_path / "my_races.csv", TODAY)
    assert result.df.empty and "my_races.csv was not found" in result.errors[0]


@pytest.mark.parametrize("content", ["", "\n\n"])
def test_empty_file(tmp_path, content):
    path = tmp_path / "my_races.csv"
    path.write_text(content)
    assert "is empty" in load_races(path, TODAY).errors[0]


def test_header_only(write_csv):
    result = load_races(write_csv(RACE), TODAY)
    assert result.df.empty and not result.errors and "no rows yet" in result.warnings[0]


def test_missing_columns(tmp_path):
    path = tmp_path / "my_races.csv"
    path.write_text("date,race_name,distance\n2025-01-01,A,5K\n")
    message = load_races(path, TODAY).errors[0]
    assert "finish_time" in message and "course_type" in message and "race_name" not in message


@pytest.mark.parametrize(
    ("override", "problem"),
    [
        ({"date": "13/40/2025"}, "date '13/40/2025'"),
        ({"date": ""}, "date is blank"),
        ({"date": "2027-01-01"}, "in the future"),
        ({"finish_time": "fast"}, "finish_time 'fast'"),
        ({"finish_time": "25:75"}, "finish_time '25:75'"),
        ({"finish_time": "25:00:00"}, "looks like a typo"),
        ({"distance": "Half Marathon", "finish_time": "1:45"}, "looks like a typo"),
        ({"distance": "15K"}, "distance '15K'"),
        ({"course_type": "Beach"}, "course_type 'Beach'"),
        ({"temp_f": "warm"}, "temp_f 'warm'"),
        ({"temp_f": "nan"}, "temp_f 'nan'"),
    ],
)
def test_invalid_race_is_skipped_and_named(write_csv, override, problem):
    result = load_races(write_csv(RACE, {}, override), TODAY)
    assert len(result.df) == 1
    assert "data/my_races.csv, row 3" in result.warnings[0] and problem in result.warnings[0]


@pytest.mark.parametrize(
    "override",
    [{"price": "cheap"}, {"elevation_gain_ft": "lots"}, {"registration_status": "Maybe"},
     {"registered": "perhaps"}, {"registration_deadline": "soon"}],
)
def test_invalid_event_is_skipped(write_csv, override):
    result = load_events(write_csv(EVENT, {}, override, name="upcoming_events.csv"), TODAY)
    assert len(result.df) == 1
    assert "data/upcoming_events.csv, row 3" in result.warnings[0]
    assert next(iter(override)) in result.warnings[0]


def test_values_are_normalized(write_csv):
    race = load_races(
        write_csv(RACE, {"distance": "half marathon", "course_type": "NET DOWNHILL",
                         "finish_time": "1:45:30", "temp_f": "", "overall_place": ""}), TODAY
    ).df.iloc[0]
    assert (race["distance"], race["course_type"]) == ("Half Marathon", "Net downhill")
    assert race["finish_seconds"] == 6330
    event = load_events(
        write_csv(EVENT, {"state": "california", "price": "$1,040", "registered": "YES"}), TODAY
    ).df.iloc[0]
    assert (event["state"], event["price"], event["registered"]) == ("CA", 1040, True)


def test_bad_place_keeps_the_race(write_csv):
    result = load_races(write_csv(RACE, {"overall_place": "first"}), TODAY)
    assert len(result.df) == 1 and "kept without it" in result.warnings[0]


def test_duplicates_are_counted(write_csv):
    result = load_races(write_csv(RACE, {}, {}, {"notes": "Different"}, {}), TODAY)
    assert len(result.df) == 2
    assert "dropped 2 exact duplicate rows (rows 3, 5)" in result.warnings[0]


def test_unquoted_comma_and_blank_lines(tmp_path):
    good = ",".join(RACE.values())
    path = tmp_path / "my_races.csv"
    path.write_text(",".join(RACE_COLUMNS) + f"\n\n{good}, and more\n{good}\n")
    result = load_races(path, TODAY)
    assert len(result.df) == 1 and "row 3" in result.warnings[0]


def test_excel_encodings(tmp_path):
    text = ",".join(RACE_COLUMNS) + "\n" + ",".join({**RACE, "race_name": "Café 5K"}.values())
    for encoding in ("utf-8-sig", "cp1252"):
        path = tmp_path / "my_races.csv"
        path.write_bytes(text.encode(encoding))
        assert load_races(path, TODAY).df.iloc[0]["race_name"] == "Café 5K"
