"""League themes and team crests.

The app re-themes with the league being watched: deep green under the PSL lights, deep blue and
saffron for the IPL. Crests are original monogram badges in each side's colours, drawn as SVG so
they stay sharp at any size. They are not the teams' official logos.
"""
from __future__ import annotations

import html
import re
from functools import lru_cache
from pathlib import Path

import streamlit as st

CRESTS = Path(__file__).resolve().parent / "static" / "crests"

THEMES = {
    "psl": {
        # Floodlit teal: a deep teal night with electric lime for the chasing side.
        "name": "PSL", "mode": "dark",
        "css": {
            "--paper": "#0F2329", "--card": "#15303A", "--tint": "#1C3B46", "--raised": "#234652", "--inset": "#0B1C21",
            "--line": "rgba(236,248,250,.09)", "--line-2": "rgba(236,248,250,.18)",
            "--ink": "#F0F7F8", "--ink-soft": "#B1C8CD", "--muted": "#8BA6AC",
            "--accent": "#C8F25A", "--accent-ink": "#D6F77F", "--accent-tint": "rgba(200,242,90,.13)", "--on-accent": "#17200A",
            "--slate": "#6E9099", "--ball": "#FF7A59", "--shadow": "0 1px 2px rgba(0,0,0,.14), 0 8px 24px rgba(0,0,0,.16)",
        },
        "chart": dict(INK="#F0F7F8", INK_SOFT="#B1C8CD", MUTED="#8BA6AC", RULE="#2C4C57", GRID="#1C3B46",
                      SURFACE="#15303A", ACCENT="#C8F25A", ACCENT_FILL="rgba(200,242,90,.20)", NEUTRAL="#6E9099",
                      NEUTRAL_SOFT="#335560", SLATE_FILL="rgba(110,144,153,.26)", BALL="#FF7A59"),
    },
    "ipl": {
        "name": "IPL", "mode": "dark",
        "css": {
            "--paper": "#060A1A", "--card": "#0B1230", "--tint": "#111A40", "--raised": "#18234F", "--inset": "#040716",
            "--line": "rgba(232,238,255,.08)", "--line-2": "rgba(232,238,255,.16)",
            "--ink": "#EEF1FF", "--ink-soft": "#A6AED0", "--muted": "#7F89B2",
            "--accent": "#FF9F1C", "--accent-ink": "#FFB54D", "--accent-tint": "rgba(255,159,28,.14)", "--on-accent": "#1A0E00",
            "--slate": "#4B5E96", "--ball": "#FF4D6D", "--shadow": "none",
        },
        "chart": dict(INK="#EEF1FF", INK_SOFT="#A6AED0", MUTED="#7F89B2", RULE="#24305E", GRID="#141C40",
                      SURFACE="#0B1230", ACCENT="#FF9F1C", ACCENT_FILL="rgba(255,159,28,.22)", NEUTRAL="#4B5E96",
                      NEUTRAL_SOFT="#28356A", SLATE_FILL="rgba(75,94,150,.34)", BALL="#FF4D6D"),
    },
}

# (initials, colour) for every side in the data. Colours follow each team's kit; crests are our own design.
TEAMS = {
    # PSL
    "Islamabad United": ("IU", "#E4002B"), "Peshawar Zalmi": ("PZ", "#FFC20E"),
    "Quetta Gladiators": ("QG", "#6B2C91"), "Lahore Qalandars": ("LQ", "#00A651"),
    "Karachi Kings": ("KK", "#0A4DA2"), "Multan Sultans": ("MS", "#00A19A"),
    "Hyderabad Kingsmen": ("HK", "#F57C00"), "Rawalpindiz": ("RP", "#8B1E3F"),
    # IPL
    "Mumbai Indians": ("MI", "#004BA0"), "Chennai Super Kings": ("CSK", "#FDB913"),
    "Royal Challengers Bangalore": ("RCB", "#D11D26"), "Royal Challengers Bengaluru": ("RCB", "#D11D26"),
    "Kolkata Knight Riders": ("KKR", "#3A225D"), "Sunrisers Hyderabad": ("SRH", "#F26522"),
    "Rajasthan Royals": ("RR", "#EA1A85"), "Delhi Daredevils": ("DD", "#1B3F95"), "Delhi Capitals": ("DC", "#17479E"),
    "Kings XI Punjab": ("KXI", "#DD1F2D"), "Punjab Kings": ("PK", "#DD1F2D"), "Gujarat Titans": ("GT", "#1B2133"),
    "Lucknow Super Giants": ("LSG", "#0A84C6"), "Deccan Chargers": ("DEC", "#5B7DB1"), "Pune Warriors": ("PW", "#2F9BE3"),
    "Gujarat Lions": ("GL", "#E04F16"), "Rising Pune Supergiant": ("RPS", "#6F2A8F"),
    "Rising Pune Supergiants": ("RPS", "#6F2A8F"), "Kochi Tuskers Kerala": ("KTK", "#F47920"),
}


