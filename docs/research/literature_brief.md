> Prepared on 2026-11-02 by a Claude research subagent (web search) during Phase 0. Items marked [U], "confirm" or "verify" are not verified. Check every citation against the original source before it appears in a deliverable (R-G1, R-X2).

# Literature brief: combine data and college scouting allocation

Checked 2 Nov 2026; unconfirmed details are flagged. JSCR = Journal of Strength and Conditioning Research.

## 1. Combine tests vs. draft position and NFL performance

McGee & Burkett: combine results predicted draft status for RB, WR and DB, "good to fair" elsewhere.
- McGee, K. J., & Burkett, L. N. (2003). The National Football League combine: A reliable predictor of draft status? JSCR, 17(1), 6-11. https://pubmed.ncbi.nlm.nih.gov/?term=McGee+Burkett+combine+2003 (finding from later summaries)
- Use: model draft outcome by position.

Kuzmits & Adams: QB/RB/WR drafted 1999-2004 showed no consistent link between tests and draft order, pay or stats, except RB sprint times.
- Kuzmits, F. E., & Adams, A. J. (2008). The NFL combine: Does it predict performance in the National Football League? JSCR, 22(6), 1721-1727. doi:10.1519/JSC.0b013e318185f09d. https://pubmed.ncbi.nlm.nih.gov/18841077/
- Use: treat drills as a screen, not a career forecast.

Robbins: 1,155 drafted invitees (2005-2009). Tests, raw or size-normalized, had only slight association with draft order; sprints and jumps mattered most.
- Robbins, D. W. (2010). The NFL combine: Does normalized data better predict performance in the NFL draft? JSCR, 24(11), 2888-2899. doi:10.1519/JSC.0b013e3181f927cc. https://www.bisp-surf.de/Record/PU201104003890
- Use: focus on 40, vertical, broad jump.

Lyons et al.: college production predicted NFL performance better than combine tests.
- Lyons, B. D., Hoffman, B. J., Michel, J. W., & Williams, K. J. (2011). On the predictive efficiency of past performance and physical ability: The case of the NFL. Human Performance, 24(2), 158-172. https://lida.sport-iat.de/ta/Record/4021294?lng=en (author names not on that page; confirm)

Vincent et al.: tests were significant but modest predictors at every position (4-62% of variance).
- Vincent, L. M., Blissmer, B. J., & Hatfield, D. L. (2019). National Scouting Combine scores as performance predictors in the NFL. JSCR, 33(1), 104-111. doi:10.1519/JSC.0000000000002937. https://digitalcommons.uri.edu/kinesiology_facpubs/89

Zhao et al.: 3,446 combine players, 2000-2024. Drill z-scores separated drafted from undrafted (all AUC > 0.6); 40-yard dash best (0.64-0.72), bench worst. Position-group norms beat pooled norms.
- Zhao, Y., Wei, X., & Zhao, K. (2025). Analysis of Z-score and total score of athleticism on drafted and undrafted players from the NFL scouting combine. Scientific Reports. doi:10.1038/s41598-025-07383-x
- Use: same data window; benchmark for our drafted/undrafted model.

## 2. Draft market efficiency

Massey & Thaler: top picks are "significantly overvalued"; surplus (value minus pay) rises through round 1 and peaks near the late first/early second round.
- Massey, C., & Thaler, R. H. (2013). The loser's curse: Decision making and market efficiency in the National Football League draft. Management Science, 59(7), 1479-1495. doi:10.1287/mnsc.1120.1657. https://repository.upenn.edu/oid_papers/170
- Use: core case for scouting where surplus peaks.

Riske replicated it under the rookie scale with PFF WAR: a non-QB first pick of round 2 returns about 56% of the No. 1 pick's WAR for far less money.
- Riske, T. (2020, March 3). PFF. https://www.pff.com/news/nfl-revisiting-the-losers-curse-the-surplus-value-of-draft-picks
- Riske, T. (2025, March 24). PFF article on historical draft hit rates by position. https://www.pff.com/news/draft-what-historical-hit-rates-reveal-about-positional-success (cited in implementation_plan.md for the hit definition only; checked in the Gemini T9 REVIEW, AI-061)

