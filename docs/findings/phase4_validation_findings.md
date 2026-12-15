# Phase 4 validation findings (method spec v2 section 10)

Status: in progress, started 2026-11-03. Every number comes from a table in outputs/tables written by `python run_all.py`. Tags: E evidence, A assumption (register ID), J judgment. Primary outcome = corrected draft field; supplied coding shown next to it.

## V1. Backtest of the fog rule (spec 10.1, pre-registered): FOG fails in every version (E)
Table: backtest_rules.csv, backtest_segments.csv (src/analysis/17_backtest.py). Score = mean share of a rule's test-window client-band picks that the common yardstick (pooled MC fit on the training window) ranks below its training median; RANDOM = all 20 sets of 3 among the 6 top-3-eligible groups.

| Backtest (train -> test) | Field | FOG picks | FOG score | VOLUME | RANDOM p95 | FOG percentile in RANDOM | Pass | Placebo pass rate |
|---|---|---|---|---|---|---|---|---|
| 2017-21 -> 2022-26 (primary) | corrected | DL, LB, OL | 0.395 | 0.345 | 0.513 | 0.35 | no | 0.000 |
| 2017-21 -> 2022-26 | supplied | DL, LB, OL | 0.378 | 0.313 | 0.506 | 0.25 | no | 0.000 |
| 2000-16 -> 2017-21 (secondary) | corrected | DL, LB, RB | 0.302 | 0.294 | 0.390 | 0.45 | no | 0.000 |
| 2000-16 -> 2017-21 | supplied | DL, LB, RB | 0.300 | 0.292 | 0.417 | 0.45 | no | 0.000 |
| 2017-20 -> 2022-26 (without 2021) | corrected | DB, OL, WR | 0.488 | 0.351 | 0.526 | 0.85 | no | 0.007 |
| 2017-20 -> 2022-26 | supplied | DB, OL, WR | 0.486 | 0.354 | 0.521 | 0.85 | no | 0.018 |

- n: training 1,729 / 5,354 / 1,294 rows; test 1,572 / 1,729 / 1,572 rows (analysis sample).
- FOG beats VOLUME in every version but never reaches the 95th percentile of RANDOM; in the primary backtest it sits at the 35th percentile, i.e., below the average random choice. (E)
- Negative control: the placebo pass rate is 0.000-0.018, at or below the nominal 0.05, so the metric does not favor fog by construction and the failure is informative. (E)
- Selection uncertainty (primary, corrected): across 500 resamples of the training window the FOG score has mean 0.430 [0.322, 0.512]; the most frequent selection is OL, RB, WR, not the point selection DL, LB, OL. The fog selection itself is unstable. (E)
- Fog rank persistence (Spearman, training vs test fog_shrunk, 8 groups): 0.238 [-0.561, 0.807] primary, 0.357 [-0.464, 0.848] secondary, -0.071 [-0.739, 0.667] without 2021. With 8 groups the intervals are wide; none supports a stable position ordering. (E)
- Without 2021 the training selection changes completely (DB, OL, WR vs DL, LB, OL): the 2017-21 fog ranking depends on the pro-day year. (E)
- Reading (pre-registered, spec 10.1 and section 9): "If FOG fails: the deck says so on the validation slide; the recommendation falls back as in section 9." The fallback already applies from Phase 3 (D-037), so the backtest confirms it rather than changing it: position-level fog does not identify where overlooked client-band picks will be. (J, pre-registered)
- Decision link (J): the validation slide states that a fog-ranked position rule did not beat random choice out of sample; scout-days follow client-band volume (D-037), and the position-level question becomes the randomized pilot's job (A-08), not a ranking.

## V2. Independent blind replication of the core metric (D-042): replicated (E)
Codex wrote a replication script from a sanitized spec excerpt on synthetic data only. We ran it unchanged on the supplied draft field and compared it with our drafted_raw rows (consultations/codex/2026-11-03_blind-replication_REVIEW.md, replication/output_real/comparison.csv).
- n: 8,655 analysis rows, 24 segments; counts identical. Point AUCs (48 segment, 3 pooled-era) and the era change agree within 5e-07. (E)
- Bootstrap-based values (intervals, logit SEs, tau2 and its interval, shrunk AUC, fog_shrunk) agree within the 0.02 tolerance. The exception is shrink_factor (9 of 24 outside, max 0.039). That traces to the independent bootstrap seed: with our inputs, Codex's pooling code reproduces our values within 1e-05. (E)
- Reading checks identical: the era-level drop is negative and its interval excludes 0; every era's tau2 interval includes 0; the 2022-26 top 3 by fog_shrunk is DL, QB, TE in both. (E)
- Limit: the corrected draft field could not be given to Codex (rule 13), so this replicates the implementation on the supplied field, not the corrected-field results and not the method's assumptions. (E)
- Decision link (J): the validation slide can say that an independent implementation reproduced the core metric. Codex's critique that shrunk intervals ignore uncertainty in the era mean and tau2 is valid. Tom decided (D-043): those intervals are labeled as plug-in intervals wherever they are shown.

