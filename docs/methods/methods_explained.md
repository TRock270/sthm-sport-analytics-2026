# Methods explained (for Tom, Q&A preparation)

Each method in two plain sentences, the one assumption it rests on, and the question a judge is likely to ask. Phase 3 adds the analysis methods.

## Data preparation (Phase 2)

### Draft-field correction against public draft records (D-021)
- What: For every player coded "drafted" I check that the recorded pick in that year belongs to a player with the same name or the same school and a compatible position. For players coded "not drafted" I look for a pick in the same year with the same name and school (or the same last name and school with a nickname such as Mike/Michael), and I accept it only if exactly one candidate exists on both sides.
- Assumption: the public draft record is right when it disagrees with the supplied file (A-04).
- Weaker matches: I signed or rejected every weaker candidate myself (23 cases), so no guess enters the data automatically.
- Likely question: "How do you know you did not create false matches?" Answer: each pick can be used only once, every match must be unique on both sides, all name-variant and nickname matches were reviewed in the data-gate audit, weak matches enter only after I sign them, and I report results with the raw and the corrected draft field.

### Derived variables and exclusions (D-022)
- What: Test results are turned into z-scores within the same position group and the same year, so a 4.50 forty is compared only with other players at that position in that year. A missing test (DNP) stays missing and gets its own yes/no indicator; it is never treated as a bad score.
- Small groups: when fewer than 10 players in a position-year took a test, I do not compute z-scores for it, because the average and spread would be unstable. Phase 3 adds a check that pools across an era instead.
- Exclusions: only 5 of 8,968 rows: one person recorded twice and four 2021 "offensive linemen" who weigh 194-254 lb, whose position label cannot be right. Everything else stays, including the 520 players who took no test at all.
- Assumption: position-year groups are comparable enough to standardize within (the label changes over time are handled with three position schemes).
- Likely question: "Why not drop players with missing tests?" Answer: after 2021 only 5 % of players take all six tests, so dropping them would remove most of the recent data, and not participating in a test is itself associated with draft position (the data does not say why players did not participate).

### Dataset conventions (D-023)
- What: Every original column is kept unchanged with the suffix `_raw`, and the cleaned version sits next to it under a simple name (for example `forty_yd_dash_raw` and `forty_yd_dash`). Empty cells mean "missing", and the codebook says for each column what missing means there (did not participate, not drafted, too few players to standardize).
- School labels: when the public draft record lists a different college, I flag the row (48 cases) but do not change the school, because I can only check drafted players and changing only them would tilt school comparisons toward drafted players.
- Likely question: "Can I trace any number back to the original file?" Answer: yes, every row keeps its original values and its Excel row number, and `python run_all.py` rebuilds everything from the raw file.

### Rebuild without the external file (D-025)
- What: The pipeline downloads the public draft file; if the download fails or the file has changed since my access date, it uses a saved copy of my derived draft columns instead and produces identical results.
- Likely question: "Can a reviewer reproduce your dataset?" Answer: yes, with or without internet access; both paths are tested.

## Analysis (Phase 3, method spec v2, frozen 2026-11-03, D-034)

### Fog: how close the tests come to a coin flip (method_spec.md sections 4-6)
- What: For each position group and era, a simple model tries to tell drafted from undrafted players using only height, weight, the six tests and whether each test was taken. Its AUC says how often it ranks a random drafted player above a random undrafted one: 1.0 is perfect, 0.5 is a coin flip, and fog is the distance from perfect on that scale (fog = 2 x (1 - AUC)).
- Assumption: draft selection reflects the league's view of a prospect (A-01), so where the public measurements cannot reproduce that view, the league relied on information the measurements do not contain.
- Likely question: "Does high fog mean the players are worse?" Answer: no, fog describes how much the public record tells about the league's choice, not how good the players are.

### Out-of-fold scoring (section 5)
- What: The data is split into five parts; the model learns on four and scores the fifth, and this repeats until every player has been scored by a model that never saw that player. I repeat the whole split five times with a fixed seed and average, so one lucky split cannot decide the result.
- Assumption: players within a segment are exchangeable enough that a random split is a fair test.
- Likely question: "Isn't your model overfit?" Answer: every AUC I report comes from players the model did not learn from.

