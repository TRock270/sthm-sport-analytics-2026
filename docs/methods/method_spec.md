# Method specification (pre-registration)

Version: v2, FROZEN 2026-11-03 (Tom signed all open decisions, D-034). History: v1 draft; v1.1 after the DeepSeek red team (D-033); v1.2 after the Qwen red team (D-035). From now on every change needs a logged decision with a reason, and Phase 4 runs only against this version.

Purpose: a reader with the codebook (deliverables/codebook/team_codebook.md) and the analysis-ready file (data/processed/nfl_combine_analysis_ready.csv) can reimplement the core metric without our code (Codex slot 2, Phase 4). Variable names below are codebook names. Tags: E evidence, A assumption (register ID), J judgment.

## 0. What was seen before this spec (honesty note)
- Spike A (2026-11-02, spike branch, preliminary corrected field): segment AUCs for 8 position groups x 3 eras, the pooled era change and the DL body-only anomaly. (E)
- Gate 2 exploratory runs (D-027, D-028): pooled baseline, test-model and missingness-only AUCs per era. (E)
- While writing this spec: segment counts of rows, drafted players and client-band picks per position group and era, all eras (section 3 table), and counts of z-scores missing for reasons other than DNP. No fog value on the final dataset was computed for this spec. (E)
- Freeze: D-034 was signed before any fog value on the final dataset was computed. (E)
- Consequence: thresholds are fixed on the training window 2017-21 or on rules that do not depend on results. Where a threshold was chosen after seeing a related number, the spec says so. (J)

## 1. Decision question and rule
- Question: in which position groups do the public pre-draft measurements tell the least about which players the league drafts, among groups where the client actually picks? (J, D-013)
- Client: a contender picking at within-round slots 20-32 in every round (D-007; `in_client_band`).
- Decision rule (D-014): a segment is eligible if its shrunk stakes `stakes_shrunk` is at least `S_MIN` (section 7) and it passes the minimum-n and fallback rules (section 8). Eligible segments are ranked by shrunk fog `fog_shrunk` (highest fog = highest priority). Stakes does not multiply fog.
- Allocation of additional scout-days (greedy, A-06, A-07, randomized test share A-08) is set in Phase 5 and only consumes the ranking defined here.

## 2. Unit, sample and windows
- Unit of observation: one row of the analysis-ready file (player-year).
- Segment: `position_primary` x `era` (eras 2000-2016, 2017-2021, 2022-2026; D-012). 8 position groups: QB, RB, WR, TE, OL, DL, LB, DB.
- Analysis sample: `exclude_any == False` and `is_specialist == False`. This keeps 8,655 of 8,968 rows (5 excluded rows, 308 specialists; overlap 0). No row is removed for DNP (R-M1). Rows with `flag_all_dnp`, `flag_reentry`, `flag_two_way`, `flag_implausible_three_cone` stay in; the 3-cone value of an implausible row already has no z-score.
- 2021 (`is_proday_2021`) stays in the primary analysis; z-scores were standardized within 2021 only. Sensitivity S-2021 drops it.
- Priority window: 2022-2026. Training window for all thresholds, priors and backtest fits: 2017-2021. Secondary backtest: train 2000-2016, test 2017-2021.

## 3. Outcomes and segment sizes
- Primary outcome: `drafted == "Y"` (corrected draft field, D-021). Sensitivity S-RAW: `drafted_raw == "Y"` (supplied coding). Every headline table shows both. (A-04)
- Client-band pick: `in_client_band == True` (drafted and `round_slot` 20-32).
- Stage-2 outcome (sensitivity only, S-STAGE2): among drafted players, `pick` rank within year; not used for the priority rule.

Segment counts in the analysis sample, corrected field (E, computed 2026-11-03 from data/processed v1):

