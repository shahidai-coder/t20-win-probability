import streamlit as st

from app import charts, core, ui
from src.config import EXPERIMENT


def render():
    meta, sp = core.meta(), core.meta()["split"]
    t = meta["test"]
    comp = core.result("comparison.csv")
    lr = comp.set_index("model").loc["Logistic regression"]

    ui.page_head("How well it works", f"Every number here comes from the <b>{sp['test_year']}</b> season: "
                 f"{sp['test_matches']} matches and {sp['test_balls']:,} deliveries the model never saw while it "
                 "was trained or tuned. It was scored on them once.")

    ui.kpis([
        (f"{t['brier']:.3f}", f"Brier score, lower is better. Logistic regression gets {lr.brier:.3f}"),
        (f"{t['auc']:.3f}", "AUC: how well it ranks winning chases above losing ones"),
        (f"{t['ece'] * 100:.1f} pts", "average gap between the predicted chance and what happened"),
        (f"{t['accuracy'] * 100:.0f}%", "of balls where the side it favoured went on to win"),
    ])

    ui.section("Against simpler models", "All three were fitted on the same seasons and scored on the same test season")
    ui.table([[r.model, f"{r.log_loss:.4f}", f"{r.brier:.4f}", f"{r.auc:.3f}", f"{r.ece * 100:.1f}", f"{r.accuracy * 100:.1f}%"]
              for r in comp.itertuples()],
             ["Model", "Log loss", "Brier", "AUC", "Calibration gap (pts)", "Accuracy"], numeric={1, 2, 3, 4, 5},
             highlight_first=True)
    better = t["log_loss"] < lr.log_loss
    ui.note(("<b>The network beats logistic regression</b>, but not by much. Most of a chase is captured by runs "
             "needed, balls left and wickets in hand, and a straight line already gets far with those. The network "
             "earns its keep on the extremes, where the chance bends sharply.") if better else
            ("<b>Logistic regression is as good or better here.</b> Most of a chase is captured by runs needed, "
             "balls left and wickets in hand, and a straight line already gets far with those. That is an honest "
             "result, not a failure: the network was tuned properly and still has little left to learn."))

    ui.section("Can you trust the percentages", "If it says 70%, the chase should be won about 70% of the time")
    a, b = st.columns([1.7, 1], gap="medium")
    with a:
        st.plotly_chart(charts.calibration(core.result("calibration.csv")), width="stretch", config=charts.NOBAR, theme=None)
    with b, st.container(border=True, key="card_calib"):
        ui.box_title("Reading the chart")
        st.markdown("Each point groups test deliveries by the chance the model gave. Across, what it predicted; up, "
                    "how often that chase was actually won. Points on the dotted line mean the percentages can be "
                    "taken at face value. Bigger points hold more deliveries.")
        ph = core.result("by_phase.csv")
        st.markdown("**By phase of the chase**")
        ui.table([[r.phase, f"{r.balls:,}", f"{r.brier:.3f}"] for r in ph.itertuples()],
                 ["Phase", "Balls", "Brier"], numeric={1, 2})

    m = core.matches_all()
    ty = sp["test_year"]
    now = m[m.year == ty].chaser_won.mean()
    before = m[(m.year < ty) & (m.year >= ty - 3)].chaser_won.mean()
    if now - before > 0.05:
        ui.note(f"<b>Why the points sit above the line.</b> {ty} was unusually kind to chasing sides: they won "
                f"{now * 100:.0f}% of matches, against {before * 100:.0f}% in the three seasons before. The model "
                "can only know what earlier seasons taught it, so it underrates chases across the board this year. "
                "The par features closed part of that gap; the rest is a genuine change it could not have seen coming.")

    ui.section("Tuning with Optuna", f"{meta['n_trials']} trials searched the network's shape and training settings "
               f"on the {sp['val_year']} season. {meta['n_pruned']} weak trials were stopped early")
    a, b = st.columns([1.7, 1], gap="medium")
    with a:
        st.plotly_chart(charts.trials(core.result("optuna_trials.csv")), width="stretch", config=charts.NOBAR, theme=None)
    with b, st.container(border=True, key="card_imp"):
        ui.box_title("What mattered", "Share of the score explained by each setting")
        imp = core.result("param_importance.csv")
        top = imp.importance.max()
        ui.block("".join(f'<div class="rank"><span>{r.param.replace("_", " ")}</span><div class="bar">'
                         f'<i style="width:{r.importance / top * 100:.0f}%"></i></div><span class="v">{r.importance:.2f}</span></div>'
                         for r in imp.itertuples()))
    st.markdown(f"**Settings of trial {meta['best_trial']}, the winner**")
    ui.chips(meta["params"])

    ui.section("Tracked in MLflow", "Every trial, its settings and its learning curves, plus the final model in the registry")
    ver = meta.get("model_version") or "1"
    ui.chips({"experiment": EXPERIMENT, "registered model": meta["registered_model"], "version": ver,
              "study run": meta["mlflow_run_id"][:12]})
    st.code("mlflow ui --backend-store-uri sqlite:///mlflow.db", language="bash")
    st.caption("Run this in the project folder, then open http://localhost:5000 to browse the runs.")
