"""Streamlit helpers shared by the pages."""

import json
from collections.abc import Callable
from datetime import date
from typing import TypeVar

import streamlit as st

from race_tracker.ai_providers import AIError, active_provider
from race_tracker.config import EVENTS_PATH, PROFILE_PATH, RACES_PATH
from race_tracker.data_loader import LoadResult, load_events, load_races
from race_tracker.formatting import escape_markdown
from race_tracker.profile import load_profile

Answer = TypeVar("Answer")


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


def ai_answer(
    label: str, caption: str, payload: dict, ask: Callable[[dict], Answer]
) -> Answer | None:
    """Show an AI button and return the answer for this payload, if there is one.

    The AI is called only on a click. Answers are kept for the session under the exact
    data they were based on, so one is never shown next to data it did not see. The caption
    can include {service}, which becomes the AI service and model in use.
    """
    answers = st.session_state.setdefault("ai_answers", {})
    provider = active_provider()
    service = f"{provider.name} ({provider.model})" if provider else ""
    key = f"{label}|{service}|{json.dumps(payload, sort_keys=True)}"
    clicked = st.button(
        "Ask again" if key in answers else label,
        key=f"ai_button_{label}", icon=":material/auto_awesome:", disabled=provider is None,
        help=f"Uses {service} and your API credit." if provider else None,
    )
    if provider:
        st.caption(caption.format(service=service))
    else:
        st.caption(
            "To use AI, add a Claude, OpenAI or Grok API key to the .env file. The README "
            "explains how."
        )
    if clicked:
        try:
            with st.spinner(f"Asking {provider.name}..."):
                answers[key] = ask(payload)
        except AIError as error:
            st.warning(str(error), icon=":material/warning:")
        else:
            st.rerun()  # updates the button label, which is drawn before the answer
    return answers.get(key)
