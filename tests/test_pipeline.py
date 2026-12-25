"""Run from the project root:  pytest"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import BALLS_PATH, FEATURES, MATCHES_PATH, META_PATH, MODEL_PATH  # noqa: E402
from src.data import parse_match  # noqa: E402
from src.train import season_split  # noqa: E402


def _delivery(runs=1, wicket=False, wide=False):
    d = {"batter": "A", "bowler": "B", "non_striker": "C", "runs": {"batter": 0 if wide else runs, "extras": 1 if wide else 0,
                                                                  "total": 1 if wide else runs}}
    if wide:
        d["extras"] = {"wides": 1}
    if wicket:
        d["wickets"] = [{"player_out": "A", "kind": "bowled"}]
    return d


def _match(outcome):
    first = {"team": "X", "overs": [{"over": 0, "deliveries": [_delivery(6)] * 6}]}
    chase = {"team": "Y", "target": {"overs": 20, "runs": 37},
             "overs": [{"over": 0, "deliveries": [_delivery(4), _delivery(wide=True), _delivery(wicket=True)]}]}
    return {"info": {"dates": ["2024-03-01"], "match_type": "T20", "overs": 20, "teams": ["X", "Y"], "outcome": outcome},
            "innings": [first, chase]}


def test_state_is_taken_before_each_ball():
    m, rows, _ = parse_match("t-1", "psl", _match({"winner": "X", "by": {"runs": 30}}))
    assert m["target"] == 37 and m["chaser_won"] == 0
    first, wide, wicket = rows
    assert (first["runs_needed"], first["balls_left"], first["wickets_left"]) == (37, 120, 10)
    assert (wide["runs_needed"], wide["balls_left"]) == (33, 119)          # the four counted, one legal ball gone
    assert (wicket["runs_needed"], wicket["balls_left"]) == (32, 119)      # a wide adds a run but no ball
    assert wicket["wicket"] == 1 and wicket["over_ball"] == "0.2"


@pytest.mark.parametrize("outcome", [{"result": "no result"}, {"result": "tie"}, {"winner": "Y", "method": "D/L"}])
def test_unclean_results_are_dropped(outcome):
    m, rows, why = parse_match("t-2", "psl", _match(outcome))
    assert m is None and why


def test_split_keeps_whole_seasons_apart():
    df = pd.DataFrame({"year": [2020] * 3 + [2021] * 2 + [2022] * 2, "match_id": list("aabccdd")})
    train, val, test, vy, ty = season_split(df)
    assert (vy, ty) == (2021, 2022)
    assert not set(train.match_id) & set(test.match_id)
    assert train.year.max() < val.year.min() < test.year.min()


@pytest.mark.skipif(not MODEL_PATH.exists(), reason="train the model first")
def test_saved_model_gives_sensible_chances():
    import json
    import torch
    from src.model import Scaler, WinProbNet, predict_proba
    meta = json.loads(META_PATH.read_text())
    p = meta["params"]
    net = WinProbNet(len(FEATURES), [p["width"]] * p["n_layers"], p["dropout"], p["activation"])
    net.load_state_dict(torch.load(MODEL_PATH, weights_only=True))
    balls = pd.read_parquet(BALLS_PATH).sample(500, random_state=0)
    probs = predict_proba(net, Scaler.from_dict(meta["scaler"]).transform(balls[FEATURES].to_numpy(np.float32)))
    assert ((probs >= 0) & (probs <= 1)).all()
    easy = balls[(balls.runs_needed <= 6) & (balls.balls_left >= 30) & (balls.wickets_left >= 6)]
    if len(easy):
        assert probs[balls.index.get_indexer(easy.index)].mean() > 0.9


def test_par_never_uses_the_season_it_describes():
    if not MATCHES_PATH.exists():
        pytest.skip("build the data first")
    m = pd.read_parquet(MATCHES_PATH)
    for (lg, y), g in m.groupby(["league", "year"]):
        prev = m[(m.league == lg) & (m.year < y)]
        if len(prev):
            last = prev[prev.year == prev.year.max()].first_innings.mean()
            assert g.par.iloc[0] == pytest.approx(last)


def test_losing_wickets_lowers_the_chance():
    from app import core
    situations = pd.DataFrame([
        core.state_row(target=180, score=120, balls_bowled=84, wickets=2, runs_last_12=16, wkts_last_12=0),
        core.state_row(target=180, score=120, balls_bowled=84, wickets=7, runs_last_12=16, wkts_last_12=0),
    ])
    chances = core.predict(situations)
    assert chances[1] < chances[0]


def test_store_from_another_folder_is_set_aside(tmp_path):
    import sqlite3
    from contextlib import closing
    from src.config import EXPERIMENT
    from src.mlflow_store import belongs_here, set_aside_foreign_store
    with closing(sqlite3.connect(tmp_path / "mlflow.db")) as con:
        con.execute("CREATE TABLE experiments (name TEXT, artifact_location TEXT)")
        con.execute("INSERT INTO experiments VALUES (?, 'file:///other/mlartifacts')", (EXPERIMENT,))
        con.commit()
    (tmp_path / "mlartifacts").mkdir()
    assert belongs_here(tmp_path, "file:///other/mlartifacts")
    backup = set_aside_foreign_store(tmp_path, "file:///here/mlartifacts")
    assert (backup / "mlflow.db").exists() and (backup / "mlartifacts").exists()
    assert not (tmp_path / "mlflow.db").exists()
