"""PR Board: personal records, totals and race history."""

from datetime import date

import pandas as pd
import streamlit as st

from race_tracker.config import DISTANCES, RACES_PATH
from race_tracker.formatting import (
    escape_markdown, format_date, format_months, format_pace, format_time, parse_hms,
)
from race_tracker.metrics import PersonalRecord, next_race, personal_records, rank_by_age
from race_tracker.ui import get_events, get_profile, get_races, show_load_messages


def goal_text(record: PersonalRecord, goal: str | None) -> str:
    if not goal:
        return "No goal set"
    gap = record.seconds - parse_hms(goal)
    if gap > 0:
        return f"{format_time(gap)} to go"
    return f"Goal met, {format_time(gap)} under" if gap else "Goal met"


def pr_card(distance: str, record: PersonalRecord | None, profile: dict, oldest: bool) -> None:
    with st.container(border=True, key="oldest_pr" if oldest else None, height="stretch"):
        with st.container(horizontal=True, horizontal_alignment="distribute"):
            st.markdown(f"**{distance}**", width="content")
            if oldest:
                st.badge("Oldest PR", icon=":material/history:", color="orange")
        if record is None:
            st.markdown("### —")
            st.caption("No races yet at this distance.")
            return
        st.markdown(f"## {format_time(record.seconds)}")
        st.markdown(format_pace(record.pace, profile["units"]))
        st.caption(f"{escape_markdown(record.race_name)}  \n{format_date(record.date)}")
        improvement = (
            "First race at this distance"
            if record.improvement is None
            else f"{format_time(record.improvement)} faster"
        )
        st.markdown(
            f"**PR age:** {format_months(record.age_months)}  \n"
            f"**Improvement:** {improvement}  \n"
            f"**Gap to goal:** {goal_text(record, profile['goal_times'][distance])}"
        )


def race_history(races: pd.DataFrame, records: dict[str, PersonalRecord], units: str) -> None:
    st.subheader("Race History")
    left, right = st.columns(2)
    years = sorted(races["date"].dt.year.unique(), reverse=True)
    distances = left.multiselect("Distance", DISTANCES, placeholder="All distances")
    chosen_years = right.multiselect("Year", years, placeholder="All years")

    pr_rows = {record.index for record in records.values()}
    table = races.assign(pr=["🏅 PR" if index in pr_rows else "" for index in races.index])
    if distances:
        table = table[table["distance"].isin(distances)]
    if chosen_years:
        table = table[table["date"].dt.year.isin(chosen_years)]
    if table.empty:
        st.info("No races match these filters.")
        return

    columns = {
        "date": "Date", "pr": "PR", "race_name": "Race", "distance": "Distance",
        "finish_seconds": "Time", "pace": "Pace", "location": "Location",
        "course_type": "Course", "weather": "Weather", "temp_f": "Temp (°F)",
        "overall_place": "Overall", "age_group_place": "Age group", "notes": "Notes",
    }
    table = table.sort_values("date", ascending=False, kind="stable")
    table = table[list(columns)].rename(columns=columns)
    # Styler changes only what is shown, so clicking a header still sorts by the real value.
    styled = table.style.format(
        {
            "Time": format_time,
            "Pace": lambda pace: format_pace(pace, units),
            "Temp (°F)": "{:.0f}", "Overall": "{:.0f}", "Age group": "{:.0f}",
        },
        na_rep="",
    ).map(lambda value: "background-color: #fdf0d5; font-weight: 600" if value else "", subset=["PR"])
    st.dataframe(
        styled,
        hide_index=True,
        column_config={
            "Date": st.column_config.DateColumn(format="MMM D, YYYY"),
            "Notes": st.column_config.TextColumn(width="large"),
        },
    )


st.title("PR Board")

today = date.today()
profile = get_profile()
races_result, events_result = get_races(), get_events()
show_load_messages(races_result, events_result)
races = races_result.df
records = personal_records(races, today)

# Only meaningful as a comparison, so it needs at least two PRs.
oldest = rank_by_age(records)[0] if len(records) > 1 else None
st.html("<style>.st-key-oldest_pr {border: 2px solid #f47230 !important;}</style>")
for column, distance in zip(st.columns(4), DISTANCES):
    with column:
        pr_card(distance, records.get(distance), profile, distance == oldest)

upcoming = next_race(events_result.df, today)
summary = st.columns(4)
summary[0].metric("Races logged", len(races), border=True, height="stretch")
summary[1].metric("Total race miles", f"{races['miles'].sum():.1f}", border=True, height="stretch")
summary[2].metric(
    "PRs this year", sum(record.date.year == today.year for record in records.values()),
    border=True, height="stretch",
)
with summary[3]:
    if upcoming is None:
        st.metric("Next race", "Not booked", border=True, height="stretch")
    else:
        day = upcoming["date"].date()
        st.metric(
            "Next race", "Today" if day == today else f"{day:%b} {day.day}",
            delta=upcoming["event_name"], delta_color="off", delta_arrow="off",
            border=True, height="stretch",
        )

if races.empty:
    st.subheader("Race History")
    st.info(f"No races to show yet. Add your results to data/{RACES_PATH.name}.")
else:
    race_history(races, records, profile["units"])