| Era | Group | n | drafted | undrafted | client-band picks | per year |
|---|---|---|---|---|---|---|
| 2017-21 | DB | 352 | 232 | 120 | 78 | 15.6 |
| 2017-21 | DL | 286 | 209 | 77 | 73 | 14.6 |
| 2017-21 | LB | 194 | 119 | 75 | 38 | 7.6 |
| 2017-21 | OL | 273 | 177 | 96 | 61 | 12.2 |
| 2017-21 | QB | 86 | 52 | 34 | 19 | 3.8 |
| 2017-21 | RB | 165 | 93 | 72 | 33 | 6.6 |
| 2017-21 | TE | 107 | 65 | 42 | 21 | 4.2 |
| 2017-21 | WR | 266 | 148 | 118 | 62 | 12.4 |
| 2022-26 | DB | 297 | 223 | 74 | 81 | 16.2 |
| 2022-26 | DL | 308 | 232 | 76 | 74 | 14.8 |
| 2022-26 | LB | 135 | 91 | 44 | 29 | 5.8 |
| 2022-26 | OL | 285 | 217 | 68 | 81 | 16.2 |
| 2022-26 | QB | 75 | 53 | 22 | 14 | 2.8 |
| 2022-26 | RB | 144 | 94 | 50 | 37 | 7.4 |
| 2022-26 | TE | 105 | 76 | 29 | 29 | 5.8 |
| 2022-26 | WR | 223 | 151 | 72 | 55 | 11.0 |

The smallest undrafted count in the priority window is 22 (QB 2022-26). Any QB value carries a small-n flag (section 8).

## 4. Features
All features come from the supplied file (no external values).
- Body: `z_height_in`, `z_weight_lb` (within `position_primary` x `year`; no missing values in the analysis sample).
- Tests: sign-aligned `z_forty_yd_dash`, `z_vertical_jump`, `z_bench_press`, `z_broad_jump`, `z_three_cone_drill`, `z_shuttle_20yd` (higher = better; within `position_primary` x `year`; cells with fewer than 10 observed values have no z-score; D-022). z-scores use the features of all rows in a position-year and never the outcome, so they carry no label information; they are computed within a year, so no value crosses a backtest window (D-028).
- Participation: `dnp_<test>` for the six tests (True = did not participate).
- Small-cell fallback (D-034, Z_FALLBACK (b)): `z_<test>_fb` equals `z_<test>` where it exists. Where a result was taken but its position-year cell has fewer than 10 values, `z_<test>_fb` is the sign-aligned z-score against `position_primary` x `era` (mean and SD of all observed values of that position and era in the analysis sample, implausible 3-cone values left out, no outcome used), if that era cell has at least 10 values. `z_source_<test>` records `year`, `era` or empty. Eras coincide with the backtest windows, so no reference crosses a window. Body z-scores need no fallback. These columns are added to the analysis-ready dataset and the codebook in src/build/05_derived_variables.py (`z_<test>` stays unchanged for the sensitivity C5).
- Unavailable z-score: set to 0 (the reference mean). If the reason is DNP, the matching `dnp_<test>` flag is True. If the result was taken but no z-score exists even at era level, or the 3-cone value was implausible, z is set to 0 without a flag. Counts before the fallback in the analysis sample (E): forty 29, vertical 49, bench 141, broad 40, 3-cone 198, shuttle 186; most are in 2022-26.
- Known gap in the priority window (E, 2022-26, took the test / has a z-score): QB has no z-score for any test (40-yd 29/0, vertical 33/0, broad 32/0, 3-cone 23/0, shuttle 25/0; 3-8 QBs per year take the 40). Agility tests are also mostly unscored for DB (3-cone 38/0), RB (3-cone 10/0, shuttle 23/0), TE (3-cone 32/0), LB (3-cone 32/10, shuttle 32/10). Under the position x year rule, QB 2022-26 "fog" would come from body measures and participation flags only. Handled by the small-cell fallback above (D-034). Across all groups 2022-26: 4,347 test results taken, 3,871 with a z-score.
- Position dummies only in pooled models (one model across groups within an era).

Models (all fit separately per segment unless "pooled"):

| ID | Name | Features |
|---|---|---|
| M0 | Baseline | z_height_in, z_weight_lb |
| M1 | Tests | M0 + six `z_<test>_fb` |
| M2 | Tests + participation (primary) | M1 + six dnp flags |
| MD | Participation only | six dnp flags |
| MC | Common battery | M0 + z_forty_yd_dash_fb, z_vertical_jump_fb, z_broad_jump_fb + their dnp flags |

