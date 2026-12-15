"""Pro-day hand check sample (D-085 item 7, X-07), shared by src/validation/proday_template.py and step 27.

Population: analysis-sample rows (exclude_any == False, is_specialist == False) of cfg.PRODAY_YEARS that are
client-band picks (in_client_band) without the full common battery in the file (has_common_battery == False). The
sample is cfg.PRODAY_N rows drawn without replacement from the population sorted by KEY, so it does not depend on file
order. check_order is a random order of the sampled rows: checking in that order keeps a partial check a simple
random subsample. second_check marks cfg.PRODAY_SECOND_CHECKS rows that a second person repeats.
"""

import numpy as np

from src.utils import config as cfg

KEY = ["year", "first_raw", "last_raw", "school_raw", "position_raw"]  # the override key of step 04
FOUND = {"pro_day", "combine"}  # a public number for the test from the draft-year pro day or Combine
TEST_VALUES = FOUND | {"not_found"}
NOT_NEEDED = "n/a"  # the file already records the test


def population(sample_df):
    """Flagged client-band picks of the check years, sorted by KEY."""
    flagged = (sample_df["year"].isin(cfg.PRODAY_YEARS) & sample_df["in_client_band"].astype(bool)
               & ~sample_df["has_common_battery"].astype(bool))
    population_df = sample_df[flagged].sort_values(KEY).reset_index(drop=True)
    missing = population_df[[f"dnp_{t}" for t in cfg.PRODAY_TESTS]].astype(bool)
    assert missing.any(axis=1).all(), "a flagged row records all three common tests"
    assert not population_df.duplicated(KEY).any()
    return population_df


def draw_sample(sample_df):
    """The check sheet design: KEY, position group, the missing tests, check_order and second_check."""
    population_df = population(sample_df)
    rng = np.random.default_rng(cfg.PRODAY_SEED)
    assert len(population_df) >= cfg.PRODAY_N
    drawn_df = population_df.iloc[np.sort(rng.choice(len(population_df), cfg.PRODAY_N, replace=False))]
    drawn_df = drawn_df.reset_index(drop=True)
    order = rng.permutation(cfg.PRODAY_N) + 1
    second = np.zeros(cfg.PRODAY_N, dtype=bool)
    second[rng.choice(cfg.PRODAY_N, cfg.PRODAY_SECOND_CHECKS, replace=False)] = True
    design_df = drawn_df[KEY + ["position_primary"]].assign(
        year=drawn_df["year"].astype(int),
        missing_tests=drawn_df.apply(
            lambda r: "; ".join(t for t in cfg.PRODAY_TESTS if bool(r[f"dnp_{t}"])), axis=1),
        check_order=order,
        second_check=second,
    )
    assert design_df["check_order"].is_unique and design_df["second_check"].sum() == cfg.PRODAY_SECOND_CHECKS
    return design_df, population_df
