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
                 "that the chasing side wins, worked out before every ball from the score, the balls left and the "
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

    seen = ("Held back to test the model: it never saw this match" if year == test_year else
            "From the season used to tune the model, not to train it" if year == val_year else
            "From a season the model was trained on")

    options = list(range(len(mb) + 1))
    key = f"ball_{mid}"
    if key not in st.session_state:
        st.session_state[key] = int(delta.abs().idxmax())
    sel = st.session_state[key]
    pc = p[sel]
    chaser, defender = core.short_team(m.chaser), core.short_team(m.defender)

    if sel < len(mb):
        r = mb.iloc[sel]
        stamp = ui.ov(r.over_ball, on=True)
        cells = (f'<div class="cell"><div class="l">Need</div><div class="v">{r.runs_needed}</div><div class="s">runs</div></div>'
                 f'<div class="cell"><div class="l">Balls left</div><div class="v">{r.balls_left}</div><div class="s">rate {r.rrr:.2f}</div></div>'
                 f'<div class="cell"><div class="l">Wickets left</div><div class="v">{10 - r.wickets}</div><div class="s">{r.score}/{r.wickets}</div></div>')
        says = (f'<div class="says">On this ball: <b>{_what(r)}</b>. The chance goes from {ui.pct(pc)}% to '
                f'{ui.pct(p[sel + 1])}%.</div>')
    else:
        stamp = '<span class="ov on">Result</span>'
        cells = (f'<div class="cell"><div class="l">Final</div><div class="v">{m.final_score}</div><div class="s">for {m.final_wickets}</div></div>'
                 f'<div class="cell"><div class="l">Target</div><div class="v">{m.target}</div><div class="s">to win</div></div>'
                 f'<div class="cell"><div class="l">Balls used</div><div class="v">{m.balls_used}</div><div class="s">of 120</div></div>')
        says = f'<div class="says"><b>{html.escape(m.winner)}</b> won by {html.escape(m.margin)}.</div>'

    ui.block(
        f'<div class="board">'
        f'<div><div class="side">Chasing {m.target}</div><div class="chaser">{html.escape(m.chaser)}</div>'
        f'<div class="defender">against <b>{html.escape(m.defender)}</b></div>'
        f'<div class="meta">{m.date:%a %d %b %Y} · {html.escape(m.venue.split(",")[0])}<br>'
        f'{html.escape(m.winner)} won by {html.escape(m.margin)}<br><span class="unseen">{seen}</span></div></div>'
        f'<div><div class="top"><span class="who">Chance {html.escape(chaser)} win</span>{stamp}</div>'
        f'<div class="big"><span class="n">{ui.pct(pc)}</span><small>%</small></div>'
        f'<div class="split"><i style="width:{pc * 100:.1f}%"></i></div>'
        f'<div class="split-l"><span>{html.escape(chaser)} <b>{ui.pct(pc)}%</b></span>'
        f'<span>{html.escape(defender)} <b>{ui.pct(1 - pc)}%</b></span></div></div>'
        f'<div><div class="cells">{cells}</div>{says}</div>'
        f'</div>')

    fmt = lambda i: "Result" if i == len(mb) else mb.over_ball[i]
    st.select_slider("Move through the chase, ball by ball", options, key=key, format_func=fmt)

    with st.container(key="worm"):
        st.plotly_chart(charts.worm(mb, sel, int(m.chaser_won), chaser, defender), width="stretch",
                        config=charts.NOBAR, theme=None)
    ui.block(f'<div class="legend"><span><i style="background:var(--accent)"></i>{html.escape(chaser)} ahead</span>'
             f'<span><i style="background:var(--slate)"></i>{html.escape(defender)} ahead</span>'
             '<span><i class="dot" style="background:var(--ball)"></i>wicket</span></div>')

    ui.section("Runs in each over", "The Manhattan of the chase. The over you are on is in gold, red dots are wickets")
    sel_over = int(mb.over_ball[sel].split(".")[0]) if sel < len(mb) else None
    with st.container(key="manhattan"):
        st.plotly_chart(charts.manhattan(mb, sel_over), width="stretch", config=charts.NOBAR, theme=None)

    ui.section("The balls that moved it most", "The five deliveries that swung the chase the most")
    top = delta.abs().sort_values(ascending=False).head(5).index
    biggest = max(delta.abs().max(), 1e-6)
    rows = "".join(
        f'<div class="sw">{ui.ov(mb.over_ball[i])}<div><div class="what">{_what(mb.iloc[i])}</div>'
        f'<div class="who">{mb.score[i]}/{mb.wickets[i]}, needing {mb.runs_needed[i]} from {mb.balls_left[i]}</div></div>'
        f'<div class="bar"><i class="{"up" if delta[i] > 0 else "wk" if mb.wicket[i] else ""}" '
        f'style="width:{abs(delta[i]) / biggest * 100:.0f}%"></i></div>'
        f'<span class="d">{"+" if delta[i] > 0 else "−"}{abs(delta[i]) * 100:.0f} pts</span></div>'
        for i in sorted(top, key=lambda i: -abs(delta[i])))
    ui.block(f'<div class="swings">{rows}</div>')
    st.caption("Points are percentage points of the chasing side's chance. Gold helped the chase, slate hurt it, "
               "red was a wicket.")