## 5. Estimation
- Classifier: L2-penalized logistic regression (scikit-learn `LogisticRegression`, `penalty="l2"`, `C = C_RIDGE = 1.0` (D-034; sensitivity C = 0.1 and C = 10), `solver="lbfgs"`, `max_iter=2000`, `class_weight=None`), features as defined above (already standardized; no further scaling).
- Cross-validation: repeated stratified 5-fold, 5 repeats (`RepeatedStratifiedKFold(n_splits=5, n_repeats=5, random_state=SEED_MODEL)`), `SEED_MODEL = 20261102` (same seed as Spike A and D-015).
- Out-of-fold score per row: mean of its 5 out-of-fold predicted probabilities (one per repeat).
- `auc`: ROC AUC of the averaged out-of-fold scores against the outcome. `auc_repeat_sd`: SD of the 5 per-repeat AUCs (fit instability).
- Pooled model per era: same, with position dummies, all 8 groups in one model.

## 6. Fog and its uncertainty
- Fog (D-013): `fog = 1 - Gini = 2 x (1 - auc)`. 0 = the measurements separate drafted from undrafted perfectly; 1 = coin flip; above 1 = worse than a coin flip (possible in small cells). On slides fog is shown as AUC on the "coin-flip scale" (0.5 to 1.0) with the plain reading "how close the tests come to a coin flip".
- Interval: percentile bootstrap of the averaged out-of-fold scores, 2,000 resamples of rows within the segment, stratified by outcome, seed `SEED_MODEL`; reported as `auc_lo`, `auc_hi` and transformed to `fog_lo`, `fog_hi`. Limitation stated in every table note: this interval holds the fitted models fixed; `auc_repeat_sd` shows the refit part. (J)
- Refit interval for headline values (D-033): the 2022-26 fog of every eligible segment and the pooled era change 2000-16 -> 2022-26 also get a refit bootstrap: 500 resamples of rows within the segment, stratified by outcome; M2 is refit on each resample and scored on the out-of-bag rows; percentile interval of the out-of-bag AUC (`auc_refit_lo`, `auc_refit_hi`). When the two intervals differ, deliverables show the wider one.
- Era differences (pooled and per segment): independent bootstrap of the two eras' out-of-fold scores (eras are disjoint samples); interval of the difference.
- Partial pooling within era (D-014, D-028): normal-normal empirical Bayes on the logit-AUC scale (AUC is bounded; D-035). Work with `l_s = logit(auc_s)` and `se_s` = bootstrap SD of the logit AUC; back-transform shrunk values and interval bounds with the inverse logit. Below, `auc` stands for its logit during pooling. For era e with segment estimates and standard errors: estimate the between-segment variance `tau2_e` by restricted maximum likelihood (REML) across the 8 segments, with a Q-profile 95 % interval for `tau2_e` (Langan et al. 2019, Research Synthesis Methods 10:83-98, recommend REML over DerSimonian-Laird; Veroniki et al. 2016, Research Synthesis Methods 7:55-79, recommend the Q-profile interval; DerSimonian-Laird runs as a sensitivity; D-033), the precision-weighted mean `mu_e`, and set `auc_shrunk_s = mu_e + B_s x (auc_s - mu_e)` with `B_s = tau2_e / (tau2_e + se_s^2)`. Posterior SD `sqrt(B_s) x se_s`; 95 % interval = shrunk value +- 1.96 x posterior SD. `fog_shrunk = 2 x (1 - auc_shrunk)`. Pooling never crosses eras.
- `tau2_e` is always reported with its Q-profile interval, since 8 segments estimate it poorly. If `tau2_e = 0` the data show no detectable spread between groups in that era; the deck then says so and the priority falls back to the stated alternative in section 9 (not a hidden default).
- Rank uncertainty: 10,000 draws from the 8 posterior normals per era; report `p_top3` (share of draws in which the segment is among the 3 highest fog values) and the 80 % rank interval.
- Incremental value of the tests: `delta_auc_tests = auc(M2) - auc(M0)` per segment with a paired bootstrap interval (same resampled rows for both models). (D-028)

## 7. Stakes
- `stakes` = client-band picks per year in the segment (count over the window divided by the number of draft years in the window).
- Shrinkage: gamma-Poisson empirical Bayes across the 8 segments within the window (method-of-moments prior); `stakes_shrunk` is the posterior mean; 95 % interval from the posterior gamma. Counts are 14-81 per segment and window, so shrinkage is small; it is kept for consistency.
- Eligibility: `eligible = stakes_shrunk >= S_MIN`. `S_MIN` = half of an even share of the training window's client-band picks: 0.5 x (client-band picks per year in 2017-21 over all 8 groups) / 8 (D-034). On data/processed v1 this is 0.5 x 77.0 / 8 = 4.81 (E); the script computes it from the training window and applies the same value to 2022-26.
- Stakes is described as what it is, mainly position volume in the client band (Spike C). (J)

