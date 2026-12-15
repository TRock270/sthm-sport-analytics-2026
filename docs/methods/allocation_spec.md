# Allocation spec: tiers and additional scout-days (Phase 5)

Status: fixed on 2026-11-05 before the first run of step 24. Decided by Tom, logged as D-064. Any change after the first run is listed under "Amendments after the first run", with its reason.

Implementation: src/analysis/24_allocation.py, constants in src/utils/config.py (block "Phase 5 allocation"), outputs in outputs/tables (section 8). All output columns are defined in docs/data/analysis_outputs_spec.csv (rule 9).

## 1. Decision question
How should a club that picks late in every round spend N additional college scout-days in the next draft cycle? Which segments get more attention, which part of it is a randomized test, and what would change the plan?

Binding inputs (no new analysis of fog here):
- Section 9 fallback (D-037): fog does not rank positions, because C10 fails, the backtest fails (V1) and the ranking is not model-stable (V4). Additional days follow client-band volume (stakes).
- Pilot scope (D-049): the randomized pilot covers all of DL, with a larger share of pilot days for DT. DT vs EDGE is a post hoc lead, not a finding. Superseded by D-072 (amendment 2): all segments with days, randomized by school-year.
- Candidate category (D-061): prospects without recorded common-battery results are an information-gap flag, justified by level and share. It is never a talent category, and we never give a reason for non-participation (rule 3).
- Objective (D-014): greedy allocation; the k-th additional day in segment s is worth w_s x r^(k-1) x q_s / c_s.

## 2. Segments and weights
- Segment: position_primary group (8 groups). Weights come from the 2022-2026 era (priority era), on the corrected draft field.
- Weight w_s: `stakes_shrunk` from outputs/tables/stakes_by_segment.csv, i.e., shrunk client-band picks per year (E).
- Eligibility: `eligible` from the same table (stakes_shrunk >= S_MIN, D-034). Segments below the floor get no additional days. In 2022-26 this is QB (3.3 per year, below 4.81).
- Sensitivities (each changes one thing):
  - supplied draft field (`drafted_raw`, hybrid client band per D-036);
  - weights from 2017-2021 (signed sensitivity era);
  - gap-volume weights: client-band picks per year missing a recorded 40-yd dash, vertical jump or broad jump (D-061 category). This asks whether aiming at the information gap would move days between segments.
- Uncertainty: 2,000 draws of each segment's rate from its gamma posterior (shape = prior shape + count, rate = prior rate + years; the same model as step 12). Each draw is allocated in full. The 2.5th and 97.5th percentiles of days per segment form the interval. It covers uncertainty in the five-year mean rate only. It is not a predictive interval for next year's count, and it leaves out r, N and cost, which are assumptions and appear in the tornado (amendment 1).

## 3. Greedy allocation
- Value of the k-th additional day in segment s: `w_s x r^(k-1) x q_s / c_s`.
  - r: diminishing-returns factor per extra day (A-07).
  - c_s: relative cost per day (A-06; baseline 1 in every segment).
  - q_s: relative prospects covered per day (A-10; baseline 1). c_s and q_s enter only as the ratio q_s / c_s, so one tornado row varies both.
- Days are integers. The algorithm takes the N highest values over all eligible segments and k = 1..N. This is the same as giving each day to the segment with the highest next value.
- Ties in the allocation (equal weights, e.g., OL and DB in 2022-26, both 81 picks) are broken by the order of config.POSITION_GROUPS, and the tie is reported.
- Ties in the top 3 (equal days for the 3rd and 4th segment) are broken by w_s x q_s / c_s, the value of the next day (amendment 1). The flag `days_tie_3rd_4th` marks every scenario where this decides the set.
- Why greedy: it is the signed rule (D-013, D-014), and a GM can follow it in two sentences.
  - With r < 1, a bigger segment gets more days, but not all of them.
  - Under equal cost the cost level cancels; only relative cost between segments can move days (D-062).

## 4. Tiers (fixed reading rule)
Even share E = client-band picks per year in the era over all 8 groups, divided by 8 (2022-26 corrected field: 400 / 5 / 8 = 10.0).

