"""Checks for the match filter and the smoothed run rate in src/data.py."""
import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data import parse_match  # noqa: E402

BALL = {"batter": "A", "bowler": "B", "non_striker": "C", "runs": {"batter": 1, "extras": 0, "total": 1}}
MATCH = {
    "info": {"dates": ["2024-03-01"], "match_type": "T20", "overs": 20, "teams": ["X", "Y"],
             "outcome": {"winner": "X", "by": {"runs": 5}}},
    "innings": [
        {"team": "X", "overs": [{"over": 0, "deliveries": [BALL] * 6}]},
        {"team": "Y", "target": {"overs": 20, "runs": 7}, "overs": [{"over": 0, "deliveries": [BALL]}]},
    ],
}


@pytest.fixture
def match():
    return copy.deepcopy(MATCH)


def test_full_match_is_kept(match):
    parsed, rows, _ = parse_match("m", "psl", match)
    assert parsed["target"] == 7 and len(rows) == 1


def test_reduced_target_is_dropped(match):
    match["innings"][1]["target"]["overs"] = 15
    assert parse_match("m", "psl", match) == (None, None, "target reduced")


def test_super_over_is_not_a_chase(match):
    match["innings"][1]["super_over"] = True
    assert parse_match("m", "psl", match) == (None, None, "no second innings")


def test_shorter_format_is_dropped(match):
    match["info"]["overs"] = 10
    assert parse_match("m", "psl", match) == (None, None, "not a 20-over T20")
