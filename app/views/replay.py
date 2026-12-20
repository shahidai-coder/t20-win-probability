import html

import pandas as pd
import streamlit as st

from urllib.parse import urlencode

from app import charts, core, theme, ui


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


def _picker(ms: pd.DataFrame, league: str, year: int, selected: str):
    """Every match of the season as a card with both crests. A card is a link, so it can be shared."""
    cards = []
    for r in ms.itertuples():
        href = "?" + urlencode({"league": league, "season": year, "match": r.match_id})
        won = "won" if r.chaser_won else ""
        res = f"{'chased it' if r.chaser_won else 'fell short'} · {r.date:%d %b}"
        cards.append(
            f'<a class="pick{" on" if r.match_id == selected else ""}" href="{href}" target="_self">'
            f'{theme.crest(r.chaser, 34)}<span class="t"><b>{html.escape(r.chaser)} v {html.escape(r.defender)}</b>'
            f'<span class="{won}">chasing {r.target} · {res}</span></span>{theme.crest(r.defender, 34)}</a>')
    with st.container(key="picker"):
        ui.block(f'<div class="picker">{"".join(cards)}</div>')


def render():
    league = theme.league()
    matches, balls = core.league_data(league)
    meta = core.meta()
    test_year, val_year = meta["split"]["test_year"], meta["split"]["val_year"]
    name = theme.current()["name"]

    ui.page_head("Watch a chase", f"Pick {'an' if name == 'IPL' else 'a'} {name} match and step through the chase. The number is the model's chance "
                 "that the chasing side wins, worked out before every ball from the score, the balls left and the "
                 "wickets in hand.")

    a, b, _ = st.columns([1, 1, 2], gap="small", vertical_alignment="bottom")
    with a:
        theme.league_switch("replay")
    years = sorted(matches.year.unique(), reverse=True)
    skey = f"season_{league}"
    if st.session_state.get(skey) not in years:
        st.session_state[skey] = years[0]
    year = b.selectbox("Season", years, key=skey, format_func=lambda y: f"{name} {y}")
    ms = matches[matches.year == year]

    mkey = f"match_{league}"
    if st.session_state.get(mkey) not in set(ms.match_id):
        st.session_state[mkey] = ms.loc[ms.swing.idxmax(), "match_id"] if year == years[0] else ms.match_id.iloc[0]
    mid = st.session_state[mkey]
    st.caption(f"{len(ms)} matches in {name} {year}. Pick one; it opens on the tensest chase of the latest season.")
    _picker(ms, league, year, mid)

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
        f'<div><div class="side">Chasing {m.target}</div>'
        f'<div class="team">{theme.crest(m.chaser, 56)}<div class="chaser">{html.escape(m.chaser)}</div></div>'
        f'<div class="vsrow">against {theme.crest(m.defender, 26)}<b>{html.escape(m.defender)}</b></div>'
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

    ui.section("Runs in each over", "The Manhattan of the chase. The over you are on is highlighted, the dots are wickets")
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
    st.caption("Points are percentage points of the chasing side's chance. Bright bars helped the chase, muted bars "
               "hurt it, and wicket-coloured bars were wickets.")