## V3. Resolve test (spec 10.2, pre-registered): fails, and could not have been informative (E)
Tables: resolve_test.csv, resolve_cells.csv, resolve_power.csv (post hoc, D-046) (src/analysis/18_resolve_test.py; readings D-044). Model: dispersion ~ fog + position fixed effects + cohort fixed effects, WLS weighted by drafted players, over 32 position x 5-year-cohort cells of the 2000-2019 classes. Dispersion = 1 - Spearman(pick, -w_av percentile) among a cell's drafted players (0 = draft order matches career-value order). Fog = M2 fog, drafted vs undrafted, in the same cell.

| Variant | Reading | n drafted | coef_fog | HC3 SE | one-sided p (t, 20 df) | Bootstrap share > 0 | 95 % bootstrap interval | Null percentile | Pass (>= 0.90) |
|---|---|---|---|---|---|---|---|---|---|
| primary (corrected field, no game = 0) | pre-registered, decides | 4,257 | 0.141 | 0.229 | 0.273 | 0.722 | [-0.408, 0.610] | 0.809 | no |
| played only | pre-registered | 3,918 | 0.021 | 0.243 | 0.466 | 0.496 | [-0.637, 0.522] | 0.549 | no |
| supplied field (S-RAW) | pre-registered | 4,214 | -0.001 | 0.199 | 0.501 | 0.477 | [-0.469, 0.490] | 0.509 | no |
| percentile within draft year | reading sensitivity | 4,257 | 0.142 | 0.250 | 0.288 | 0.694 | [-0.509, 0.626] | 0.806 | no |
| primary, bootstrap within position | reading sensitivity | 4,257 | 0.141 | 0.229 | 0.273 | 0.759 | [-0.262, 0.570] | 0.809 | no |

- n: 6,323 analysis rows 2000-2019, 4,257 drafted (corrected field), 52-211 drafted per cell; all 4,257 drafted rows matched their reconciled external pick; 339 drafted players have no NFL game and count as 0 (A-09). Three TE cells have fewer than 30 undrafted rows (flagged, kept, as the spec uses all 32 cells). No bootstrap draw was unidentified. (E)
- Cell values: M2 AUC 0.56-0.78 (fog 0.43-0.87), dispersion 0.23-0.56; a single cell's dispersion interval is typically 0.2-0.3 wide. (E)
- The sign is positive in the primary version, but the bootstrap share is 0.72, below the 0.90 the pass rule needs, and the real coefficient sits at the 81st percentile of the within-position permutation null. Size: the raw SD of cell fog is 0.10, so the point estimate links 0.10 more fog with 0.014 more dispersion (E); that is small next to cell dispersion intervals of 0.2-0.3 (J).
- Every alternative reading gives a bootstrap share at or below 0.76 (played-only 0.50, supplied field 0.48, draft-year percentile 0.69, bootstrap within position 0.76), so none of the D-044 readings decides the verdict. (E)
- The point estimate moves with the coding: played-only and the supplied draft field both give about 0. The supplied field moves cell dispersion by at most 0.013 but cell fog by up to 0.085, so the difference comes from fog. Paired cell-bootstrap differences include 0: primary minus supplied field 0.141 [-0.071, 0.403], primary minus played-only 0.119 [-0.035, 0.323]. Cell fog is sensitive to a few relabeled rows, which is one more reason for the label-flip run in grid 10.4. (E)
- Power (post hoc, D-046, computed after the verdict; the pass rule is unchanged): after the position and cohort effects, the cell-to-cell variation of fog is mostly estimation noise (reliability 0.03; dispersion 0.10), so even a perfect true link could show a partial correlation of at most about 0.06. The smallest true coefficient the pass rule would detect with 80 % power is 0.49, more than three times the point estimate. The noise term comes from the fixed-model fog interval, which is too narrow (D-043), so the true reliability is, if anything, lower. (E)
- Reading (J): the test fails as pre-registered, and with this design it could only have detected a very strong link. The result is therefore not informative: it is neither evidence for nor against the claim that foggy segments are where draft order and later value disagree.
- Reading (pre-registered, spec 10.2): "Failure is reported on the validation slide; A-05 and the randomized scout-day pilot then carry the argument openly." (J, pre-registered)
- Caveats stated with the result (J): fog per cell is an estimate with its own error, which pulls the coefficient toward 0 (quantified in the power bullet); fog (drafted vs undrafted) and dispersion (order among drafted players) describe different margins of the draft; w_av is a career total as of the access date (2026-11-02), so 2015-19 careers are still running (cohort effects absorb the level, and the draft-year percentile gives the same result). Competing explanations for a near-zero link, for Q&A, not tested: w_av may track draft slot partly because early picks may get more playing time, which would compress dispersion everywhere; dispersion over all seven rounds may mostly reflect the gap between early and late rounds rather than the client band.
- Decision link (J): together with V1, the data do not show that the foggy positions are where draft order and later value disagree most. The deck therefore does not claim that extra scout-days in foggy segments are associated with more disagreement that scouting could close. Suggested deck wording: "We pre-registered a check that position groups whose test results say less about who gets drafted also show more disagreement between draft order and later career value. It did not pass, and with 32 cells it could only have found a very strong link, so we treat it as inconclusive: scout-days follow client-band volume, and a randomized scout-day pilot collects the missing evidence." Scout-days follow client-band volume (D-037). Whether extra attention changes information at all (A-05) becomes the question the randomized scout-day pilot answers (A-08, a recommendation, not a finding). Information need for leadership (R-A5): pilot outcomes plus season-level value on first contracts, which draft_picks does not have.

