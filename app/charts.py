"""Plotly charts, coloured by the league theme: accent = chasing side, slate = defending side, ball colour = wickets."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from app import theme

FONT, MONO = "Space Grotesk, system-ui, sans-serif", "JetBrains Mono, ui-monospace, monospace"
NOBAR = {"displayModeBar": False}
_KEYS = ["INK", "INK_SOFT", "MUTED", "RULE", "GRID", "SURFACE", "ACCENT", "ACCENT_FILL", "NEUTRAL", "NEUTRAL_SOFT",
         "SLATE_FILL", "BALL"]


def _pal():
    """Colours of the league being watched."""
    c = theme.current()["chart"]
    return [c[k] for k in _KEYS]


def _base(fig: go.Figure, height: int, title: str = "", top: int = 24) -> go.Figure:
    INK, INK_SOFT, MUTED, RULE, GRID, SURFACE, ACCENT, ACCENT_FILL, NEUTRAL, NEUTRAL_SOFT, SLATE_FILL, BALL = _pal()
    axis = dict(gridcolor=GRID, zeroline=False, linecolor=RULE, showline=False, tickcolor=RULE, automargin=True,
                tickfont=dict(family=MONO, size=11, color=MUTED), title=dict(font=dict(size=12, color=MUTED), standoff=12))
    fig.update_layout(
        height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=INK_SOFT, size=13), margin=dict(l=20, r=20, t=top + (24 if title else 0), b=16),
        title=dict(text=title, x=0, xref="container", pad=dict(l=20), font=dict(size=15, color=INK)) if title else None,
        xaxis=axis, yaxis=axis, showlegend=False,
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=RULE, font=dict(color=INK, family=FONT)),
    )
    return fig


def worm(b: pd.DataFrame, selected: int, chaser_won: int, chaser: str, defender: str) -> go.Figure:
    """Tug of war: the chasing side's colour above 50% while it leads, slate below while the defending side does."""
    INK, INK_SOFT, MUTED, RULE, GRID, SURFACE, ACCENT, ACCENT_FILL, NEUTRAL, NEUTRAL_SOFT, SLATE_FILL, BALL = _pal()
    x = list(b.ball_idx) + [len(b)]
    y = np.array(list(b.p * 100) + [100.0 * chaser_won])
    hover = [f"{o}  {s}/{w}, need {n} from {bl}" for o, s, w, n, bl in
             zip(b.over_ball, b.score, b.wickets, b.runs_needed, b.balls_left)] + ["result"]
    fig = go.Figure()
    for part, fill in [(np.maximum(y, 50), ACCENT_FILL), (np.minimum(y, 50), SLATE_FILL)]:
        fig.add_scatter(x=x, y=[50] * len(x), mode="lines", line=dict(width=0), hoverinfo="skip")
        fig.add_scatter(x=x, y=part, mode="lines", line=dict(width=0, shape="spline", smoothing=0.3),
                        fill="tonexty", fillcolor=fill, hoverinfo="skip")
    fig.add_hline(y=50, line=dict(color=RULE, width=1))
    fig.add_scatter(x=x, y=y, mode="lines", line=dict(color=ACCENT, width=2.5, shape="spline", smoothing=0.3),
                    customdata=hover, hovertemplate="%{customdata}<br><b>%{y:.0f}%</b> chasing side<extra></extra>")
    wk = b[b.wicket == 1]
    if len(wk):
        fig.add_scatter(x=wk.ball_idx + 1, y=[y[i + 1] for i in wk.ball_idx], mode="markers",
                        marker=dict(size=9, color=BALL, line=dict(color=SURFACE, width=2)),
                        customdata=[f"{o}  wicket: {p}" for o, p in zip(wk.over_ball, wk.player_out)],
                        hovertemplate="%{customdata}<br>%{y:.0f}% after it<extra></extra>")
    fig.add_vline(x=selected, line=dict(color=INK_SOFT, width=1, dash="dot"))
    fig.add_scatter(x=[selected], y=[y[selected]], mode="markers", hoverinfo="skip",
                    marker=dict(size=13, color=ACCENT, line=dict(color=SURFACE, width=3)))
    for yy, text, color, anchor in [(97, f"{chaser} ahead", ACCENT, "top"), (3, f"{defender} ahead", INK_SOFT, "bottom")]:
        fig.add_annotation(x=0, xref="paper", y=yy, text=text, showarrow=False, xanchor="left", yanchor=anchor,
                           xshift=8, font=dict(size=12, color=color))
    over_start = b.groupby(b.over_ball.str.split(".").str[0].astype(int)).ball_idx.min()
    ticks = [(int(over_start[o]), str(o)) for o in range(0, 20, 2) if o in over_start.index]
    fig.update_xaxes(tickvals=[t for t, _ in ticks], ticktext=[l for _, l in ticks], title="over",
                     range=[-1, len(b) + 1], showgrid=False)
    fig.update_yaxes(range=[0, 100], tickvals=[0, 25, 50, 75, 100], ticksuffix="%", showgrid=False)
    return _base(fig, 400, top=16)


