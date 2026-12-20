"""Small HTML building blocks and the stylesheet."""
from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

CSS = Path(__file__).resolve().parent / "assets" / "style.css"
_e = html.escape

_INFO = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" '
         'stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>')


def block(s: str):
    st.markdown(s, unsafe_allow_html=True)


def inject_css():
    from app import theme
    block(f"<style>{CSS.read_text()}\n{theme.css_overrides()}</style>")


def page_head(title: str, text: str = ""):
    block(f'<div class="page-head"><h1>{_e(title)}</h1>{f"<p>{text}</p>" if text else ""}</div>')


def section(title: str, sub: str = ""):
    block(f'<div class="sec"><h2>{_e(title)}</h2>{f"<div class=sub>{sub}</div>" if sub else ""}</div>')


def ov(over_ball: str, on: bool = False) -> str:
    """The signature: an over.ball stamp, e.g. 17.3"""
    return f'<span class="ov{" on" if on else ""}">{_e(over_ball)}</span>'


def pct(p: float) -> str:
    return f"{p * 100:.0f}"


def kpis(items: list[tuple[str, str]]):
    block('<div class="kpis">' + "".join(
        f'<div class="kpi{" hl" if i == 0 else ""}"><div class="n">{n}</div><div class="t">{_e(t)}</div></div>'
        for i, (n, t) in enumerate(items)) + "</div>")


def note(msg: str):
    block(f'<div class="note">{_INFO}<div>{msg}</div></div>')


def box_title(title: str, sub: str = ""):
    block(f'<div class="box-title">{_e(title)}</div>' + (f'<div class="box-sub">{_e(sub)}</div>' if sub else ""))


def chips(d: dict):
    fmt = lambda v: f"{v:.3g}" if isinstance(v, float) else str(v)
    block('<div class="chips">' + "".join(f"<span>{_e(k)} <b>{_e(fmt(v))}</b></span>" for k, v in d.items()) + "</div>")


def steps(items: list[tuple[str, str]]):
    block('<ol class="flow">' + "".join(f'<li><span class="t">{_e(t)}</span><span class="d">{_e(d)}</span></li>'
                                       for t, d in items) + "</ol>")


def table(rows: list[list], head: list[str], numeric: set[int] = frozenset(), highlight_first=False):
    h = "".join(f'<th class="{"r" if i in numeric else ""}">{_e(c)}</th>' for i, c in enumerate(head))
    b = "".join(f'<tr class="{"hl" if highlight_first and j == 0 else ""}">' +
                "".join(f'<td class="{"r" if i in numeric else ""}">{_e(str(v))}</td>' for i, v in enumerate(r)) + "</tr>"
                for j, r in enumerate(rows))
    block(f'<div class="tbl-wrap"><table class="tbl"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>')


def footer():
    block('<div class="foot"><span>T20 Win Probability. Ball-by-ball data from Cricsheet (ODC-BY). '
          'PyTorch, Optuna, MLflow and Streamlit</span><span>'
          '<a href="https://cricsheet.org" target="_blank" rel="noopener">Cricsheet</a></span></div>')