### Comparison models M0, MD, MC (sections 4 and 9, checks C1-C3)
- What: Next to the main model I fit a body-only model (height and weight), a participation-only model (which tests have no recorded result) and a model with only the three tests most players still take (40, vertical, broad). If the main model is barely better than body-only, the tests add little; if participation alone does as well, the signal is who took tests, not how they did.
- Assumption: the three common tests mean the same thing in every era.
- Likely question: "Isn't your 'going dark' just players skipping tests?" Answer: the file does not say why a result is missing; the common-battery check only compares rows with and without the three recorded results (see the post hoc entry below), and the slide wording follows its result.

### Intervals and partial pooling (section 6)
- What: Each fog value gets a bootstrap interval: I resample the players 2,000 times and see how much the AUC moves. Small groups are pulled toward their era's average in proportion to how noisy they are, so a QB group with 22 undrafted players cannot top the list on noise alone.
- Assumption: the 8 position groups in one era are similar enough to share an average (pooling never crosses eras).
- Caveat on the shrunk intervals (D-043): they are plug-in intervals. They treat the era average and the spread between groups (tau2) as known, although both are estimated from 8 groups, so they are too narrow. If tau2 is 0 they shrink to a single point. I label them "plug-in" wherever they appear and never use them alone to rank groups.
- Likely question: "Why should I trust a ranking of 8 groups?" Answer: "You should not, and I do not: the pre-registered test finds no detectable difference between the groups (C10), so scout-days follow client-band volume. The simulated top-3 shares are shown only as a description and overstate certainty."

### Stakes floor (sections 1 and 7)
- What: A group only qualifies if the client picks enough players from it in its draft slots (picks 20-32 of each round) per year. Among qualifying groups the ranking is by fog alone, because multiplying by volume would just reproduce "scout the biggest groups".
- Assumption: client-band picks per year in the recent past are a fair guide to the next drafts (A-02).
- Likely question: "Why not just weight by how many players you draft there?" Answer: I tried that design in the strategy phase; it ranked almost exactly by group size, so fog would add nothing.

### Permutation test for the position spread (check C10)
- What: I shuffle position labels within each year 1,000 times and see how much fog spread appears by chance. Only if the real spread is larger than 95 % of the shuffled ones do I say the groups truly differ, and single groups are named only after a Holm correction for testing 8 groups.
- Assumption: under "no real difference", position labels are interchangeable within a year.
- Likely question: "With 8 groups, aren't differences just noise?" Answer: that is what this test checks, and if it fails, the deck says so and falls back to the era-level finding.

### Small-cell z-scores (section 4, D-034)
- What: A test score is compared with players at the same position in the same year when at least 10 of them took the test. When fewer did (for example, only 3-8 quarterbacks per year run the 40 since 2022), the score is compared with all players at that position in the same era instead, and the row is marked so I can show how much of a group's information comes from this fallback.
- Assumption: within an era (five years), the average and spread of a test at a position change little from year to year.
- Likely question: "What do you know about QBs?" Answer: their tests can now be scored against the 2022-26 era, but most QB information comes from that fallback and only 22 QBs went undrafted, so QBs are shown in a separate row and cannot enter the top 3.

### Year-by-year trend (check C8, D-036)
- What: For each year from 2000 to 2026 I fit the same model on that year's players alone and record how well it separates drafted from undrafted players. A sudden drop at 2018, 2021 or 2024 would point to a label or Combine change, a gradual drift to a real change in how much the tests tell.
- Assumption: about 310-330 players per year are enough to fit the model; the year values sit slightly below the era values because each model learns from fewer players.
- Likely question: "Is the drop just one bad year?" Answer: the figure shows every year with its interval, so you can see whether 2025-26 alone account for the era result.

### Raw draft field next to the corrected one (check C11, D-036)
- What: Every table is computed twice, once with my corrected draft field and once with the field as supplied. For client-band picks the supplied file has no slot within the round, so the supplied version counts a player only if the supplied file codes the player as drafted and the corrected pick falls in slots 20-32.
- Likely question: "Do your corrections change the result?" Answer: compare the two columns; where they differ, the deck says so.

