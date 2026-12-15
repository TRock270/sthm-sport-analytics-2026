"""Number trace (D-087, R-S4): helper functions on small inputs, and the manifest against the tables and the storyline."""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

from src.utils.paths import TABLES_DIR

SCRIPT = Path(__file__).resolve().parents[1] / "src" / "validation" / "number_trace.py"
spec = importlib.util.spec_from_file_location("number_trace", SCRIPT)
number_trace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(number_trace)


def test_format_value():
    assert number_trace.format_value(0.385, ".1%") == "38.5%"
    assert number_trace.format_value(44400.0, ",.0f") == "44,400"
    assert number_trace.format_value(1292, ",d") == "1,292"
    assert number_trace.format_value(19.0, "d") == "19"
    assert number_trace.format_value(2, "word") == "two"
    with pytest.raises(ValueError):
        number_trace.format_value(pd.Series([1, 2]), "d")


def test_contains_respects_number_boundaries():
    text = "OL 19 [16, 21], spread 0.052; 38.5% of 400 and two of five"
    assert number_trace.contains(text, "19")
    assert number_trace.contains(text, "38.5%")
    assert number_trace.contains(text, "two")
    assert not number_trace.contains(text, "1")  # only inside 19, 16 and 21
    assert not number_trace.contains(text, "0.05")  # prefix of 0.052
    assert not number_trace.contains(text, "40")  # prefix of 400


def test_unlisted_numbers_ignore_years_and_ids():
    text = "1. In 2022-26 (A-05, D-084, K3, A9, App 13) 31 picks of 400 cost 44,400; 0:50"
    assert number_trace.unlisted_numbers(text, ["400"]) == ["31", "44,400"]


def test_storyline_sections_skip_source_lines(tmp_path):
    path = tmp_path / "s.md"
    path.write_text(
        "## S1. A\nOn the slide 12.\nNumbers and sources: 99\n10:00 cut (about 5 words): 98\n"
        "## S2. B\nSay 7.\n## Appendix plan\n| A1 | 5 |\n"
    )
    texts = number_trace.storyline_slides(path)
    assert set(texts) == {"S1", "S2"}
    assert "12" in texts["S1"] and "99" not in texts["S1"] and "98" not in texts["S1"]


def test_compute_reads_table_filter_and_expression(tmp_path, monkeypatch):
    table = tmp_path / "toy.csv"
    pd.DataFrame({"g": ["a", "b", "b"], "x": [0.25, 0.5, 0.75]}).to_csv(table, index=False)
    number_trace.load_table.cache_clear()
    monkeypatch.setattr(number_trace, "TABLES_DIR", tmp_path)
    row = {"table": "toy.csv", "column": "x", "filter": "g == 'b'", "rounding": ".1%", "expression": "v.mean()"}
    assert number_trace.compute(row) == "62.5%"
    assert number_trace.compute({**row, "filter": "g == 'a'", "expression": ""}) == "25.0%"
    number_trace.load_table.cache_clear()


@pytest.mark.skipif(
    not number_trace.STORYLINE.exists(),
    reason="deliverables/presentation/storyline.md is not published in this repo; see README",
)
def test_manifest_matches_tables_and_storyline():
    if not (TABLES_DIR / "allocation_rule_check.csv").exists():
        pytest.skip("run python run_all.py first")
    number_trace.load_table.cache_clear()
    manifest_df, failures = number_trace.run([number_trace.STORYLINE])
    assert len(manifest_df) > 100
    assert set(manifest_df["slide"]) == {f"S{i}" for i in range(1, 11)} - {"S9"}
    assert failures == []


def test_portrait_pptx_is_keyed_by_page(tmp_path):
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(8.5), Inches(11)
    for text in ["38.5% of 400", "References 1999"]:
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.shapes.add_textbox(0, 0, Inches(2), Inches(1)).text_frame.text = text
    path = tmp_path / "summary.pptx"
    prs.save(path)
    texts = number_trace.pptx_slides(path)
    assert set(texts) == {"P1", "P2"}
    assert "38.5%" in texts["P1"]


def test_summary_manifest_matches_tables_and_pages():
    summary = number_trace.DELIVERABLES_DIR / "executive_summary"
    source = summary / "STHM2026_AlphaHawk_Executive_Summary.pptx"
    if not (TABLES_DIR / "allocation_rule_check.csv").exists() or not source.exists():
        pytest.skip("run python run_all.py and src/deck/build_summary.py first")
    number_trace.load_table.cache_clear()
    manifest_df, failures = number_trace.run([source], summary / "number_manifest.csv")
    assert set(manifest_df["slide"]) == {"P1"}
    assert failures == []
