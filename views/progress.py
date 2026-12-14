"""Progress: pace trends and what affects them."""

from datetime import date

import streamlit as st

from race_tracker.ai import analyze_races, race_names, race_payload
from race_tracker.charts import course_bars, pace_over_time, temperature_bars
from race_tracker.config import DISTANCES
from race_tracker.formatting import escape_markdown, format_pace, join_words
from race_tracker.metrics import insights, pace_by_course, pace_by_temperature, personal_records
from race_tracker.ui import ai_answer, get_profile, get_races, show_load_messages

CHART = {"theme": None, "config": {"displayModeBar": False}}

st.title("Progress")

profile = get_profile()
units = profile["units"]
result = get_races()
show_load_messages(result)
races = result.df
if races.empty:
    st.info("No races to chart yet. Add your results to data/my_races.csv.")
    st.stop()

available = [distance for distance in DISTANCES if distance in set(races["distance"])]
with st.sidebar:
    selected = st.multiselect("Distances to show", available, default=available)
if not selected:
    st.info("Choose at least one distance in the sidebar.")
    st.stop()

races = races[races["distance"].isin(selected)]

sentences = insights(races, units)
st.info(
    "  \n".join(sentences) if sentences
    else "Race a distance more than once to see how your pace is changing.",
    icon=":material/lightbulb:",
)

analysis_payload = race_payload(races, profile, date.today())
analysis = ai_answer(
    "Analyze my races",
    "the races shown, your notes, age, weekly mileage and goals",
    analysis_payload,
    analyze_races,
)
if analysis:
    with st.container(border=True):
        st.markdown(f"**AI analysis**  \n{escape_markdown(analysis.summary)}")
        for pattern in analysis.patterns:
            st.markdown(
                f"- **{escape_markdown(pattern.title)}:** {escape_markdown(pattern.detail)}"
            )
            sources = race_names(pattern, analysis_payload)
            if sources:
                st.caption(f"Based on {escape_markdown(join_words(sources))}")
        st.markdown(f"**Try next:** {escape_markdown(analysis.next_step)}")
        st.caption("Written by AI, so check it against your own experience.")

st.subheader("Pace over time")
st.plotly_chart(pace_over_time(races, personal_records(races, date.today()), units), **CHART)
with st.expander("Show the numbers"):
    table = races.sort_values("date", ascending=False, kind="stable")
    table = table[["date", "race_name", "distance", "pace", "course_type", "temp_f"]]
    table.columns = ["Date", "Race", "Distance", "Pace", "Course", "Temp (°F)"]
    st.dataframe(
        table.style.format(
            {"Pace": lambda pace: format_pace(pace, units), "Temp (°F)": "{:.0f}"}, na_rep=""
        ),
        hide_index=True,
        column_config={"Date": st.column_config.DateColumn(format="MMM D, YYYY")},
    )

left, right = st.columns(2, gap="large")
with left:
    st.subheader("Pace by course type")
    distance = st.selectbox("Distance", selected)
    by_course = pace_by_course(races, distance)
    st.plotly_chart(course_bars(by_course, units), **CHART)
    counts = ", ".join(f"{course} {count}" for course, count in by_course["races"].items())
    st.caption(f"{distance} races on each course type: {counts}.")
with right:
    st.subheader("Pace and temperature")
    st.caption(
        f"Average seconds per {units.removesuffix('s')} faster or slower than my average pace at the "
        "same distance."
    )
    by_temperature = pace_by_temperature(races)
    if by_temperature.empty:
        st.info(
            "This chart needs a distance with at least two races, and a temperature for at "
            "least one of them."
        )
    else:
        st.plotly_chart(temperature_bars(by_temperature, units), **CHART)
        counts = ", ".join(f"{band} {count}" for band, count in by_temperature["races"].items())
        st.caption(f"Races in each band: {counts}.")