### Unavailable z-scores in the models (section 4)
- What: When a test result is unavailable, the model enters the average score (0 on the z-scale) as a placeholder, and in the main model M2 a separate yes/no flag records that the player did not participate. The dataset itself never stores a 0 for a DNP; the placeholder exists only inside the model.
- Likely question: "Doesn't a 0 treat a DNP as an average result?" Answer: "In M2 the DNP flag carries the difference, so the model learns how players without a result differ; only the comparison model M1 has no flag, and I report it as a comparison, not as the main result."

### Players with and without the three common tests (post hoc, D-038)
- What: I repeat the era comparison separately for players with a recorded 40, vertical and broad and for players missing at least one of them. Players without all three are always harder to tell apart (drafted vs not) from the Combine record, in every era, and they make up a growing share of the prospects in the client's pick range. Whether the drop over time differs between the two groups is not detectable once I compare with the recent seasons that were recorded the same way (D-061), so I justify extra attention for this group by its level and its growing share, not by a change over time.
- Assumption: the split was added after the first results (post hoc), and it groups players by whether they tested, which changed over time, so the two groups are not the same kind of player in every era. The file does not say why a result is missing, and I do not guess.
- Likely question: "Is your 'going dark' just players skipping tests?" Answer: "The file does not say why a result is missing, so I cannot say anyone skipped anything. What I see: the share of prospects without a recorded 40, vertical or broad rose, and on my corrected draft field the drop is detectable only in that group (TAKE2), while the change in the two groups does not differ detectably (D-061). Limited to those with at least one recorded result, the drop has about the same size but is no longer detectable (TAKE3). So the split is a lead, not a mechanism." For those prospects the Combine record in the file says the least; that extra scouting adds most there is my assumption (A-05), which the proposed pilot is meant to test.

### Calibrated AUC for small groups (post hoc, D-039)
- What: The out-of-fold AUC I use reads a little too low in small groups with a weak signal, so I also report Harrell's correction, which fits on resamples and subtracts the measured over-optimism. In my simulations without any signal the out-of-fold value sits below 0.5 and Harrell's above it, so at zero signal the two bracket the truth; I read them together as a range.
- Likely question: "Is DL only on top because of a measurement artifact?" Answer: "The measurement correction does not change the order: DL, RB and WR are the top three under all three versions. But no version shows the groups to differ (C10), and DL mixes interior linemen and edge rushers, so I do not rank on it."

### Phase 4 tests defined now (section 10)
- Backtest: I build the ranking on 2017-21 and check on 2022-26 whether the three top-fog groups hold a larger share of client-band picks that one common test yardstick ranks low, compared with a volume rule and with every random choice of three groups. If fog does not beat 95 % of random choices and the volume rule, the deck says so; a run with shuffled labels checks that the test cannot be won by construction.
- Resolve test: for 2000-2019 draft classes I check whether foggier position-cohorts show more disagreement between draft order and later career value. A positive link supports "extra scouting can find something there"; a failed test is shown and the claim rests on a randomized scout-day pilot.
- Ceiling check: a gradient-boosting model (a flexible method) is run on the same data; if it ranks the groups the same way, fog is not an artifact of the simple model.
- Likely question: "How do you know this would have worked?" Answer: the backtest is fixed before I look at the 2022-26 results, and the pass rule is written down in the method spec.

### Phase 4 results in one line each (phase4_validation_findings.md V1 to V5)
- Backtest (V1, fails): a fog ranking built on 2017-21 picked DL, LB and OL; on 2022-26 it landed at the 35th percentile of the 20 random choices of three groups, below the 95th percentile it needed. In the primary version a run with shuffled labels never passed (0.000), so the test was fair and the failure is real. The rule did beat plain volume (0.395 vs 0.345), but that was not the bar.
- Independent replication (V2, replicated): Codex wrote its own code from a written spec on fake data; run on the supplied draft field it matched my AUCs to within 5e-07 and my intervals to within 0.02. It could not see the corrected draft field (rule 13), so it checks the code, not my corrections.
- Career check, called the Resolve test (V3, fails, not informative): across 32 position x five-year cells of the 2000-19 classes, foggier cells did not show clearly more disagreement between draft order and career value (coefficient 0.141 [-0.408, 0.610], bootstrap share 0.72 against the 0.90 needed). A power check after the verdict showed the design could only have found a very strong link, so the result is neither for nor against the idea.
- Flexible model (V4, ranking not model-stable): gradient boosting separated drafted from undrafted players no better than my simple model in any group, and it also shows the era drop (-0.055 [-0.086, -0.022] vs -0.039 [-0.072, -0.007]). It orders the groups differently (rank correlation 0.43 against the 0.70 needed), mainly because of LB.
- Grid (V5, readings hold): finer or coarser position groups, heavy outside linebackers moved to DL, plausible label errors and multiple imputation leave the era drop and the "no detectable position spread" reading unchanged.
- Likely question: "So nothing you tested worked?" Answer: the position ranking failed every test I fixed in advance, and I say so on S5. The data does not show where an extra scout-day pays off, so the days follow the club's pick volume and the pilot measures the payoff directly. What held under every check is the era-level finding and the missing-results gap on S4.
- Likely question: "Did you try machine learning?" Answer: yes, gradient boosting on the same data and folds. It did no better than the simple model and also shows the drop in the later era; it ranks the positions differently, which is one more reason I do not rank positions.