| Tier | Rule | Meaning for the GM |
|---|---|---|
| increase | eligible, not the pilot segment, and `stakes_lo` > E (since amendment 2: eligible and `stakes_lo` > E) | client-band volume is clearly above average; additional days go here first |
| test | the pilot segment (DL, D-049); removed by amendment 2 | DL receives its greedy days, but as a randomized pilot (section 5); it is the explore part of explore/exploit (A-08) |
| hold | eligible, not the pilot segment, and `stakes_lo` <= E (since amendment 2: eligible and `stakes_lo` <= E) | volume not clearly above average; gets a smaller greedy share; no extra priority |
| no additional days | not eligible (below S_MIN) | current coverage stays; no additional days |
| reduce | no segment today | the data has no existing coverage or spend, so nothing can be shown to be over-scouted; a segment can move here only through a trigger (KPI plan) |

- The tier rule uses only stakes and its interval, not r, N or cost. The tornado (section 6) shows whether the days follow the tiers.
- The A-08 test share is therefore DL's greedy share of N. It is not a separate parameter. The spec reports that share and checks it against the A-08 wording ("a fixed share").

## 5. Pilot and information-gap targeting (implementation rules; recommendations, not findings)
- Superseded by amendment 2 (D-072, D-073); kept as the rule of the DL-only sensitivity in step 25. Pilot share inside DL: DT candidates get `PILOT_DT_SHARE` = 0.6 of DL's days and EDGE/DE candidates 0.4. This is D-049's "larger share" made concrete, using the DT vs EDGE lead. Within each sub-group, a random half of the client-band candidates on the club's list get the additional days, and the other half are the control group. The full design (unit, outcome, power) goes in docs/methods/pilot_design.md.
- Superseded for the fall days by P5 (D-077, D-079): the club's own measurements run at pro days and private workouts from January to March, outside the 100 fall road days, and the fall days follow the school-year draw (D-073). gap_days_baseline in priority_tiers.csv is kept as a sizing reference only. Original rule: information-gap targeting inside each segment: aim the share of a segment's days equal to its share of client-band picks missing a recorded 40-yd dash, vertical jump or broad jump (2022-26, Wilson interval) at such candidates.
  - Purpose: the club's own measurements at pro days, private workouts or from tracking data, where clubs do this in practice (Gabriel 2014; Galko 2024; literature brief section 9).
  - Wording: the flag describes a missing public record, not the player.

## 6. Grids and tornado
Baseline: N = 100, r = 0.90, q/c = 1 everywhere, corrected field, 2022-26 weights, volume weights.

| Parameter | Baseline | Grid / tornado values | Basis |
|---|---|---|---|
| N additional days | 100 | 50, 200 | Practitioner anchor: one director of college scouting was away more than 85% of nights from August to Thanksgiving, about 100 fall nights (ESPN 2020; our estimate). 100 days is about one scout's fall road season (A) |
| r (A-07) | 0.90 | 0.70, 0.80, 0.95 | No NFL evidence. Half-lives of the value of an extra day: 1.9, 3.1, 6.6 and 13.5 days. Proxy evidence that extra looks flatten after several looks (Schmidt & Zimmerman 2004; Gabriel 2014) supports r < 1, not a value (A) |
| q_s / c_s for one segment (A-06, A-10) | 1 | 0.75 and 1.35, one eligible segment at a time | 1.35 = top federal meal tier / standard tier (92 / 68, FY2027): a sourced scale for geographic cost differences (A) |
| draft field | corrected | supplied | C11 logic (A-04) |
| weight era | 2022-26 | 2017-21 | strategy record (signed sensitivity) |
| weights | volume | gap volume | D-061 category |

The full grid crosses N x r x field x weight era x weight variant: 3 x 4 x 2 x 2 x 2 = 96 scenarios, each with posterior intervals.

