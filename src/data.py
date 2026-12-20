"""Turn Cricsheet ball-by-ball JSON into one row per delivery of every usable chase.

Run from the project root:  python -m src.data

Input : data/raw/psl_json.zip and data/raw/ipl_json.zip from https://cricsheet.org/downloads/
Output: data/processed/chase_balls.parquet and data/processed/matches.parquet

Every feature describes the state of the chase BEFORE the delivery is bowled, so the
model never sees the ball it is predicting. A match is kept only when the result is a
plain win over a full 20 overs: no-results, ties, super overs and rain-reduced (DLS)
games are dropped, because their target or their label means something different.
"""
from __future__ import annotations

import json
import zipfile
from collections import deque

import numpy as np
import pandas as pd

from src.config import BALLS_PATH, LEAGUES, MATCHES_PATH, PROCESSED_DIR, RAW_DIR, RESULTS_DIR

NOT_DISMISSALS = {"retired hurt", "retired not out"}
PRIOR_RATE, PRIOR_OVERS = 8.0, 2.0


def current_rate(score: float, legal_balls: int) -> float:
    """Run rate so far, smoothed toward 8 an over with two overs of pretend history.

    A raw rate is wild at the start: a four off the first ball is 24 an over. Shrinking it
    means one big hit early cannot swing the chance on its own, while after a few overs the
    real rate dominates.
    """
    return (score + PRIOR_RATE * PRIOR_OVERS) / (legal_balls / 6 + PRIOR_OVERS)


def _is_legal(d: dict) -> bool:
    ex = d.get("extras", {})
    return "wides" not in ex and "noballs" not in ex


def _usable(info: dict, innings: list) -> tuple[bool, str]:
    out = info.get("outcome", {})
    if info.get("match_type") != "T20" or info.get("overs") != 20:
        return False, "not a 20-over T20"
    if "winner" not in out:
        return False, out.get("result", "no winner")            # no result, tie
    if "method" in out:
        return False, "rain-affected (DLS)"
    if len(innings) < 2 or innings[1].get("super_over"):
        return False, "no second innings"
    tgt = innings[1].get("target", {})
    if tgt.get("overs", 20) != 20:
        return False, "target reduced"
    return True, ""


def _innings_total(inn: dict) -> int:
    return sum(d["runs"]["total"] for o in inn["overs"] for d in o["deliveries"])


def parse_match(match_id: str, league: str, doc: dict):
    info, innings = doc["info"], doc.get("innings", [])
    ok, why = _usable(info, innings)
    if not ok:
        return None, None, why

    first, chase = innings[0], innings[1]
    target = chase.get("target", {}).get("runs") or _innings_total(first) + 1
    chaser = chase["team"]
    defender = next(t for t in info["teams"] if t != chaser)
    winner = info["outcome"]["winner"]
    by = info["outcome"].get("by", {})
    margin = (f"{by['wickets']} wickets" if "wickets" in by else f"{by['runs']} runs" if "runs" in by else "")
    date = pd.Timestamp(info["dates"][0])
    ev = info.get("event", {})

    match = dict(
        match_id=match_id, league=league, year=date.year, date=date, venue=info.get("venue", ""),
        city=info.get("city", ""), batting_first=first["team"], chaser=chaser, defender=defender,
        first_innings=target - 1, target=target, winner=winner, chaser_won=int(winner == chaser), margin=margin,
        stage=str(ev.get("stage", "") or (f"Match {ev['match_number']}" if "match_number" in ev else "")),
    )

    rows, score, wkts, legal = [], 0, 0, 0
    recent = deque(maxlen=12)            # (runs, wicket) of the last 12 deliveries
    for o in chase["overs"]:
        legal_in_over = 0
        for d in o["deliveries"]:
            runs_needed = target - score
            balls_left = 120 - legal
            wickets_left = 10 - wkts
            crr = current_rate(score, legal)
            rrr = min(runs_needed / (balls_left / 6), 36.0) if balls_left else 36.0
            rows.append(dict(
                match_id=match_id, league=league, year=date.year, is_psl=int(league == "psl"),
                ball_idx=len(rows), over_ball=f"{o['over']}.{legal_in_over + 1}",
                score=score, wickets=wkts,
                runs_needed=runs_needed, balls_left=balls_left, wickets_left=wickets_left, target=target,
                crr=crr, rrr=rrr, rr_gap=rrr - crr,
                runs_needed_per_wicket=runs_needed / max(wickets_left, 1),
                runs_last_12=sum(r for r, _ in recent), wkts_last_12=sum(w for _, w in recent),
                progress=legal / 120,
                # what happened on this ball, for the replay (not a model input)
                batter=d.get("batter", ""), bowler=d.get("bowler", ""),
                ball_runs=d["runs"]["total"], legal=int(_is_legal(d)),
                wicket=int(any(w.get("kind") not in NOT_DISMISSALS for w in d.get("wickets", []))),
                player_out=", ".join(w.get("player_out", "") for w in d.get("wickets", [])),
                chaser_won=match["chaser_won"],
            ))
            r, w = rows[-1]["ball_runs"], rows[-1]["wicket"]
            score += r
            wkts += w
            recent.append((r, w))
            if _is_legal(d):
                legal += 1
                legal_in_over += 1
    if not rows:
        return None, None, "empty chase"
    match["final_score"], match["final_wickets"], match["balls_used"] = score, wkts, legal
    return match, rows, ""


