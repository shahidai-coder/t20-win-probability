import streamlit as st

from app import core, ui

FEATURES = [
    ("runs_needed", "Runs still needed to win"),
    ("balls_left", "Legal balls left out of 120"),
    ("wickets_left", "Wickets in hand"),
    ("target", "The total being chased"),
    ("crr", "Current run rate, smoothed toward 8 an over early on"),
    ("rrr", "Required run rate, capped at 36"),
    ("rr_gap", "Required rate minus current rate"),
    ("runs_needed_per_wicket", "Runs needed for each wicket in hand"),
    ("runs_last_12", "Runs off the last 12 deliveries"),
    ("wkts_last_12", "Wickets in the last 12 deliveries"),
    ("progress", "Share of the innings gone"),
    ("par", "Last season's average first-innings total in this league"),
    ("target_vs_par", "How far the target sits above or below par"),
    ("runs_needed_vs_par", "Runs needed against par's pace for the balls left"),
    ("is_psl", "PSL or IPL"),
]


def render():
    meta, sp, ds = core.meta(), core.meta()["split"], core.data_summary()
    ui.page_head("How it works", "Where the data comes from, how the model was trained and tested, and where it "
                 "falls short.")

    ui.section("The data", "Free ball-by-ball records from Cricsheet")
    lg = ds.get("by_league", {})
    psl, ipl = lg.get("psl", {}), lg.get("ipl", {})
    ui.kpis([
        (f"{ds.get('usable_matches', meta['n_matches']):,}", "matches with a clean result over a full 20 overs"),
        (f"{ds.get('deliveries', 0):,}", "chase deliveries, one row each"),
        (f"{psl.get('matches', 0)}", f"PSL matches, {psl.get('first_year', '')} to {psl.get('last_year', '')}"),
        (f"{ipl.get('matches', 0):,}", f"IPL matches added so the network has more to learn from"),
    ])
    skipped = ds.get("skipped", {})
    if skipped:
        ui.note("<b>Dropped on purpose:</b> " + ", ".join(f"{v} {k}" for k, v in skipped.items()) +
                ". Rain-reduced games have a different target, and ties or no-results have no clean winner.")

    ui.section("Split by season, never by ball", "Deliveries from one match are near copies of each other")
    ui.table([["Train", f"{sp['train_years'][0]} to {sp['train_years'][1]}", f"{sp['train_matches']:,}", f"{sp['train_balls']:,}", "fit the network"],
              ["Validation", str(sp["val_year"]), f"{sp['val_matches']:,}", f"{sp['val_balls']:,}", "Optuna picks settings and stops training"],
              ["Test", str(sp["test_year"]), f"{sp['test_matches']:,}", f"{sp['test_balls']:,}", "scored once, at the very end"]],
             ["Part", "Seasons", "Matches", "Deliveries", "Used to"], numeric={2, 3})
    st.markdown("If deliveries were shuffled into train and test at random, the test set would be full of balls whose "
                "neighbours, from the same match with the same result, were in training. The score would look far "
                "better than it really is. Splitting by season means the test matches are genuinely new.")

    ui.section("What the model sees", "Everything is known before the ball is bowled")
    ui.note("<b>Why par matters.</b> T20 scoring has climbed fast: a 190 target was huge a decade ago and is roughly "
            "par today. The first version of the model learned from older seasons that 190 is a big chase, so it "
            "underrated modern chases. Telling it last season's average first-innings total lets it judge a target "
            "against its own era. Only the previous season is used, so nothing leaks from the season being predicted.")
    half = (len(FEATURES) + 1) // 2
    cols = [FEATURES[:half], FEATURES[half:]]
    ui.block('<div class="feats">' + "".join(
        "<div>" + "".join(f'<div class="feat"><code>{n}</code><span>{d}</span></div>' for n, d in c) + "</div>"
        for c in cols) + "</div>")

    ui.section("From raw files to a forecast")
    ui.steps([("Parse", "Cricsheet JSON to one row per chase delivery"),
              ("Scale", "standardise with training-season statistics only"),
              ("Tune", f"Optuna, {meta['n_trials']} trials, each one an MLflow run"),
              ("Refit and test", "train + validation, then one look at the test season"),
              ("Register", "log the network to the MLflow Model Registry")])
    with st.expander("The network"):
        p = meta["params"]
        st.code(f"WinProbNet(\n  Linear({len(meta['features'])} → {p['width']}) → {p['activation']} → Dropout({p['dropout']:.2f})"
                + f"\n  × {p['n_layers']} layer{'s' if p['n_layers'] > 1 else ''}\n  Linear({p['width']} → 1) → sigmoid\n)"
                f"\nAdamW(lr={p['lr']:.2e}, weight_decay={p['weight_decay']:.1e}), batch {p['batch_size']}, "
                f"{meta['epochs']} epochs, binary cross-entropy", language="text")
        st.markdown(f"A sanity check runs after training: adding 10 runs to the target, with nothing else changed, "
                    f"should never make the chase more likely. It holds for **{meta['monotonic_share'] * 100:.1f}%** "
                    "of test situations.")

    ui.section("What it can't do")
    ui.table([["It doesn't know who is batting", "A set Babar Azam and a new tail-ender look the same to it. Player data would help but needs far more matches per player."],
              ["It only covers the chase", "The first innings has no target yet, which is a different and harder problem."],
              ["It ignores the pitch and venue", "Dew, a small ground or a slow pitch all change par, and none of it is in the inputs."],
              ["Rare situations are guesses", "Very few chases need 60 off 12, so its number there rests on little data."]],
             ["Limit", "Why it matters"])
