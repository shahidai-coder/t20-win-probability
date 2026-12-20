"""Paths and constants shared by the pipeline, the training script and the app."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
MODELS_DIR = ROOT / "models"
RESULTS_DIR = ROOT / "results"

BALLS_PATH = PROCESSED_DIR / "chase_balls.parquet"   # one row per delivery of every usable chase
MATCHES_PATH = PROCESSED_DIR / "matches.parquet"     # one row per usable match
MODEL_PATH = MODELS_DIR / "winprob.pt"               # state_dict of the final network (the app loads this)
META_PATH = MODELS_DIR / "meta.json"                 # architecture, scaler, split and metrics

# MLflow: a local SQLite store, so the Model Registry works without a server.
MLFLOW_URI = f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}"
MLFLOW_ARTIFACTS = (ROOT / "mlartifacts").as_uri()
EXPERIMENT = "t20-win-probability"
REGISTERED_MODEL = "t20-win-probability"

SEED = 42
N_TRIALS = int(os.environ.get("N_TRIALS", 40))   # Optuna trials
MAX_EPOCHS = int(os.environ.get("MAX_EPOCHS", 40))   # per trial, with early stopping and pruning
PATIENCE = 5

LEAGUES = {"psl": "Pakistan Super League", "ipl": "Indian Premier League"}

# Inputs the network sees. Everything is known before the ball is bowled.
NUMERIC_FEATURES = [
    "runs_needed", "balls_left", "wickets_left", "target",
    "crr", "rrr", "rr_gap", "runs_needed_per_wicket",
    "runs_last_12", "wkts_last_12", "progress",
    "par", "target_vs_par", "runs_needed_vs_par",   # what a normal score is this season (from last season)
]
LEAGUE_FEATURE = "is_psl"
FEATURES = NUMERIC_FEATURES + [LEAGUE_FEATURE]
TARGET = "chaser_won"
