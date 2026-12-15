# Simplification review: five points that are simpler at nearly the same performance

Status: adopted by Tom on 2026-11-06 (D-087) and implemented on phase/6-deliverables the same day: P1b as step 29 (outputs/tables/allocation_rule_check.csv), P2' with start state (a), P3' with 15 slides, P4', P5' and side findings 1 to 5; P1a rejected. No table in outputs/tables or data/processed changed (section 12). The evaluation below is kept as written; corrections found during the implementation are marked "Correction (D-087)".

Every number below was printed by one of the scripts in docs/findings/2026-11-06_simplification_review_scripts/ or read from a table in outputs/tables on 2026-11-06. The storyline variants and the judge input files were working copies in the session scratchpad and are not part of the repository. Tags: E = evidence from our tables or the jury runs, A = assumption, J = judgment.

## Bottom line

- Five simplifications were found and tested: the allocation rule (P1), the tier labels (P2), the appendix (P3), the number trace (P4) and the jury loops (P5). [E, J]
- The full-storyline jury cannot tell before from after. Before: 74.17 (mean of two runs on the same input). After (P1a, P2 and P3 applied): 74.62. The difference of 0.45 is barely above the same-input spread of 0.27, and the per-judge differences point both ways (+0.60, -0.53, +1.27). [E]
- In the blinded paired comparison, the simpler version scores higher for P1 (+1.45 weighted points) and P2 (+0.90), and the same for P3 (-0.40). [E]
- Recommended: P5', P2', P1b, P3', P4', in that order. P1a (a full switch of the split) is not recommended: it nearly preserves the result but reopens D-064 and cascades into numbers on four slides and four files before the pipeline stop. [J]
- Rejected after testing: a simpler pilot rule, dropping the fall calendar, dropping the dual draft field, and removing the pre-registered checks. [E, J]
- Two errors of mine were found: one during the review (section 9, item 6) and one during the implementation (section 9, item 8). [E]

## 1. Method

Candidates came from a sweep of the pipeline, the analysis tables, the storyline v1.2, the implementation and pilot plans, and the remaining Phase 6 work plan. Work that is already built is sunk, so the sweep looked mainly at planned work and at what Tom must explain alone on stage and in Q&A. [J]

Criteria (scale 1 to 5; 5 = best for the simplification):

| # | Criterion | 5 means |
|---|---|---|
| 1 | Analytical loss (days, power, coverage, interval width) | no measurable loss |
| 2 | Jury effect per rubric criterion, weighted | clear gain |
| 3 | Time: effort to build against hours saved before Nov 15 | large net saving |
| 4 | Explainability and Q&A exposure (parameters and assumptions removed; two-sentence test of rule 11) | much easier to defend |
| 5 | Rule and decision risk (hard rules, R-IDs, signed decisions that would reopen) | no risk |
| 6 | Pipeline and number risk (cascade, Nov 12 stop, number trace) | no cascade |
| 7 | Reversibility | fully reversible |

Jury design (judge-panel subagents, three judges each, official rubric weights PF 10, DP 15, M 25, I 20, R&F 20, C 10):

| Run | Input | Purpose |
|---|---|---|
| A | storyline v1.2 as is, neutral brief, no earlier jury reports | before |
| A2 | same input and brief as A | same-input noise |
| B | storyline with P1a, P2 and P3 applied, same brief | after |
| C | blinded X/Y excerpts per point (P1, P2, P3), order drawn with seed 20261106 | paired before/after per point |

Unblinding of run C: P1 X = after, P2 X = before, P3 X = before. P4 and P5 change no deliverable text, so they have no jury comparison; their jury effect is 0 by construction. [J]

Reading rule: a difference smaller than the same-input spread counts as "the same". [J]

## 2. Jury before and after (full storyline)

Panel means per criterion (scale 0 to 10) and panel totals (weighted, 0 to 100). [E]