## 8. Reporting rules
- Every AUC, fog, stakes or rank value carries n (rows, drafted, undrafted) and an interval or `p_top3`. Observed n per test and segment (`n_obs_<test>`) sits next to every fog value (D-027).
- Small-n rule (D-034, MIN_N_RULE (b)): `flag_small_segment` = fewer than 30 undrafted or fewer than 30 drafted rows in the segment. A flagged segment is not eligible for the top 3; it is shown in a separate row with the flag.
- Fallback rule (D-034): `share_z_fallback` = share of the segment's test z-scores (all six tests) that come from the era fallback. A segment with `share_z_fallback > 0.5` is not eligible for the top 3 and is shown in a separate row.
- Raw vs corrected draft field side by side in every headline table.
- Wording: "is associated with"; no causal verbs (CLAUDE.md rule 5). Fog describes the public record, including test participation, relative to the league's selection; it does not describe player quality.

## 9. Pre-registered checks run in Phase 3
Each check names the competing explanation it tests, the output, and the rule that decides how the result is read. "Holds" means the headline wording stays; "weakens" means the headline gets a stated caveat; "fails" means the claim is dropped or replaced by the fallback named.

| ID | Competing explanation tested | Check | Reading rule |
|---|---|---|---|
| C1 | Fog differences are body type, not tests (D-028) | M0 vs M2 per segment; `delta_auc_tests` with paired interval | Report always. A segment's fog is described as "tests add little" when the interval of `delta_auc_tests` includes 0 |
| C2 | Fog is only the participation pattern (D-027) | MD per segment vs M2 | If `auc(MD)` is within 0.02 of `auc(M2)` in a segment, that segment's fog is described as a participation signal |
| C3 | Fog is the DNP regime: agility tests vanished after 2021 (red-team 4, D-027) | MC (common battery) per segment and pooled per era; Spearman between the M2 and MC rankings of eligible 2022-26 segments (D-033) | Going-dark headline holds only if the pooled era drop 2000-16 -> 2022-26 keeps its sign under MC and its interval excludes 0; otherwise it is worded as "fewer tests taken", not "tests tell less". Segment ranking: reported, with each segment's rank under both models; if the M2 and MC top 3 share fewer than 2 segments, the deck states that the ranking depends on which tests are counted (D-035) |
| C4 | Fog reflects players who took no test (D-027) | M2 without `flag_all_dnp` rows | Ranking of eligible segments compared by Spearman; reported, no pass rule |
| C5 | Fog is an artifact of dropped z-scores in small cells (D-025) | Primary uses the era fallback (D-034). C5 reruns M2 (i) with position x year z-scores only (`z_<test>`, D-025 rule) and (ii) with position x era z-scores for all values; count of fallback z-scores per test and segment | Reported with the counts and each segment's rank change; ranking change by Spearman |
| C6 | Clubs rely more on non-Combine information (D-019a) | M2 among rows with `n_tests_completed == 6` vs all rows, per era (pooled) | Reported; n of complete testers in 2022-26 is 79, so per-segment values are not computed |
| C7 | Complete testers are a selected group (D-019b) | Drafted share and median `pick` of complete testers vs others, per era, raw vs corrected | Reported as a description of selection |
| C8 | The drop is a break inside 2022-26 or at a scheme change (D-019c, red-team 4) | Pooled M2 AUC by year 2000-2026 with intervals; breaks inspected at 2018, 2021, 2024 | Reported as a figure; no pass rule |
| C9 | The 40-yd trend is a back-fill artifact (D-019d, DQ-09) | 40-alone model by era; 2000-16 also without `flag_forty_only_pre2017` rows | 40-yd era comparisons use 2017+ only in any deliverable |
| C10 | The position spread is noise (red-team 2) | Null: shuffle `position_primary` within year (2022-26), recompute the SD of the 8 segment AUCs, 1,000 permutations, seed `SEED_MODEL`; one CV repeat inside the null for speed, the same single-repeat AUCs on the real labels for the comparison. Per-group test: `auc_g` minus the mean of the other 7, bootstrap p, Holm across 8 | Spread holds if the observed SD exceeds the 95th percentile of the null; a single group is named as different only if its Holm-adjusted p < 0.05 |
| C11 | Results depend on the draft field (A-04) | Every check with `drafted_raw` | Reported side by side |
| C12 | Results depend on the 2021 pro days | Rerun without 2021 | Reported side by side |
| C13 | Combine attendance differs by position, so the ranking describes different shares of each group's picks (D-033) | Coverage: share of the external draft record's client-band picks per position group and era that appear in the file (position mapped with NFLVERSE_POSITION_GROUPS; DE counted as DL) | Reported next to the ranking; every ranking statement is worded as conditional on Combine or pro-day attendance (R-I1) |
| C14 | Fog differences reflect school exposure (big programs are drafted for reasons the tests do not show) (D-033) | Add `school_tier_high` (one of the 25 schools with the most rows in the same era, supplied field `school_clean`) to M0 and M2; rerun the ranking | Ranking change by Spearman and per-segment rank; if the top 3 change, the deck names school mix as a caveat |
| C15 | Fog is low where a segment has many obvious early picks, which says little about the late picks the client makes (Qwen, D-035; early-round share of drafted players 2022-26 ranges 0.15 RB to 0.36 DL) | M2 on client-band picks vs undrafted only (other drafted rows left out), per segment, same CV and interval | Ranking Spearman with the primary and per-segment rank; if the top 3 differ, the deck shows the client-relevant version next to the primary and FOG_METRIC is revisited before Phase 4 |

