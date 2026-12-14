"""Profile: edit the runner profile and see values computed from it."""

from datetime import date

import streamlit as st

from race_tracker.config import DISTANCES, PROFILE_PATH, SEXES, UNITS, US_STATES
from race_tracker.profile import (
    age_group, bmi, effective_max_hr, hr_zones, profile_age, save_profile, validate_profile,
)
from race_tracker.ui import get_profile, optional_number

st.title("Profile")
st.caption(
    "Your profile is stored only on this computer, in profile.json. If you use the AI buttons on "
    "other pages, your age, weekly mileage, goals and race preferences are sent to the AI service you set up. Your "
    "name, date of birth, sex, height, weight and heart rate are never sent."
)

today = date.today()
profile = get_profile()

if st.session_state.pop("profile_saved", False):
    st.success("Profile saved.", icon=":material/check_circle:")

age, group = profile_age(profile, today), age_group(profile, today)
body_mass, max_hr = bmi(profile), effective_max_hr(profile, today)
for column, (label, value) in zip(
    st.columns(3),
    [
        ("Age", age),
        ("Race age group", group),
        ("BMI", f"{body_mass:.1f}" if body_mass else None),
    ],
):
    column.metric(label, "—" if value is None else value, border=True)


def number(column, label: str, key: str, whole: bool = True, **options):
    """A number box that can be left blank. Ranges are checked on save."""
    return optional_number(
        column, label, f"profile_{key}", profile[key], whole=whole,
        step=1 if whole else 1.0, format="%d" if whole else "%.1f", **options,
    )


with st.form("profile_form"):
    st.subheader("About you")
    row = st.columns(3)
    name = row[0].text_input("Name", profile["name"])
    born = row[1].date_input(
        "Date of birth",
        value=date.fromisoformat(profile["date_of_birth"]) if profile["date_of_birth"] else None,
        min_value=date(1900, 1, 1), max_value=today, format="MM/DD/YYYY",
    )
    sex = row[2].selectbox(
        "Sex", SEXES, index=SEXES.index(profile["sex"]), help="Used only for age-group labels.",
    )
    row = st.columns(3)
    height_ft = number(row[0], "Height (feet)", "height_ft")
    height_in = number(row[1], "Height (inches)", "height_in")
    weight = number(row[2], "Weight (lb)", "weight_lb", whole=False)

    st.subheader("Training")
    row = st.columns(4)
    resting_hr = number(row[0], "Resting heart rate (bpm)", "resting_hr")
    new_max_hr = number(
        row[1], "Max heart rate (bpm)", "max_hr",
        placeholder=f"{220 - age} (220 minus age)" if age else "220 minus age",
        help="Leave blank to use 220 minus your age.",
    )
    mileage = number(row[2], "Weekly mileage (miles)", "weekly_mileage", whole=False)
    units = row[3].selectbox("Show pace per", UNITS, index=UNITS.index(profile["units"]))

    st.subheader("Race preferences")
    row = st.columns([2, 2, 1])
    distances = row[0].multiselect(
        "Preferred distances", DISTANCES, default=profile["preferred_distances"]
    )
    states = row[1].multiselect(
        "Preferred states", list(US_STATES), default=profile["preferred_states"],
        format_func=US_STATES.get,
    )
    max_fee = number(
        row[2], "Max entry fee (USD)", "max_entry_fee", whole=False, placeholder="No limit"
    )

    st.subheader("Goal times")
    st.caption("Optional. Use h:mm:ss, for example 0:24:30.")
    goals = {
        distance: column.text_input(
            distance, profile["goal_times"][distance] or "", placeholder="h:mm:ss"
        ).strip() or None
        for column, distance in zip(st.columns(4), DISTANCES)
    }
    submitted = st.form_submit_button("Save", type="primary", icon=":material/save:")

if submitted:
    updated = {
        "name": name.strip(),
        "date_of_birth": born.isoformat() if born else None,
        "sex": sex,
        "height_ft": height_ft,
        "height_in": height_in,
        "weight_lb": weight,
        "resting_hr": resting_hr,
        "max_hr": new_max_hr,
        "weekly_mileage": mileage,
        "units": units,
        "preferred_distances": [d for d in DISTANCES if d in distances],
        "preferred_states": states,
        "max_entry_fee": max_fee,
        "goal_times": goals,
    }
    problems = validate_profile(updated, today)
    if problems:
        st.error("Nothing was saved. Please fix:\n" + "\n".join(f"- {p}" for p in problems.values()))
    else:
        save_profile(PROFILE_PATH, updated)
        st.session_state.pop("profile_warnings", None)
        st.session_state["profile_saved"] = True
        st.rerun()  # refreshes the sidebar summary, which is drawn before this page

st.subheader("Heart rate zones")
if max_hr is None:
    st.info("Add your date of birth or max heart rate to see your zones.")
else:
    source = "your saved max heart rate" if profile["max_hr"] is not None else "220 minus your age"
    st.caption(f"Based on a max heart rate of {max_hr} bpm ({source}).")
    st.table(hr_zones(max_hr))
