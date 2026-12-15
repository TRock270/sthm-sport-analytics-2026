"""Project-wide constants. Import from here instead of hard-coding numbers in scripts."""

SEED = 2026

# Source columns exactly as in the supplied xlsx (sheet "STHM Sport Analytics Competitio").
SOURCE_COLUMNS = [
    "First",
    "Last",
    "Position",
    "School",
    "Height",
    "Weight",
    "40-yd Dash",
    "Vertical Jump",
    "Bench Press",
    "Broad Jump",
    "3-Cone Drill",
    "20-yd Shuttle",
    "Drafted",
    "Team",
    "Round",
    "Pick",
    "Year",
]
TEST_COLUMNS = [
    "40-yd Dash",
    "Vertical Jump",
    "Bench Press",
    "Broad Jump",
    "3-Cone Drill",
    "20-yd Shuttle",
]
DRAFT_COLUMNS = ["Team", "Round", "Pick"]

EXPECTED_ROWS = 8968
FIRST_YEAR, LAST_YEAR = 2000, 2026
PRO_DAY_YEAR = 2021  # no Combine in 2021; the source records pro-day results

# Missing-value codes in the source file (case packet, "Missing values and data preparation").
DNP_CODE = "DNP"  # test not taken: unavailable result, never zero
NA_CODE = "NA"  # Team/Round/Pick for undrafted players; check against Drafted before recoding

# Analysis eras, signed in the strategy decision (D-012): DNP regimes shift in 2017 and 2022 (Phase 0 audit).
# Priorities come from the most recent era; earlier eras feed the trend and the backtest (D-014).
ERAS = {
    "2000-2016": (2000, 2016),
    "2017-2021": (2017, 2021),
    "2022-2026": (2022, 2026),
}
# Finer split used only as a sensitivity: the 2011 rookie wage scale is a change in the football
# environment (R-C12) that falls inside the first signed era.
ERAS_FINE = {
    "2000-2010": (2000, 2010),
    "2011-2016": (2011, 2016),
    "2017-2021": (2017, 2021),
    "2022-2026": (2022, 2026),
}

# External data X-01: nflverse draft_picks (docs/logs/external_sources.md).
DRAFT_PICKS_URL = (
    "https://github.com/nflverse/nflverse-data/releases/download/draft_picks/draft_picks.csv"
)
# The release is rebuilt weekly (career columns such as w_av and games change during the season), so
# reproducibility is pinned on the draft-only columns used for the reconciliation, not on the whole file.
DRAFT_SUBSET_COLUMNS = [
    "season",
    "round",
    "pick",
    "team",
    "pfr_player_id",
    "pfr_player_name",
    "position",
    "college",
]
DRAFT_SUBSET_SHA256 = "cc77966b34d2a90e47c606ee75a6e78e5eeb628f0980f6a2fd6ab197d34c4bc6"
EXPECTED_DRAFT_PICKS = 6901  # nflverse picks for seasons 2000-2026

# Column names in the analysis-ready dataset. Each source column keeps its exact source value in
# `<base>_raw` (string); cleaned versions use the base name (crosswalk in the codebook, R-B3).
SOURCE_TO_BASE = {
    "First": "first",
    "Last": "last",
    "Position": "position",
    "School": "school",
    "Height": "height",
    "Weight": "weight",
    "40-yd Dash": "forty_yd_dash",
    "Vertical Jump": "vertical_jump",
    "Bench Press": "bench_press",
    "Broad Jump": "broad_jump",
    "3-Cone Drill": "three_cone_drill",
    "20-yd Shuttle": "shuttle_20yd",
    "Drafted": "drafted",
    "Team": "team",
    "Round": "round",
    "Pick": "pick",
    "Year": "year",
}
TEST_BASES = [SOURCE_TO_BASE[column] for column in TEST_COLUMNS]
# +1 if a higher value is better, -1 if a lower value (a time) is better; used to sign-align z-scores.
TEST_DIRECTION = {
    "forty_yd_dash": -1,
    "vertical_jump": 1,
    "bench_press": 1,
    "broad_jump": 1,
    "three_cone_drill": -1,
    "shuttle_20yd": -1,
}