| Run | PF | DP | M | I | R&F | C | Total | J1 | J2 | J3 |
|---|---|---|---|---|---|---|---|---|---|---|
| A (before) | 7.83 | 8.03 | 7.37 | 7.53 | 7.00 | 6.93 | 74.30 | 78.05 | 70.70 | 74.15 |
| A2 (before, repeat) | 7.67 | 7.93 | 7.33 | 7.37 | 7.00 | 7.40 | 74.03 | 77.25 | 69.95 | 74.90 |
| Before, mean of A and A2 | 7.75 | 7.98 | 7.35 | 7.45 | 7.00 | 7.17 | 74.17 | 77.65 | 70.32 | 74.53 |
| B (after: P1a, P2, P3) | 7.80 | 7.93 | 7.30 | 7.47 | 7.17 | 7.40 | 74.62 | 78.25 | 69.80 | 75.80 |
| After minus before | +0.05 | -0.05 | -0.05 | +0.02 | +0.17 | +0.23 | +0.45 | +0.60 | -0.53 | +1.27 |
| Same-input spread, abs(A - A2) | 0.17 | 0.10 | 0.03 | 0.17 | 0.00 | 0.47 | 0.27 | 0.80 | 0.75 | 0.75 |

Reading: the after version is not worse on any criterion beyond the same-input spread. The R&F gain (+0.17) is above its spread (0.00), but a spread of zero from two runs is not a reliable noise floor. Per judge, the spread of about 0.75 to 0.80 is larger than two of the three per-judge differences. The full-storyline panel does not separate the two versions. [E, J]

The defect themes of A and A2 overlap almost fully; A2 added one new theme (the cost-basis mix on S1). Themes raised in all three full runs (A, A2, B) are listed in section 9; none of them is caused or removed by the simplifications. [E]

## 3. Paired comparison per point (run C)

After minus before, per criterion and weighted (0 to 100 scale). [E]

| Point | PF | DP | M | I | R&F | C | Weighted | Preferred | Confidence |
|---|---|---|---|---|---|---|---|---|---|
| P1 proportional split | 0 | 0 | +0.3 | +0.2 | 0 | +0.3 | +1.45 | after | medium |
| P2 no tier labels | 0 | 0 | 0 | +0.3 | 0 | +0.3 | +0.90 | after | medium |
| P3 short appendix | 0 | -0.1 | -0.1 | 0 | 0 | 0 | -0.40 | none (no real difference) | low |

Judge comments that matter for the decision:
- P1: a methods professor on the panel would notice "worth 90% of the one before" and ask where 0.9 comes from. If P1a is adopted, Tom should say "logarithmic returns" aloud and avoid "optimal". [E]
- P2: "hold WR with 15 days" reads as a contradiction (WR gets more days than TE and LB but is labeled hold). Without tiers, the judge expects year-to-year swings in the days to become the attack point. [E]
- P3: the merged A9 (23 monitoring items) and A1 (15 assumptions) would be unreadable when projected. [E]

These are single runs with one judge per pair. Deltas of 0.1 to 0.3 per criterion are inside the per-criterion spread of section 2 (0 to 0.47). [E, J]

## 4. The five points

### P1. Allocation rule: proportional split instead of the greedy rule with r = 0.9

Today (step 24, D-064): a greedy rule gives each next day to the group with the highest remaining value, and each extra day in a group is worth 90% of the one before (A-07, r = 0.9, no published source). Weights are stakes_shrunk (gamma-Poisson shrunk client-band picks per year, 2022-26, corrected field). QB is below the floor S_MIN = 4.8125 and gets 0 days. [E, A]

Simpler: days in proportion to stakes_shrunk among the eligible groups, rounded by largest remainder. This is the split that maximizes the sum of w times ln(days), so it is the member eta = 1 of the family days proportional to w^(1/eta). It has no free parameter only because eta = 1 is chosen as a convention; it is not "parameter-free" and not "optimal" in any absolute sense. Like the greedy rule, it ignores the club's existing coverage. [E, A]

Baseline, corrected field (posterior from stakes_by_segment.csv, 2,000 draws): [E]