def load(raw_dir=RAW_DIR):
    matches, balls, skipped = [], [], {}
    for league in LEAGUES:
        zpath = raw_dir / f"{league}_json.zip"
        if not zpath.exists():
            print(f"missing {zpath.name}, skipping {league.upper()}")
            continue
        with zipfile.ZipFile(zpath) as z:
            for name in sorted(n for n in z.namelist() if n.endswith(".json")):
                doc = json.loads(z.read(name))
                m, rows, why = parse_match(f"{league}-{name[:-5]}", league, doc)
                if m is None:
                    skipped[why] = skipped.get(why, 0) + 1
                    continue
                matches.append(m)
                balls.extend(rows)
    if not matches:
        raise SystemExit("No matches parsed. Put psl_json.zip and/or ipl_json.zip in data/raw/.")
    return pd.DataFrame(matches).sort_values("date").reset_index(drop=True), pd.DataFrame(balls), skipped


def add_par(matches: pd.DataFrame, balls: pd.DataFrame, fallback: float = 160.0):
    """Par for a season = the average first-innings total of the PREVIOUS season in the same league.

    T20 scoring has climbed fast (a 190 target was huge in 2015 and roughly par by 2024), so the
    same target means different things in different years. Using only the previous season keeps
    it leak-free: nothing from the season being predicted goes in.
    """
    season_avg = matches.groupby(["league", "year"]).first_innings.mean()
    par = {}
    for (league, year) in season_avg.index:
        prev = season_avg.loc[league]
        prev = prev[prev.index < year]
        par[(league, year)] = float(prev.iloc[-1]) if len(prev) else fallback
    matches["par"] = [par[(lg, y)] for lg, y in zip(matches.league, matches.year)]
    balls["par"] = [par[(lg, y)] for lg, y in zip(balls.league, balls.year)]
    balls["target_vs_par"] = balls.target - balls.par
    balls["runs_needed_vs_par"] = balls.runs_needed - balls.par * balls.balls_left / 120
    return matches, balls


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    matches, balls, skipped = load()
    matches, balls = add_par(matches, balls)
    float_cols = balls.select_dtypes("float").columns
    balls[float_cols] = balls[float_cols].astype(np.float32)
    matches.to_parquet(MATCHES_PATH, index=False)
    balls.to_parquet(BALLS_PATH, index=False)
    print(f"{len(matches):,} usable matches, {len(balls):,} chase deliveries")
    print(matches.groupby("league").year.agg(["min", "max", "count"]))
    print("skipped:", skipped)
    print(f"chasing team won {matches.chaser_won.mean():.1%} of usable matches")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    summary = {"usable_matches": len(matches), "deliveries": len(balls), "skipped": skipped,
               "chaser_win_rate": float(matches.chaser_won.mean()),
               "by_league": {lg: {"matches": int((matches.league == lg).sum()),
                                  "first_year": int(matches[matches.league == lg].year.min()),
                                  "last_year": int(matches[matches.league == lg].year.max())}
                             for lg in matches.league.unique()}}
    (RESULTS_DIR / "data_summary.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