# Draft reconciliation (step 04). nflverse position -> compatible primary groups. DE and LB/OLB are
# compatible with both DL and LB because edge rushers moved between labels in 2018 (DQ-14).
NFLVERSE_POSITION_GROUPS = {
    "QB": {"QB"},
    "RB": {"RB"},
    "FB": {"RB", "TE"},
    "WR": {"WR"},
    "TE": {"TE"},
    "T": {"OL"},
    "OT": {"OL"},
    "G": {"OL"},
    "OG": {"OL"},
    "C": {"OL"},
    "OL": {"OL"},
    "DE": {"DL", "LB"},
    "DT": {"DL"},
    "NT": {"DL"},
    "DL": {"DL"},
    "LB": {"LB", "DL"},
    "OLB": {"LB", "DL"},
    "ILB": {"LB"},
    "CB": {"DB"},
    "S": {"DB"},
    "SAF": {"DB"},
    "FS": {"DB"},
    "DB": {"DB"},
    "K": {"ST"},
    "P": {"ST"},
    "LS": {"ST"},
}
# Client profile (D-007): a club that picks late in every round = within-round slots 20-32.
CLIENT_BAND_SLOTS = (20, 32)

# Derived variables (step 05). Thresholds come from the Phase 0 audit (DQ-09, DQ-11, DQ-20).
FORTY_BACKFILL_LAST_YEAR = 2016  # 40-yd DNP is 0-3 % per year through 2016, then 17 % (DQ-09)
OL_MIN_PLAUSIBLE_WEIGHT = 260  # lb; the lightest OL outside 2021 weighs 263 (DQ-11)
THREE_CONE_MIN_GAP = 2.0  # s; 3-cone minus shuttle is 2.06-3.95 s in all other rows (DQ-11)
REENTRY_MAX_GAP = 3  # years; larger gaps with the same name are namesakes or father/son (DQ-20)
REENTRY_MAX_WEIGHT_DIFF = 5  # lb; a re-entry after a transfer keeps height and (almost) weight
Z_MIN_CELL_N = 10  # observed values needed in a position_primary x year cell to standardize
# Check C14 (method spec section 9): "high-exposure" schools = the 25 schools with the most rows of the
# analysis sample (exclude_any == False, is_specialist == False) in an era; ties at rank 25 included.
SCHOOL_TIER_TOP = 25

# Phase 3 analysis: method spec v2 (docs/methods/method_spec.md), signed D-034. Pre-registered values;
# change only with a logged decision.
SEED_MODEL = 20261102  # CV folds and all resampling (same seed as Spike A and D-015)
ANALYSIS_SAMPLE_ROWS = 8655  # exclude_any == False and is_specialist == False (spec section 2)
POSITION_GROUPS = ["QB", "RB", "WR", "TE", "OL", "DL", "LB", "DB"]
OUTCOME_FIELDS = ["drafted", "drafted_raw"]  # corrected (primary) and supplied coding (S-RAW, C11)
EARLY_ERA, TRAINING_ERA, PRIORITY_ERA = list(ERAS)  # 2000-16, training window 2017-21, priority 2022-26
C_RIDGE = 1.0  # L2 strength, fixed (D-034); sensitivity values below
C_SENSITIVITY = [0.1, 10.0]
CV_SPLITS, CV_REPEATS = 5, 5
N_BOOT = 2000  # out-of-fold-score bootstrap
N_BOOT_REFIT = 500  # refit out-of-bag bootstrap for headline values (D-033)
N_PERM = 1000  # permutation null of check C10
N_BOOT_HARRELL = 200  # optimism bootstrap of the post hoc calibration (D-039)
CALIBRATION_MODELS = ["M0", "M2", "MD"]  # D-039: weak-signal and primary models
# Phase 4 backtest (method spec v2 section 10.1): name -> (training years, test era)
BACKTESTS = {
    "primary": ((2017, 2021), "2022-2026"),
    "secondary": ((2000, 2016), "2017-2021"),
    "primary_without_2021": ((2017, 2020), "2022-2026"),
}
BACKTEST_PASS_QUANTILE = 95  # FOG must reach this percentile of RANDOM and beat VOLUME (D-014)
N_PLACEBO = 1000  # negative control: client-band labels shuffled within year (D-035)
N_BOOT_SELECTION = 500  # training-window resamples for the FOG selection uncertainty (D-035)
SCORE_TIE_TOL = 1e-12  # equal backtest scores are ties, not float noise (step 17)
# Phase 4 Resolve test (method spec v2 section 10.2, D-044): drafted classes with a career value
RESOLVE_YEARS = (2000, 2019)
RESOLVE_COHORTS = {
    "2000-2004": (2000, 2004),
    "2005-2009": (2005, 2009),
    "2010-2014": (2010, 2014),
    "2015-2019": (2015, 2019),
}
RESOLVE_MIN_DRAFTED = 30  # drafted players a cell needs (does not bind: 52-211 per cell)
N_BOOT_RESOLVE = 2000  # cell bootstrap of the fog coefficient (also the within-cell dispersion interval)
N_PERM_RESOLVE = 1000  # null: fog permuted across cohorts within position
RESOLVE_PASS_SHARE = 0.90  # RESOLVE_RULE (b): bootstrap share of fog coefficient > 0
# w_av and games change weekly in the nflverse release; the test is pinned on these columns for the
# resolve years as read on our access date (2026-11-02). A different checksum -> cell-level snapshot.
RESOLVE_SUBSET_COLUMNS = ["season", "pick", "w_av", "games"]
RESOLVE_SUBSET_SHA256 = "baca55bea673cb551f736fc82fc608c3a7f3210fd831cbe4812e2b2d08c6cc72"
EXPECTED_RESOLVE_PICKS = 5095  # nflverse picks for seasons 2000-2019
# Phase 4 flexible-model ceiling check (method spec v2 section 10.3, D-015, D-034; readings D-047)
GBM_PARAMS = {"learning_rate": 0.05, "max_iter": 200, "max_leaf_nodes": 15, "min_samples_leaf": 20,
              "l2_regularization": 1.0, "early_stopping": False}