Fallback if C10 fails (no detectable spread) or `tau2 = 0` in 2022-26: the priority signal becomes the era-level finding (the tests separate drafted from undrafted less well in 2022-26 than before) combined with stakes, i.e., scout-days follow client-band volume, and the deck says that the position-level fog ranking is not supported. (J)

## 10. Pre-registered Phase 4 tests (defined now, run in Phase 4)

### 10.1 Backtest (D-014)
- Primary: train 2017-21, test 2022-26. Secondary: train 2000-16, test 2017-21. Sensitivity: primary without 2021.
- Training: fog (M2, shrunk), stakes, eligibility, priors and any z-score reference come from the training window only.
- Rules compared (each selects `K_TOP = 3` eligible segments (D-034) and spreads a fixed budget evenly over them): FOG (top by `fog_shrunk`), VOLUME (top by training-window `stakes_shrunk`), UNIFORM (all 8 segments, even split), and RANDOM (every possible set of `K_TOP` eligible segments, enumerated exactly).
- Test metric (D-034, BACKTEST_METRIC (b)): one common yardstick for all segments, different from the per-segment M2 that defines fog. Yardstick = pooled MC logistic model (features z_height_in, z_weight_lb, z_forty_yd_dash_fb, z_vertical_jump_fb, z_broad_jump_fb, their three dnp flags, position dummies; outcome drafted; C = 1.0), fit on all training-window rows. Threshold `tau` = median yardstick prediction over all training-window rows. In the test window a client-band pick is "ranked low" if its yardstick prediction is below `tau`. `low_share_s` = ranked-low client-band picks / client-band picks in segment s (test window). A rule's score = mean of `low_share_s` over its chosen segments (even budget).
- Per-day reading (reported, no pass rule): under A-10 (a scout-day covers the same number of prospects in any segment), overlooked client-band picks per scout-day are proportional to `low_share_s` x (client-band picks / rows in segment s); the second factor is volume and is covered by the stakes floor.
- Pass rule (D-014): FOG passes if its score is at or above the 95th percentile of RANDOM and strictly above VOLUME.
- Negative control (D-035): 1,000 placebo runs with `in_client_band` shuffled among test-window drafted rows within year; FOG should pass in about 5 % of placebos. A clearly higher placebo pass rate means the metric favors fog mechanically, and the real result is reported as not informative.
- Selection uncertainty (D-035): repeat the FOG selection in 500 bootstrap resamples of the training window; report the distribution of the FOG score next to RANDOM (no pass rule). Also reported: top-k overlap of FOG and VOLUME, and fog rank persistence (Spearman between training and test `fog_shrunk`, Fisher-z interval; with 8 segments this interval is wide, which the deck states).
- If FOG fails: the deck says so on the validation slide; the recommendation falls back as in section 9.

