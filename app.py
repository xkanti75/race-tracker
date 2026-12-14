"""Race Tracker entry point. Run with: uv run streamlit run app.py"""

from datetime import date

import streamlit as st

from race_tracker.ai_providers import active_provider
from race_tracker.formatting import escape_markdown
from race_tracker.profile import age_group, is_blank
from race_tracker.ui import get_profile

st.set_page_config(page_title="Race Tracker", page_icon=":material/directions_run:", layout="wide")

profile_page = st.Page("views/profile.py", title="Profile", icon=":material/person:")
analysis_page = st.Page(
    "views/analysis.py", title="Race Analysis", icon=":material/auto_awesome:"
)
pages = [
    st.Page("views/pr_board.py", title="PR Board", icon=":material/trophy:", default=True),
    st.Page("views/progress.py", title="Progress", icon=":material/trending_up:"),
    analysis_page,
    st.Page("views/upcoming.py", title="Upcoming Events", icon=":material/event:"),
    profile_page,
]
# The built-in menu cannot gray out a page, so it is hidden and drawn below with page links.
page = st.navigation(pages, position="hidden")

profile = get_profile()

with st.sidebar:
    for item in pages:
        locked = item == analysis_page and active_provider() is None
        st.page_link(
            item, disabled=locked, width="stretch",
            help="Add an API key to the .env file to use this page." if locked else None,
        )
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
