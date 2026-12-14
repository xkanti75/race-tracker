"""Race Tracker entry point. Run with: uv run streamlit run app.py"""

from datetime import date

import streamlit as st

from race_tracker.formatting import escape_markdown
from race_tracker.profile import age_group, is_blank
from race_tracker.ui import get_profile

st.set_page_config(page_title="Race Tracker", page_icon=":material/directions_run:", layout="wide")

profile_page = st.Page("views/profile.py", title="Profile", icon=":material/person:")
page = st.navigation(
    [
        st.Page("views/pr_board.py", title="PR Board", icon=":material/trophy:", default=True),
        st.Page("views/progress.py", title="Progress", icon=":material/trending_up:"),
        st.Page("views/upcoming.py", title="Upcoming Events", icon=":material/event:"),
        profile_page,
    ]
)

profile = get_profile()

with st.sidebar:
    with st.container(border=True):
        st.markdown(f"**{escape_markdown(profile['name'] or 'Runner')}**")
        details = [
            age_group(profile, date.today()),
            f"{profile['weekly_mileage']:g} miles a week" if profile["weekly_mileage"] else None,
            f"Pace per {'kilometer' if profile['units'] == 'kilometers' else 'mile'}",
        ]
        st.caption("  \n".join(detail for detail in details if detail))
    if st.button("Reload data", icon=":material/refresh:", width="stretch"):
        st.cache_data.clear()
        st.toast("Data reloaded from the CSV files.")

for warning in st.session_state.get("profile_warnings", []):
    st.warning(escape_markdown(warning), icon=":material/warning:")
if is_blank(profile):
    st.info(
        "Your profile is empty. Fill in the Profile page to see goals, age group and "
        "better event suggestions.",
        icon=":material/info:",
    )
    if page != profile_page:
        st.page_link(profile_page, label="Go to Profile")

page.run()