## V4. Flexible-model ceiling check (spec 10.3, pre-registered): the position ranking is not model-stable; the era drop holds (E)
Tables: gbm_ceiling_segments.csv, gbm_ceiling_pooled.csv, gbm_ceiling_summary.csv (src/analysis/19_gbm_ceiling.py; readings D-047). Gradient boosting (HistGradientBoostingClassifier, pre-registered settings) gets the M2 feature matrix and the same repeated stratified folds; both models are scored on the same bootstrap resamples.

| Outcome field | Spearman(fog M2, fog GBM), 8 groups 2022-26 | GBM above M2 upper bound | Model-stable (rho >= 0.7, none above) | Pooled era change 2000-16 -> 2022-26, M2 | Same, GBM |
|---|---|---|---|---|---|
| corrected (decides) | 0.429 | none | no | -0.039 [-0.072, -0.007] | -0.055 [-0.086, -0.022] |
| supplied | 0.357 | none | no | -0.095 [-0.127, -0.064] | -0.110 [-0.142, -0.081] |

- n: 2022-26 segments as in method spec section 3 (QB 22 and TE 29 undrafted carry the small-n flag); pooled eras 5,354 / 1,729 / 1,572 rows. (E)
- No detectable gain from boosting: in no group does its AUC exceed the M2 upper bound, and the paired GBM - M2 difference interval includes 0 in every group except LB, where boosting is lower (-0.120 [-0.201, -0.042]). For DL, the high-fog group D-015 asked about, boosting gives 0.560 vs 0.582 for M2 (difference -0.022 [-0.098, 0.049]). (E)
- What this rules out (E): pooled per era the models differ by -0.010 to +0.005 on the corrected field (-0.014 to +0.002 on the supplied field), and every paired upper bound is at most +0.012, so a pooled gain of more than about 0.01 AUC is excluded (the bound holds scores fixed, so it is somewhat narrow). Per group it rules out little: to clear the M2 upper bound boosting would need a gain of 0.03 (DB) to 0.20 (LB) AUC, and in QB and TE the training folds hold only about 18-23 undrafted rows against a minimum leaf size of 20 (J).
- Why the rank correlation fails (J): the two models are scored on the same rows, so shared sampling noise does not explain it. The groups differ by about as much as the two models disagree on the same rows, and on the corrected field the one group where the paired difference excludes 0 is LB, where boosting is lower; LB moves from the lowest fog (rank 8 of 8) to rank 3. The verdict stays "not model-stable". This fits tau2 = 0 in 2022-26 (Phase 3) and the unstable backtest selection (V1).
- The era-level finding holds under the flexible model: the pooled drop from 2000-16 to 2022-26 keeps its sign and its interval excludes 0 under boosting in both fields (E). The boosting drop is larger in point estimate only; the difference is not tested and should not be read, since boosting's edge over M2 also shrinks with sample size (+0.005 at 5,354 rows, -0.010 at 1,572 rows, corrected field), which could account for it (J).
- Reading (pre-registered rule, spec 10.3): the fog ranking is not model-stable. This adds to the section 9 fallback and to V1; it does not change the recommendation. (J)
- Decision link (J): the deck can answer "did you try machine learning?" with two sentences: "Yes. A gradient-boosting model on the same data and folds separated drafted from undrafted players no better than our simple model and also shows the drop in the later era; it ranks the position groups differently, mainly because of LB, which is one more reason we do not rank positions by fog." Scout-days follow client-band volume (D-037); the position question stays with the pilot (A-08).

