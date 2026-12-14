"""Race Analysis: patterns an AI finds in the race log and notes."""

from datetime import date

import streamlit as st

from race_tracker.ai import Pattern, analyze_races, race_payload, supporting_races
from race_tracker.ai_providers import active_provider
from race_tracker.config import DISTANCES
from race_tracker.formatting import escape_markdown, format_date
from race_tracker.ui import ai_answer, get_profile, get_races, show_load_messages


def pattern_card(pattern: Pattern, payload: dict) -> None:
    with st.container(border=True, height="stretch"):
        st.markdown(f"#### {escape_markdown(pattern.title)}")
        st.markdown(escape_markdown(pattern.detail))
        races = supporting_races(pattern, payload)
        if races:
            lines = [
                f"{race['name']}, {format_date(date.fromisoformat(race['date']))}: "
                f"{race['finish_time']}"
                for race in races
            ]
            st.caption("Based on:\n" + "\n".join(f"- {escape_markdown(line)}" for line in lines))


st.title("Race Analysis")
st.markdown("An AI looks for patterns in your results and race notes that charts can't show.")

# The menu link is disabled without a key, but the page can still be opened by its address.
if active_provider() is None:
    st.info(
        "This page needs an API key. Add one for Claude, OpenAI or Grok to the .env file, then "
        "refresh. The README explains how.",
        icon=":material/key:",
    )
    st.stop()

result = get_races()
show_load_messages(result)
races = result.df
if races.empty:
    st.info("No races to analyze yet. Add your results to data/my_races.csv.")
    st.stop()

available = [distance for distance in DISTANCES if distance in set(races["distance"])]
with st.sidebar:
    selected = st.multiselect("Distances to analyze", available, default=available)
if not selected:
    st.info("Choose at least one distance in the sidebar.")
    st.stop()

races = races[races["distance"].isin(selected)]
payload = race_payload(races, get_profile(), date.today())
analysis = ai_answer(
    "Analyze my races",
    f"{len(races)} race{'' if len(races) == 1 else 's'}, your notes, age, weekly mileage and goals",
    payload,
    analyze_races,
)
if analysis is None:
    st.stop()

st.subheader("Overview")
st.markdown(escape_markdown(analysis.summary))

if analysis.patterns:
    st.subheader("Patterns")
    for start in range(0, len(analysis.patterns), 2):
        for column, pattern in zip(st.columns(2), analysis.patterns[start : start + 2]):
            with column:
                pattern_card(pattern, payload)

st.subheader("Try next")
st.success(escape_markdown(analysis.next_step), icon=":material/flag:")
st.caption("Written by AI, so check it against your own experience.")
