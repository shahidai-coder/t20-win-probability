"""Loading the trained network and everything the pages compute from it.

The app reads the exported copy in models/ (the same network that is registered in
MLflow), so it runs anywhere without an MLflow server.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import streamlit as st
import torch

from src.config import BALLS_PATH, FEATURES, MATCHES_PATH, META_PATH, MODEL_PATH, RESULTS_DIR
from src.data import current_rate
from src.model import Scaler, WinProbNet, predict_proba

REQUIRED = [MODEL_PATH, META_PATH, BALLS_PATH, MATCHES_PATH]


def missing():
    return [p for p in REQUIRED if not p.exists()]


@st.cache_resource
def model_and_scaler():
    meta = json.loads(META_PATH.read_text())
    p = meta["params"]
    net = WinProbNet(len(meta["features"]), [p["width"]] * p["n_layers"], p["dropout"], p["activation"])
    net.load_state_dict(torch.load(MODEL_PATH, map_location="cpu", weights_only=True))
    net.eval()
    return net, Scaler.from_dict(meta["scaler"])


@st.cache_data
def meta() -> dict:
    return json.loads(META_PATH.read_text())


@st.cache_data
def result(name: str) -> pd.DataFrame:
    return pd.read_csv(RESULTS_DIR / name)


@st.cache_data
def data_summary() -> dict:
    p = RESULTS_DIR / "data_summary.json"
    return json.loads(p.read_text()) if p.exists() else {}


def predict(df: pd.DataFrame) -> np.ndarray:
    net, scaler = model_and_scaler()
    return predict_proba(net, scaler.transform(df[FEATURES].to_numpy(np.float32)))


@st.cache_data
def matches_all() -> pd.DataFrame:
    return pd.read_parquet(MATCHES_PATH)


@st.cache_data
def league_data(league: str = "psl") -> tuple[pd.DataFrame, pd.DataFrame]:
    """One league's matches (newest first) and their deliveries with the model's chance before every ball."""
    matches = pd.read_parquet(MATCHES_PATH)
    balls = pd.read_parquet(BALLS_PATH)
    if not (matches.league == league).any():
        league = matches.league.iloc[0]
    matches = matches[matches.league == league].sort_values("date", ascending=False).reset_index(drop=True)
    balls = balls[balls.match_id.isin(matches.match_id)].copy()
    balls["p"] = predict(balls)
    # how much the chance moved over the chase: the replay opens on the tensest one of the latest season
    swing = balls.groupby("match_id").p.apply(lambda s: float(np.abs(np.diff(s)).sum()))
    matches["swing"] = matches.match_id.map(swing).fillna(0)
    return matches, balls


@st.cache_data
def latest_par() -> dict:
    """Par the model uses for a new match today: the latest season's value for each league."""
    m = pd.read_parquet(MATCHES_PATH)
    return {lg: float(g.sort_values("date").par.iloc[-1]) for lg, g in m.groupby("league")}


def state_row(target: int, score: int, balls_bowled: int, wickets: int, runs_last_12: int, wkts_last_12: int,
              is_psl: int = 1, par: float = 180.0) -> dict:
    """The same features the pipeline builds, for a hand-made match situation."""
    runs_needed, balls_left, wickets_left = target - score, 120 - balls_bowled, 10 - wickets
    crr = current_rate(score, balls_bowled)
    rrr = min(runs_needed / (balls_left / 6), 36.0) if balls_left else 36.0
    return dict(runs_needed=runs_needed, balls_left=balls_left, wickets_left=wickets_left, target=target,
                crr=crr, rrr=rrr, rr_gap=rrr - crr, runs_needed_per_wicket=runs_needed / max(wickets_left, 1),
                runs_last_12=runs_last_12, wkts_last_12=wkts_last_12, progress=balls_bowled / 120, is_psl=is_psl,
                par=par, target_vs_par=target - par, runs_needed_vs_par=runs_needed - par * balls_left / 120)


def short_team(name: str) -> str:
    words = name.split()
    return name if len(words) == 1 else words[0] if len(name) > 16 else name
