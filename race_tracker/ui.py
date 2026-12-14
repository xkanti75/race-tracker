"""Streamlit helpers shared by the pages."""

from datetime import date

import streamlit as st

from race_tracker.config import EVENTS_PATH, PROFILE_PATH, RACES_PATH
from race_tracker.data_loader import LoadResult, load_events, load_races
from race_tracker.formatting import escape_markdown
from race_tracker.profile import load_profile


# `today` is part of the cache key because validation depends on it.
@st.cache_data(show_spinner="Loading races...")
def _cached_races(today: date) -> LoadResult:
    return load_races(RACES_PATH, today)


@st.cache_data(show_spinner="Loading events...")
def _cached_events(today: date) -> LoadResult:
    return load_events(EVENTS_PATH, today)


def get_races() -> LoadResult:
    return _cached_races(date.today())


def get_events() -> LoadResult:
    return _cached_events(date.today())


def get_profile() -> dict:
    """Read the profile. Problems found are kept so they stay visible for the session."""
    profile, warnings = load_profile(PROFILE_PATH, date.today())
    if warnings:
        st.session_state["profile_warnings"] = warnings
    return profile


def show_load_messages(*results: LoadResult) -> None:
    """Show file errors, then row warnings, folding long lists away."""
    for result in results:
        for message in result.errors:
            st.error(escape_markdown(message), icon=":material/error:")
        if len(result.warnings) > 3:
            with st.expander(
                f"{len(result.warnings)} problems found in your data file", icon=":material/warning:"
            ):
                for message in result.warnings:
                    st.warning(escape_markdown(message))
        else:
            for message in result.warnings:
                st.warning(escape_markdown(message), icon=":material/warning:")


def optional_number(
    container, label: str, key: str, default: float | None, whole: bool = False, **options
) -> float | None:
    """A number box that can be cleared to mean "not set".

    Passing `value=default` would make Streamlit restore the default when the box is
    cleared, so the starting value goes in through session state instead.
    """
    cast = int if whole else float
    if key not in st.session_state:
        st.session_state[key] = None if default is None else cast(default)
    return container.number_input(label, value=None, min_value=cast(0), key=key, **options)