def manhattan(b: pd.DataFrame, selected_over: int | None) -> go.Figure:
    """Cricket's own chart: runs in each over of the chase, with wickets as red dots on top."""
    INK, INK_SOFT, MUTED, RULE, GRID, SURFACE, ACCENT, ACCENT_FILL, NEUTRAL, NEUTRAL_SOFT, SLATE_FILL, BALL = _pal()
    ov = b.over_ball.str.split(".").str[0].astype(int)
    per = b.groupby(ov).agg(runs=("ball_runs", "sum"), wkts=("wicket", "sum")).reindex(range(ov.max() + 1), fill_value=0)
    colors = [ACCENT if o == selected_over else NEUTRAL for o in per.index]
    fig = go.Figure(go.Bar(x=per.index + 1, y=per.runs, marker_color=colors, width=0.7,
                           hovertemplate="over %{x}: <b>%{y}</b> runs<extra></extra>"))
    wx, wy = [], []
    for o, r in per.iterrows():
        for k in range(int(r.wkts)):
            wx.append(o + 1)
            wy.append(r.runs + 2.2 + k * 2.6)
    if wx:
        fig.add_scatter(x=wx, y=wy, mode="markers", marker=dict(size=8, color=BALL, line=dict(color=SURFACE, width=1.5)),
                        hovertemplate="wicket in over %{x}<extra></extra>")
    fig.update_xaxes(title="over", dtick=1, range=[0.4, 20.6], showgrid=False)
    fig.update_yaxes(title="runs", rangemode="tozero")
    return _base(fig, 220, top=12)


def scenario(curves: dict[int, tuple[np.ndarray, np.ndarray]], current_wl: int, current_rn: int, current_p: float):
    """Chance against runs needed, one line per wickets-in-hand; the current one carries the accent."""
    INK, INK_SOFT, MUTED, RULE, GRID, SURFACE, ACCENT, ACCENT_FILL, NEUTRAL, NEUTRAL_SOFT, SLATE_FILL, BALL = _pal()
    fig = go.Figure()
    for wl, (rn, p) in sorted(curves.items()):
        on = wl == current_wl
        fig.add_scatter(x=rn, y=p * 100, mode="lines", line=dict(color=ACCENT if on else NEUTRAL, width=2.5 if on else 1.2),
                        hovertemplate=f"{wl} wickets left, need %{{x}}<br><b>%{{y:.0f}}%</b><extra></extra>")
        k = int(np.argmin(np.abs(p - 0.5)))
        if (on or wl in (min(curves), max(curves))) and 0.15 < p[k] < 0.85:
            fig.add_annotation(x=rn[k], y=float(p[k] * 100), text=f"{wl} wkts in hand" if on else f"{wl} wkts",
                               showarrow=False, xanchor="left" if not on else "right", yanchor="bottom" if not on else "top",
                               xshift=6 if not on else -8, yshift=2 if not on else -4, bgcolor=SURFACE,
                               font=dict(family=MONO, size=11, color=ACCENT if on else MUTED))
    fig.add_scatter(x=[current_rn], y=[current_p * 100], mode="markers", hoverinfo="skip",
                    marker=dict(size=12, color=ACCENT, line=dict(color=SURFACE, width=3)))
    fig.update_xaxes(title="runs still needed", rangemode="tozero")
    fig.update_yaxes(range=[0, 100], tickvals=[0, 25, 50, 75, 100], ticksuffix="%")
    return _base(fig, 360, top=20)