## V5. Grid of preparation choices (spec 10.4, pre-registered): the Phase 3 readings hold; DT vs EDGE is a post hoc lead, not a finding (E)
Tables: grid_segments.csv, grid_checks.csv (src/analysis/20_grid.py; readings D-048). Features stay the primary-scheme z-scores and DNP flags of M2; only the grouping, the labels or the missing-value handling change. Primary rows are recomputed with the same folds and seeds and asserted equal to step 10.

**Position schemes (check C10 on 2022-26).** (E)

| Scheme (groups) | Outcome field | SD of group AUCs | Null mean / 95th pct | p | Groups named by Holm |
|---|---|---|---|---|---|
| fine (13; DE and FB left out) | corrected | 0.071 | 0.092 / 0.140 | 0.82 | EDGE |
| fine | supplied | 0.097 | 0.090 / 0.134 | 0.34 | G, LB_unspecified |
| coarse (5) | corrected | 0.042 | 0.056 / 0.110 | 0.65 | none |
| coarse | supplied | 0.019 | 0.055 / 0.103 | 0.96 | none |

- No scheme and no field shows a detectable spread, and no group difference survives in both the fine and the coarse scheme (the pre-registered reading). In three of the four runs the observed spread is below the mean of the null. The test has little power: "fails" means "not detectable", not "no spread" (J). 4 of 1,000 fine-scheme permutations (corrected) could not be fitted and are counted, not used.
- DL split (fine scheme, post hoc relative to the failed spread test): DT 0.517 [0.403, 0.633] (n 134, 32 undrafted) vs EDGE 0.775 [0.688, 0.853] (n 149, 40 undrafted) on the corrected field; on the supplied field DT 0.574 [0.464, 0.678] vs EDGE 0.699 [0.605, 0.785], so the gap halves. EDGE is named by Holm only on the corrected field (Holm across the groups of the spread test, p 0.039; supplied 0.055; not the same adjustment as the 8-row Holm of the addendum below), and the named set changes with the field. The Holm intervals hold the out-of-fold scores fixed (plug-in, as D-043), so they are too narrow. (E)
- Reading (J): descriptively, in 2022-26 EDGE is more predictable from the public record than DT. The gap is not supported by the pre-registered test and depends on the draft field. It is weak evidence for D-037(c): it supports including DT in a pilot, not dropping EDGE.

**Edge by weight (D-029; 128 pre-2018 OLB rows in 2000-16 and 7 in 2017 moved to DL).** (E)
- DL's shrunk-fog rank is unchanged on the corrected field in all three windows (5 in 2000-16 and 2017-21, 7 in 2017-20); on the supplied field it moves 4 -> 5 (2017-21) and 6 -> 5 (2017-20).
- LB reaches rank 1 in 2000-16 (fog_shrunk 0.557 -> 0.578 [0.518, 0.642]), but the top four then lie within 0.010 of each other (LB 0.578, QB 0.577, RB 0.569, TE 0.568). Spearman with the primary ranks 0.857 (2000-16), 1.000 (2017-21), 0.976 (2017-20) on the corrected field.
- The moved rows keep their LB-referenced z-scores inside the DL model, so this variant changes the grouping only (J).
- Reading (J): reclassifying heavy outside linebackers does not change the DL picture of the earlier eras, so it gives no grounds to narrow the pilot to one DL subtype.