### 10.2 Resolve test (D-014, B-light)
- Data: drafted players of draft classes 2000-2019 (`year` 2000-2019, `drafted == "Y"`), external career value `w_av` from nflverse draft_picks matched by the reconciliation keys (X-01). A drafted player without an NFL game has value 0 (A-09); sensitivity: played-only.
- Cells: `position_primary` x 5-year cohort (2000-04, 2005-09, 2010-14, 2015-19): 32 cells.
- Outcome percentile: rank of `w_av` within the cell's position x cohort.
- Dispersion per cell: `dispersion = 1 - Spearman(pick, -outcome percentile)` among drafted players in the cell (earlier pick = lower number; sign set so that 0 = pick order matches outcome order perfectly).
- Fog per cell: M2 out-of-fold AUC in the same position x cohort rows (drafted vs undrafted), converted to fog.
- Model: OLS `dispersion ~ fog + position fixed effects + cohort fixed effects`, weighted by the cell's number of drafted players; HC3 standard errors; plus a cell bootstrap (2,000 draws) of the fog coefficient.
- Cells need at least 30 drafted players (all 32 cells have 52-211, so the rule does not bind; D-035). Null distribution: permute fog across cohorts within position 1,000 times and report where the real coefficient falls (D-035).
- Expected sign: positive (more fog, more outcome spread at the same slot). Pass rule (D-034, option (b)): bootstrap share of draws with fog coefficient > 0 is at least 0.90; the one-sided HC3 p-value is reported next to it, and the deck names (b) as the more lenient of the options considered. Failure is reported on the validation slide; A-05 and the randomized scout-day pilot then carry the argument openly.
- Caveat stated with the result: drafted-vs-undrafted fog and among-drafted dispersion describe different margins of the draft.

### 10.3 Flexible-model ceiling check (D-015)
- `HistGradientBoostingClassifier(learning_rate=0.05, max_iter=200, max_leaf_nodes=15, min_samples_leaf=20, l2_regularization=1.0, early_stopping=False, random_state=SEED_MODEL)` on the M2 features plus position dummies where pooled; same folds and AUC definition as M2.
- Rule: the fog ranking counts as model-stable if Spearman(fog_logit, fog_gbm) across the 8 segments in 2022-26 is at least `GBM_RHO_MIN = 0.7` (D-034; P(rho >= 0.7) = 0.029 under random order with 8 segments, exact enumeration) and no segment's GBM AUC exceeds its M2 interval upper bound. Optional MLP row: Tom decides (default: not run).

### 10.4 Further Phase 4 grid items (already decided)
- Position schemes: `position_fine` and `position_coarse`, plus edge-by-weight (pre-2018 OLB with `weight_lb >= 245` counted as DL, D-029). Reading: report how many of the C10 group differences survive in both fine and coarse schemes, with and without 2021.
- Residual label errors (red-team 3): rerun with all loose-match candidates flipped to drafted; count the flips needed to close the largest fog gap; rerun on rows verified by year + pick + name + school.
- Multiple imputation inside training folds only, never imputing `flag_all_dnp` rows (D-027).

## 11. Decisions (signed by Tom as D-034, 2026-11-03)

Signed values: S_MIN (b), K_TOP 3, RESOLVE_RULE (b), GBM_RHO_MIN 0.7, C_RIDGE 1.0 fixed, Interval as in section 6, Z_FALLBACK (b) with demotion above 50 % fallback, FOG_METRIC (a) total fog (incremental in C1, client-relevant in C15), BACKTEST_METRIC (b), MIN_N_RULE (b), assumption A-10 accepted. The table below records the options considered.

Columns "DeepSeek" and "Qwen" = blind red-team recommendations (consultations/deepseek/2026-11-03_method-spec-redteam_REVIEW.md, consultations/qwen/2026-11-03_method-spec-redteam_REVIEW.md).