### Grid of preparation choices (section 10.4, D-048)
- What: I rerun the core checks under other defensible preparation choices: finer and coarser position groups, heavy pre-2018 outside linebackers counted as defensive linemen, draft labels changed where my matches are loose, and unavailable test results filled in by multiple imputation (five plausible values per gap, estimated from the player's other measurements, never from the draft outcome). A finding I report has to survive these choices; one that changes with them is called fragile.

### Outside check against a published study (D-019, D-055)
- What: A 2026 study (Doyle et al., JSCR) used only players with all six tests recorded, split them into four position groups and found that the Combine predicts drafted vs undrafted with an AUC below 0.75. I rebuilt their four groups from my labels on the same kind of players and got values in that range for two of the three groups I can estimate, and just above it for skill players (the interval includes 0.75), so my pipeline is not producing an unusually strong or weak Combine signal.
- Likely question: "Why not compare with their exact numbers?" Answer: their years, position labels and handling of missing tests differ from mine, so the check is a plausibility range, not a replication; the replication is V2.

### Robustness scorecard (D-055)
- What: one table lists every check I ran, the alternative explanation it tests, whether its pass rule was written down before I saw the result, the number of players, the estimate with its interval and the verdict. Every number in it is read by a script from the result tables, so it cannot drift from the analysis.

### Allocation of additional scout-days (Phase 5, D-064)
- What: each extra day goes to the position group where it is worth most, counting a group's late-round picks per year (its volume) and making every further day in the same group worth a bit less (90% of the previous one at baseline). The result is about 18-19 extra days each for OL, DB and DL out of 100, fewer for the smaller groups and none for QB, whose volume is below my floor.
- Why volume and not fog: the position ranking by fog did not pass my pre-registered tests, so I follow the signed fallback and say so; the extra layer is that all 100 days are delivered as a randomized test (D-072).
- Likely question: "Where does 0.9 come from?" Answer: there is no public number for it (assumption A-07), so I show the allocation for 0.7 to 0.95 and name the settings that change the top three (2017-21 weights; WR cost per day about a quarter lower or DL cost per day about a third higher). The order does not depend on the rule either: splitting the days in plain proportion to each group's late picks gives OL 21, DB 20, DL 19, the same top three, and every group inside my intervals (step 29, allocation_rule_check.csv, D-087).
- Likely question: "Isn't this just the Combine invite list?" Answer: close to it, yes. The late-pick mix differs from the participant mix by at most about two points per group. With no position ranking that passed its tests, spreading days by volume is the honest default; the randomized pilot is the part that produces new evidence.
- Likely question: "Shouldn't a first-round pick count more than a seventh?" Answer: I checked. Weighting every late pick by a pick-value curve, once flat and once steep, keeps OL, DL and DB on top and moves no group by more than four days; I keep plain counts as the default because the curve's two anchor values are my assumptions (A-14).
- Likely question: "Didn't you just lump C, G and OT together to make OL first?" Answer: on the finer position scheme the days per group barely move (OL 21, DL 19, DB 19, WR 13 against 19, 18, 18, 15). The tier labels do change with the grouping, which is one reason the days are the only output I show (D-087).

### Tiers (Phase 5, D-064; descriptive only since D-087)
- What: the table still labels OL, DB and DL "increase" (the lower end of their volume interval is above an even share of 10 picks a year), the other eligible groups "hold" and QB "no additional days". Since D-087 no slide and no trigger uses the labels; the days are the output. What can change a group is the floor: a group enters or leaves the split only after two annual updates in a row on the other side of the minimum volume, because TE has crossed it back and forth (7 times in the 2019-26 updates). Nothing is put in "reduce", because the data does not show how much the club already scouts any group.

### Randomized scout-day pilot (Phase 5, D-066, scope D-072, unit D-073)
- What: each summer the club groups its list of draftable prospects (about 231 per draft) by school and flips a coin for each school: at the treated half of the schools, the listed prospects get the extra days; after the draft it compares how much closer the club's final projections were than a public consensus board for the two halves. Because chance alone decided which schools got the extra days, if the club runs the pilot, a clear gap between the halves can be credited to the extra attention, which my historical data cannot do.
- Why schools and not players: a scout's visit covers a whole school, and 88% of prospects share a school-year with a prospect at another position, so a coin per player would put treated and control players in the same practice.
- Power: simulated on the real 2022-26 school rosters, the signed rule (stop after draft 1 if the estimate is not positive, then up to two more looks) expands the days in about seven of ten pilots if the true gain is 0.15 standard deviations (69.5%), in 94% at 0.25, and in 12% if there is no gain at all (school-level correlation 0.05). With no gain, half the pilots end after the first draft. At a school-level correlation of 0.20 the 0.15 case falls to about six in ten (58.7%). A pilot in DL alone, without the futility look, would have caught 0.15 only about four times in ten.
- Likely question: "Doesn't your outcome reward copying the mock drafts?" Answer: no. The pilot measures the club against a frozen public consensus, so copying it scores zero; only knowing more than the public scores. The club's own picks are analyzed separately, because there the club sets the outcome.
- Likely question: "What if the pilot shows nothing?" Answer: the extra days end and every position keeps today's coverage. A null result never cuts current coverage, because the pilot only tests extra days. I report the largest gain the data still allows, not "there is no gain".
- Likely question: "And if it works, do you spread the days over everyone?" Answer: no. Spread over the whole list, 100 days would give each prospect about 0.43 days, a dose the pilot never tested. A pass keeps the randomized design at the tested dose. The club can raise the treated share to three quarters (about 150 days), but a control group always stays, so a wrong expansion still shows up in the annual review.
- Likely question: "Can you tell which position gains most?" Answer: not reliably; each position has only 17 to 49 listed prospects per draft, so segment results are shown with intervals as description, and the decision is taken on all positions together.
- Likely question: "What is a 0.15 SD gain worth?" Answer: it depends on how much the club's draft-eve read misses today, which only the club's own history shows. If that spread is 0.30 log points, the gain is worth at most about a tenth of the club's own first-round pick per draft, and one cycle with a reassigned scout pays for itself if the club values the first overall pick at about 0.4 to 1.1 million dollars or more (allocation_break_even.csv). The 2026 first pick signed for 57.3 million over four years, so the bar is low; what is unknown is whether the gain exists, which is why I test it.
- Likely question: "What does 0.15 SD mean on draft day?" Answer: if the club's draft-eve read misses by about 0.30 log points today (my assumption, A-14), a 0.15 SD gain puts its projection about 4.6% closer to the actual pick than the public board: about one slot at its late first-round pick and five to six slots in round 4 (0.6 to 2.0 and 2.8 to 9.5 slots across spreads of 0.15 to 0.50; allocation_break_even.csv). For a club picking around 26, that is the difference between "he will still be there" and "trade up one spot"; whether the club also graded the player better shows only seasons later, in the grade audit (K6).
- Likely question: "Why measure the market read and not player quality?" Answer: a late-picking club's draft-day calls are availability and trade calls, and the market read can be scored at every draft for about 230 prospects, so the pilot can decide in one to three years. Player quality takes several seasons to show, so it is the later check (K6); draft position itself is an organizational outcome, not NFL performance.
- Likely question: "Can one scout actually deliver 100 extra days in one fall?" Answer: I played the pilot's random school assignments against the real college schedules of the last five falls, with six days away a week, one flight a week and a 250-mile driving range around the week's game. One scout fills the 100 days with about 80 campus days, 13 game days and 7 travel days, reaches 81% of the planned school-year days on site, and needs about 17 flights, fewer than my cost model assumes; the schools left out are mostly ones planned for less than a day, so the June plan books whole days.
- Likely question: "Can you stop early if it is not working?" Answer: yes, it is built in. The days end after the first draft whenever the estimate is not positive, which ends half of the no-gain pilots one cycle early, so with no real gain the pilot runs about 1.9 cycles on average instead of 2.8; it costs about six points of power at 0.15 SD.
- Likely question: "Why an 80% interval and not 95%?" Answer: it is a business rule for keeping or ending 100 days a year, which the annual review can reverse; I report the 95% interval next to it and fixed the rule before any pilot data exist.

## Deliverables (Phase 6)

### The missing-results finding on S4 (takers_share.csv, takers_split.csv)
- What: among the picks in the club's range, the share missing at least one of the three tests nearly everyone runs (40-yd dash, vertical jump, broad jump) rose from 22.2% [20.0, 24.6] of 1,292 picks (2000-16) and 23.6% [19.7, 28.1] of 385 (2017-21) to 38.5% [33.9, 43.4] of 400 (2022-26). The brackets are 95% Wilson intervals, a standard interval for a share that stays sensible when the share is small or the group is small.
- Point ratio 0.48: in 2022-26 the file separates drafted from undrafted players with an AUC of 0.618 [0.571, 0.662] when one of these results is missing (n 681) and 0.745 [0.708, 0.782] when all three are there (n 891). Measured as distance above a coin flip (0.5), that is (0.618 - 0.5) / (0.745 - 0.5) = 0.48, so about half as well. It is a ratio of two point estimates, so the two AUC intervals carry the uncertainty.
- Assumption: none beyond the file itself; the flag is a fact about the record. The data does not say why a result is missing, so I never read the flag as a statement about the player (rule 3).
- Likely question: "Isn't that just fewer numbers?" Answer: partly, yes, and that is the point. For about 31 picks a year in the club's range (154 over 2022-26), the public file holds less, so the club should measure them itself.

### Pro-day web check (D-086, proday_check.csv, step 27)
- What: 40 of the 78 flagged 2025-26 picks in the club's range were drawn at random, and a web check (AI first pass) searched public pro-day and Combine reports for the missing numbers. Public reports gave every missing number for 7 of 40 (17.5% [8.7, 31.9]), at least one for 14 (35.0% [22.1, 50.5]), and any report at all for 23 (57.5% [42.2, 71.5]).
- Reading rule, fixed before the search: if public reports had filled most of the gaps, the measurement task would shrink to reading reports; they did not, so the plan keeps the club's own spring measurements. I re-checked 8 of the rows on 2026-11-07: 6 of 8 agree, and no share changed.
- Likely question: "Why not just look the numbers up?" Answer: that was tried on a random sample. For most of these players the public reports are missing the same numbers.

### Proportional rule check (D-087, allocation_rule_check.csv, step 29)
- What: splitting the 100 days in plain proportion to each group's late picks, with no 0.9 assumption, gives OL 21, DB 20, DL 19, the same top three as my rule, and every group lands inside my intervals in the baseline. Across all settings, 16 of 184 group rows fall outside, all in alternative settings.
- Likely question: "Is your answer driven by the 0.9?" Answer: no; the rule that needs no such number gives the same top three.

### Cost of the days (allocation_budget.csv, X-05)
- What: 100 days cost USD 25,700 to 44,400 a year in cash (travel, lodging, meals, at USD 257 to 444 a day from federal per diem and mileage rates) if an existing scout is reassigned, and USD 45,700 to 94,400 a year if the club hires a fixed-term scout and prices the time. With no true gain the decision rule ends the pilot after 1.91 drafts on average.
- Assumption: trip costs follow public federal rates and my trip assumptions, and a day costs the same in every position group (A-06); the club's own costs are an information need (I2).
- Likely question: "What does a wrong decision cost?" Answer: a wrong keep costs up to about USD 44,400 a year in cash with a reassigned scout, and the annual review can reverse it.

### Number trace (src/validation/number_trace.py)
- What: every number on the slides and in the talk is listed in number_manifest.csv with the table, column and filter it comes from; the script recomputes each one from outputs/tables and fails on any mismatch. At storyline v1.4 it checks 181 numbers with 0 failures.
- Likely question: "How do I know the slide numbers match your files?" Answer: run the script; it reads every slide number back from the result tables.

