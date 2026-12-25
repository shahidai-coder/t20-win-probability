"""Keep the MLflow store tied to the folder this project really sits in.

MLflow saves absolute artifact paths in mlflow.db. If the project is moved, or cloned on
another computer, those paths point nowhere and the logged model cannot be loaded.

Check the store with:   python -m src.mlflow_store
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

from src.config import EXPERIMENT, MLFLOW_ARTIFACTS, MLFLOW_URI, REGISTERED_MODEL, ROOT


def _same_path(a: str, b: str) -> bool:
    return os.path.normcase(unquote(a)).rstrip("/\\") == os.path.normcase(unquote(b)).rstrip("/\\")


def stored_location(root: Path = ROOT) -> str | None:
    """Artifact folder recorded in mlflow.db, or None if there is no store yet."""
    db = root / "mlflow.db"
    if not db.exists():
        return None
    with closing(sqlite3.connect(db)) as con:
        try:
            row = con.execute("SELECT artifact_location FROM experiments WHERE name = ?", (EXPERIMENT,)).fetchone()
        except sqlite3.OperationalError:   # empty or unfinished database
            return None
    return row[0] if row else None


def belongs_here(root: Path = ROOT, artifacts: str = MLFLOW_ARTIFACTS) -> bool:
    location = stored_location(root)
    return location is None or _same_path(location, artifacts)


def set_aside_foreign_store(root: Path = ROOT, artifacts: str = MLFLOW_ARTIFACTS) -> Path | None:
    """Move a store made in another folder to mlflow_backup/, so training starts a clean one here."""
    if belongs_here(root, artifacts):
        return None
    backup = root / "mlflow_backup" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup.mkdir(parents=True)
    for name in ("mlflow.db", "mlartifacts"):
        if (root / name).exists():
            shutil.move(str(root / name), str(backup / name))
    return backup


def main() -> int:
    if stored_location() is None:
        print("No MLflow store here yet. Run: python -m src.train")
        return 1
    if not belongs_here():
        print(f"This store was made in another folder: {stored_location()}\nRun: python -m src.train")
        return 1
    import mlflow
    mlflow.set_tracking_uri(MLFLOW_URI)
    client = mlflow.MlflowClient()
    version = max(int(v.version) for v in client.search_model_versions(f"name='{REGISTERED_MODEL}'"))
    mlflow.pytorch.load_model(f"models:/{REGISTERED_MODEL}/{version}")
    runs = mlflow.search_runs(experiment_names=[EXPERIMENT])
    print(f"OK: {len(runs)} runs, and {REGISTERED_MODEL} version {version} loads.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
