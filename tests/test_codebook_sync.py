"""R-S1/R-S2: the codebook spec and the shipped dataset use exactly the same variable names."""

import pandas as pd
import pytest

from src.utils.paths import DOCS_DIR, PROCESSED_DIR, TABLES_DIR

SPEC = DOCS_DIR / "data" / "codebook_spec.csv"
OUTPUTS_SPEC = DOCS_DIR / "data" / "analysis_outputs_spec.csv"
DATASET_CSV = PROCESSED_DIR / "nfl_combine_analysis_ready.csv"
REQUIRED_FIELDS = ["type", "missing_convention", "definition", "source"]


def test_spec_and_dataset_names_identical():
    if not DATASET_CSV.exists():
        pytest.skip("run python run_all.py first")
    spec_df = pd.read_csv(SPEC, dtype=str, keep_default_na=False)
    dataset_columns = list(pd.read_csv(DATASET_CSV, nrows=0).columns)
    assert spec_df["variable"].is_unique
    assert set(spec_df["variable"]) == set(dataset_columns)


def test_every_variable_has_definition_type_missing_rule_and_source():
    spec_df = pd.read_csv(SPEC, dtype=str, keep_default_na=False)
    for field in REQUIRED_FIELDS:
        empty = spec_df.loc[spec_df[field].str.strip() == "", "variable"].tolist()
        assert not empty, f"{field} empty for {empty}"


def test_analysis_tables_match_outputs_spec():
    outputs_df = pd.read_csv(OUTPUTS_SPEC, dtype=str, keep_default_na=False)
    assert (outputs_df["definition"].str.strip() != "").all()
    for table, table_df in outputs_df.groupby("table"):
        path = TABLES_DIR / f"{table}.csv"
        if not path.exists():
            pytest.skip("run python run_all.py first")
        assert list(pd.read_csv(path, nrows=0).columns) == table_df["column"].tolist(), table
    # Every table in outputs/tables is documented: Phase 2 tables in the codebook sheets, Phases 3 to 5 here.
    documented = set(outputs_df["table"]) | {"recode_log", "draft_reconciliation_by_year"}
    assert {p.stem for p in TABLES_DIR.glob("*.csv")} <= documented


def test_every_parameter_shown_in_deliverables_is_defined():
    """R-S1: config constants that the number manifests show need a row in the parameters spec."""
    from src.utils import config
    from src.utils.paths import DELIVERABLES_DIR

    params_df = pd.read_csv(DOCS_DIR / "data" / "analysis_parameters_spec.csv", dtype=str, keep_default_na=False)
    shown = set()
    for path in [DELIVERABLES_DIR / "presentation" / "number_manifest.csv",
                 DELIVERABLES_DIR / "executive_summary" / "number_manifest.csv"]:
        manifest_df = pd.read_csv(path, dtype=str, keep_default_na=False)
        shown |= set(manifest_df.query("table == 'config'")["column"])
    assert params_df["parameter"].is_unique
    assert shown <= set(params_df["parameter"]), sorted(shown - set(params_df["parameter"]))
    assert all(hasattr(config, name) for name in params_df["parameter"])
    assert (params_df[["definition", "basis"]].apply(lambda s: s.str.strip()) != "").all().all()