| Key | Question | Options (trade-off) | Claude's note | DeepSeek | Qwen |
|---|---|---|---|---|---|
| S_MIN | Minimum shrunk client-band picks per year for eligibility | (a) 3.0: excludes nobody in 2017-21 (lowest QB 3.8); mild floor. (b) 4.8 = half of an even share of 2017-21 client-band picks (77 per year / 8 / 2): excludes QB and TE in 2017-21. (c) none: rank all 8; simplest, but tiny segments can top the list | (b) has a stated logic; (a) leaves QB eligible although its undrafted n is 22 | (b) | (b) |
| K_TOP | Segments chosen by each rule in the backtest | (a) 2. (b) 3: 56 possible sets of 8, so the 95th percentile is meaningful. (c) 4 | With 8 segments, 3 keeps the test able to fail | (b) 3 | 3 |
| RESOLVE_RULE | When the Resolve test passes | (a) coefficient > 0 with one-sided p < 0.05 (HC3). (b) bootstrap P(coefficient > 0) >= 0.90. (c) sign only, reported with interval | 32 cells and 20 residual df: (a) may have little power; (b) is more lenient and must be named as such | (b) | (b), report p too |
| GBM_RHO_MIN | Spearman threshold for model stability | (a) 0.7. (b) 0.5. (c) sign only (rho > 0) | With 8 segments, rho = 0.7 corresponds to one-sided p of about 0.03 | (a) 0.7 | (b) 0.5 |
| C_RIDGE | L2 strength | (a) C = 1.0 fixed (as Spike A, features already standardized). (b) C tuned by inner CV (more complex, harder for blind replication) | Fixed C with a sensitivity at 0.1 and 10 is easier to explain | (a) fixed, sensitivity 0.1 and 10 | (a) |
| Interval | Uncertainty for segment AUCs | Adopted in section 6 (D-033): out-of-fold-score bootstrap for all tables, refit out-of-bag bootstrap for headline values | Settled unless Tom objects | refit at least for top segments and era differences | refit for sparse segments and era changes |
| Z_FALLBACK | z-scores for test results in position-year cells with fewer than 10 values (QB 2022-26 has none) | (a) keep position x year only (D-025 primary); QB 2022-26 and other segments where a test has no z-score are marked "no test information" and shown outside the fog ranking. (b) Fallback reference: such values get a z-score against position x era (mean and SD from all rows of that era and position, no outcome), flagged `z_source = era`; eras equal the backtest windows, so no value crosses a window (the leak argument against position x era in D-022 does not apply when eras and windows coincide). (c) Swap primary and sensitivity: position x era everywhere | (b) keeps the position-year rule where it works and gives QB a test signal; it changes the Gate 2 decision D-025 and therefore needs Tom's signature | (c) position x era everywhere, (a) as sensitivity | (b), flagged; segments with more than 50 % fallback z-scores demoted |
| FOG_METRIC | Primary fog measure | (a) total: 2 x (1 - AUC of M2) as signed in D-013; incremental value of the tests reported next to it (C1). (b) incremental: `1 - max(0, (AUC_M2 - AUC_M0) / (1 - AUC_M0))`, tests' added value beyond body measures | (a) answers "how much does the public record tell", which is the scouting question; (b) answers "how much do the tests add", which fits the going-dark story but is unstable when AUC_M0 is near or below 0.5 (Spike A saw a body-only AUC below 0.5 in one cell). Recommendation: (a) primary, (b) reported in C1 | (b) primary, (a) descriptive | Brier ratio for client-band picks from a common-battery model; AUC secondary |
| BACKTEST_METRIC | What the backtest scores | (a) v1 `missed_rate` per row, reframed as a persistence test. (b) per client-band pick: share of test-window client-band picks that the measurements rank low, where "rank low" comes from one pooled common-battery model (all positions, MC features, fit on the training window) with an absolute threshold fixed on the training window (the training-window median prediction), so the yardstick is the same in every segment and differs from the per-segment M2 that defines fog. (c) decision-curve net benefit at a fixed threshold | v1 divides by all rows, so the score also moves with a segment's client-band share (2022-26: 0.19 for QB to 0.28 for OL), and the per-segment median split makes it close to test-window fog itself. The test can still fail (if fog does not persist, FOG picks a random set), so the claim "won by construction" overstates it. Recommendation: (b), stated as "do the segments we flag in 2017-21 hold more of the 2022-26 client-band picks that a common test yardstick ranks low" | independent criterion (fixed non-M2 score) or net benefit | per client pick, adjusted for training client rate, plus placebo labels |
| MIN_N_RULE | What happens to segments with fewer than 30 drafted or undrafted rows | (a) flag only (v1). (b) not eligible for the top 3, shown in a separate row with the flag (Qwen) | In 2022-26 only QB is below 30 undrafted (22); with S_MIN (b) QB is likely ineligible anyway, so (b) mainly makes the rule explicit | flag plus minimum events rule | (b) |
| A-10 | New assumption for the backtest metric | A scout-day covers a fixed number of prospects in any segment | Needed to read `missed_rate` as "per scout-day" | no view | no view |

