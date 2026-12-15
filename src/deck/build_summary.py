"""Executive summary build (Phase 6, D-091): one Letter page plus a references page, as .pptx for the PDF export.

Not part of run_all.py, like the deck build: it lays out a deliverable from finished outputs and computes no number.
Page 1 holds everything the case asks for (problem, findings, recommendations, limitations), figure and table
included, because the opening mail allows "no more than one page" (R-E1). Page 2 holds the references (R-E2).
Design as the deck (Tom, 2026-11-08): light green and dark gray, Arial, helpers and colors from build_deck.py.
The figure is es_missing_common_tests from step 28, drawn at its placed size. Every number on page 1 is checked
against its table by the number trace with its own manifest:

    python src/deck/build_summary.py
    python -I src/validation/number_trace.py --manifest deliverables/executive_summary/number_manifest.csv \
        --source deliverables/executive_summary/STHM2026_AlphaHawk_Executive_Summary.pptx

The PDF is exported from the .pptx with Microsoft PowerPoint (as the deck). The file is byte-identical on a rebuild.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pptx import Presentation  # noqa: E402
from pptx.enum.text import PP_ALIGN  # noqa: E402
from pptx.util import Inches  # noqa: E402

from src.deck.build_deck import (FIXED_TIME, GREEN, INK2, MUTED, REFERENCES, TINT, add_box,  # noqa: E402
                                 add_picture, add_table, add_text, normalize_zip)
from src.utils.paths import DELIVERABLES_DIR  # noqa: E402
from src.viz import style  # noqa: E402

OUT = DELIVERABLES_DIR / "executive_summary" / "STHM2026_AlphaHawk_Executive_Summary.pptx"
PAGE_W, PAGE_H = 8.5, 11.0
LEFT, RIGHT = 0.55, 8.5 - 0.55
CONTENT_W = RIGHT - LEFT
BODY, SMALL, TAG = 8.0, 7.2, 7
COL_GAP = 0.25
RIGHT_COL_W = style.ES_FIGSIZE[0]  # the figure is placed at its drawn width
LEFT_COL_W = CONTENT_W - COL_GAP - RIGHT_COL_W


def tag(text):
    return (f" [{text}]", {"size": TAG, "color": GREEN})


def lead(text):
    return (f"{text} ", {"bold": True})


def heading(slide, y, text, x=LEFT, w=CONTENT_W):
    add_text(slide, x, y, w, 0.2, [[(text, {"bold": True, "color": GREEN})]], size=10, space_after=0,
             name=f"Heading {text}")


def page_one(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_text(slide, LEFT, 0.38, CONTENT_W, 0.2,
             ["Executive summary  |  4th STHM Sport Analytics Competition 2026, Graduate division  |  Team AlphaHawk, Lehigh University"],
             size=8, color=GREEN, space_after=0, name="Event")
    add_text(slide, LEFT, 0.58, CONTENT_W, 0.3,
             [[("No position bet: measure what the file misses, and test the extra days", {"bold": True})]],
             size=15, space_after=0, name="Title")

    add_box(slide, LEFT, 0.98, CONTENT_W, 0.5, fill=TINT, radius=0.08, name="Answer box")
    add_text(slide, LEFT + 0.12, 1.04, CONTENT_W - 0.24, 0.42, [[
        lead("Recommendation to the GM and the director of college scouting."),
        "Today: approve 100 added scout-days a year and a fixed-term scout, name the analyst, and sign the "
        "decision rule before the first draw (June 2027). The days run as a randomized pilot, and "
        "listed prospects missing a common test get a club measurement before the final board. Not priced: spring "
        "trips and analyst time.", tag("J")]],
        size=8.8, space_after=0, name="Answer")

    # Left column: the problem and the findings.
    y0 = 1.58
    heading(slide, y0, "The problem and the objective", w=LEFT_COL_W)
    add_text(slide, LEFT, y0 + 0.21, LEFT_COL_W, 1.95, [
        [lead("Question."), "Where should the club add college scouting attention? The client is a contender "
         "that picks late in every round (slots 20 to 32 within each round), a profile, not a named club. "
         "Objective: put each added scout-day where it adds the most information about players in that range.",
         tag("J")],
        [lead("Data and its limits."), "8,968 Combine and pro-day records, 2000-26 (2021 holds pro-day results). "
         "They cover recorded participants, not every draftable player, and hold no scouting spend, current "
         "coverage, roster needs, contracts or careers. Draft selection and draft position are club choices: they do not "
         "measure NFL performance, career value or scouting efficiency, and the drafting team shows a selection, "
         "not how much anyone scouted.", tag("E"), " Assumptions bridge the gaps: extra attention can change "
         "what the club knows (A-05), a day costs the same in every group (A-06), patterns carry over to the next "
         "drafts (A-02). Roster needs stay with the GM: the split follows pick volume, not need.", tag("A")],
    ], size=BODY, space_after=3, name="Problem text")

    y1 = y0 + 2.02
    heading(slide, y1, "Findings", w=LEFT_COL_W)
    add_text(slide, LEFT, y1 + 0.21, LEFT_COL_W, 3.2, [
        [lead("1  The supplied file codes 195 records of drafted players as undrafted."), "The draft fields were "
         "rebuilt from public records (matched on year, name and school; raw values kept). Without the fix the 2026 drafted rate is 11.7 points too low (n 317). A check against draft pages found 0 "
         "errors in 37 corrections (95% upper bound 9%; 24% weighted by stratum). DNP stays \"result not "
         "available\": never zero, no player dropped for it; 5 rows leave the models (duplicate or "
         "implausible body data).", tag("E")],
        [lead("2  Recent picks in your range more often miss a common test"), "(figure; post hoc split). In "
         "2022-26, 38.5% [33.9, 43.4] of 400 such picks lack at least one recorded 40-yd dash, vertical jump or "
         "broad jump, against 23.6% [19.7, 28.1] of 385 in 2017-21. The rise covers the whole field (43.3% "
         "[40.9, 45.8] of 1,572 participants in 2022-26). Without one of these results, the file separates "
         "drafted from undrafted participants only about half as far above a coin flip (AUC 0.618 [0.571, 0.662], "
         "n 681, vs 0.745 [0.708, 0.782], n 891).",
         tag("E"), " The file does not say why; a change in what it records and in how tests are run both fit.",
         tag("J"), " A web check (AI first pass, sample re-checked by Tom) found every missing number in public reports "
         "for 7 of a random 40 such picks from 2025-26 (17.5% [8.7, 31.9]); for most, at least one was in no "
         "report it found.", tag("E")],
        [lead("3  No position ranking passed."), "No position group showed reliably more hidden "
         "information: the spread in separation between groups is 0.052 AUC, below the 0.106 set in advance; the backtest fails, and gradient boosting ranks the groups differently. Separation changed by -0.039 AUC (95% interval -0.072 to -0.007) from 2000-16 to "
         "2022-26; against two of five baseline periods the interval includes 0, so the drop is borderline.", tag("E")],
    ], size=BODY, space_after=3, name="Findings text")

    # Right column: figure and the days table.
    x = LEFT + LEFT_COL_W + COL_GAP
    add_text(slide, x, y0, RIGHT_COL_W, 0.2, [[("Picks in your range missing a common test", {"bold": True,
             "color": GREEN})]], size=8.5, space_after=0, name="Figure title")
    add_picture(slide, "es_missing_common_tests", x, y0 + 0.22, RIGHT_COL_W, "Figure")
    fig_h = RIGHT_COL_W * style.ES_FIGSIZE[1] / style.ES_FIGSIZE[0]
    add_text(slide, x, y0 + 0.26 + fig_h, RIGHT_COL_W, 0.55, [[
        "Share missing at least one of the three tests, by era, with 95% Wilson bands; dots and thin lines are "
        "single drafts with their intervals. Post hoc split, corrected draft fields.", tag("E")]], size=SMALL,
        color=INK2, space_after=0, name="Figure caption")

    yt = y0 + 0.86 + fig_h
    add_text(slide, x, yt, RIGHT_COL_W, 0.2, [[("Days per group and spring workload", {"bold": True,
             "color": GREEN})]], size=8.5, space_after=0, name="Table title")
    rows = [["Group", "Days [95%]", "Missing a test (post hoc)"],
            ["OL", "19 [16, 21]", "28 of 81, 35% [25, 45]"],
            ["DB", "18 [17, 21]", "26 of 81, 32% [23, 43]"],
            ["DL", "18 [16, 20]", "34 of 74, 46% [35, 57]"],
            ["WR", "15 [13, 17]", "18 of 55, 33% [22, 46]"],
            ["RB", "12 [9, 14]", "11 of 37, 30% [17, 46]"],
            ["TE", "9 [6, 12]", "13 of 29, 45% [28, 62]"],
            ["LB", "9 [6, 12]", "15 of 29, 52% [34, 69]"],
            ["QB", "0", "9 of 14, 64% [39, 84]"]]
    table = add_table(slide, x, yt + 0.22, [0.5, 0.85, RIGHT_COL_W - 1.35], rows, size=SMALL,
                      row_heights=[0.2] * len(rows), aligns={1: PP_ALIGN.RIGHT, 2: PP_ALIGN.RIGHT}, name="Days table")
    for row in table.table.rows:
        for cell in row.cells:
            cell.margin_top = cell.margin_bottom = Inches(0.01)
            cell.margin_left = cell.margin_right = Inches(0.05)
    add_text(slide, x, yt + 0.27 + 0.2 * len(rows), RIGHT_COL_W, 0.9, [[
        "Days: baseline split, 95% interval over 2,000 posterior draws of the group rates (rate uncertainty only); "
        "QB is below the minimum volume in 96.4% of draws. Missing: picks in your range, 2022-26, 95% Wilson "
        "interval; a workload, not a ranking.", tag("E")]], size=SMALL, color=INK2, space_after=0,
        name="Table caption")

    # Full width: recommendations and limitations.
    y2 = 7.04
    heading(slide, y2, "Recommendations")
    add_text(slide, LEFT, y2 + 0.21, CONTENT_W, 2.5, [
        [lead("1  Add 100 scout-days a year, split by the volume of picks in your range"), "(table). With no tested "
         "ranking, the plan assumes a day tells as much about a prospect in any group (A-13) and each extra day in a group "
         "is worth 90% of the one before (A-07), so days follow volume (set in advance).", tag("A"),
         " The top three hold in 10 of the 13 settings that could change them.", tag("E"), " With the fixed-term "
         "scout the plan only adds days, so current coverage stays as it is.", tag("J")],
        [lead("2  Run the days as a randomized pilot."), "Each June a random half of the listed school-years gets the "
         "days (about 41 of 82 per draft); control schools keep today's coverage. The day before the draft the club "
         "freezes its projected pick for each listed prospect next to a public consensus board; the outcome is how "
         "much closer the club lands than the board, treated against control. The signed rule ends the days after draft 1 if the estimate is not positive; after "
         "draft 2 it keeps them if the 80% interval is above 0, ends them if below, else runs draft 3, where only "
         "above 0 keeps them.", tag("J"), " In 4,200 simulated pilots per setting "
         "(within-school correlation 0.05, no carry-over) the rule wrongly keeps the days in 12.2% of no-gain cases "
         "and keeps them in 69.5% (65.3% to 73.9% for correlations 0 to 0.10) at a true gain of 0.15 SD; with no "
         "gain it stops after 1.91 drafts on average.", tag("E"), " Under assumed spreads of draft outcomes, 0.15 "
         "SD is about 1 draft slot at pick 26 (0.6 to 2.0).", tag("A")],
        [lead("3  Measure the gap before the final board."), "On lists built from the 2022-26 rosters, "
         "about 96 prospects per draft (82 to "
         "116) miss a common test; about 31 a year ended up as picks in your range.", tag("E"), " The analyst first "
         "counts which ones the club already measures; area scouts measure the rest at pro days and workouts, "
         "outside the 100 fall days, with a target of 90% before the final board.", tag("J")],
        [lead("4  Cost and dates."), "USD 45,700 to 94,400 a year for the 100 fall days with a fixed-term "
         "scout (spring trips and analyst time not included); a full role (75,700 to 169,400) only after "
         "the rule keeps the days.", tag("E, A"), " A 0.15 SD gain is worth up to about 0.11 (0.06 to 0.18 across "
         "assumed spreads and curves) of the club's own first-round pick per draft, an upper bound in pick value, not player "
         "value.", tag("A"), " First draw June 2027, end-only look June 2028, first keep decision June 2029; each "
         "May the analyst re-runs the pipeline, and dated triggers decide what moves.", tag("J")],
    ], size=BODY, space_after=3, name="Recommendations text")

    y3 = 9.79
    heading(slide, y3, "Limitations")
    add_text(slide, LEFT, y3 + 0.21, CONTENT_W, 0.7, [[
        "The findings are associations in recorded participants and differ by era and position group. The "
        "pilot scores the club's read of the draft, not player quality, so it does not show that the club drafts "
        "better players; it tests one dose, and scouts know which schools get the extra days. The split is a "
        "starting default: third and fourth place tie in 49 of 96 grid scenarios. A pilot result after the 2028 or "
        "2029 draft, the club's coverage log or a change in what the Combine records would change this "
        "recommendation.", tag("E, J")]], size=BODY, space_after=0, name="Limitations text")

    add_text(slide, LEFT, 10.62, CONTENT_W, 0.2, [[
        ("E", {"bold": True, "color": GREEN}), " evidence   ", ("A", {"bold": True, "color": GREEN}),
        " assumption   ", ("J", {"bold": True, "color": GREEN}), " judgment.   Every number traces to a result "
        "table (number_manifest.csv). Code, methods, AI disclosure: README. References: page 2."]], size=7, color=MUTED, space_after=0, name="Footer")


def page_two(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_text(slide, LEFT, 0.5, CONTENT_W, 0.3, [[("References", {"bold": True})]], size=15, space_after=0,
             name="Title")
    paras = []
    for head, items in REFERENCES:
        paras.append([(head, {"bold": True, "color": GREEN, "size": 10})])
        paras.extend([[item] for item in items])
    add_text(slide, LEFT, 1.0, CONTENT_W, 8.5, paras, size=9, space_after=5, name="References")
    add_text(slide, LEFT, 10.6, CONTENT_W, 0.2,
             ["Matching, coverage and redistribution of every source: docs/logs/external_sources.md and the codebook "
              "section External sources."], size=7, color=MUTED, space_after=0, name="Footer")


def main():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(PAGE_W), Inches(PAGE_H)
    page_one(prs)
    page_two(prs)
    props = prs.core_properties
    props.title = "Executive summary: no position bet, measure what the file misses, and test the extra days"
    props.author = props.last_modified_by = "Team AlphaHawk"
    props.subject = "STHM Sport Analytics Competition 2026"
    props.keywords = props.comments = props.category = ""
    props.revision = 1
    props.created = props.modified = FIXED_TIME
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    normalize_zip(OUT)
    print(f"{OUT.relative_to(DELIVERABLES_DIR.parent)}: {len(prs.slides)} pages")


if __name__ == "__main__":
    main()