Brill & Wyner: with expected surplus the curse holds for non-QBs; if GMs value the odds of an elite player, trade prices look rational.
- Brill, R. S., & Wyner, A. J. (2026). The loser's curse and the critical role of the utility function. The American Statistician, 80(1), 15-30 (online 2025-07-14). doi:10.1080/00031305.2025.2505512. Preprint arXiv:2411.10400 (Crossref checked 2026-11-05, AI-062)
- Use: state our objective (expected value vs. star odds).

Mid/late rounds: on Baldwin's curve (item 3) pick 73 keeps 48% of peak surplus; rounds 4-7 filled 35% of 2023 rosters (item 7).

## 3. Pick value charts

Jimmy Johnson: Cowboys VP Mike McCoy compiled 1987-1990 trades. Pick 1 = 3,000, 2 = 2,600, 31 = 600; No. 1 is over 4x No. 24. It records prices paid, not returns.
- Bushnell, H. (2022, April 25). Yahoo Sports. https://sports.yahoo.com/the-chart-that-guides-nfl-draft-trades-has-a-glaring-flaw-it-isnt-very-good-134240503.html

Rich Hill (Pats Pulpit, around 2017): refit to post-2011 trades, which still closely mirrored Johnson. We did not find the original post or formula; verify values before use.
- Bushnell (2022), above.

Fitzgerald-Spielberger: 2011-2015 draftees valued by second-contract APY as a share of top-5 APY at the position, smoothed. 1 = 3,000; 32 = 1,244; 64 = 892; 128 = 541; 256 = 190.
- Fitzgerald, J., & Spielberger, B. (n.d.). Over The Cap. https://overthecap.com/?p=15949

Chase Stuart: 1970-2007 drafts; per player, sum of max(AV - 2, 0) over five seasons, averaged by pick and smoothed. Flatter than Johnson.
- Stuart, C. (2019, April 23). Football Perspective. https://www.footballperspective.com/revisiting-the-draft-value-chart

Ben Baldwin: surplus = second-contract APY minus rookie cost, both as % of cap, QBs excluded. Pick 1: 6.5% - 4.1% = 2.4%. Peaks at picks 12-14 (pick 1 = 63% of peak), then decays slowly.
- Baldwin, B. (2023, updated 2025). Open Source Football. https://opensourcefootball.netlify.app/posts/2023-02-23-nfl-draft-value-chart/
- Use: report results under one trade chart and one outcome chart.

## 4. Composite athletic scores

RAS (Kent Lee Platte): 0-10 within position, 5.00 near median. Up to 10 inputs (height, weight, 40, 10/20 splits, bench, vertical, broad, shuttle, 3-cone), each a position percentile, averaged; at least 6 required.
- Platte, K. L. (2017). RAS.football. https://ras.football/2017/01/10/relative-athletic-scores-overview/
- Use: transparent recipe we can rebuild.

Speed Score (Bill Barnwell, 2008): (weight x 200) / (40 time)^4; average NFL RB about 100.
- Knowles, B. (2024, March 3). FTN. https://ftnfantasy.com/nfl/isaac-guerendo-tops-2024-rb-speed-scores
- Use: size-adjusted speed for RB, TE, EDGE.

SPARQ: Nike's recruiting test (speed, power, agility, reaction, quickness); formula proprietary. Zach Whitman published an approximation (pSPARQ); Seattle was tied to its use.
- Kapadia, S. (2015, May 20). Philadelphia Magazine. https://www.phillymag.com/birds247/2015/05/20/wake-up-call-the-eagles-and-sparq/
- Use: background only.

## 5. Pro day vs. combine measurement

Hand-timed 40s averaged 4.90 s vs. 5.12 s electronic (0.22 s faster).
- Mann, J. B., et al. (2015). Validity and reliability of hand and electronic timing for 40-yd sprint in college football players. JSCR, 29(6), 1509-1514. https://pubmed.ncbi.nlm.nih.gov/25785707/ (numbers via secondary summary; check abstract)

1,813 prospects (2003-2020) ran both: pro day about 0.08 s faster, narrowing to 0.038 s in 2016-2020, similar across positions.
- Spencer, M. (2021, April 1). RotoViz. https://www.rotoviz.com/?p=267078
- Use: flag pro-day rows, add 0.04-0.08 s with a sensitivity check; give 2021 its own dummy.

