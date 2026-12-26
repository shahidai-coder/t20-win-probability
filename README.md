# T20 Win Probability

What is the chance the chasing team wins, before every ball of a T20 chase? This project answers that for the Pakistan Super League with a PyTorch network trained on ball-by-ball data from the PSL and the IPL, tuned with Optuna, and tracked from first trial to registered model with MLflow. A Streamlit app replays any PSL or IPL chase ball by ball, re-themed for each league, with original team crests.

- **Team:** Neural Avengers
- **Live app:** https://t20-win-probability-p4ai.streamlit.app
- **Data:** [Cricsheet](https://cricsheet.org), Open Data Commons Attribution License (ODC-BY)

| PSL theme | IPL theme |
|---|---|
| ![Replaying a PSL 2026 chase](results/figures/app_replay.png) | ![Replaying an IPL 2026 chase](results/figures/app_replay_ipl.png) |

The app has four pages: **Watch a chase** (pick any PSL or IPL match and step through it ball by ball), **Set up a chase** (describe any match situation), **How well it works** (test-season results, calibration, Optuna trials) and **How it works** (data, split, features, limits). Each league has its own theme, and every team has an original club-style badge.

---

## Team

**Neural Avengers:** Shahid Ali, Muhammad Azeem and Muhammad Abdullah. This is a university group project.
Most commits were made from Shahid's account.

## 1. Problem

At any moment of a chase, estimate **P(chasing team wins)** from what is on the scoreboard: runs needed, balls left, wickets in hand, the recent run rate, and how big the target is for this era of T20 cricket. It is a binary classification problem judged on probabilities, not just right or wrong, so the main metrics are **log loss**, **Brier score** and **calibration**.

## 2. Data

Cricsheet ball-by-ball JSON for every PSL and IPL match (`data/raw/psl_json.zip`, `data/raw/ipl_json.zip`). `src/data.py` turns each chase into one row per delivery, describing the state **before** the ball is bowled.

| | |
|---|---|
| Usable matches | 1,524 (PSL 339, IPL 1,185) |
| Chase deliveries | 176,675 |
| Dropped on purpose | 27 rain-affected (DLS), 12 no result, 17 target reduced, 20 tie |

Dropped matches have no clean winner (ties, no results) or a different target (rain-reduced, DLS), so their label would mean something else.

## 3. Features

All known before the ball: `runs_needed`, `balls_left`, `wickets_left`, `target`, current and required run rate and their gap, runs needed per wicket, runs and wickets in the last 12 deliveries, share of the innings gone, league, and three **par** features.

**Why par.** T20 scoring has climbed fast. The average IPL first innings went from about 159 in 2022 to about 192 in 2026. The first version of the model learned from older seasons that 190 is a big chase, and on the 2026 test season it gave chasing sides about 36% at the first ball when they actually won 65%. Its calibration was off by 14 percentage points. `par` is the average first-innings total of the **previous** season in the same league, so it never uses the season it describes, and `target_vs_par` and `runs_needed_vs_par` let the network judge a target against its own era.

## 4. Split

Deliveries from one match are near copies of each other, so the split is by **season**, never by ball:

| Part | Seasons | Matches | Deliveries | Used to |
|---|---|---|---|---|
| Train | 2008 to 2024 | 1,313 | 152,686 | fit the network |
| Validation | 2025 | 99 | 11,240 | Optuna's objective and early stopping |
| Test | 2026 | 112 | 12,749 | scored once, at the very end |

## 5. Model and tuning

`src/model.py`: an MLP (`Linear → activation → Dropout` × n, then one logit) trained with AdamW and binary cross-entropy. Inputs are standardised with training statistics only.

`src/train.py` runs an **Optuna** study (TPE sampler, median pruner, seed 42) over:

| Setting | Range |
|---|---|
| layers | 1 to 4 |
| width | 16, 32, 64, 128, 256 |
| dropout | 0 to 0.4 |
| activation | ReLU, GELU, SiLU |
| learning rate | 1e-4 to 1e-2, log scale |
| weight decay | 1e-6 to 1e-2, log scale |
| batch size | 256 to 2048 |

Each trial trains with early stopping on validation log loss (patience 5) and can be pruned after epoch 4 if it trails the median. The best settings are refit on train + validation for the best trial's number of epochs, then scored once on the test season.

**Chosen:** 4 layers of 16 units, SILU, dropout 0.06, learning rate 1.91e-04, weight decay 3.1e-04, batch 512, 2 epochs (trial 19 of 40, 8 pruned).

## 6. MLflow tracking

Everything is logged to a local SQLite store (`mlflow.db`, artifacts in `mlartifacts/`), so the Model Registry works without a server:

- a parent run `optuna-study` with the search setup, split sizes and the best settings
- one nested run per trial with its parameters, per-epoch train and validation loss, and its state (complete or pruned)
- a nested `final-model` run with the test metrics, the comparison, calibration and per-phase tables as artifacts, and the network logged with `mlflow.pytorch.log_model` with a signature and input example
- the network registered as **`t20-win-probability`** in the Model Registry

```bash
python -m src.mlflow_store    # checks that the registered model loads
mlflow ui --backend-store-uri sqlite:///mlflow.db
# open http://localhost:5000
```

MLflow stores absolute paths, so the committed store only opens its artifacts in the folder where the model was trained. In a new clone the runs are visible but the model does not load; run `python -m src.train` once and it builds a store for your folder (the old one moves to `mlflow_backup/`).

## 7. Results on the 2026 season

| Model | Log loss | Brier | AUC | Calibration gap (pts) | Accuracy |
|---|---|---|---|---|---|
| Neural network (this project) | 0.3525 | 0.1130 | 0.937 | 10.8 | 83.9% |
| Logistic regression | 0.3442 | 0.1099 | 0.939 | 10.1 | 83.9% |
| Base rate only | 0.6820 | 0.2445 | 0.500 | 11.5 | 63.7% |

Honest reading: logistic regression is marginally better on log loss (0.3442 vs 0.3525) and the two tie on accuracy. Most of a chase is captured by runs needed, balls left and wickets in hand, and a straight line already gets far with those. The bigger win in this project came from the par features, not from the network's depth.

A sanity check after training adds 10 runs to the target with nothing else changed. The chance should never go up, and that holds for 100.0% of test situations.

![Results page](results/figures/app_performance.png)

## 8. Limitations

- It does not know who is batting or bowling.
- It covers the chase only; the first innings has no target yet.
- Pitch, venue and dew are not in the inputs.
- Rare situations (60 needed off 12) rest on very little data.

![Set up any chase](results/figures/app_scenario.png)

## 9. Run it

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements-train.txt

python -m src.data                # parse Cricsheet zips into data/processed/
python -m src.train               # Optuna + MLflow, about 5 minutes on a laptop CPU
pytest                            # checks parsing, the match filter, the split, par and the saved model
streamlit run app/streamlit_app.py
```

The trained model, the processed data and the MLflow store are committed, so the app runs straight after `pip install -r requirements.txt`.

## 10. Project layout

```
src/config.py      paths, features, MLflow names
src/data.py        Cricsheet JSON -> one row per chase delivery, plus par
src/model.py       the network, scaler and helpers
src/mlflow_store.py checks and resets the MLflow store
src/train.py       Optuna study, MLflow tracking, final test, registry
app/               Streamlit app (replay, scenario, results, method)
models/            exported network and meta.json for the app
results/           test metrics, calibration, Optuna trials
mlflow.db          MLflow tracking and registry store
tests/             test_pipeline.py (split, par, model), test_data_rules.py (match filter, run rate)
```

Interface designed with the [unslop](https://github.com/heydamir/unslop) rules by Damir Sokolovsky (CC BY 4.0). Typefaces: Space Grotesk and JetBrains Mono (SIL OFL).