## 7. Reading rules (fixed before the run)
1. Baseline top 3 = the three segments with the most days at baseline (with ties as in section 3). The allocation is called **stable** if every tornado row keeps the same top-3 set. Every row that changes the set is named in the deck, with the parameter value that changes it.
2. A segment's tier is called **interval-stable** if, in at least 90% of the posterior draws at baseline, its days rank in the same group as its tier (increase and test segments in the top 3, hold segments outside it, "no additional days" segments below S_MIN; the last part is amendment 1). Otherwise the tier gets a caveat.
3. If the supplied field or the 2017-21 weights change the top 3, the deck shows both versions and says that the volume ranking depends on the field or the era.
4. If gap-volume weights change the top 3, the deck says that aiming at the information gap would move days, and names the segment.
5. The test share (DL's share of N) is reported with its interval. If it falls below 10% of N at any grid point, the pilot gets a power caveat. The full power check is in the pilot design.
6. No allocation result is a finding about player quality or future success (rule 5). Days follow volume because the fog ranking failed, and the deck says so.

## 8. Outputs
- `priority_tiers.csv`: one row per outcome field x position group (2022-26).
  - Stakes with interval, even share, S_MIN, eligibility, tier and reason.
  - Baseline days with posterior interval, and the share of draws in which the segment is in the top 3.
  - Client-band picks with and without battery, with the share and its Wilson interval, and gap-targeted days.
  - Decision link.
- `allocation.csv`: one row per grid scenario x position group. Weight, eligibility, days, share of N, posterior interval of days, and whether the segment is in the scenario's top 3.
- `allocation_tornado.csv`: one row per tornado setting x position group. Days, baseline days, change, the top-3 set and whether it equals the baseline set.
- `allocation_scheme_check.csv`: the tier rule and the allocation on the fine position scheme, per fine group and summed to the primary groups (amendment 1).
- `allocation_budget.csv`: budget-to-days conversion from sourced components (section 9), low and high per day, cost of N days for each N in the grid.

## 9. Budget-to-days conversion (assumption-only range around sourced components)
Under A-06 this conversion does not move days between segments. It answers only "what does N cost".

| Component | Low | High | Source or assumption |
|---|---|---|---|
| Lodging + meals per day | $181 ($113 + $68) | $205 ($113 + $92) | Federal Register, 2026-09-10 (FY2027 CONUS) (E); NFL clubs may pay differently (A) |
| Ground travel per day | 100 miles x $0.76 = $76 | 200 miles x $0.76 = $152 | IRS rate from 2026-07-01 (E); miles per day (A) |
| Air travel per day (alternative to ground) | $478 / 3 trip days = $159 | $478 / 2 trip days = $239 | BTS Q1 2025 round-trip fare (E); trip length (A) |
| Rental car | not included | not included | not found (both research runs) |
| Salary share (only if days are added by hiring) | $50,000 / 250 = $200 | $125,000 / 250 = $500 | pay range Stratton 2018 (E, small survey); 250 working days (A) |

- Per-day cost, reassigned staff: low = lodging and meals low + the cheaper travel low; high = lodging and meals high + the dearer travel high.
- Per-day cost, hired staff: the same plus the salary share.
- Context: an agent's 2011 estimate of $2-3 million per year for a whole scouting department (Bechta 2011, estimate). The table states the cost of N days as a share of $2.5 million, labeled "context, not a benchmark".

## Amendments after the first run
1. 2026-11-05, after the Phase 5 red-team review (D-068; docs/findings/2026-11-05_phase5_red-team.md). Reasons and effects:
   - Top-3 tie-break. The first run broke equal days by group order, and WR comes before OL, DL and DB in that order. In 10% of the baseline draws the 3rd and 4th segments tie, so WR's share of draws in the top 3 (0.136) was partly an artifact. Equal days are now broken by the next day's value. WR falls to 0.061 (hold is interval-stable), DL rises to 0.960, OL 0.988, DB 0.991. The grid keeps OL+DL+DB in 84 of 96 scenarios (49 have a 3rd/4th tie); all 12 changes are 2017-21 weights on the corrected field, where WR's weight (12.15) is above OL's (11.97).
   - The floor tier now has a stability test (share of draws below S_MIN). QB: 0.964 on the corrected field, 0.946 on the supplied field.
   - Two sensitivities added. Full-draft weights: client-band picks of all drafted players, Combine participants or not (shipped aggregate data/external/client_band_coverage_snapshot.csv), keep the top 3 (DB 20, OL 18, DL 18 days). Fine position scheme (position_fine, DE merged into EDGE; allocation_scheme_check.csv): days summed to the primary groups are OL 21, DL 19, DB 19, WR 13, RB 10, TE 8, LB 8, QB 2 against 19, 18, 18, 15, 12, 9, 9, 0. The tier labels depend on the grouping (on the fine scheme CB and WR are increase, OT, G and C are hold), so the deck leads with days and calls the tiers grouping-dependent labels.
   - The day intervals are labeled as rate uncertainty only (section 2).
   - Section 1 now has q_s in the value formula, as in section 3.
2. 2026-11-05, after the judge panel (D-070) and Tom's scope decision (D-072), with the school-year unit (D-073). Reasons and effects:
   - Tom chose to randomize all 100 days within the P2 split instead of DL only (pilot_scope_options.csv: a 0.15 SD gain expands in 80.0% of simulated pilots against 39.6% for DL only, same false-expand rate). The test tier is removed: every segment with days is in the pilot (`in_pilot` in priority_tiers.csv), and the tier rule is now increase if eligible and `stakes_lo` > E, hold if eligible otherwise, no additional days below S_MIN.
   - Effect on the tiers: DL moves from test to increase (`stakes_lo` 11.42 > 10.0 on the corrected field, in the top 3 in 96.0% of draws, interval-stable). The tiers are increase OL, DB, DL; hold WR, RB, TE, LB; no additional days QB. They now match the baseline top 3. On the fine scheme the DL rows read EDGE increase and DT hold. The days do not change.
   - Section 5's DT/edge split (`PILOT_DT_SHARE`) and reading rule 5 (test share of at least 10% of N) apply only to the DL sensitivity in step 25; the columns pilot_days_dt, pilot_days_edge, test_share_lo, test_share_hi, test_share_grid_min and pilot_power_caveat were removed from priority_tiers.csv. The A-08 test share is now all of N.
   - Unit of randomization: the school-year (D-073), because 87.9% of 2022-26 participants share a school-year with another position group (pilot_pool.csv). Design and error rates: docs/methods/pilot_design.md, pilot_cluster_oc.csv.
3. 2026-11-05, after the second judge panel and the red-team review of the cluster pilot (D-074). Reasons and effects:
   - Retrospective check of the volume rule (allocation_retro.csv): the rule with 2017-21 weights against the 2022-26 split, compared with an equal split of the 100 days over the segments eligible in 2017-21. This is a check, not a change of the rule; it runs inside budget S1 of D-065.
   - A full-role hired cost (`hired_full_role` in allocation_budget.csv): salary for whole roles (ceil(N / 100) roles at USD 50,000 to 125,000 a year) plus travel, because one hire for 100 days is paid for the whole year.
   - Flag wording in this spec: "missing a recorded 40-yd dash, vertical jump or broad jump" (has_common_battery is False), because "without all three" read as "none of the three".
4. 2026-11-05, after the third judge panel (D-075). The retrospective check gets a third comparator, the 2017-21 invite mix (participant counts through the same greedy rule and the same eligible groups), so the check isolates the client-band filter; allocation_budget.csv gets two- and three-cycle totals. Neither changes the rule or the days.
5. 2026-11-05, after the fourth judge panel (D-076; Claude recommended a value anchor after Tom chose pick value as the lever for P2, and Tom reviewed and adopted the final anchor). Reasons and effects:
   - Pick-value sensitivity (`pick_value_flat`, `pick_value_steep` in allocation_tornado.csv): each group's volume weight and posterior draws are multiplied by its pick-value factor, the mean v(t) = exp(-lambda (t-1)^beta) of its 2022-26 client-band picks (corrected field) over the mean of all band picks. The functional form is from Massey and Thaler (2013); their fitted parameters were not used, because we could not check them in the paper. Each curve is fixed by two assumed anchors, v(33) and v(225) relative to pick 1: flat 0.50 and 0.10, steep 0.30 and 0.02 (A-14). Eligibility stays the volume eligibility. Result: the top 3 hold under both curves and no group moves by more than 4 days; the tornado now has 25 alternative settings, 22 of which keep the top 3. The default stays plain counts (section 2 of phase5_recommendations.md).
   - Break-even table (allocation_break_even.csv): what a pilot effect could be worth on the client's seven own picks (slot 26 of each round) and the dollar value of pick 1 at which one cycle of 100 days breaks even, over an assumed grid of the outcome SD (0.15, 0.30, 0.50 log points; A-14). Judgment: a read delta log points better is worth at most the trade-down from t to t x exp(delta). It is an upper bound, because it credits the gain to every own pick.
   - Budget level `low_air`: the low rates with the low air travel (USD 478 / 3 a day), because a low-cost day that cannot be driven was missing.
   - Reference: Massey, C., & Thaler, R. H. (2013). The loser's curse: Decision making and market efficiency in the National Football League draft. Management Science, 59(7), 1479-1495. https://doi.org/10.1287/mnsc.1120.1657 (metadata checked on Crossref 2026-11-05; only the functional form is used).
6. 2026-11-05, after the fifth judge panel (D-078; Tom asked to follow the jury's recommendation on a dollar anchor). The break-even table gets a scale reference: the reported four-year rookie contract of the 2026 No. 1 pick, USD 57,271,500 (X-04; CBS Sports contract tracker, Pereles 2026, citing Spotrac; signing confirmed by NFL.com). anchor_ratio_reassigned_high and anchor_ratio_full_role_high divide the reference by the break-even value of pick 1. Reading: above 1, the upper-bound gain covers the cycle if the club values pick 1 at least at its contract (A-14 (d)). The ratios are 17 to 215 (reassigned, high cost) and 4.4 to 56 (full role), so the decision rests on whether a gain exists, not on its price.
7. 2026-11-06, after the simplification review (D-087; docs/findings/2026-11-06_simplification_review.md). Reasons and effects:
   - The tiers of section 4 are descriptive only. priority_tiers.csv keeps the tier column unchanged, but no trigger changes it and no slide shows it; the days are the output of the split. Reason: the increase and hold labels were already stable (5 label changes in the 2022-26 updates, 1 under the two-update rule), while the year-to-year swing sits in the days and in the floor. A judge read "hold WR with 15 days" as a contradiction.
   - Triggers T1 and T2 of the implementation plan are retired. T3 (floor) now needs two consecutive annual updates on the other side of S_MIN, starting from the 2026 split (TE in, QB out). Reason: TE is above S_MIN in the five-year windows ending 2019, 2022, 2024 and 2026, never in two in a row, and crossed the floor 7 times in the 2019-26 updates.
   - Rule check (step 29, allocation_rule_check.csv): every tornado setting except the r rows re-run under a proportional rule (days in proportion to weight x coverage per cost, largest remainder, remainder ties in group order). The proportional rule maximizes the sum of w ln(days), so it is the member eta = 1 of the family days proportional to w^(1/eta); eta = 1 is a convention, not an estimate, and like the greedy rule it ignores the club's existing coverage (A-06). Baseline: OL 21, DB 20, DL 19, WR 14, RB 10, TE 8, LB 8, QB 0, every group inside the greedy 95% interval, the same top 3. OL and DB have identical weights, so OL's extra day rests on the group order under both rules. The greedy rule of section 3 stays the signed split (D-064); nothing in step 24 changes.
   - Stability wording: the top 3 by days equals the top 3 by value under both rules (asserted in step 29), so 9 of the 22 alternatives other than r cannot move the top 3 by construction (the n_days rows, a higher coverage per cost for a top-3 segment and a lower one for any other). Of the 13 that can, 10 keep the top 3 under both rules (`can_change_top3`). The ties of reading rule 3 are almost all in the 2017-21 weights: 46 of the 48 scenarios with those weights tie 3rd and 4th, against 3 of 48 with the 2022-26 weights, all at r = 0.7 (allocation.csv).
