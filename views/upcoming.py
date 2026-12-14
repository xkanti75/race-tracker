"""Upcoming Events: suggestions and a filtered calendar."""

import math
from datetime import date

import pandas as pd
import streamlit as st

from race_tracker.ai import advise_events, event_payload
from race_tracker.config import DISTANCES
from race_tracker.formatting import escape_markdown, format_date, format_time
from race_tracker.metrics import personal_records
from race_tracker.suggestions import Suggestion, filter_events, suggest_events, visible_events
from race_tracker.ui import (
    ai_answer, get_events, get_profile, get_races, optional_number, show_load_messages,
)

# Dark text on a light tint, so the label is readable and never color alone.
STATUS_STYLES = {
    "Open": "background-color: #dcf5e0; color: #006c10",
    "Closing soon": "background-color: #fdefc8; color: #6b4a00",
    "Waitlist": "background-color: #dfeafb; color: #0f4a96",
    "Closed": "background-color: #ececec; color: #4a4a4a",
}


def format_fee(price: float) -> str:
    return "Fee not listed" if math.isnan(price) else f"${price:,.2f}".removesuffix(".00")


def suggestion_card(suggestion: Suggestion) -> None:
    event = suggestion.event
    with st.container(border=True, height="stretch"):
        st.markdown(f"#### {escape_markdown(event['event_name'])}")
        place = escape_markdown(f"{event['city']}, {event['state']}")
        st.markdown(f"{format_date(event['date'])}  \n{place}")
        st.caption(
            f"{event['distance']} · {event['course_type']} · "
            f"{escape_markdown(format_fee(event['price']))}"
        )
        st.markdown(f"**Why this race:** {escape_markdown(suggestion.reason)}")

        record = suggestion.current_pr
        current, predicted = st.columns(2)
        current.metric("Current PR", format_time(record.seconds) if record else "None yet")
        if suggestion.prediction:
            seconds, source = suggestion.prediction
            predicted.metric("Predicted finish", format_time(seconds))
            st.caption(
                f"Predicted from your {source.distance} PR of {format_time(source.seconds)}."
            )
        else:
            predicted.metric("Predicted finish", "Not available")
            st.caption("A prediction needs a PR at another distance.")

        has_link = event["url"].lower().startswith(("http://", "https://"))
        st.link_button(
            f"Register by {format_date(event['registration_deadline'])}",
            event["url"] if has_link else "https://example.com",
            type="primary", width="stretch", disabled=not has_link,
            help=None if has_link else "This event has no valid link in the CSV file.",
        )


def ai_advice(candidates: list[Suggestion], profile: dict) -> None:
    advice = ai_answer(
        "Get AI advice",
        f"Sends the top {len(candidates)} matching events, your PRs, age, weekly mileage, goals and "
        "preferences to {service}. Each click uses your API credit.",
        event_payload(candidates, profile, date.today()),
        advise_events,
    )
    if not advice:
        return
    st.markdown("#### AI advice")
    st.markdown(escape_markdown(advice.summary))
    for column, pick in zip(st.columns(3), advice.picks):
        event = candidates[pick.event_id - 1].event
        with column, st.container(border=True, height="stretch"):
            st.markdown(f"**{escape_markdown(event['event_name'])}**")
            st.caption(f"{format_date(event['date'])} · {event['distance']}")
            st.markdown(escape_markdown(pick.why))
            st.markdown(f"**Watch out:** {escape_markdown(pick.watch_out)}")
    st.caption("Written by AI. Check the event's own page before you register.")


def events_table(events: pd.DataFrame) -> None:
    columns = {
        "date": "Date", "event_name": "Event", "distance": "Distance", "city": "City",
        "state": "State", "registration_status": "Status", "registered": "Registered",
        "registration_deadline": "Register by", "price": "Fee", "course_type": "Course",
        "elevation_gain_ft": "Climb (ft)", "url": "Link", "description": "Description",
    }
    table = events[list(columns)].rename(columns=columns)
    table["Registered"] = table["Registered"].map({True: "Yes", False: ""})
    styled = table.style.format(
        {"Fee": format_fee, "Climb (ft)": "{:,.0f}"}, na_rep=""
    ).map(STATUS_STYLES.get, subset=["Status"])
    st.dataframe(
        styled,
        hide_index=True,
        column_config={
            "Date": st.column_config.DateColumn(format="MMM D, YYYY"),
            "Register by": st.column_config.DateColumn(format="MMM D, YYYY"),
            "Link": st.column_config.LinkColumn(display_text="Open"),
            "Description": st.column_config.TextColumn(width="large"),
        },
    )


st.title("Upcoming Events")

today = date.today()
profile = get_profile()
events_result, races_result = get_events(), get_races()
show_load_messages(events_result, races_result)
records = personal_records(races_result.df, today)

with st.sidebar:
    distances = st.multiselect("Distance", DISTANCES, placeholder="All distances")
    months_ahead = st.slider("Months ahead", 1, 12, 6)
    max_fee = optional_number(
        st, "Max entry fee (USD)", "max_fee_filter", profile["max_entry_fee"],
        step=5.0, format="%.0f", placeholder="No limit",
        help="Starts at the fee in your profile. Clear it for no limit.",
    )
    open_only = st.checkbox("Registration open only", help="Includes events that are closing soon.")
    preferred_only = st.checkbox(
        "Preferred states only", disabled=not profile["preferred_states"],
        help="Uses the states chosen on the Profile page.",
    )

upcoming = visible_events(events_result.df, today)
if upcoming.empty:
    st.info("No upcoming events. Add future races to data/upcoming_events.csv.")
    st.stop()

filtered = filter_events(
    upcoming, today, distances or DISTANCES, months_ahead, max_fee, open_only,
    profile["preferred_states"] if preferred_only else None,
)
if filtered.empty:
    st.info("No events match these filters. Try more months, a higher fee or more distances.")
    st.stop()

st.subheader("Suggested for you")
suggestions = suggest_events(filtered, records, profile)
if suggestions:
    for column, suggestion in zip(st.columns(3), suggestions):
        with column:
            suggestion_card(suggestion)
    ai_advice(suggest_events(filtered, records, profile, limit=8, per_distance=3), profile)
else:
    st.info(
        "Nothing to suggest from these events. Suggestions leave out closed and waitlisted "
        "races, ones you have entered, and any above the max fee in your profile."
    )

st.subheader("All matching events")
st.caption(f"{len(filtered)} event{'' if len(filtered) == 1 else 's'}, soonest first.")
events_table(filtered)
