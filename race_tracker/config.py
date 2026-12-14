"""Constants shared across the app."""

import os
from pathlib import Path

from dotenv import dotenv_values

PROJECT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_DIR / ".env"


def setting(name: str, default: str = "") -> str:
    """Read a setting from the environment, then .env. Blank counts as not set.

    .env is read on every call, so a new key works without restarting the app.
    """
    return os.environ.get(name) or dotenv_values(ENV_PATH).get(name) or default


DATA_DIR = Path(setting("RACE_TRACKER_DATA_DIR", str(PROJECT_DIR / "data"))).expanduser()
RACES_PATH = DATA_DIR / "my_races.csv"
EVENTS_PATH = DATA_DIR / "upcoming_events.csv"
PROFILE_PATH = DATA_DIR / "profile.json"

# Distances in miles, shortest first. This order is used everywhere.
DISTANCE_MILES = {
    "5K": 3.10686,
    "10K": 6.21371,
    "Half Marathon": 13.1094,
    "Marathon": 26.2188,
}
DISTANCES = list(DISTANCE_MILES)
KM_PER_MILE = 1.609344

COURSE_TYPES = ["Flat", "Rolling", "Hilly", "Net downhill", "Trail"]
FAST_COURSES = {"Flat", "Net downhill"}

STATUSES = ["Open", "Closing soon", "Waitlist", "Closed"]
OPEN_STATUSES = {"Open", "Closing soon"}

RACE_COLUMNS = [
    "date", "race_name", "distance", "location", "finish_time", "overall_place",
    "age_group_place", "weather", "temp_f", "course_type", "notes",
]
EVENT_COLUMNS = [
    "event_name", "date", "distance", "city", "state", "registration_deadline", "price",
    "course_type", "elevation_gain_ft", "registration_status", "registered", "url",
    "description",
]

# Finish times outside these paces (seconds per mile) are almost certainly typos,
# such as a half marathon entered as 1:45 and read as 1 minute 45 seconds.
MIN_PACE_PER_MILE = 4 * 60
MAX_PACE_PER_MILE = 30 * 60

DEFAULT_AI_MODEL = "claude-opus-5-5"

SEXES = ["Female", "Male", "Non-binary", "Prefer not to say"]
UNITS = ["miles", "kilometers"]

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan",
    "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota",
    "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee",
    "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}