GBM_RHO_MIN = 0.7  # Spearman(fog M2, fog GBM) over the 8 segments 2022-26 needed for "model-stable"
N_RANK_DRAWS = 10000  # posterior draws for p_top3 and rank intervals
K_TOP = 3
MIN_SEGMENT_N = 30  # fewer drafted or undrafted rows: not top-3 eligible (MIN_N_RULE b)
MAX_FALLBACK_SHARE = 0.5  # more era-fallback z-scores: not top-3 eligible (Z_FALLBACK b)
MD_TOLERANCE = 0.02  # C2: participation-only AUC within this of M2 = participation signal
S_MIN_SHARE = 0.5  # S_MIN = S_MIN_SHARE x training-era client-band picks per year / number of groups
NULL_QUANTILE = 0.95  # C10: observed spread must exceed this quantile of the null
HOLM_ALPHA = 0.05
BREAK_YEARS = [2018, 2021, 2024]  # C8: position-scheme and Combine regime changes
BODY_FEATURES = ["z_height_in", "z_weight_lb"]
COMMON_BATTERY = ["forty_yd_dash", "vertical_jump", "broad_jump"]  # tests most players still take
FOG_MODELS = {
    "M0": BODY_FEATURES,
    "M1": BODY_FEATURES + [f"z_{base}_fb" for base in TEST_BASES],
    "M2": BODY_FEATURES + [f"z_{base}_fb" for base in TEST_BASES] + [f"dnp_{base}" for base in TEST_BASES],
    "MD": [f"dnp_{base}" for base in TEST_BASES],
    "MC": BODY_FEATURES + [f"z_{base}_fb" for base in COMMON_BATTERY] + [f"dnp_{base}" for base in COMMON_BATTERY],
}
# C13: one group per nflverse label for external picks that are not in the file. Labels compatible with
# two groups in the reconciliation get a fixed group here (spec: DE counted as DL).
C13_POSITION_MAP = {
    label: next(iter(groups)) for label, groups in NFLVERSE_POSITION_GROUPS.items() if len(groups) == 1
} | {"FB": "RB", "DE": "DL", "LB": "LB", "OLB": "LB"}
# Phase 4 grid (method spec v2 section 10.4; readings D-048)
GRID_SCHEMES = {"fine": "position_fine", "coarse": "position_coarse"}  # dataset columns of the other schemes
GRID_UNSPECIFIED_SUFFIX = "_unspecified"  # generic source labels (OL/DL/DB/LB): own groups, flagged
EDGE_SOURCE_LABEL, EDGE_LAST_YEAR, EDGE_MIN_WEIGHT = "OLB", 2017, 245  # D-029: pre-2018 OLB >= 245 lb -> DL
EDGE_WINDOWS = {"2000-2016": (2000, 2016), "2017-2021": (2017, 2021), "2017-2020": (2017, 2020)}
VERIFIED_TIERS = ["T1_exact", "T2"]  # drafted rows confirmed by year + pick + name + school, or name + school
LOOSE_TIERS = ["T3", "T4_signed"]  # drafted rows resting on a last-name match or a signed review
FLIP_GROUP = "DL"  # rank 1 of the primary 2022-26 ranking: label flips needed to move it out of the top 3
MI_IMPUTATIONS = 5  # IterativeImputer draws per training fold (sample_posterior), outcome never an input
# Post hoc DL split test (D-050): interior vs edge labels of position_fine within DL
DL_INTERIOR_LABELS = ["DT"]
DL_EDGE_LABELS = ["DE", "EDGE"]  # DE before the 2018 scheme change, EDGE after; both mark edge rushers (DQ-14)
# A-04 hand spot-check of recoded draft rows (D-051, D-053): seeded, stratified by draft_match_tier
A04_SEED = [SEED_MODEL, 2204]
A04_STRATA = {"T2": 15, "T3": 8, "T4_signed": 6, "undrafted_copy": 8}  # undrafted_copy = all 8 rows
A04_DL_TOP_N = 3  # highest-scored undrafted DL rows of 2022-26 (M2, corrected field; V5 flip order)
A04_TOM_CHECKS = {"T2": 3, "T3": 2, "T4_signed": 2, "undrafted_copy": 2, "dl_top_undrafted": 1}
A04_WIKIPEDIA_AS_OF = "2026-11-04T00:00:00Z"  # pinned: last revision of each '<year> NFL draft' page before this
# External check against Doyle et al. (2026, JSCR; D-019, D-055): complete-case rows (all six tests recorded),
# their four position groups rebuilt from our labels (our assumption: the abstract names the groups, not the members)
DOYLE_GROUPS = {"QB": ["QB"], "SK": ["WR", "RB", "DB"], "BIG": ["OL", "DL"], "MID": ["LB", "TE"]}
DOYLE_AUC_BOUND = 0.75  # the abstract reports cross-validated AUC < 0.75 in every group

