"""League themes and team crests.

The app re-themes with the league being watched: deep green under the PSL lights, deep blue and
saffron for the IPL. Crests are original monogram badges in each side's colours, drawn as SVG so
they stay sharp at any size. They are not the teams' official logos.
"""
from __future__ import annotations

import html

import streamlit as st

THEMES = {
    "psl": {
        "name": "PSL",
        "css": {
            "--paper": "#06110C", "--card": "#0B1912", "--tint": "#11231A", "--raised": "#173022", "--inset": "#040B08",
            "--line": "rgba(232,245,238,.08)", "--line-2": "rgba(232,245,238,.16)",
            "--ink": "#ECF4EF", "--ink-soft": "#A1B5AA", "--muted": "#7B9186",
            "--accent": "#3DDC84", "--accent-ink": "#6BE7A3", "--accent-tint": "rgba(61,220,132,.14)", "--on-accent": "#04130B",
            "--slate": "#5E7A6E", "--ball": "#E0533D",
        },
        "chart": dict(INK="#ECF4EF", INK_SOFT="#A1B5AA", MUTED="#7B9186", RULE="#22382C", GRID="#142A1E",
                      SURFACE="#0B1912", ACCENT="#3DDC84", ACCENT_FILL="rgba(61,220,132,.22)", NEUTRAL="#5E7A6E",
                      NEUTRAL_SOFT="#2A4236", SLATE_FILL="rgba(94,122,110,.30)", BALL="#E0533D"),
    },
    "ipl": {
        "name": "IPL",
        "css": {
            "--paper": "#060A1A", "--card": "#0B1230", "--tint": "#111A40", "--raised": "#18234F", "--inset": "#040716",
            "--line": "rgba(232,238,255,.08)", "--line-2": "rgba(232,238,255,.16)",
            "--ink": "#EEF1FF", "--ink-soft": "#A6AED0", "--muted": "#7F89B2",
            "--accent": "#FF9F1C", "--accent-ink": "#FFB54D", "--accent-tint": "rgba(255,159,28,.14)", "--on-accent": "#1A0E00",
            "--slate": "#4B5E96", "--ball": "#FF4D6D",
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


def css_overrides() -> str:
    return ":root { " + " ".join(f"{k}: {v};" for k, v in current()["css"].items()) + " }"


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


def crest(name: str, size: int = 40) -> str:
    """An original monogram crest: a shield in the team's colour with its initials, as crisp SVG."""
    initials, color = _team(name)
    ink = "#0B0B0B" if _light(color) else "#FFFFFF"
    fs = {1: 18, 2: 15, 3: 12}.get(len(initials), 11)
    return (f'<svg class="crest" width="{size}" height="{size}" viewBox="0 0 40 40" role="img" aria-label="{html.escape(name)}">'
            f'<path d="M20 2.5 34.5 7.5v12c0 9-6.2 15.4-14.5 18.5C11.7 34.9 5.5 28.5 5.5 19.5v-12Z" fill="{color}"/>'
            f'<path d="M20 2.5 34.5 7.5v12c0 9-6.2 15.4-14.5 18.5C11.7 34.9 5.5 28.5 5.5 19.5v-12Z" fill="none" '
            f'stroke="rgba(255,255,255,.28)" stroke-width="1"/>'
            f'<path d="M9 9.6 20 5.8l11 3.8" fill="none" stroke="rgba(255,255,255,.22)" stroke-width="1"/>'
            f'<text x="20" y="22.5" text-anchor="middle" dominant-baseline="middle" fill="{ink}" '
            f'font-family="Space Grotesk, system-ui, sans-serif" font-weight="600" font-size="{fs}" '
            f'letter-spacing=".02em">{html.escape(initials)}</text></svg>')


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