def league() -> str:
    return st.session_state.get("league", "psl")


def current() -> dict:
    return THEMES[league()]


# Streamlit draws its own widgets from config.toml (dark). In the light theme these rules repaint them.
LIGHT_WIDGETS = """
.stApp { color-scheme: light; }
[data-testid="stHeader"] nav a p, [data-testid="stHeader"] nav a span, [data-testid="stTopNavLinkContainer"] p,
[data-testid="stTopNavLinkContainer"] span { color: var(--ink) !important; }
[data-testid="stHeader"] nav a[aria-current="page"], [data-testid="stTopNavLinkContainer"] a[aria-current="page"] { background: var(--tint) !important; }
[data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] { color: var(--ink) !important; }
[data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="base-input"] { background-color: var(--card) !important; border-color: var(--line-2) !important; }
[data-baseweb="select"] *, [data-baseweb="input"] input, [data-baseweb="base-input"] input { color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important; }
[data-baseweb="select"] svg { fill: var(--muted) !important; color: var(--muted) !important; }
[data-testid="stSelectbox"] [data-baseweb="select"] div, [data-testid="stSelectbox"] [data-baseweb="select"] input {
  background-color: var(--card) !important; color: var(--ink) !important; }
[data-testid="stSelectbox"] [data-baseweb="select"] > div { border: 1px solid var(--line-2) !important; }
[data-baseweb="slider"] [role="slider"] { background-color: var(--accent) !important; }
[data-baseweb="popover"] > div, [data-baseweb="menu"], [data-baseweb="popover"] ul { background-color: var(--card) !important; color: var(--ink) !important; }
[data-baseweb="popover"] li { color: var(--ink) !important; }
[data-baseweb="popover"] li:hover, [data-baseweb="popover"] li[aria-selected="true"] { background-color: var(--tint) !important; }
[data-testid="stSliderTickBarMin"], [data-testid="stSliderTickBarMax"] { color: var(--muted) !important; }
[data-testid="stButtonGroup"] button { background-color: var(--card) !important; color: var(--ink-soft) !important; border-color: var(--line-2) !important; }
[data-testid="stButtonGroup"] button p { color: inherit !important; }
[data-testid="stNumberInput"] button { background-color: var(--tint) !important; color: var(--ink) !important; }
[data-testid="stNumberInput"] input, [data-testid="stNumberInput"] [data-baseweb="input"],
[data-testid="stNumberInput"] [data-baseweb="input"] > div { background-color: var(--card) !important; color: var(--ink) !important;
  -webkit-text-fill-color: var(--ink) !important; }
[data-testid="stExpander"] details, [data-testid="stExpander"] summary { background-color: var(--card) !important; color: var(--ink) !important; }
[data-testid="stExpander"] summary svg { color: var(--ink) !important; fill: var(--ink) !important; }
[data-testid="stCode"] pre, [data-testid="stCode"] code { background-color: var(--tint) !important; color: var(--ink) !important; }
[data-testid="stCaptionContainer"] p { color: var(--muted) !important; }
[data-testid="stHeaderActionElements"], [data-testid="stToolbar"] button { color: var(--ink) !important; }
.board, .kpi, .swings, .pick, [data-testid="stPlotlyChart"], [class*="st-key-card_"], .tbl-wrap, .readout { box-shadow: var(--shadow); }
.pick:hover { box-shadow: 0 1px 2px rgba(15,31,24,.06), 0 8px 24px rgba(15,31,24,.08); }
.crest { filter: none; }
"""


def css_overrides() -> str:
    t = current()
    css = ":root { " + " ".join(f"{k}: {v};" for k, v in t["css"].items()) + f" color-scheme: {t['mode']}; }}"
    return css + (LIGHT_WIDGETS if t["mode"] == "light" else "")


def logo_file() -> str:
    return "logo-light.svg" if current()["mode"] == "light" else "logo.svg"


def _team(name: str) -> tuple[str, str]:
    if name in TEAMS:
        return TEAMS[name]
    words = [w for w in name.split() if w[0].isupper()]
    initials = "".join(w[0] for w in words)[:3] or name[:2].upper()
    hue = sum(map(ord, name)) % 360
    return initials, f"hsl({hue} 55% 45%)"


def _light(hex_color: str) -> bool:
    if not hex_color.startswith("#"):
        return False
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.299 * r + 0.587 * g + 0.114 * b > 150


def _shade(hex_color: str, f: float) -> str:
    """f < 0 darkens, f > 0 lightens."""
    if not hex_color.startswith("#"):
        return hex_color
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    t = 255 if f > 0 else 0
    f = abs(f)
    return "#" + "".join(f"{int(c + (t - c) * f):02X}" for c in (r, g, b))


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@lru_cache(maxsize=None)
def _image_for(name: str) -> str | None:
    """A logo image you added yourself in app/static/crests/<team-slug>.png|svg|webp, if there is one."""
    for ext in ("svg", "png", "webp"):
        if (CRESTS / f"{slug(name)}.{ext}").exists():
            return f"/app/static/crests/{slug(name)}.{ext}"
    return None