## 12. Outputs (Phase 3)
Tables in outputs/tables, one row per segment x model x outcome field unless stated; all column names go into the codebook section "Analysis outputs" in the same commit (rule 9).
- `fog_by_segment.csv`: era, position_primary, model, outcome_field, n, n_drafted, n_undrafted, n_obs_<test>, auc, auc_lo, auc_hi, auc_repeat_sd, fog, fog_lo, fog_hi, auc_shrunk, fog_shrunk, fog_shrunk_lo, fog_shrunk_hi, p_top3, flag_small_segment.
- `fog_era_change.csv`: pooled and per-segment era differences with intervals, M1, M2, MC, both outcome fields.
- `fog_by_year.csv`: pooled M2 AUC per year with interval (C8).
- `stakes_by_segment.csv`: era, position_primary, client_band_picks, years, stakes, stakes_shrunk, stakes_lo, stakes_hi, eligible.
- `priority_ranking.csv`: 2022-26 eligible segments with fog_shrunk, interval, p_top3, rank, volume rank, top-k overlap.
- `fog_checks.csv`: one row per check C1-C12 and segment, with the value, interval and reading.
Figures (raw, outputs/figures): fog map (fog_shrunk with intervals by segment, 2022-26), going-dark trend (C8).

## 13. Implementation map
src/analysis/10_fog_by_segment.py, 11_going_dark_trend.py, 12_stakes_floor.py, 13_fog_checks.py, 14_priority_ranking.py; shared functions in src/analysis/fog.py with tests in tests/test_fog.py on synthetic data with known AUC; constants (SEED_MODEL, C_RIDGE, CV folds and repeats, B, S_MIN, K_TOP, thresholds) in src/utils/config.py; all steps registered in run_all.py.

## Amendments after the freeze
Changes decided by Tom after the first Phase 3 run (2026-11-03). Post hoc analyses are labeled as such in every output; none changes a pre-registered rule, threshold or primary estimate.
- D-038 (post hoc analysis): era comparison split by `has_common_battery` (all of 40, vertical and broad recorded); src/analysis/15_takers_split.py.
- D-039 (post hoc sensitivity): mean of per-repeat AUCs and Harrell optimism-corrected AUC next to the primary out-of-fold AUC; src/analysis/16_oof_calibration.py.
- D-040 (amendment to section 4): the 2021 pro days form their own reference cell for `z_<test>_era`; 2017-20 rows use 2017-20 only. Primary features are unchanged in the analysis sample; check C5(ii) is unaffected (2022-26 only); the 2017-21 values matter for Phase 4 uses.
- D-043 (labeling only, after the Codex replication): the shrunk interval of section 7 (posterior SD `sqrt(B_s) x se_s`) is a plug-in interval that treats `mu_e` and `tau2_e` as known, so it is too narrow, and it collapses to a point at `tau2_e = 0`. Formula and outputs are unchanged; every table definition, figure and slide that shows it calls it a plug-in interval.

- D-044 (implementation readings of 10.2, no rule changed): cell bootstrap iid over the 32 cells, outcome percentile within position x cohort and S-RAW as fog from `drafted_raw` with dispersion among rows drafted in both fields; two reading sensitivities without a pass rule (bootstrap within position group, percentile within position x draft year); src/analysis/18_resolve_test.py.
- D-046 (post hoc reading, after the 10.2 verdict): reliability of the cell fog and dispersion variation within the fixed effects, minimum detectable coefficient and paired variant differences (outputs/tables/resolve_power.csv); the pass rule and the verdict are unchanged.
- D-047 (implementation readings of 10.3, no rule changed): Spearman on unshrunk fog of both models, the out-of-fold-score interval as the M2 upper bound, pooled GBM per era reported with the era change, no MLP row; src/analysis/19_gbm_ceiling.py.
- D-048 (implementation readings of 10.4, no rule changed): C10 per position scheme (fine, coarse) in 2022-26 with generic labels as flagged groups; edge-by-weight as shrunk fog ranks in 2000-16, 2017-21 and 2017-20; label variants (review candidates flipped, verified tiers only, flips until DL leaves the top 3) on the corrected field; multiple imputation with m = 5 inside the training folds, never from the outcome, flag_all_dnp rows at 0; src/analysis/20_grid.py.
