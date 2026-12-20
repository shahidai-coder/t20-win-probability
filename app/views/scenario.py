import numpy as np
import pandas as pd
import streamlit as st

from app import charts, core, theme, ui

OVERS = [f"{o}.{b}" for o in range(20) for b in range(6)]


def _balls(ob: str) -> int:
    o, b = ob.split(".")
    return int(o) * 6 + int(b)


def render():
    ui.page_head("Set up a chase", "Describe any moment in a T20 chase and see the model's chance that the "
                 "chasing team gets there.")

    left, right = st.columns([1, 1], gap="large")
    with left, st.container(border=True, key="card_inputs"):
        ui.box_title("The match so far")
        a, b = st.columns(2)
        target = a.number_input("Target", 60, 300, 180, step=1)
        with b:
            theme.league_switch("scenario")
        league = theme.current()["name"]
        ob = st.select_slider("Overs bowled", OVERS, value="14.0")
        bowled = _balls(ob)
        score = st.slider("Runs scored", 0, int(target) - 1, min(int(target) - 1, 120))
        wickets = st.slider("Wickets lost", 0, 9, 3)
        with st.expander("Last two overs"):
            crr = score / (bowled / 6) if bowled else 8.0
            last_runs = st.slider("Runs in the last 12 balls", 0, 60, int(round(min(crr * 2, 60))))
            last_wkts = st.slider("Wickets in the last 12 balls", 0, min(wickets, 6), min(wickets, 1))

    par = core.latest_par().get(league.lower(), 180.0)
    row = core.state_row(int(target), score, bowled, wickets, last_runs, last_wkts, int(league == "PSL"), par)
    p = float(core.predict(pd.DataFrame([row]))[0])
    with right:
        ui.block(
            f'<div class="readout"><div class="top"><span class="who">Chance the chasing team wins</span>{ui.ov(ob, on=True)}</div>'
            f'<div class="n">{ui.pct(p)}<small>%</small></div>'
            f'<div class="split"><i style="width:{p * 100:.1f}%"></i></div>'
            f'<div class="split-l"><span>Chasing <b>{ui.pct(p)}%</b></span><span>Defending <b>{ui.pct(1 - p)}%</b></span></div>'
            f'<div class="state"><div><div class="l">Need</div><div class="v">{row["runs_needed"]} <small>from {row["balls_left"]}</small></div></div>'
            f'<div><div class="l">Rate needed</div><div class="v">{row["rrr"]:.2f}</div></div>'
            f'<div><div class="l">Rate so far</div><div class="v">{row["crr"]:.2f}</div></div></div>'
            f'<div class="says">The defending team\'s chance is everything else: <b>{ui.pct(1 - p)}%</b>.</div></div>')

    ui.section("Runs needed against wickets in hand",
               f"Same {row['balls_left']} balls left. Each line is a number of wickets in hand; yours is highlighted")
    rn = np.arange(1, max(row["runs_needed"] * 2, 40) + 1)
    curves = {}
    for wl in sorted({2, 4, 6, 8, 10, 10 - wickets}):
        rows = [core.state_row(int(score + n), score, bowled, 10 - wl, last_runs, min(last_wkts, 10 - wl),
                               int(league == "PSL"), par) for n in rn]
        curves[wl] = (rn, core.predict(pd.DataFrame(rows)))
    st.plotly_chart(charts.scenario(curves, 10 - wickets, row["runs_needed"], p), width="stretch",
                    config=charts.NOBAR, theme=None)
    st.caption(f"Par for {league} this season is taken as {par:.0f}, the average first-innings total of its latest "
               "season. Target moves with runs needed so the score stays fixed. A chase the model has rarely seen, "
               "like needing 150 from 12 balls, is a guess beyond its data.")