def calibration(c: pd.DataFrame) -> go.Figure:
    INK, INK_SOFT, MUTED, RULE, GRID, SURFACE, ACCENT, ACCENT_FILL, NEUTRAL, NEUTRAL_SOFT, SLATE_FILL, BALL = _pal()
    fig = go.Figure()
    fig.add_scatter(x=[0, 100], y=[0, 100], mode="lines", line=dict(color=NEUTRAL, dash="dot", width=1.2), hoverinfo="skip")
    fig.add_scatter(x=c.predicted * 100, y=c.actual * 100, mode="lines+markers", line=dict(color=ACCENT, width=2),
                    marker=dict(size=np.clip(np.sqrt(c.n) / 4, 6, 16), color=ACCENT, line=dict(color=SURFACE, width=2)),
                    customdata=c.n, hovertemplate="said %{x:.0f}%<br>happened %{y:.0f}%<br>%{customdata:,} balls<extra></extra>")
    fig.add_annotation(x=80, y=70, text="perfectly calibrated", showarrow=False, font=dict(color=MUTED, size=12), textangle=-38)
    fig.update_xaxes(title="predicted chance (%)", range=[0, 100])
    fig.update_yaxes(title="how often the chase was won (%)", range=[0, 100])
    return _base(fig, 380, top=20)


def trials(t: pd.DataFrame) -> go.Figure:
    INK, INK_SOFT, MUTED, RULE, GRID, SURFACE, ACCENT, ACCENT_FILL, NEUTRAL, NEUTRAL_SOFT, SLATE_FILL, BALL = _pal()
    done = t[t.state == "complete"].copy()
    pruned = t[t.state == "pruned"]
    fig = go.Figure()
    best = done.sort_values("number").value.cummin()
    fig.add_scatter(x=done.sort_values("number").number, y=best, mode="lines", line=dict(color=ACCENT, width=2, shape="hv"),
                    hovertemplate="best so far %{y:.4f}<extra></extra>")
    fig.add_scatter(x=done.number, y=done.value, mode="markers", marker=dict(size=7, color=NEUTRAL, line=dict(color=SURFACE, width=1)),
                    hovertemplate="trial %{x}<br>validation log loss %{y:.4f}<extra></extra>")
    lo = float(done.value.min())
    hi = float(min(done.value.quantile(0.9), done.value.max()))
    hi = lo + max(hi - lo, 0.004) * 1.15
    if len(pruned):
        fig.add_scatter(x=pruned.number, y=[hi] * len(pruned), mode="markers", cliponaxis=False,
                        marker=dict(size=7, symbol="x-thin", line=dict(color=MUTED, width=1.5)),
                        hovertemplate="trial %{x} pruned early<extra></extra>")
    fig.update_xaxes(title="trial")
    fig.update_yaxes(title="validation log loss (lower is better)", range=[lo - (hi - lo) * 0.08, hi])
    fig.add_annotation(x=1, xref="paper", y=hi, text="× pruned, ● finished, line = best so far", showarrow=False,
                       xanchor="right", yanchor="bottom", font=dict(size=11, color=MUTED))
    return _base(fig, 320, top=20)
