"""Entry point:  streamlit run app/streamlit_app.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"
st.set_page_config(page_title="T20 Win Probability", page_icon=str(STATIC / "mark.svg"), layout="wide")

from app import core, theme, ui  # noqa: E402

st.session_state.setdefault("league", "psl")
theme.apply_query_params()
st.logo(str(STATIC / theme.logo_file()), size="large")
ui.inject_css()

if missing := core.missing():
    st.error("The trained model isn't here yet.")
    st.markdown("Run these from the project folder, then reload:\n\n```\npython -m src.data\npython -m src.train\n```")
    st.caption("Missing: " + ", ".join(p.relative_to(ROOT).as_posix() for p in missing))
    st.stop()

from app.views import method, performance, replay, scenario  # noqa: E402

pages = [
    st.Page(replay.render, title="Watch a chase", icon=":material/sports_cricket:", url_path="replay", default=True),
    st.Page(scenario.render, title="Set up a chase", icon=":material/tune:", url_path="scenario"),
    st.Page(performance.render, title="How well it works", icon=":material/insights:", url_path="performance"),
    st.Page(method.render, title="How it works", icon=":material/schema:", url_path="method"),
]
st.navigation(pages, position="top").run()
ui.footer()