# Phase 5 allocation (docs/methods/allocation_spec.md, D-064; step 24)
ALLOC_N_BASE = 100  # additional scout-days; about one scout's fall road season (ESPN 2020, our estimate)
ALLOC_N_GRID = [50, 100, 200]
# budget rows only: 150 days = three quarters treated at the tested dose, the expansion option with a control arm (D-082)
ALLOC_BUDGET_DAYS = [50, 100, 150, 200]
ALLOC_R_BASE = 0.90  # diminishing-returns factor per extra day in a segment (A-07)
K3_TARGET = 0.90  # K3 target: flagged prospects measured before the final board (judgment, D-088)
ALLOC_R_GRID = [0.70, 0.80, 0.90, 0.95]
ALLOC_COST_TORNADO = [0.75, 1.35]  # q_s / c_s for one segment; 1.35 = 92 / 68, FY2027 federal M&IE tiers
ALLOC_WEIGHT_VARIANTS = ["volume", "gap_volume"]  # gap_volume: client-band picks without the battery (D-061)
# Pick-value sensitivity (Tom, D-076; A-14): each 2022-26 client-band pick weighted by v(t) = exp(-lambda (t-1)^beta),
# the functional form of Massey & Thaler (2013, Management Science 59(7), doi 10.1287/mnsc.1120.1657). Their
# published parameter values were not verified here, so each curve is fixed by two assumed anchors:
# (value of pick 33, value of pick 225) relative to pick 1.
PICK_VALUE_CURVES = {"flat": (0.50, 0.10), "steep": (0.30, 0.02)}
PICK_VALUE_ANCHOR_PICKS = (33, 225)
# Break-even of the pilot effect (round-4 judge J3, D-076; A-14). The pilot outcome is in SD units of
# (consensus abs log error - club abs log error); its SD is unknown (I3), so it is a grid in log points.
BREAK_EVEN_OUTCOME_SD = [0.15, 0.30, 0.50]  # assumption A-14, log points of the actual pick
BREAK_EVEN_EFFECTS = [0.10, 0.15, 0.25]  # effects in outcome SDs, as in PILOT_CLUSTER_EFFECTS
BREAK_EVEN_SLOT_IN_ROUND = 26  # middle of CLIENT_BAND_SLOTS: the client's own pick in each round
BREAK_EVEN_ROUNDS = 7
BREAK_EVEN_TEAMS = 32
# Scale reference for the break-even (X-04, D-078; A-14 (d)): reported four-year rookie contract of the 2026
# No. 1 overall pick, CBS Sports contract tracker (Pereles, 2026-07-28, citing Spotrac). A lower bound on what a
# club that keeps pick 1 commits to it, not a measure of the pick's value.
PICK1_CONTRACT_USD = 57_271_500
ALLOC_SENSITIVITY_ERA = TRAINING_ERA  # 2017-21 weights as the signed sensitivity era
N_ALLOC_DRAWS = 2000  # gamma-posterior draws of the segment rates
ALLOC_TIER_STABLE_SHARE = 0.90  # reading rule 2: tier is interval-stable at this share of draws
# Red-team sensitivities (D-068): fine position scheme and full-draft client-band counts
ALLOC_FINE_MERGE = {"DE": "EDGE"}  # DE before 2018 and EDGE after mark the same role (DQ-14)
PILOT_GROUP = "DL"  # D-049 DL-only scope; superseded by D-072, kept as the DL sensitivity in step 25
PILOT_DT_SHARE = 0.6  # DL sensitivity only: share of DL days for DT candidates (D-049 'larger share', D-064)
# Budget-to-days conversion (spec section 9): sourced components (E) and assumptions (A)
COST_LODGING = 113  # USD per night, FY2027 standard CONUS (Federal Register 2026-09-10)
COST_MIE_LOW, COST_MIE_HIGH = 68, 92  # USD per day, FY2027 M&IE standard rate and top tier
COST_MILE = 0.76  # USD per mile, IRS business rate from 2026-07-01
MILES_PER_DAY = (100, 200)  # assumption
AIRFARE_ROUND_TRIP = 478  # USD, BTS Q1 2025 average domestic round-trip fare
TRIP_DAYS = (3, 2)  # assumption: low cost spreads one flight over 3 days, high over 2
SALARY_RANGE = (50000, 125000)  # USD per year, area scouts (Stratton 2018, small survey)
WORK_DAYS = 250  # assumption
DEPARTMENT_BUDGET_CONTEXT = 2_500_000  # USD, midpoint of a 2011 agent estimate (Bechta 2011), context only
# Phase 5 pilot power (docs/methods/pilot_design.md, D-066; step 25)
PILOT_POOL_MULTIPLES = [2, 3, 4]  # candidates on the club's DL list per DL client-band pick (A-12)
PILOT_DRAFTS = [1, 2, 3]  # draft cycles pooled in the analysis
PILOT_TREAT_SHARE = 0.5  # random half of each stratum gets the additional days
PILOT_RHO = [0.0, 0.5]  # correlation of the outcome with a covariate recorded before randomization (the
# preseason projected round); 0 is the planning case, 0.5 optimistic (A-12, D-068)
PILOT_TESTS = {"conventional": (0.05, 2), "decision_rule": (0.10, 1)}  # (alpha, sides)
PILOT_POWER = 0.80
PILOT_MIN_DAYS_PER_TREATED = 0.5  # dose floor per treated prospect and draft (A-12)
N_PILOT_SIMS = 4000  # simulation check of the analytic minimum detectable effect
PILOT_OC_EFFECTS = [0.0, 0.15, 0.25, 0.40]  # true effects (outcome SDs) for the decision-rule error rates
PILOT_OC_POOL = 44  # baseline pool per draft (3 x DL client-band picks)
PILOT_SCOPE_OPTIONS = {  # option: (scope, treated share); judge panel 2026-11-05, D-070; scope choice is Tom's (D-049)
    "dl_half": ("DL", 0.5),  # D-049 baseline
    "dl_quarter": ("DL", 0.25),  # twice the dose per treated DL prospect
    "all_half": ("ALL", 0.5),  # all ALLOC_N_BASE days randomized across every segment
}
PILOT_SCOPE_POOL_MULTIPLE = 3  # pool = 3 x yearly client-band picks of the scope (A-12 sizing)
# Primary pilot design (D-072 all segments, Tom; D-073 school-year clusters, delegated): the club's list holds
# PILOT_SCOPE_POOL_MULTIPLE x yearly client-band picks per segment with baseline days; the unit of
# randomization is the school-year; strata by listed prospects per school-year
PILOT_CLUSTER_STRATA = {"1": (1, 1), "2-3": (2, 3), "4-6": (4, 6), "7+": (7, 10_000)}  # listed prospects
# per school-year; 4+ split into 4-6 and 7+ after the red team (D-074)
PILOT_ICC = [0.0, 0.05, 0.10, 0.20]  # within-school-year correlation of the outcome (A-12); a grid; 0.20 added
# after the red team, D-074 (the ICC of the log actual pick is in pilot_cluster_icc.csv)
PILOT_ZERO_SHARE = 0.30  # sensitivity (judge re-score, D-074): share of listed prospects whose outcome is
# exactly 0 in both arms (both boards call him undrafted and he goes undrafted); run at ICC 0.05, rho 0
PILOT_DOSE_DRAWS = 5000  # assignments drawn per roster year for the dose distribution per segment
PILOT_CLUSTER_EFFECTS = [0.0, 0.10, 0.15, 0.25, 0.40]  # true effects (outcome SDs)
PILOT_CLUSTER_SIMS_PER_ORDER = 70  # simulated pilots per ordered triple of 2022-26 rosters (60 x 70 = 4,200)
# Fall load of the pilot (round-7 judge point 3, D-083; A-15): pure travel days count inside the ALLOC_N_BASE days
PILOT_FALL_DRAWS = 2000  # stratified school-year assignments per roster year
PILOT_TRAVEL_ONLY_SHARES = [0.0, 0.15, 0.30]  # share of the days that are pure travel (no prospect seen)
PILOT_FALL_WEEKS = 17  # Aug 1 to the Sunday after Thanksgiving, about 17 weeks (A-15)
PILOT_FALL_HEAVY_DAYS = 5  # a treated school-year with this many planned days or more needs a multi-day stay
PILOT_TRAVEL_ONLY_CAP = 0.15  # K4 (D-083): the largest PILOT_TRAVEL_ONLY_SHARES value whose lowest segment p05 dose
# stays at or above PILOT_MIN_DAYS_PER_TREATED (pilot_fall_load.csv); step 25 asserts it
PILOT_FILM_SHARE_CAP = 0.25  # K4 (D-083, J): at most a quarter of the days on film, so at least three of four
# days give the practice and interview look the treatment is about
# Real-schedule fall calendar (step 26, D-083; A-15, X-06): fall season Y-1 for roster year Y
CFBD_BASE_URL = "https://api.collegefootballdata.com"
CFBD_SEASON_TYPE = "regular"
FALL_WINDOW_START = (8, 1)  # Aug 1; the window ends on the Sunday after Thanksgiving (fourth Thursday of November)
ROUTE_DRAWS = 200  # stratified assignments per roster year for the route heuristic
ROUTE_RADIUS_MILES = 250  # straight-line driving range around the week's game site (A-15)
ROUTE_DAYS_PER_WEEK = 6  # Monday to Saturday away, Sunday at home (A-15)
CFBD_MATCH_TARGET = 0.95  # share of listed school-years with a fall schedule; unmatched ones are film-only
# Fallback time zone by longitude when CFBD has none (step 26): (western bound, zone), checked east to west
FALL_LONGITUDE_ZONES = [(-87.5, "America/New_York"), (-101.0, "America/Chicago"), (-114.5, "America/Denver"),
                        (-180.0, "America/Los_Angeles")]
# Pro-day hand check (D-085 item 7, X-07; protocol docs/methods/proday_check_protocol.md): client-band picks of the
# last two drafts without the full common battery in the file, checked against public pro-day and Combine reports
PRODAY_YEARS = [2025, 2026]
PRODAY_N = 40  # of 78 analysis-sample rows; checked in check_order, so a partial check is still a random subsample
PRODAY_SEED = [SEED_MODEL, 2701]
PRODAY_SECOND_CHECKS = 8  # rows a second checker repeats (the person who did not do the first pass)
PRODAY_TESTS = ["forty_yd_dash", "vertical_jump", "broad_jump"]  # the common battery behind has_common_battery