**Residual label errors (2022-26, corrected field).** (E)
- Flipping the one remaining review candidate (WR 2025, rejected at Gate 2) moves WR from 0.653 to 0.625 and swaps WR and OL at the third eligible place (top 3 DL, RB, OL). The eligible RB, WR and OL lie within 0.03 of each other (0.668 / 0.653 / 0.640), so places 2-4 are within label noise.
- Drafted rows limited to the verified tiers (27 rows dropped: 15 T1_school, 5 T3, 7 T4_signed) and loose matches reverted to undrafted (12 rows, report-only): Spearman 1.000 with the primary ranking, same top 3 (DL, RB, WR).
- Adversarial flips: coding the 11 highest-scored undrafted DL rows (14 % of 76) as drafted removes all detectable spread between the groups (tau2 0.00065 at 10 flips, 0 at 11; a refit at 11 flips gives the same). DL is never overtaken before that. A first version stopped at a tie-break artifact; the red team found it and the rule now stops only when DL is strictly below the third group or tau2 = 0 (D-048).
- Reading (J): DL's descriptive first place is robust to plausible label errors, but the spread it sits on is thin, which is the section 9 fallback again. The three highest-scored undrafted DL rows are all-DNP DTs; they go into the A-04 hand spot-check as possible remaining DQ-01-type errors.

**Multiple imputation inside the training folds (m = 5, outcome never used, all-DNP rows at 0).** (E)
- Pooled AUC per era (corrected field), primary vs MI: 2000-16 0.728 vs 0.727; 2017-21 0.742 vs 0.739; 2022-26 0.689 vs 0.688. The era change 2000-16 -> 2022-26 is -0.039 [-0.072, -0.007] primary and -0.039 [-0.070, -0.007] with MI; supplied field -0.095 [-0.127, -0.064] vs -0.092 [-0.123, -0.061].
- Segment ranking: Spearman 1.000 with the primary (corrected), 0.964 (supplied, QB 3 -> 5); same top 3 in both fields. Every paired segment difference MI - primary has an interval that includes 0 in both fields; the largest on the corrected field is QB +0.021 [-0.017, 0.069].
- Reading (J): the era drop does not depend on how unavailable results are filled in. Both models keep the DNP flags, so this does not test whether participation itself carries the signal; that question belongs to the takers split (D-038).

- Decision link (J): the grid supports reporting the era-level finding and the section 9 fallback without a scheme caveat. Scout-days still follow client-band volume (D-037). For the pilot scope (D-037(c)), the grid supports a DL pilot that covers both DT and EDGE, with DT the group whose public record is least informative; Tom decides.

**Addendum (post hoc, D-050, D-052): targeted DT vs EDGE test.** Table: dl_split_test.csv (src/analysis/21_dl_split_test.py). Not pre-registered: it was chosen after the spread test failed and after V5 showed the gap, and its test statistic was fixed after provisional results had been seen (D-052). Gap = AUC(edge) - AUC(DT), each side with its own M2 model (5x5 out-of-fold AUCs); p from 1,000 refits with the DT/edge labels permuted within year; the single-repeat version that D-050 first named is shown next to it, and Holm across the 8 rows (D-052). (E)

| Era | Edge labels | Field | n DT (undrafted) | n edge (undrafted) | Gap [95 % interval] | p (5x5) | p (single repeat) |
|---|---|---|---|---|---|---|---|
| 2022-26 | EDGE | corrected | 134 (32) | 149 (40) | +0.259 [+0.118, +0.408] | 0.009 | 0.052 |
| 2022-26 | EDGE | supplied | 134 (43) | 149 (53) | +0.125 [-0.008, +0.264] | 0.234 | 0.150 |
| 2022-26 | DE + EDGE | corrected | 134 (32) | 174 (44) | +0.164 [+0.016, +0.307] | 0.115 | 0.395 |
| 2022-26 | DE + EDGE | supplied | 134 (43) | 174 (58) | +0.054 [-0.083, +0.196] | 0.575 | 0.770 |
| 2017-21 | DE + EDGE | corrected | 59 (18) | 110 (30) | +0.083 [-0.088, +0.267] | 0.506 | 0.979 |
| 2017-21 | DE + EDGE | supplied | 59 (20) | 110 (33) | +0.170 [-0.007, +0.355] | 0.143 | 0.518 |
| 2000-16 | DE + EDGE | corrected | 417 (111) | 444 (122) | +0.073 [-0.006, +0.152] | 0.111 | 0.100 |
| 2000-16 | DE + EDGE | supplied | 417 (113) | 444 (124) | +0.074 [-0.009, +0.151] | 0.082 | 0.076 |

