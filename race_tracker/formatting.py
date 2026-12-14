"""Parsing and display of times, paces and dates."""

import re
from datetime import date

from race_tracker.config import KM_PER_MILE

_HMS = re.compile(r"(\d{1,2}):([0-5]\d):([0-5]\d)")
_MS = re.compile(r"(\d{1,3}):([0-5]\d)")


def parse_hms(text: str) -> int | None:
    """Parse strict h:mm:ss into seconds. Returns None if it is not a positive time."""
    match = _HMS.fullmatch(text.strip())
    if not match:
        return None
    hours, minutes, seconds = map(int, match.groups())
    return (hours * 3600 + minutes * 60 + seconds) or None


def parse_finish_time(text: str) -> int | None:
    """Parse h:mm:ss or mm:ss into seconds. Returns None if it is not a positive time."""
    match = _MS.fullmatch(text.strip())
    if match:
        minutes, seconds = map(int, match.groups())
        return (minutes * 60 + seconds) or None
    return parse_hms(text)


def format_time(seconds: float) -> str:
    """Format seconds as h:mm:ss, or m:ss when under an hour."""
    total = round(abs(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def unit_label(units: str) -> str:
    return "km" if units == "kilometers" else "mi"


def to_unit_pace(seconds_per_mile, units: str):
    """Convert seconds per mile to seconds per display unit. Works on numbers and Series."""
    return seconds_per_mile / KM_PER_MILE if units == "kilometers" else seconds_per_mile


def format_pace(seconds_per_mile: float, units: str) -> str:
    return f"{format_time(to_unit_pace(seconds_per_mile, units))} /{unit_label(units)}"


def format_date(value: date) -> str:
    return f"{value:%b} {value.day}, {value.year}"


def format_months(months: int) -> str:
    if months < 1:
        return "Less than 1 month"
    return f"{months} month{'' if months == 1 else 's'}"


def join_words(parts: list[str]) -> str:
    """Join as 'a', 'a and b' or 'a, b and c'."""
    if len(parts) < 2:
        return "".join(parts)
    return f"{', '.join(parts[:-1])} and {parts[-1]}"


def plain_text(text: str) -> str:
    """Remove Markdown and extra spacing from AI text, so the pages control the layout."""
    lines = [re.sub(r"^\s*(?:#{1,6}|>|[-*•]|\d+\.)\s+", "", line) for line in text.splitlines()]
    text = " ".join(" ".join(lines).split())
    text = re.sub(r"\*\*|__|`", "", text)
    return re.sub(r"(?<!\w)([*_])(\S(?:[^*_]*\S)?)\1(?!\w)", r"\2", text)


def escape_markdown(text: str) -> str:
    """Escape text from the CSV files or profile so Streamlit shows it literally."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|~$:<>])", r"\\\1", str(text))