## 6. Small-school prospects

Hendricks et al.: both statistical discrimination (noisier signals hurt less-scouted players) and option value (late gambles on high-variance players) appear in draft choices.
- Hendricks, W., DeBrock, L., & Koenker, R. (2003). Uncertainty, hiring, and subsequent performance: The NFL draft. Journal of Labor Economics, 21(4), 857-886. doi:10.1086/377025. https://ideas.repec.org/a/ucp/jlabec/v21y2003i4p857-886.html

Kitchens: holding ability fixed, players from highly ranked programs go earlier, yet affiliation does not affect career success. Gains to a team exploiting this are small.
- Kitchens, C. T. (2015). Are winners promoted too often? Evidence from the NFL draft 1999-2012. Economic Inquiry, 53(2), 1317-1330. doi:10.1111/ecin.12165. https://econpapers.repec.org/RePEc:bla:ecinqu:v:53:y:2015:i:2:p:1317-1330
- Use: best published support for small-school attention, with a cap on payoff.

Stuart: RB/WR/QB/TE 2000-2009; big- and small-program players performed about as their slot predicted.
- Stuart, C. (2013, April 24). Football Perspective. https://footballperspective.com/are-big-school-prospects-overrated-in-the-nfl-draft
- Use: counter-evidence.

## 7. Undrafted free agents

UDFAs were 24.9% of 2023 rosters (practice squad excluded), more than any round (round 1: 14.1%). Of 2025 UDFAs, 24.1% with $200K+ guarantees made the 53, vs. 6.4% with $0.
- Fitzgerald, J. (2023, Sept 10). Over The Cap. https://overthecap.com/2023-roster-breakdowns ; Fitzgerald, J. (2025, Sept 2). https://overthecap.com/looking-at-the-2025-udfa-class

UDFA share of 100-snap offensive players fell from 16.4% (2019 class) to 1.8% (2024, less time to accrue); Rick Spielman ties it to NIL keeping Day 3 players in school.
- Edwards, J. (2025, Aug 12). CBS Sports. https://www.cbssports.com/nfl/news/while-the-impact-of-nfl-undrafted-free-agents-is-declining-these-10-rookies-are-making-a-name-for-themselves
- Use: real talent source, shrinking; weight recent years.

## 8. Structural breaks

