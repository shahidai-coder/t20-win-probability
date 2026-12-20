import html

import pandas as pd
import streamlit as st

from app import charts, core, ui


def _label(r) -> str:
    stage = f" · {r.stage}" if r.stage and not r.stage.startswith("Match") else ""
    return f"{r.chaser} chasing {r.target} v {r.defender} · {r.date:%d %b}{stage}"


def _what(b) -> str:
    if b.wicket:
        return f"{html.escape(b.player_out or b.batter)} out, bowled by {html.escape(b.bowler)}"
    runs = int(b.ball_runs)
    if not b.legal:
        return f"{runs} extra{'s' if runs != 1 else ''}, {html.escape(b.bowler)} to {html.escape(b.batter)}"
    word = {0: "dot ball", 1: "a single", 4: "four", 6: "six"}.get(runs, f"{runs} runs")
    return f"{html.escape(b.batter)}, {word} off {html.escape(b.bowler)}"


def render():
    matches, balls = core.psl()
    meta = core.meta()
    test_year, val_year = meta["split"]["test_year"], meta["split"]["val_year"]

    ui.page_head("Watch a chase", "Pick a PSL match and step through the chase. The number is the model's chance "
                 "that the chasing team wins, worked out before every ball from the score, the overs left and the "
                 "wickets in hand.")

    a, b = st.columns([1, 3], gap="small")
    years = sorted(matches.year.unique(), reverse=True)
    year = a.selectbox("Season", years, format_func=lambda y: f"PSL {y}")
    ms = matches[matches.year == year]
    labels = {r.match_id: _label(r) for r in ms.itertuples()}
    ids = list(labels)
    tense = ids.index(ms.loc[ms.swing.idxmax(), "match_id"]) if year == years[0] else 0
    mid = b.selectbox("Match", ids, index=tense, format_func=labels.get, key=f"match_{year}")
    m = ms.set_index("match_id").loc[mid]
    mb = balls[balls.match_id == mid].sort_values("ball_idx").reset_index(drop=True)

    # chance before every ball, plus the result as the last point
    p = list(mb.p) + [float(m.chaser_won)]
    delta = pd.Series([p[i + 1] - p[i] for i in range(len(mb))])

    seen = ("This season was held back to test the model, so it never saw this match."
            if year == test_year else
            "This season was used to choose the model's settings, not to train it." if year == val_year else
            "The model was trained on this season.")
    ui.block(f'<div class="fixture"><span class="teams"><span class="chaser">{html.escape(m.chaser)}</span> '
             f'<span class="vs">chasing {m.target} against</span> {html.escape(m.defender)}</span></div>'
             f'<div class="fixture-meta">{m.date:%A %d %B %Y} · {html.escape(m.venue)} · '
             f'{html.escape(m.winner)} won by {html.escape(m.margin)} · <span class="unseen">{seen}</span></div>')

    options = list(range(len(mb) + 1))
    key = f"ball_{mid}"
    if key not in st.session_state:
        st.session_state[key] = int(delta.abs().idxmax())
    fmt = lambda i: "Result" if i == len(mb) else mb.over_ball[i]
    sel = st.select_slider("Before ball", options, key=key, format_func=fmt)

    left, right = st.columns([1.7, 1], gap="medium")
    with left, st.container(key="worm"):
        st.plotly_chart(charts.worm(mb, sel, int(m.chaser_won)), width="stretch", config=charts.NOBAR, theme=None)
    with right:
        pc = p[sel]
        if sel < len(mb):
            r = mb.iloc[sel]
            stamp = ui.ov(r.over_ball, on=True)
            state = (f'<div><div class="l">Score</div><div class="v">{r.score}/{r.wickets}</div></div>'
                     f'<div><div class="l">Need</div><div class="v">{r.runs_needed} <small>from {r.balls_left}</small></div></div>'
                     f'<div><div class="l">Rate needed</div><div class="v">{r.rrr:.2f}</div></div>')
            after = p[sel + 1]
            says = (f'<div class="says">On this ball: <b>{_what(r)}</b>. The chance goes from '
                    f'{ui.pct(pc)}% to {ui.pct(after)}%.</div>')
        else:
            stamp = '<span class="ov on">Result</span>'
            state = (f'<div><div class="l">Final</div><div class="v">{m.final_score}/{m.final_wickets}</div></div>'
                     f'<div><div class="l">Target</div><div class="v">{m.target}</div></div>'
                     f'<div><div class="l">Balls used</div><div class="v">{m.balls_used}</div></div>')
            says = f'<div class="says"><b>{html.escape(m.winner)}</b> won by {html.escape(m.margin)}.</div>'
        ui.block(
            f'<div class="readout"><div class="top"><span class="who">Chance {html.escape(core.short_team(m.chaser))} win</span>{stamp}</div>'
            f'<div class="n">{ui.pct(pc)}<small>%</small></div>'
            f'<div class="split"><i style="width:{pc * 100:.1f}%"></i></div>'
            f'<div class="split-l"><span>{html.escape(core.short_team(m.chaser))} <b>{ui.pct(pc)}%</b></span>'
            f'<span>{html.escape(core.short_team(m.defender))} <b>{ui.pct(1 - pc)}%</b></span></div>'
            f'<div class="state">{state}</div>{says}</div>')

    ui.section("The balls that moved it most", "The five deliveries that changed the chasing team's chance the most")
    top = delta.abs().sort_values(ascending=False).head(5).index
    biggest = max(delta.abs().max(), 1e-6)
    rows = "".join(
        f'<div class="sw">{ui.ov(mb.over_ball[i])}<div><div class="what">{_what(mb.iloc[i])}</div>'
        f'<div class="who">{mb.score[i]}/{mb.wickets[i]}, needing {mb.runs_needed[i]} from {mb.balls_left[i]}</div></div>'
        f'<div class="bar"><i class="{"up" if delta[i] > 0 else ""}" style="width:{abs(delta[i]) / biggest * 100:.0f}%"></i></div>'
        f'<span class="d">{"+" if delta[i] > 0 else "−"}{abs(delta[i]) * 100:.0f} pts</span></div>'
        for i in sorted(top, key=lambda i: -abs(delta[i])))
    ui.block(f'<div class="swings">{rows}</div>')
    st.caption("Points are percentage points of the chasing team's chance. Gold bars helped the chase, grey bars hurt it.")
