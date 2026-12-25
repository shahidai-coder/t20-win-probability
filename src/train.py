"""Tune, train, evaluate and register the win-probability network.

Run from the project root (after `python -m src.data`):   python -m src.train
Then look at every experiment with:                       mlflow ui --backend-store-uri sqlite:///mlflow.db

1. Split by SEASON: the latest season is the test set, the one before it is the
   validation set, everything older is training. Deliveries of one match are near
   copies of each other, so a random split by ball would leak the result.
2. Optuna searches the architecture and the optimiser on train -> validation.
   Each trial is a nested MLflow run with its parameters and per-epoch curves.
   Weak trials are pruned early.
3. The best configuration is refit on train + validation for its best number of
   epochs, then scored ONCE on the test season, next to two baselines.
4. The final network is logged to MLflow, registered in the Model Registry, and
   exported to models/ for the Streamlit app.
"""
from __future__ import annotations

import json
import time

import mlflow
import mlflow.pytorch
import numpy as np
import optuna
import pandas as pd
import torch
from mlflow.models import infer_signature
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from torch import nn

from src.config import (BALLS_PATH, EXPERIMENT, FEATURES, MATCHES_PATH, MAX_EPOCHS, META_PATH, MLFLOW_ARTIFACTS,
                        MLFLOW_URI, MODEL_PATH, MODELS_DIR, N_TRIALS, PATIENCE, REGISTERED_MODEL, RESULTS_DIR,
                        SEED, TARGET)
from src.mlflow_store import set_aside_foreign_store
from src.model import Scaler, WinProbNet, predict_proba, set_seed

torch.set_num_threads(max(1, torch.get_num_threads()))


# ------------------------------------------------------------------ data
def season_split(balls: pd.DataFrame):
    years = sorted(balls.year.unique())
    if len(years) < 3:
        raise SystemExit("Need at least three seasons to split into train, validation and test.")
    test_year, val_year = years[-1], years[-2]
    return (balls[balls.year < val_year], balls[balls.year == val_year], balls[balls.year == test_year],
            int(val_year), int(test_year))


def arrays(df: pd.DataFrame, scaler: Scaler):
    return scaler.transform(df[FEATURES].to_numpy(np.float32)), df[TARGET].to_numpy(np.float32)


# ------------------------------------------------------------------ metrics
def ece(y, p, bins: int = 10) -> float:
    """Expected calibration error: how far predicted chances sit from what really happened."""
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    return float(sum(abs(p[idx == b].mean() - y[idx == b].mean()) * (idx == b).mean()
                     for b in range(bins) if (idx == b).any()))


def scores(y, p) -> dict:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return {"log_loss": float(log_loss(y, p)), "brier": float(brier_score_loss(y, p)),
            "auc": float(roc_auc_score(y, p)), "ece": ece(y, p), "accuracy": float(((p > .5) == y).mean())}


def calibration_table(y, p, bins: int = 10) -> pd.DataFrame:
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    rows = [{"bin_mid": (edges[b] + edges[b + 1]) / 2, "predicted": float(p[idx == b].mean()),
             "actual": float(y[idx == b].mean()), "n": int((idx == b).sum())} for b in range(bins) if (idx == b).any()]
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ training
def build(params: dict) -> WinProbNet:
    hidden = [params["width"]] * params["n_layers"]
    return WinProbNet(len(FEATURES), hidden, params["dropout"], params["activation"])


def fit(params, Xtr, ytr, Xva=None, yva=None, epochs=MAX_EPOCHS, trial=None, log_curves=False):
    """Mini-batch training with early stopping on validation log loss. Returns the model and its history."""
    set_seed(SEED)
    model = build(params)
    opt = torch.optim.AdamW(model.parameters(), lr=params["lr"], weight_decay=params["weight_decay"])
    loss_fn = nn.BCEWithLogitsLoss()
    Xt, yt = torch.from_numpy(Xtr), torch.from_numpy(ytr)
    g = torch.Generator().manual_seed(SEED)
    best, best_state, best_epoch, bad, history = np.inf, None, 0, 0, []
    for epoch in range(1, epochs + 1):
        model.train()
        perm = torch.randperm(len(Xt), generator=g)
        total = 0.0
        for i in range(0, len(Xt), params["batch_size"]):
            b = perm[i:i + params["batch_size"]]
            opt.zero_grad()
            loss = loss_fn(model(Xt[b]), yt[b])
            loss.backward()
            opt.step()
            total += loss.item() * len(b)
        train_loss = total / len(Xt)
        rec = {"epoch": epoch, "train_log_loss": train_loss}
        if Xva is not None:
            val = log_loss(yva, np.clip(predict_proba(model, Xva), 1e-6, 1 - 1e-6))
            rec["val_log_loss"] = val
            if val < best - 1e-5:
                best, best_epoch, bad = val, epoch, 0
                best_state = {k: v.clone() for k, v in model.state_dict().items()}
            else:
                bad += 1
            if trial is not None:
                trial.report(val, epoch)
                if trial.should_prune():
                    if log_curves:
                        mlflow.log_metrics({k: v for k, v in rec.items() if k != "epoch"}, step=epoch)
                    raise optuna.TrialPruned()
        if log_curves:
            mlflow.log_metrics({k: v for k, v in rec.items() if k != "epoch"}, step=epoch)
        history.append(rec)
        if Xva is not None and bad >= PATIENCE:
            break
    if best_state is not None:
        model.load_state_dict(best_state)
    return model, {"best_val_log_loss": best, "best_epoch": best_epoch or epochs, "history": history}


