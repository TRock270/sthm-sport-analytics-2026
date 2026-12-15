"""Step 23 scorecard rules on small inputs with known answers (D-055)."""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

STEP23 = Path(__file__).resolve().parents[1] / "src" / "analysis" / "23_robustness_scorecard.py"
spec = importlib.util.spec_from_file_location("step23", STEP23)
step23 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step23)

TABLE = pd.DataFrame({"segment": ["A", "B", "C"], "value": [0.2, -0.1, 0.4], "lo": [0.1, -0.3, 0.2],
                      "hi": [0.3, 0.1, 0.6], "n": [10, 20, 30]})


def spec_row(**changes):
    row = {"check_id": "X", "claim": "c", "competing_explanation": "-", "registration": "pre-registered",
           "scope": "s", "source_table": "t", "query": "segment == 'A'", "aggregate": "one", "estimate_col": "value",
           "lo_col": "lo", "hi_col": "hi", "n_col": "n", "interval_meaning": "m", "verdict_expr": "lo > 0",
           "verdict_true": "holds", "verdict_false": "fails", "decision_link": "d"}
    return pd.Series(row | changes)


@pytest.fixture(autouse=True)
def fake_source(monkeypatch):
    monkeypatch.setattr(step23, "source", lambda name: TABLE)


def test_one_row_reads_values_and_applies_the_rule():
    out = step23.scorecard_row(spec_row())
    assert (out["estimate"], out["estimate_lo"], out["estimate_hi"], out["n"]) == (0.2, 0.1, 0.3, 10)
    assert out["verdict"] == "holds"
    assert step23.scorecard_row(spec_row(query="segment == 'B'"))["verdict"] == "fails"
    assert step23.scorecard_row(spec_row(verdict_expr=""))["verdict"] == "descriptive (no pass rule)"


def test_count_and_min_aggregate_over_rows():
    count = step23.scorecard_row(spec_row(query="n > 0", aggregate="count", verdict_true="segments above 0",
                                          verdict_expr="lo > 0"))
    assert (count["estimate"], count["n"], count["verdict"]) == (2.0, 3, "2 of 3 segments above 0")
    low = step23.scorecard_row(spec_row(query="n > 0", aggregate="min", verdict_expr=""))
    assert (low["estimate"], low["n"]) == (-0.1, 20)


def test_one_row_query_must_select_exactly_one_row():
    with pytest.raises(AssertionError, match="expected 1"):
        step23.scorecard_row(spec_row(query="n > 0"))
    with pytest.raises(AssertionError, match="selects no row"):
        step23.scorecard_row(spec_row(query="n > 99"))