- Every 5x5 gap is positive: in all three eras and both fields the public record separates drafted from undrafted edge rows better than DT rows (the single-repeat gap is -0.005 for 2017-21 on the corrected field). (E)
- Only one of the eight rows has p < 0.05: 2022-26, EDGE only, corrected field (p 0.009). The same comparison on the supplied field halves the gap and gives p 0.234; adding the 25 DE rows of 2022-26 gives p 0.115; neither earlier era reaches p < 0.05. Single-repeat p values are higher in 5 of 8 rows (2022-26 EDGE corrected: 0.052). 2017-21 has 18-33 undrafted rows per side and the widest gap intervals (0.36 wide). (E)
- The intervals of the gap hold the out-of-fold scores fixed (plug-in, D-043), so they are too narrow (E); the permutation p is the better guide (J). Step 21 seeds its bootstraps per run, so its AUC intervals differ slightly from the V5 ones (EDGE 2022-26 corrected: [0.693, 0.853] here vs [0.688, 0.853] in grid_segments.csv); the AUCs themselves are identical (asserted). (E)
- Multiplicity (E): Holm across the 8 rows gives 0.072 for that row, so no row stays below 0.05 after adjustment; the rows overlap (EDGE is nested in DE + EDGE, both fields use the same rows), so Holm is conservative here. Under the single-repeat statistic that D-050 first named, no row is below 0.05 either (smallest p 0.052): the one row below 0.05 exists only under the statistic chosen in D-052.
- Reading (J): the direction is consistent across eras and fields, but the one row with unadjusted p < 0.05 is a post hoc subgroup on one draft field, with a statistic chosen after provisional results, among eight rows, and does not survive Holm; it depends on relabeled rows (A-04) and is not replicated in the earlier eras. This supports D-049 as decided (DT and EDGE in the pilot, more pilot days for DT, deck calls DT vs EDGE a post hoc lead) and does not support upgrading the lead to a finding or dropping EDGE.
- Decision link (J): the pilot slide may show the 2022-26 gap with both p values and the supplied-field row, labeled post hoc; the pilot's DT share stays a judgment (D-049), and whether the gap holds is one of the questions the randomized pilot answers (A-08).

## Robustness scorecard (Phase 4 exit criterion, D-055)
- The scorecard is generated by step 23 from docs/findings/scorecard_spec.csv: outputs/tables/robustness_scorecard.csv (33 rows) and the readable view outputs/robustness_scorecard.md. Every estimate, interval and verdict there is read from a pipeline table; this section therefore quotes no numbers of its own. (E)
- What the scorecard shows (J): the era drop is the one pre-registered finding whose sign is stable under the model and imputation checks (common battery, boosting, multiple imputation); its size depends on the baseline and the draft field (takers_split_change: against 2011-16 or 2017-20 alone the interval includes 0; supplied field larger), so it is reported as a modest, borderline drop (Phase 3 finding 1). The scorecard ERA row shows the refit interval (spec section 6, D-033); the V4 and V5 tables quote the out-of-fold-score interval of the same change. Every attempt to rank positions fails (C10 in three schemes, the backtest, model stability); the post hoc leads (takers split, DT vs EDGE) are labeled post hoc and feed the pilot, not the priority list.
- Doyle et al. check (E, D-055): on complete-case rows with their four groups rebuilt from our labels (A), two of the three estimable groups are below the published bound of 0.75 and the skill group is just above it by point estimate, with an interval that contains 0.75 (doyle_check.csv); QB has 13 complete-case rows and is not estimated. Reading (J): our core metric is in the published range, a plausibility check, not a validation of the priorities.
- Spike numbers (J, Tom, D-055): the spike A figures (M2 vs M1, QB, position spread) and the spike B AV list were computed without intervals and are superseded by Phase 3 and V1-V5; they are never used in a deliverable. Spike A's era question is now ERA and C3; its position spread is C10, V5F and V5C; spike B's question (does fog point to where value is hidden) is V3.
- A-05 (Tom, D-055): status untested-indirect-uninformative; the deck says the priority rests on this assumption and that the randomized pilot tests it.