| Group | Greedy days [95%] | Proportional days [95%] | p_top3 greedy | p_top3 proportional |
|---|---|---|---|---|
| OL | 19 [16, 21] | 21 [17, 25] | 0.988 | 0.988 |
| DB | 18 [17, 21] | 20 [17, 25] | 0.991 | 0.991 |
| DL | 18 [16, 20] | 19 [15, 23] | 0.960 | 0.960 |
| WR | 15 [13, 17] | 14 [11, 18] | 0.061 | 0.061 |
| RB | 12 [9, 14] | 10 [7, 13] | 0.000 | 0.000 |
| TE | 9 [6, 12] | 8 [6, 11] | 0.000 | 0.000 |
| LB | 9 [6, 12] | 8 [6, 11] | 0.000 | 0.000 |
| QB | 0 | 0 | 0.000 | 0.000 |

- Correction (D-087): the p_top3 proportional column now shows the step 29 values. The first version came from p1_proportional.py with its own seed 20261102 and showed 0.944 to 0.989. Step 29 reuses the step 24 draws, and in every draw the top three by days equal the top three by value under both rules, so p_top3 is identical. The days and intervals are unchanged.
- Same top three (OL, DL, DB). Every proportional point lies inside the greedy 95% interval. Mean absolute difference 1.25 days per group. [E]
- Intervals are wider: mean width 6.71 against 4.86 days (38% wider). This reflects the curvature of the rule (the greedy rule damps differences in the weights), not weaker evidence. [E]
- OL and DB have identical weights (15.754 each, 81 client-band picks each), so under the proportional rule the 21st day for OL is a remainder tie. Any slide or answer that quotes "OL 21, DB 20" must say so. [E]
- WR would need 1.32 times DL's coverage per cost to take third place under either rule (DL weight / WR weight = 1.323). [E]

Stability: [E]
- Tornado: greedy keeps the top three in 22 of 25 alternatives; proportional in 19 of 22 (the three r rows drop out). For both rules the honest count is 10 of 13: 12 of the 25 alternatives cannot change the top three by construction, because the top three by days always equals the top three by weight times coverage per cost. Rows 7 (2017-21 weights), 15 (WR coverage per cost 1.35) and 20 (DL coverage per cost 0.75) change the top three under both rules.
- Grid: 49 of 96 greedy scenarios tie third and fourth place; 46 of those 49 use the 2017-21 weights (46 of 48 such scenarios). With the 2022-26 weights, 3 of 48 tie, all at r = 0.7. The proportional grid has 24 scenarios: same top three in 21, ties in 7, all in 2017-21 cells.
- Fine scheme, proportional summed to primary groups: QB 4, RB 9, WR 13, TE 7, OL 22, DL 18, LB 8, DB 19 (greedy fine summed: 2, 10, 13, 8, 21, 19, 8, 19).
- Curvature: eta = 0.5 gives OL 26 and LB 4; eta = 2 gives OL 17 and TE 11. For comparison, greedy r = 0.8 gives OL 16 and r = 0.95 gives OL 23. The curvature question does not go away; it moves from r to eta.

Retrospective check (rule built on 2017-21, scored on the 2022-26 split; mean absolute miss in days per group): [E]

| Rule and field | Rule | Invite mix | Equal split | Skill vs equal split |
|---|---|---|---|---|
| Greedy, corrected | 2.50 | 2.50 | 3.50 | 0.29 |
| Greedy, supplied | 2.75 | 2.50 | 3.50 | 0.21 |
| Proportional, both fields | 2.75 | 3.00 | 4.50 | 0.39 |

Each rule is scored against its own 2022-26 target, so the misses are not comparable across rules. Against one shared target (the realized share of client-band picks), proportional misses 2.62 (corrected) and 2.67 (supplied) against 2.91 and 3.12 for greedy. [E]

Relation to the invite mix (the recurring "this is just the invite list" attack): over the eligible groups, the greedy days differ from the participant share by a mean of 1.28 and a maximum of 2.57 points; the proportional days by a mean of 1.0 and a maximum of 1.96. The proportional split sits slightly closer to the invite mix. [E]