# Badge outlines in a 40x40 box. Each team gets one by a stable hash, so the set feels like a league of clubs.
_SHAPES = {
    "shield": "M20 2.5 34.5 7.5v12c0 9-6.2 15.4-14.5 18.5C11.7 34.9 5.5 28.5 5.5 19.5v-12Z",
    "roundel": "M20 3a17 17 0 1 0 0.01 0Z",
    "hex": "M20 2.5 35 11v18L20 37.5 5 29V11Z",
    "pennant": "M6 4h28v20c0 6-6.5 10.5-14 13.5C12.5 34.5 6 30 6 24Z",
}
# Patterns drawn inside the badge, in the team's colour and a deeper shade of it.
_PATTERNS = {
    "split": '<path d="M0 0h20v40H0Z" fill="{dark}"/>',
    "diagonal": '<path d="M0 26 40 6v34H0Z" fill="{dark}"/>',
    "stripes": '<path d="M8 0h5v40H8ZM18 0h5v40h-5ZM28 0h5v40h-5Z" fill="{dark}" opacity=".75"/>',
    "chevron": '<path d="M0 22 20 32 40 22v18H0Z" fill="{dark}"/><path d="M0 18 20 28 40 18v3L20 31 0 21Z" fill="{light}" opacity=".55"/>',
    "band": '<path d="M0 15h40v10H0Z" fill="{dark}"/>',
}


def crest(name: str, size: int = 40) -> str:
    """The team's image from app/static/crests if you added one, otherwise an original club-style badge:
    a shape and a pattern in the team's kit colour, a soft sheen and its initials. Not the official logo."""
    img = _image_for(name)
    if img:
        return (f'<img class="crest" src="{img}" width="{size}" height="{size}" alt="{html.escape(name)}" '
                f'style="object-fit:contain">')
    initials, color = _team(name)
    h = sum((i + 1) * ord(c) for i, c in enumerate(name))
    shape = _SHAPES[list(_SHAPES)[h % len(_SHAPES)]]
    pattern = _PATTERNS[list(_PATTERNS)[(h // 7) % len(_PATTERNS)]].format(dark=_shade(color, -0.32),
                                                                           light=_shade(color, 0.45))
    ink = "#111111" if _light(color) else "#FFFFFF"
    fs = {1: 15, 2: 12.5, 3: 9.5}.get(len(initials), 9)
    uid = slug(name)
    return (
        f'<svg class="crest" width="{size}" height="{size}" viewBox="0 0 40 40" role="img" aria-label="{html.escape(name)}">'
        f'<defs><clipPath id="c-{uid}"><path d="{shape}"/></clipPath>'
        f'<linearGradient id="g-{uid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".28"/>'
        f'<stop offset=".55" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>'
        f'<g clip-path="url(#c-{uid})"><rect width="40" height="40" fill="{color}"/>{pattern}'
        f'<rect width="40" height="40" fill="url(#g-{uid})"/></g>'
        f'<path d="{shape}" fill="none" stroke="{_shade(color, -0.45)}" stroke-width="1.6"/>'
        f'<path d="{shape}" fill="none" stroke="rgba(255,255,255,.35)" stroke-width=".7" transform="translate(20 20) scale(.86) translate(-20 -20)"/>'
        f'<circle cx="20" cy="20.5" r="9.2" fill="{_shade(color, -0.5) if not _light(color) else _shade(color, 0.6)}" opacity=".55"/>'
        f'<text x="20" y="21" text-anchor="middle" dominant-baseline="middle" fill="{ink}" '
        f'font-family="Space Grotesk, system-ui, sans-serif" font-weight="600" font-size="{fs}" letter-spacing=".02em">'
        f'{html.escape(initials)}</text></svg>')


def league_switch(where: str):
    """A PSL / IPL switch. The choice lives in a plain session key, so it survives moving between pages."""
    key = f"lg_{where}"

    def _set():
        if st.session_state.get(key):
            st.session_state["league"] = st.session_state[key]

    st.session_state[key] = league()
    st.segmented_control("League", list(THEMES), key=key, on_change=_set,
                         format_func=lambda k: THEMES[k]["name"])


def apply_query_params():
    """Links on the match cards reload the page with ?league=&season=&match= ; read them once per visit."""
    qp = st.query_params
    if st.session_state.get("_qp_done"):
        return
    st.session_state["_qp_done"] = True
    lg = qp.get("league")
    if lg in THEMES:
        st.session_state["league"] = lg
    if qp.get("season", "").isdigit():
        st.session_state[f"season_{league()}"] = int(qp["season"])
    if qp.get("match"):
        st.session_state[f"match_{league()}"] = qp["match"]