## A-04 hand spot-check (D-051, D-053, D-056, pre-registered design): no error found (E)
- 40 seeded rows: 37 recoded draft rows stratified by match tier plus the three highest-scored undrafted DL rows of 2022-26 (V5), checked against pinned Wikipedia '<year> NFL draft' revisions (X-02, values kept internal). Every row agrees by the D-053 rule; Tom checked 10 rows himself and agreed in all. (E)
- Per stratum (primary): 0 of 15 T2, 0 of 8 T3, 0 of 6 T4_signed, 0 of 8 undrafted_copy; the Wilson upper bounds are wide (0.20 to 0.39), so a small error share in any one tier is not ruled out. Pooled without weights: 0 of 37, upper bound 0.094 (T2 counts by its sample share). (E; outputs/tables/a04_spot_check.csv)
- The three top-scored undrafted DL rows are undrafted on Wikipedia too, so the V5X flips are not explained by those rows being mislabeled. (E)
- Gate refinement (E, D-060): the population-weighted conservative bound over the 208 recoded rows is about 0.24 (a04_spot_check.csv, row all_recoded_weighted_bound), because T2 holds 158 of the 208 rows but 15 of the 37 checked; the unweighted pool understates the uncertainty. The check measures the precision of our recodes, not recall: drafted players still coded N were not sampled. The two school-flag rows of 2006 and 2009 agree with the linked player articles in height, weight and draft slot (pinned revisions in the sheet).
- Reading (J, Tom, D-056, D-060): A-04 tested-holds for the precision of recodes, with wide bounds. Deck wording: 'No error in a hand check of 37 of 208 recoded draft rows; in the largest tier up to about 20 % could still be wrong, so recode-dependent results are also shown on the supplied coding.' The corrected field stays primary (C11, DLS).

## Post hoc check of the common-battery split without rows that have no recorded result (D-057, D-058): not detectable (E)
- Why (E): the Qwen review (AI-056) found that rows with no recorded test result are almost absent before 2017 and frequent in 2022-26 (6 / 112 / 296 rows per era; takers_share.csv). So "without the battery" does not mean the same thing across eras. The reading rule was committed before the run (D-057).
- Result, 2000-16 -> 2022-26, M2, corrected field (takers_split_change.csv): rows without the battery that have at least one result show a change whose interval includes 0 (scorecard TAKE3). The point estimate is close to the one for all rows without the battery (TAKE2), on fewer rows. The supplied field keeps an interval below 0. (E)
- Reading (J, Tom, D-058): not detectable is not absent. The data cannot tell whether the drop rests on rows with no recorded result. The rule's second clause was not applied, and this amendment is logged as made after the result. TAKE2 and TAKE3 are shown side by side wherever the split is used, and the share of rows with no recorded result is stated next to the candidate category.
- Decision link (J): the Phase 5 candidate category keeps its name. It remains a post hoc, information-gap flag (AI-055, AI-056) that rests on A-04 and never on a reason for non-participation.

## Gate addendum: does the era change differ between rows with and without the battery? (post hoc, D-061)
- Why (E): the gate red team noted that TAKE1 ('no change') next to TAKE2 ('drop') implies a contrast that was never tested, and that against 2017-21 both subgroups barely move while the pooled AUC drops (takers_split_change.csv), the signature of a composition shift. The reading rule was committed before the run (D-061).
- Result (E, takers_split_interaction.csv, scorecard TAKEX and TAKEX0): on the corrected field, against the same-regime base 2017-21 the interaction (change without minus change with) has an interval that includes 0, and against 2017-20 as well; against 2000-16, whose 40-yd results are back-filled, it is below 0. On the supplied field no base shows a detectable difference.
- Reading (J, Tom, D-061): no 'with the battery: no change, without: dropped' contrast is stated. Against seasons recorded the same way, the pooled drop is consistent with a composition shift: more rows fall into the group that separates worse in every era. The 2000-16 result is shown but not read as specific to that group, because the recording regimes differ.
- Decision link (J): the Phase 5 candidate category 'prospects without recorded common-battery results' is justified by level and share: lower separation than rows with the battery in every era (takers_split.csv) and a growing share of client-band picks (takers_share.csv, including those with no recorded result at all). It rests on A-05 and stays an information-gap flag, never a reason for non-participation.

## Phase 4 open items
- Done 2026-11-04: DeepSeek and Qwen on competing explanations for the common-battery pattern (AI-055, AI-056); check (a) run (D-057, D-058); checks (b) and (c) parked.