Two variants:
- P1a, full switch: the S1, S6, P2 and P4 numbers change; figure S6 (step 28), the codebook rows for allocation.csv, the step 25 pilot doses and the pilot numbers that depend on them change; D-064 and A-07 reopen; the K3 slider for A-07 loses its purpose. All of this lands before the Nov 12 stop. [E, J]
- P1b, keep the greedy split: add the proportional rule as one row in the step 24 tornado and one Q&A answer: "The order does not depend on the rule. A proportional split gives OL 21, DB 20, DL 19, the same top three, and every group inside our intervals." No other number changes. About 1 hour. [J] Correction (D-087): built as a separate step 29 with its own table, so the step 24 tornado stays byte-identical.

Red team: "nearly the same" survives for P1; P1a fails on cost against benefit; P1b survives. The log justification is weaker than the first draft claimed (eta = 1 is a convention, and the rule ignores existing coverage). [E]

### P2. Tier labels: drop increase/hold and T1/T2, add one two-update rule for the floor

Today: every eligible group carries a tier label (increase: OL, DB, DL; hold: WR, RB, TE, LB; no additional days: QB), shown as bar colors on S6 and maintained by triggers T1 (hold to increase) and T2 (increase to hold), each after two consecutive annual updates. T3 (floor) moves a group in or out of "no additional days" as soon as stakes_shrunk crosses S_MIN, with no two-update rule. [E]