def suggest(trial: optuna.Trial) -> dict:
    return {
        "n_layers": trial.suggest_int("n_layers", 1, 4),
        "width": trial.suggest_categorical("width", [16, 32, 64, 128, 256]),
        "dropout": trial.suggest_float("dropout", 0.0, 0.4),
        "activation": trial.suggest_categorical("activation", ["relu", "gelu", "silu"]),
        "lr": trial.suggest_float("lr", 1e-4, 1e-2, log=True),
        "weight_decay": trial.suggest_float("weight_decay", 1e-6, 1e-2, log=True),
        "batch_size": trial.suggest_categorical("batch_size", [256, 512, 1024, 2048]),
    }


# ------------------------------------------------------------------ main
def main():
    t0 = time.time()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    balls, matches = pd.read_parquet(BALLS_PATH), pd.read_parquet(MATCHES_PATH)
    train, val, test, val_year, test_year = season_split(balls)
    scaler = Scaler().fit(train[FEATURES].to_numpy(np.float32))
    Xtr, ytr = arrays(train, scaler)
    Xva, yva = arrays(val, scaler)
    split = {
        "train_years": [int(train.year.min()), int(train.year.max())], "val_year": val_year, "test_year": test_year,
        "train_matches": int(train.match_id.nunique()), "val_matches": int(val.match_id.nunique()),
        "test_matches": int(test.match_id.nunique()),
        "train_balls": len(train), "val_balls": len(val), "test_balls": len(test),
    }
    print(json.dumps(split, indent=1))

    backup = set_aside_foreign_store()   # paths inside mlflow.db only work in the folder that made it
    if backup:
        print(f"The MLflow store came from another folder. Moved it to {backup} and starting a new one.")
    mlflow.set_tracking_uri(MLFLOW_URI)
    if mlflow.get_experiment_by_name(EXPERIMENT) is None:
        mlflow.create_experiment(EXPERIMENT, artifact_location=MLFLOW_ARTIFACTS)
    mlflow.set_experiment(EXPERIMENT)
    optuna.logging.set_verbosity(optuna.logging.WARNING)

    with mlflow.start_run(run_name="optuna-study") as parent:
        mlflow.log_params({"n_trials": N_TRIALS, "max_epochs": MAX_EPOCHS, "patience": PATIENCE, "seed": SEED,
                           "features": ",".join(FEATURES), **{f"split_{k}": v for k, v in split.items()
                                                              if not isinstance(v, list)}})

        def objective(trial: optuna.Trial) -> float:
            params = suggest(trial)
            with mlflow.start_run(run_name=f"trial-{trial.number:02d}", nested=True):
                mlflow.log_params(params)
                try:
                    _, info = fit(params, Xtr, ytr, Xva, yva, trial=trial, log_curves=True)
                except optuna.TrialPruned:
                    mlflow.set_tag("state", "pruned")
                    raise
                mlflow.set_tag("state", "complete")
                mlflow.log_metrics({"best_val_log_loss": info["best_val_log_loss"], "best_epoch": info["best_epoch"]})
                trial.set_user_attr("best_epoch", info["best_epoch"])
                print(f"trial {trial.number:02d}  val log loss {info['best_val_log_loss']:.4f}  {params}")
                return info["best_val_log_loss"]

        study = optuna.create_study(direction="minimize", study_name=EXPERIMENT,
                                    sampler=optuna.samplers.TPESampler(seed=SEED),
                                    pruner=optuna.pruners.MedianPruner(n_startup_trials=5, n_warmup_steps=4))
        study.optimize(objective, n_trials=N_TRIALS)
        best = study.best_trial
        best_params, best_epoch = best.params, best.user_attrs["best_epoch"]
        mlflow.log_params({f"best_{k}": v for k, v in best_params.items()})
        mlflow.log_metrics({"best_val_log_loss": best.value, "best_trial": best.number})

        # ---------- final model: train + validation, fixed epochs, then the ONE test evaluation
        trval = pd.concat([train, val])
        scaler = Scaler().fit(trval[FEATURES].to_numpy(np.float32))
        Xtv, ytv = arrays(trval, scaler)
        Xte, yte = arrays(test, scaler)
        with mlflow.start_run(run_name="final-model", nested=True):
            mlflow.log_params({**best_params, "epochs": best_epoch, "trained_on": f"{split['train_years'][0]}-{val_year}"})
            model, _ = fit(best_params, Xtv, ytv, epochs=best_epoch, log_curves=True)
            p_te = predict_proba(model, Xte)
            test_scores = scores(yte, p_te)
            mlflow.log_metrics({f"test_{k}": v for k, v in test_scores.items()})

            # baselines, fit on the same train + validation seasons
            logit = LogisticRegression(max_iter=2000).fit(Xtv, ytv)
            p_lr = logit.predict_proba(Xte)[:, 1]
            p_const = np.full_like(yte, ytv.mean())
            comparison = pd.DataFrame([
                {"model": "Neural network (this project)", **test_scores},
                {"model": "Logistic regression", **scores(yte, p_lr)},
                {"model": "Base rate only", **scores(yte, p_const)},
            ])
            comparison.to_csv(RESULTS_DIR / "comparison.csv", index=False)
            calib = calibration_table(yte, p_te)
            calib.to_csv(RESULTS_DIR / "calibration.csv", index=False)

            phase = pd.cut(120 - test.balls_left, [-1, 35, 89, 120], labels=["Powerplay", "Middle overs", "Death overs"])
            by_phase = pd.DataFrame([{"phase": ph, "balls": int(m.sum()), **scores(yte[m], p_te[m])}
                                     for ph in ["Powerplay", "Middle overs", "Death overs"]
                                     for m in [(phase == ph).to_numpy()]])
            by_phase.to_csv(RESULTS_DIR / "by_phase.csv", index=False)

            # sanity check: more runs needed, all else equal, should never raise the chance
            grid = test.sample(min(3000, len(test)), random_state=SEED).copy()
            base = predict_proba(model, scaler.transform(grid[FEATURES].to_numpy(np.float32)))
            harder = grid.copy()
            harder["runs_needed"] += 10
            harder["target"] += 10
            harder["rrr"] = np.minimum(harder.runs_needed / np.maximum(harder.balls_left / 6, 1 / 6), 36)
            harder["rr_gap"] = harder.rrr - harder.crr
            harder["runs_needed_per_wicket"] = harder.runs_needed / np.maximum(harder.wickets_left, 1)
            worse = predict_proba(model, scaler.transform(harder[FEATURES].to_numpy(np.float32)))
            monotonic = float((worse <= base + 1e-3).mean())
            mlflow.log_metric("sanity_monotonic_share", monotonic)

            for f in ["comparison.csv", "calibration.csv", "by_phase.csv"]:
                mlflow.log_artifact(str(RESULTS_DIR / f), artifact_path="evaluation")

            example = Xte[:5]
            signature = infer_signature(example, predict_proba(model, example))
            info = mlflow.pytorch.log_model(model, name="model", input_example=example, signature=signature,
                                            registered_model_name=REGISTERED_MODEL)
            version = getattr(info, "registered_model_version", None)

    trials = pd.DataFrame([{"number": t.number, "state": t.state.name.lower(), "value": t.value,
                            "best_epoch": t.user_attrs.get("best_epoch"), **t.params} for t in study.trials])
    trials.to_csv(RESULTS_DIR / "optuna_trials.csv", index=False)
    importance = optuna.importance.get_param_importances(study)
    pd.Series(importance, name="importance").rename_axis("param").reset_index().to_csv(
        RESULTS_DIR / "param_importance.csv", index=False)

    torch.save(model.state_dict(), MODEL_PATH)
    meta = {
        "features": FEATURES, "scaler": scaler.to_dict(), "params": best_params, "epochs": best_epoch,
        "split": split, "test": test_scores, "best_val_log_loss": best.value, "best_trial": best.number,
        "n_trials": len(study.trials), "n_pruned": int((trials.state == "pruned").sum()),
        "monotonic_share": monotonic, "base_rate_train": float(ytv.mean()),
        "mlflow_run_id": parent.info.run_id, "registered_model": REGISTERED_MODEL, "model_version": version,
        "torch_version": torch.__version__, "train_seconds": round(time.time() - t0),
        "n_matches": int(matches.shape[0]),
    }
    META_PATH.write_text(json.dumps(meta, indent=1))
    print(comparison.round(4).to_string(index=False))
    print(f"monotonic sanity check: {monotonic:.1%} of states get no more likely with 10 more runs needed")
    print(f"done in {time.time() - t0:.0f}s. Registered {REGISTERED_MODEL} version {version}")


if __name__ == "__main__":
    main()