- 1994: draft cut to 7 rounds; compensatory picks begin (max 32 a year; 876 awarded 1994-2021). https://global.espn.com/nfl/story/_/id/36180094/when-did-nfl-draft-change-seven-rounds ; https://operations.nfl.com/updates/football-ops/nfl-announces-36-compensatory-draft-choices-to-17-clubs
- 2011 CBA: slotted rookie pay, 4-year deals, fifth-year option (Bradford 2010: $50M guaranteed; Newton 2011: 4 yrs, $22.0M). Corry, J. (2019, April 24). CBS Sports. https://www.cbssports.com/nfl/news/agents-take-fixing-the-rookie-wage-scale-plus-a-look-at-its-history-and-how-it-works
- Aug 21, 2020: extra COVID year for fall athletes. https://frontofficesports.com/ncaa-grants-extra-year-of-eligibility-fall-sports-athletes
- Jan 18, 2021: no combine workouts; testing at pro days. Gordon, G. NFL.com. https://www.nfl.com/news/nfl-memo-details-different-format-for-combine-individual-workouts-will-be-held-o
- Apr 15, 2021: one-time transfer exception. https://www.ncaa.com/news/ncaa/article/2021-04-15/ncaa-di-council-adopts-new-transfer-legislation
- Jul 1, 2021: NCAA interim NIL policy. https://www.ncaa.com/news/ncaa/article/2021-06-30/ncaa-adopts-interim-name-image-and-likeness-policy
- Early entrants: 106 (2018), 82 (2023), 60 (2024), 70 (2025); classes are older. https://fieldlevelmedia.com/news/only-55-underclassmen-enter-2025-nfl-draft
- Drill skipping: 2022 bench moved to on-field day, 18 of 59 OL lifted (Williams, C., 2022, March 4, PFT: https://www.nbcsports.com/nfl/profootballtalk/rumor-mill/news/combine-schedule-change-prompts-prospects-to-skip-the-bench-press). 2026 Day 1 front-seven participation 37% vs. 63% in 2020 (Acme Packing Company, 2026, author not shown: https://www.acmepackingcompany.com/green-bay-packers-draft/79804/the-nfl-combine-had-just-a-37-percent-participation-rate-on-day-1).
- Jul 1 / Aug 2, 2024: Texas, Oklahoma to SEC; USC, UCLA, Oregon, Washington to Big Ten; Pac-12 left with two schools. https://fbschedules.com/college-football-realignment-conference-changes-for-2024-take-effect-monday/
- Jun 6, 2025: House v. NCAA; from Jul 1 schools may pay athletes about $20.5M a year; roster limits replace scholarship limits. https://www.crowell.com/en/insights/client-alerts/house-settlement-approved-how-to-prepare-for-implementation-by-july-1-2025
- Positions: 2015-2024 first-rounders were EDGE 50, OT 43, CB 41, QB 35, RB 14 (Auman, G., 2025, FOX Sports: https://amp.foxsports.com/stories/nfl/nfl-draft-which-positions-most-least-valued-over-past-decade). Round 1 vs. later production gap: RB 86%, EDGE 47%, CB 29%, RG 2% (Weaver, J., 2026, Sports Info Solutions: https://www.sportsinfosolutions.com/?p=9773).

- Added 2026-11-02 from the consultant gap checks (verified; consultations/*/2026-11-02_structural-change-gapcheck_REVIEW.md):
  - Since 1999 (Combine): 40-yd dash partially electronic (hand start, laser finish); earlier times unofficial. Timing method roughly stable within 2000-26 at the Combine, not at 2021 pro days. https://en.wikipedia.org/wiki/40-yard_dash ; https://www.nationalfootballpost.com/clarification-on-pro-days-versus-combine-times
  - Jan 2016 (from the 2016 Combine): prospects with convictions for violence, weapons, domestic violence or sexual assault are not invited (a handful a year; e.g., Joe Mixon 2017). Changes who appears in the data. https://amp.nfl.com/news/players-with-domestic-violence-convictions-barred-from-combine-0ap3000000635000
  - Jun 2018: NCAA four-game redshirt rule (effective 2018-19). Context only; the data has no age variable. https://www.si.com/college/2018/06/13/new-redshirt-rule-play-four-football-games-season-eligibility
  - Feb 2020: on-field workouts moved to prime time; formal interviews cut from 60 to 45 per club. Coincides with the 2020 rise in 3-cone/shuttle DNP in our data (54 % vs 40 % in 2019). https://www.nfl.com/news/nfl-reduces-formal-combine-interviews-from-60-to-45-0ap3000001098649 ; https://www.steelers.com/news/2020-combine-debuts-primetime-schedule
  - Invitations: 321 (2024), 329 (2025); our data has 321 and 331 rows in those years, consistent with the data being Combine invitees (R-I1). https://nbcboston.com/news/sports/nfl/full-list-prospects-invites-2024-nfl-combine ; https://www.saturdaydownsouth.com/sec-football/nfl-announces-329-players-invited-to-scouting-combine-ahead-of-draft
  - Our data (E): DNP breaks fall on the era cuts, 40-yd between 2016 and 2017, bench/3-cone/shuttle between 2021 and 2022; 40-yd, vertical and broad-jump DNP keep rising within 2022-26. Events above coincide with these breaks; they are cohort-level context and never the reason for one player's DNP.
Use: split at 2011 and 2021; treat skipped drills as informative missingness; fix one conference definition (e.g., 2023 Power 5).
Cited in the deck and summary (D-099, slide 9 row 4, dates only): Christovich, A. (2020, August 21), Front Office Sports (extra year); NCAA (2021, April 15), NCAA.com (one-time transfer rule); Hosick, M. B. (2021, June 30), NCAA.com (interim NIL policy); Kelley, K. (2024, June 30), FBSchedules (2024 realignment). Titles and dates checked on the publisher pages 2026-11-10.

## 9. Scouting organization and value of information

Clubs typically use about six area scouts covering 5-6 states each, plus 2-3 cross-checkers who see only top prospects; the Bears cut to about 600 prospects by December, 4-5 reports each. Department size varies a lot (Cleveland had 17 scouts and assistants in 2018; Stratton, N., 2019, Succeed in Football: https://succeedinfootball.com/2019/06/04/a-look-at-modern-nfl-scouting-department-models/).
- Gabriel, G. (2022, Oct 18). Windy City Gridiron. https://www.windycitygridiron.com/2022/10/18/23410880/nfl-chicago-bears-how-clubs-scout-college-prospects-draft-giants-jerry-angelo-greg-gabriel
- Use: realistic unit of "additional attention" (one region or one cross-check).

Pitts & Evans: for 2002-2013 skill players, most team habits fit the data, but some traits are over- or undervalued.
- Pitts, J. D., & Evans, B. (2019). Drafting for success: How good are NFL teams at identifying future productivity at offensive-skill positions in the draft? The American Economist, 64(1), 102-122. doi:10.1177/0569434518812678

Added 2026-11-05 from the Gemini Deep Research run, each source opened and checked (AI-061, D-062; consultations/gemini/2026-11-05_scouting-operations-costs_REVIEW.md):
- Staff size: the mean college scouting staff was 23.47 in 2025, down from 23.81 in 2024 (first decrease since tracking began in 2021); four clubs had fewer than four area scouts, the Rams one. Stratton, N. (2025, Oct 17). Are NFL front offices getting smaller? Succeed in Football. https://succeedinfootball.com/2025/10/17/are-nfl-front-offices-getting-smaller/
- Pay: area-scout pay from under $50,000 to $125,000 or more; common road per diem $50-59; car allowances mostly $500-700 per month (small anonymous survey). Stratton, N. (2018, May 4). 2018 NFL scouting salaries: Our survey breakdown. Succeed in Football. https://succeedinfootball.com/2018/05/04/2018-nfl-scouting-salaries-our-survey-breakdown/
- Budget: an agent's estimate of $2-3 million per year per scouting department, area scouts about $95,000 on average (2011 dollars, estimate). Bechta, J. (2011, Apr 12). Are NFL scouting departments underfunded? National Football Post (re-hosted; URL shows 2026/05/29). https://www.nationalfootballpost.com/2026/05/29/are-nfl-scouting-departments-underfunded
- Cross-checks: December cross-check lists of about 30-35 players per scout. Gabriel, G. (2015, Jan 16). What goes on in an NFL scouting department? National Football Post (re-hosted). https://www.nationalfootballpost.com/2026/05/29/what-goes-on-in-an-nfl-scouting-department
- Calendar: May area lists; Aug to Thanksgiving school visits and games; December top-30 meeting and cross-check lists; January all-star games; February first board meeting and the Combine; March pro days; April board meetings with coaches. McCreight, T. J. (2023, Sep 29). What does a scout's year look like? SumerSports. https://sumersports.com/the-zone/what-does-a-scouts-year-look-like/
- Repeated looks (baseball, practitioner opinion, not evidence of diminishing returns): "the more looks you get at a player, the better"; two or three looks make a repeated bad day unlikely. Bodet, G. (2011). National cross checking. In Can He Play? SABR. https://sabr.org/journal/article/national-cross-checking/
- Optional: scouts appear to undervalue college rushing ability of quarterbacks (abstract). Craig, J. D., & Winchester, N. (2021). Predicting the national football league potential of college quarterbacks. European Journal of Operational Research, 295(2), 733-743. doi:10.1016/j.ejor.2021.03.013
- Still not found (Gemini run and own search): any public figure for the full cost of one road scout-day, road days per scout, prospects per day, evidence on diminishing returns to repeat looks, and any randomized or quasi-experimental test of scouting allocation in any sport. A-06, A-07 and A-10 stay assumptions.

Added 2026-11-05 from the Claude Chat Research run, each quote found on the source page (AI-062, D-063; consultations/claude-chat/2026-11-05_scouting-operations-costs_REVIEW.md):
- Cost components (federal benchmark, not NFL practice): FY2027 standard CONUS rate $113 lodging + $68 meals and incidentals from 2026-10-01; 295 non-standard areas have higher lodging caps; meal tiers $68-$92. General Services Administration (2026, Sep 10). Maximum per diem reimbursement rates for the Continental United States (CONUS). Federal Register, doc 2026-18439. https://www.federalregister.gov/documents/2026/09/10/2026-18439/maximum-per-diem-reimbursement-rates-for-the-continental-united-states-conus
- Mileage: 76 cents per mile from 2026-07-01 (72.5 cents January-June 2026). Internal Revenue Service. Standard mileage rates. https://www.irs.gov/tax-professionals/standard-mileage-rates
- Airfare: average domestic round-trip fare $478 in Q1 2025 (all itineraries $397). Bureau of Transportation Statistics (2025, Jul 15). First quarter 2025 average air fare decreases 1.2% from fourth quarter 2024. https://www.bts.gov/newsroom/first-quarter-2025-average-air-fare-decreases-12-fourth-quarter-2024 (checked 2026-11-05 through the search index text of that page, which gives $397 overall and $478 for round trips; the page blocks automated fetches with HTTP 403; the Q2 2025 release revises the Q1 inflation-adjusted average to $401 and gives no revised round-trip figure)
- Effect-size convention used in the pilot power reading (0.45 SD read as a medium effect): Cohen, J. (1988). Statistical power analysis for the behavioral sciences (2nd ed.). Lawrence Erlbaum Associates. Standard textbook, cited for the convention only.
- Road nights: the Lions' director of college scouting was away more than 85% of nights from August to Thanksgiving and compiled "more than 300 player evaluations" a season (one named practitioner; about 100 fall nights is our estimate). Rothstein, M. (2020, Feb 24). Life as an NFL scout: 3,000 nights in hotels, chain restaurants, lots of video. ESPN. https://www.espn.com/nfl/story/_/id/28749868/3000-nights-hotels-chain-restaurants-lots-video
- Repeat looks in practice (one club, pre-2015): about 15 major schools per area, each visited at least three times a year; cross-checkers watch 4-6 games on each of about 30 players. Gabriel, G. (2014, Feb 6). An insider's guide into the NFL scouting process. Bleacher Report. https://bleacherreport.com/articles/1950498-an-insiders-guide-into-the-nfl-scouting-process
- Film era vs. today: scouts once made 3-5 school calls a week; digitized tape now moves film work off campus. Gabriel, G. (2023, Jul 25). A scout's take: How do NFL scouts evaluate players? Windy City Gridiron. https://www.windycitygridiron.com/2023/7/25/23806971/a-scouts-take-how-do-nfl-scouts-evaluate-players-chicago-bears-new-york-giants-college (the 2022 Gabriel article above adds 4-5 scout opinions per prospect and "only a few players" per cross-check stop)
- Measurement gaps (named practitioner): top prospects often run only one or two timed drills at their pro day; clubs add position drills and private workouts. Gabriel, G. (2014, Mar 6). Why college pro days are important for NFL draft prospects. Bleacher Report. https://bleacherreport.com/articles/1983716-why-college-pro-days-are-important-for-nfl-draft-prospects
- Tracking data (secondary): clubs use player-tracking data from all-star games (example: the Shrine Bowl) to measure speed and explosiveness. Galko, R. (2024, Apr 23). 2024 NFL Draft: How teams use data to build their boards. CBS Sports. https://www.cbssports.com/nfl/draft/news/2024-nfl-draft-how-teams-use-data-to-build-their-boards-from-athletic-evaluation-to-cognitive-assessment/
- Grade audit (club source): the Ravens compare each scout's first grades with later NFL performance and flag positions they over- or undervalue. Mink, R. (2018, Feb 27). How Ravens scout the scouts, constantly tweak process. BaltimoreRavens.com. https://www.baltimoreravens.com/news/how-ravens-scout-the-scouts-constantly-tweak-process-including-at-wide--20393835
- Optional: the Vikings track which scouts are most expert at each position. Clark, K. (2019, Apr 22). The race to make the NFL draft an exact science. The Ringer. https://www.theringer.com/2019/04/22/nfl-draft/nfl-draft-analytics-player-tracking
- More raters (personnel research, proxy for A-07 only): averaging 3-4 independent unstructured interviews matched the validity of one structured interview; results differ across datasets. Schmidt, F. L., & Zimmerman, R. D. (2004). A counterintuitive hypothesis about employment interview validity and some supporting evidence. Journal of Applied Psychology, 89(3), 553-561. doi:10.1037/0021-9010.89.3.553
- Value of club scouting (NHL, drafts 1998-2002): team scouting beat Central Scouting rankings by about $1.7M-$5.2M a year. Schuckers, M. E., & Argeris, S. (2015). You can beat the "market": Estimating the return on investment for NHL team scouting. Journal of Sports Analytics. doi:10.3233/JSA-150015
- Closest experiment (bias, not allocation): AI-anonymized footage shifted scouts' attention to tactical abilities at a pro soccer club; within-subjects, 10 scouts, 60 observations, too small for statistical tests. Dubois, L.-E., & Walzak, L. (2025). Blind scouting: Using artificial intelligence to alleviate bias in selection. Personnel Review, 54(4), 953-970. doi:10.1108/PR-02-2024-0130
- Optional: scouting-report text and on-ice statistics both predict NHL draft outcomes, best combined (abstract). Luo, H. (2024). Improving NHL draft outcome predictions using scouting reports. Journal of Quantitative Analysis in Sports, 20(4), 331-349. doi:10.1515/jqas-2024-0047
- Still not found after two research runs: an all-in cost per road scout-day, a 2015+ annual road-day figure, prospects per day by activity or position, NFL data on when extra looks stop changing a grade, a rental-car rate, and any allocation experiment. A-06, A-07 and A-10 stay assumptions.

Gap: we found no peer-reviewed study of how teams spread scouts across regions or of the value of one more evaluation. Hendricks et al. and Brill & Wyner come closest: information pays most where uncertainty is high and the upside tail is fat.
- Use: present our allocation rule as new work built on these ideas.

## 10. Additions from consultant gap checks (2026-11-02, verified)

Source: DeepSeek and Qwen literature gap checks; every reference resolved through Crossref or the publisher page by Claude Code (consultations/*/2026-11-02_literature-gapcheck_REVIEW.md). Findings come from abstracts only: read the paper before citing a specific result. Several consultant DOIs were wrong; the DOIs below are the corrected ones.

Combine validity (sports-specific)
- Doyle, B. P., Stanelle, S. T., Riechman, S. E., & Mann, J. B. (2026). The NFL Scouting Combine explains within-position physical performance variance but is a poor predictor of draft outcomes. JSCR (online 2026-08-25). doi:10.1519/JSC.0000000000005654. Complete-case sample (n = 3,681), four position groups, cross-validated draft-prediction AUC < 0.75.
- Use: external check for our fog estimates; note their complete-case sample vs our DNP-inclusive one.
- Frank, D. J., King, M. J., Dennard, C. D., & Macnamara, B. N. (2023). Discriminant function analysis reveals which combination of measures from the NFL Scouting Combine predict NFL performance. Journal of Expertise, 6(2). https://journalofexpertise.org/articles/volume6_issue2/JoE_6_2_Frank_etal.html
- Use: position-specific validity (defensive positions in the abstract).
- Sierer, S. P., Battaglini, C. L., Mihalik, J. P., Shields, E. W., & Tomasini, N. T. (2008). The National Football League Combine: Performance differences between drafted and nondrafted players entering the 2004 and 2005 drafts. JSCR, 22(1), 6-12. doi:10.1519/JSC.0b013e31815ef90c
- Use: counter-evidence; tests do carry draft signal, so fog is relative.
- Szekely, B., Sinnott, C., Halow, S., & Ryan, G. (2023). NFL career success as predicted by NFL Scouting Combine. arXiv:2303.05774.
- Use: reaching the NFL is predictable from the Combine, playing time is not (supports R-I2).

Draft value
- Duquette, C. M., & Cebula, R. J. (2020). The economics of the NFL draft: Improved estimates of draft-order valuations. International Journal of Sport Finance, 15(4), 155-165. doi:10.32731/jsf.2020.a927057
- Use: middle of the draft gives the most value per unit cost (client stakes).
- Zilberman, B., & Brill, R. S. (2024). Expected value curves don't tell the full story: Exploring NFL draft position trade value curves derived from alternative nonlinear value functions. Wharton Sports Analytics Journal. https://wsb.wharton.upenn.edu/wp-content/uploads/2024/12/Expected-value-curves-dont-tell-the-full-story-1.pdf
- Use: counter-argument; elite outcomes drive trade value.

Learning, screening and allocation (theory)
- Altonji, J. G., & Pierret, C. R. (2001). Employer learning and statistical discrimination. QJE, 116(1), 313-350. doi:10.1162/003355301556329
- Lange, F. (2007). The speed of employer learning. Journal of Labor Economics, 25(1), 1-35. doi:10.1086/508730
- Use: noisy entry signals have value (Altonji & Pierret); counter for Q&A: learning can be fast (Lange).
- Komiyama, J., & Noda, S. (2026). On statistical discrimination as a failure of social learning: A multiarmed bandit approach. Management Science, 72(1), 442-455. doi:10.1287/mnsc.2022.00893
- Use: without deliberate exploration, under-observed groups stay underestimated; theory for the randomized test share.
- Weitzman, M. L. (1979). Optimal search for the best alternative. Econometrica, 47(3), 641. doi:10.2307/1910412
- Arlotto, A., Chick, S. E., & Gans, N. (2014). Optimal hiring and retention policies for heterogeneous workers who learn. Management Science, 60(1), 110-129. doi:10.1287/mnsc.2013.1754
- Use: allocation of search and screening effort (appendix level).
- Optional: Gittins (1979), JRSS B 41(2), 148-164, doi:10.1111/j.2517-6161.1979.tb01068.x; Thompson (1933), Biometrika 25(3-4), 285-294, doi:10.1093/biomet/25.3-4.285; Farber & Gibbons (1996), QJE 111(4), 1007-1047, doi:10.2307/2946706; Kahn (2000), JEP 14(3), 75-94, doi:10.1257/jep.14.3.75.

Missing data
- Rubin, D. B. (1976). Inference and missing data. Biometrika, 63(3), 581-592. doi:10.1093/biomet/63.3.581
- Little, R. J. A., & Rubin, D. B. (2019). Statistical analysis with missing data (3rd ed.). Wiley. doi:10.1002/9781119482260
- van Buuren, S. (2007). Multiple imputation of discrete and continuous data by fully conditional specification. Statistical Methods in Medical Research, 16(3), 219-242. doi:10.1177/0962280206074463
- Use: MCAR/MAR/MNAR vocabulary for DNP (plausibly MNAR) and the citation for the MI sensitivity.

## 11. Data source for the fall calendar (X-06, 2026-11-06)
- CollegeFootballData.com. (2026). College football data API: games (regular season, 2021-2025), teams and venues [Data set]. Accessed November 6, 2026. https://api.collegefootballdata.com (terms: https://collegefootballdata.com/terms). Data provided by CollegeFootballData.com.
- Use: game dates, sites and team locations for the mock fall route in step 26 (pilot_fall_calendar.csv, A-15, D-083); feasibility only, no ranking or error rate depends on it. Reference-list entry for the deck and the executive summary.

## 12. Within-era pooling method (D-033, cited in the deck and summary since D-098)
- Langan, D., Higgins, J. P. T., Jackson, D., Bowden, J., Veroniki, A. A., Kontopantelis, E., Viechtbauer, W., & Simmonds, M. (2019). A comparison of heterogeneity variance estimators in simulated random-effects meta-analyses. Research Synthesis Methods, 10(1), 83-98. doi:10.1002/jrsm.1316 (online 2018-09-06; Crossref checked 2026-11-08).
- Veroniki, A. A., Jackson, D., Viechtbauer, W., Bender, R., Bowden, J., Knapp, G., Kuss, O., Higgins, J. P. T., Langan, D., & Salanti, G. (2016). Methods to estimate the between-study variance and its uncertainty in meta-analysis. Research Synthesis Methods, 7(1), 55-79. doi:10.1002/jrsm.1164 (online 2015-09-02; Crossref checked 2026-11-08).
- Use: REML for the between-segment variance tau2 within each era and the Q-profile interval for it (method_spec.md line 87, src/analysis/fog.py reml_tau2); DerSimonian-Laird runs as a sensitivity.