Simpler (P2'): the days are the only output of the split. Drop the increase/hold labels and T1/T2; keep priority_tiers.csv as a table (no codebook change). Add one rule: a group's days and its floor status change only after two agreeing annual updates. Correction (D-087): the rule applies to the floor status only; the days follow the latest weights among the eligible groups. The day-change figures below were computed that way. Five triggers remain (floor, pilot result, coverage, drift, environment). The jury variant also dropped the tier colors on S6 and shortened the S10 re-run line. [J]

Rolling five-year windows, corrected field, S_MIN fixed at 4.8125: [E]
- The top three by weight changed in 3 of the 5 updates of 2022-26 (WR replaced OL in the 2021 and 2023 windows).
- Year-to-year day changes in 2022-26, mean per group-year (max): greedy 2.00 (9); greedy with the two-update floor rule 0.35 (2); proportional 1.85 (8); proportional with the rule 0.55 (3).
- Increase/hold label changes in the 2022-26 updates: 5 raw, 1 under the T1/T2 rule. The labels are already stable; the days are not.
- Floor crossings in the 2019-26 updates: TE 7, QB 3, every other group 0. TE stakes_shrunk by window end: 4.54, 5.06, 4.76, 4.68, 4.88, 4.69, 4.88, 4.78, 6.10 (2018 to 2026). TE is above the floor in the windows ending 2019, 2022, 2024 and 2026, never in two in a row (Correction, D-087: the first version said "only in the newest window"). QB is below the floor in every window since 2021.

So the swing risk the judge named is real, and it sits in the floor and in the days, not in the labels. The two-update rule cuts the mean change from 2.00 to 0.35 days. T1/T2 stabilize only the labels. [E, J]

Open decision on the start state: [E, J]
- (a) Start the rule from today's split (recommended): TE keeps its 9 days; from the 2027 update on, TE leaves the floor only after two updates below S_MIN.
- (b) Apply the rule retroactively from 2016: the 2026 split becomes QB 0, RB 13, WR 17, TE 0, OL 20, DL 19, LB 11, DB 20 (greedy). TE gets 0 because it is never above the floor in two consecutive windows. This changes S1, S6 and the pilot and has the same cascade as P1a.

Cascade of P2' with start state (a): implementation_plan.md sections 2 to 5 (T1/T2 rows, the June "sign the tier table" step, K7), the step 28 bar colors of figure S6, pilot_design.md line 54 (segment estimates reported per tier: report per group instead), storyline S6 and S10. No pipeline number changes. [E]

Red team: P2 as first written (labels removed, nothing in their place) fails, because the year-to-year swing remains. The red team proposed the two-update rule that P2' adopts. [E]

### P3. Appendix: about 14 slides instead of 24

Today: the storyline plans 24 appendix slides (A1 to A24) plus Q&A backups. [E]

Tested in run B: 11 slides plus an index. Paired result -0.40 (no real difference); the merged slides A1 (15 assumptions) and A9 (23 monitoring items) were judged unreadable when projected, and the red team found the 37-row scorecard unreadable on one slide and the merged data slide (A2) too dense for Data Preparation (15%). [E]

Simpler (P3'), about 14 slides: [J]
1. Objective formula, amendment 1 and the assumptions the deck relies on, one line each (full register in the file)
2. Draft-field reconciliation and the A-04 spot check
3. DNP handling, regime shifts, 2021 pro days, position crosswalk
4. How we measure separation (out-of-fold AUC, M0, M2, MC)
5. Backtest and placebo
6. Stability scorecard, 8 to 10 headline rows (full 37 rows in robustness_scorecard.csv)
7. With and without the common battery, by era
8. Allocation: tornado, fine scheme, pick-value curves, retrospective check
9. Budget and what a gain is worth (break-even)
10. Pilot error rates and fall feasibility
11. Triggers and KPIs
12. Information needs
13. Codebook excerpt and dataset conventions
14. How AI was used and verified

Correction (D-087): this list leaves out the era change under five baselines (old A6), which S5 cites for its refit intervals. It stays a slide of its own, so the built appendix has 15 slides (storyline v1.3, A1 to A15).

At most five Q&A backup slides follow. Nothing is lost: every removed slide's content stays in its file. About 10 fewer slides to build, trace and keep in sync. [J]

### P4. Number trace: manifest plus a sweep for unlisted numbers

Today: the number-trace script (Phase 6, task 4) is planned as a parser of every number in the deck. The storyline alone holds 843 numeric tokens, 193 distinct values and 14 distinct years. [E]

Simpler (P4'): a manifest CSV with one row per displayed number (slide, displayed text, table, column, filter, rounding, and an expression column for derived numbers such as differences or sums), seeded from the ten "Numbers and sources" lines of the storyline. The script checks each value against its table and its presence in the PPTX and PDF text. A regex sweep then lists every number in the deck text that is not in the manifest, with a whitelist for years and slide numbers. Same R-S4 coverage. Estimated 1.5 hours against 3 to 4 for a full parser. [J]

The sweep matters: a manifest alone checks only what someone listed. A live example exists today: storyline line 276 says "Stability scorecard (35 rows)", but robustness_scorecard.csv has 37 rows. [E]

Jury effect 0 by construction. [J]

### P5. Jury loops: one run per deliverable plus one final run

Today's plan: S4 scoring review "over 85" after the first deck draft (3 h), S6 two extra summary versions in a blind comparison (1 h), K4 a second DeepSeek jury round (1 h), plus judge runs after each draft. [E]

Measured in this review: the same input scored twice differs by 0.27 total points and by up to 0.47 on a single criterion; the repeat run added one new defect theme. A blind comparison of three summary versions with differences of a few tenths cannot be read against that noise. [E]

Simpler (P5'): one judge run per deliverable (deck, summary) and one final run before the freeze, one of them by another model family (K4, DeepSeek, with a sanitized packet that follows rule 13). Fix only fact and rule findings. Drop S4 "over 85" and the S6 three-version comparison. About 4 hours saved. Expected jury loss 0. [E, J]

## 5. Criteria matrix

Scale 1 to 5, 5 = best for the simplification. Time scores are judgments. [J]

| Point | 1 Loss | 2 Jury | 3 Time | 4 Explain | 5 Rule risk | 6 Number risk | 7 Reversible | Sum |
|---|---|---|---|---|---|---|---|---|
| P1a full proportional switch | 4 | 4 | 2 | 4 | 2 | 2 | 3 | 21 |
| P1b proportional as a sensitivity row | 5 | 3 | 4 | 3 | 5 | 4 | 5 | 29 |
| P2' no labels, two-update rule | 5 | 4 | 3 | 5 | 3 | 4 | 5 | 29 |
| P3' about 14 appendix slides | 5 | 4 | 5 | 4 | 5 | 5 | 4 | 32 |
| P4' manifest plus sweep | 5 | 3 | 4 | 3 | 4 | 4 | 5 | 28 |
| P5' fewer jury loops | 5 | 3 | 5 | 3 | 4 | 4 | 5 | 29 |

Score notes: P1a loses one point on loss for the wider intervals and the move from r to eta; P1b gets jury 3 because the S6 text stays as it is. P2' gets rule risk 3 because it changes the signed implementation plan (D-067, D-068). P3' gets reversibility 4 because slides once cut are rebuilt only with effort. P5' gets rule risk 4 because R-G1 still needs one verified review per deliverable. [J]

## 6. Checked and rejected candidates

| Candidate | Result | Why rejected |
|---|---|---|
| Pilot: fixed two drafts, one decision, no futility look after draft 1 | at 0.15 SD (ICC 0.05, no carry-over, no unreachable prospects): power 57.6% against 69.5% for the signed rule; false expansion 9.6% against 12.2% | a trade-off of 12 points of power for 2.6 points of false expansion, not "nearly as good" |
| Pilot: two looks, no futility look | power 75.1%, false expansion 14.0%, expected 2.81 drafts with no effect against 1.91 | longer and more expensive under no effect |
| Drop the fall calendar (step 26, CFBD X-06) | already built; it gives the numbers the judges ask for (81% of planned days on site, 29% of treated school-years without an on-site day) | small saving, likely loss on R&F |
| Drop the dual draft field (corrected and supplied) | carries Data Preparation (15%) and the S3 figure | loss on the second-largest criterion family |
| Remove the pre-registered checks from run_all.py | they document which checks were fixed before the results | loss of the forking-paths defense |

Source: pilot_cluster_oc.csv rows with design "school-year clusters, all segments", icc 0.05, rho 0, zero_share 0 (p_expand_total_fut0, p_expand_after_2, p_expand_total, expected_drafts_fut0, expected_drafts); storyline line 250 for the fall figures. The red team confirmed the pilot rejection if it is stated as a trade-off. [E]

## 7. Recommendation and order

1. P5' now: it saves the most time and touches no file. [J]
2. P2' with start state (a), before the first full deck draft, so figure S6 and the S6 and S10 text are built once. [J]
3. P1b in step 24 before the Nov 12 stop (one tornado row, one codebook spec row, one Q&A answer). [J]
4. P3' when the appendix is built. [J]
5. P4' when the trace script is written, before Gate 6. [J]

P1a is not recommended. If Tom still prefers the proportional rule, it should come with eta named as an assumption, the OL = DB tie disclosed, and the full cascade done before Nov 12. [J]

## 8. Open decisions for Tom

1. P1: P1b (recommended), P1a, or neither.
2. P2': adopt or not; start state (a) today's split (recommended) or (b) retroactive (TE 0).
3. P3': about 14 slides with the list in section 4, or another count.
4. P5': which runs stay (proposal: one deck run, one summary run, one final run, one of them DeepSeek K4); drop S4 "over 85" and S6.
5. Side findings 1 to 5 below: fix now or at the deck build.

## 9. Side findings (apply whatever Tom decides)

1. Stability wording: "22 of 25 settings" counts 12 alternatives that cannot change the top three by construction. Honest wording: "10 of the 13 settings that could change it" (S5, S6). [E]
2. Tie line: "49 of 96 grid scenarios tie third and fourth place" comes almost entirely from the 2017-21 weights (46 of 48); with the 2022-26 weights it is 3 of 48, all at r = 0.7. The S6 line should name the scope. [E]
3. OL = DB weights are identical (15.754); any split that gives them different days rests on a tie or a rounding rule. [E]
4. TE floor flipping: T3 has no two-update rule, and TE crossed the floor 7 times in the 2019-26 updates. This gap exists today, with or without P2'. [E]
5. Scorecard count: the storyline (line 276) and checklist R-C12 cite 35 rows; robustness_scorecard.csv has 37. [E]
6. My own error: in the after variant, the retrospective numbers for the proportional rule were first written as 3.0, 3.0 and 4.75. They came from raw band counts instead of the stakes_shrunk weights. The correct values are 2.75, 3.0 and 4.5 on both fields. I fixed them after the judge runs; judge B and the pair-X reader of P1 saw the wrong numbers in one Q&A parenthetical. The red team found the same error independently. The effect on the scores is likely small, but the B and C results for P1 rest on that one wrong parenthetical. [E, J]
7. Themes raised in all three full jury runs, independent of the simplifications: the split is close to the invite mix; the club may already hold pro-day numbers, so P5 looks weaker than stated; the pilot outcome is a market forecast; S8 power ignores the 81% delivery and the 29% of school-years without an on-site day; slides are dense and carry internal codes. Raised in two of three: the S1 cost line mixes bases (45,700 against 44,400). Raised once: no break-even on S8, no references slide, no one-line AI disclosure. [E]
8. My second error, found during the implementation (D-087): section 4 said TE is above the floor only in the newest window. p2_stability.py prints TE above S_MIN in the windows ending 2019, 2022, 2024 and 2026, never two in a row. The conclusions do not change (start state (a) keeps TE in; (b) gives TE 0), and the wording is corrected in section 4. [E]
9. Found by the number trace (P4') on its first run, in storyline v1.2: the pro-day upper bound is 31.9 (Wilson bound 31.94999%), not 32.0, and S8 said "70 percent" for 69.5%. Both are prose fixes; the tables were right. [E]

## 10. Limitations

- The judges are subagents of the same model family that wrote the storyline and the variants, so they may share its blind spots. [A]
- The noise estimate rests on one repeat run (one pair of runs). The spread of 0.27 is one difference, not a distribution. [E]
- The paired comparison is one judge per point and one run. [E]
- The storyline is a plan, not the built deck; effects on the real slides may differ. [J]
- All time estimates are judgments. [J]
- Both allocation rules ignore the club's existing coverage, which the data does not contain (A-06, information need I1). [A]
- The retrospective misses of section 4 are not comparable across rules. [E]

## 11. Files

Scripts (read-only on outputs/tables; run from the repo root):

| Script | What it checks | Run |
|---|---|---|
| p1_proportional.py | proportional split for the baseline and all 25 tornado rows, posterior intervals and p_top3, fine scheme, proportional grid | python3 -I docs/findings/2026-11-06_simplification_review_scripts/p1_proportional.py "$PWD" |
| p1_retro_tornado.py | retrospective check, ties by era, which tornado rows can change the top three | same pattern |
| p2_stability.py | rolling five-year windows 2008-2026, greedy and proportional with and without the two-update rule, top three per window, floor crossings, TE weights; asserts that the 2026 window equals stakes_by_segment.csv | .venv/bin/python -I -B docs/findings/2026-11-06_simplification_review_scripts/p2_stability.py "$PWD" |
| jury_scores.py | asserts the reported totals, panel means, deltas and the paired deltas from the judges' criterion scores | python3 -I docs/findings/2026-11-06_simplification_review_scripts/jury_scores.py "$PWD" |
| jury_gate.py | the jury gate of section 12: totals of runs V1, V2, W1, W2 asserted, gate and variant rule applied | python3 -I docs/findings/2026-11-06_simplification_review_scripts/jury_gate.py |

The adopted P1b runs in the pipeline as src/analysis/29_allocation_rule_check.py (outputs/tables/allocation_rule_check.csv, tests/test_allocation_rule_check.py); p1_proportional.py stays as the review script with its own seed.

Tables read: allocation.csv, allocation_tornado.csv, allocation_retro.csv, allocation_scheme_check.csv, priority_tiers.csv, stakes_by_segment.csv, pilot_cluster_oc.csv, robustness_scorecard.csv. AI contributions: docs/logs/ai_usage_log.md AI-097 to AI-100.

## 12. Implementation check (D-087)

Results unchanged. [E]
- sha256 of every file in data/external, data/interim, data/processed, data/reference, deliverables/codebook, outputs/figures and outputs/tables was taken before the implementation (124 files). After it, `python run_all.py` ran twice (28 steps OK both times).
- Against the before state, exactly the expected files differ: outputs/tables/allocation_rule_check.csv (new), outputs/figures/deck_s6_scout_days.png and .svg (one bar color), deliverables/codebook/team_codebook.md and .xlsx (new spec rows and the tier note). The two runs are byte-identical to each other.
- The full test suite passes (194 tests), and the number trace reports 164 manifest rows and 0 failures on the storyline.

Environment finding (not caused by D-087). [E]
- In this shell, `python` resolves to the conda base interpreter (/opt/anaconda3, Python 3.14.7, numpy 2.4.6, scikit-learn 1.9.0, pandas 3.0.5, pyarrow 23.0.1). The committed outputs come from that interpreter.
- A first full run with the project virtual environment (.venv, Python 3.12.10, numpy 2.5.4, scikit-learn 1.9.1, pandas 3.1.0, pyarrow 26.0.0) changed two existing tables in late decimals:
  - oof_calibration.csv: auc_harrell and optimism in 2 rows at the sixth decimal.
  - pilot_fall_calendar.csv: 41 rows, for example share_planned_days_delivered_on_site 0.802765 vs 0.802734, consistent with one of the 200 route draws taking a different tie.
- It also changed the bytes, but not the content, of the interim parquet files and four PNG figures (pixels identical). data/processed stayed identical.
- Each interpreter is deterministic on its own (steps 16 and 26 repeated three times; the BLAS thread count does not matter). Re-running with the conda interpreter restored every file byte for byte.
- No number shown in the storyline changes under either interpreter (number trace 0 failures on both).
- Information need for the freeze: the README and requirements-lock.txt must name the interpreter that produced the submitted outputs, and a reviewer with other library versions should expect late-decimal differences in these two tables. [J]

Jury gate (fixed in the plan before the runs). [E]
- Rule: the mean total must stay at least 73.90 (before mean 74.17 minus the same-input spread 0.27), and no criterion mean may fall below its before mean minus max(spread, 0.3).
- Runs V1 and V2 on storyline v1.3 used the neutral brief of run A: mean total 74.64, every criterion above its floor, pass.
- Communication fell by 0.40 (7.17 to 6.77), inside its same-input spread of 0.47. Both runs named the new nested tie line on S6.
- Variant rule, fixed before the confirming runs: the tie counts move to the S6 speaker notes, and the slide keeps the scope in words. The variant would be adopted only if it passed the same gate and its Communication mean was at least 6.77.
- Runs W1 and W2 on that variant: mean total 75.12, Communication 6.97, every criterion above its floor, so it was adopted.
- After the rules audit (AI-103), the slide line got one count back for rule 7: "Third and fourth place tie in 49 of 96 grid scenarios, almost all with the older 2017-21 weights (A9)." The other counts stay in the notes. No jury run scored this last wording; it is one count longer than W1 and W2 saw. In the same pass, the S1 spoken draft lost a promise ("gives you better information" became "is built to find out whether more scouting gives you better information"). [E]

| Criterion mean | Before (A, A2) | v1.3 (V1, V2) | Adopted (W1, W2) | Floor |
|---|---|---|---|---|
| Problem Framing | 7.75 | 7.83 | 7.83 | 7.45 |
| Data Preparation | 7.98 | 8.02 | 8.10 | 7.68 |
| Methods | 7.35 | 7.50 | 7.40 | 7.05 |
| Interpretation | 7.45 | 7.68 | 7.82 | 7.15 |
| Recommendations | 7.00 | 6.95 | 7.02 | 6.70 |
| Communication | 7.17 | 6.77 | 6.97 | 6.70 |
| Weighted total | 74.17 | 74.64 | 75.12 | 73.90 |

- The two W runs differ by 2.2 points on the same input, far more than the 0.27 of A and A2. The same-input noise is therefore larger than one pair suggested. The result reads as "no detectable drop", not as an improvement. [E, J]
- Defect themes recur in all four runs on v1.3 and are older than D-087; they are inputs to the first deck draft [E]:
  - the pilot outcome versus the fall treatment (S7, S8);
  - P5 without cost, owner or a target net of prospects who cannot test (S1, S10);
  - density and internal codes on S1, S5 and S8;
  - a split that matches the invite mix.
- Two older wording points were also flagged [E]:
  - The S1 cost line pairs the top of the reassigned range with the bottom of the fixed-term range.
  - The S7 example shows the mean 0.87 days per prospect next to a sum of group medians (0.79 x 2 + 0.75 + 0.82 = 3.15, "about three").
- Scores and the gate: docs/findings/2026-11-06_simplification_review_scripts/jury_gate.py. AI contributions: AI-101 to AI-103.
