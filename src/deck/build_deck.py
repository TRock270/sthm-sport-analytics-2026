"""Deck build (Phase 6): the presentation from storyline v1.4, as an editable .pptx.

Not part of run_all.py: it builds a deliverable from finished outputs and needs python-pptx (requirements.txt,
"deliverables"). The main slides compute no number. Slide text follows the "On the slide" parts of
deliverables/presentation/storyline.md; the speaker notes are read from the same file (the talk, the 10:00 cut, the
speaker notes and the sources line of each slide), so the notes cannot drift from the storyline. Figures come from
step 28 (outputs/figures) and are placed at their drawn size, so 14 pt on a figure stays 14 pt on the slide.
The 15 appendix slides read their values from outputs/tables at build time (selection, rounding, and a few row
means or counts named in the code); the DNP shares on App 3 are counted from the analysis-ready file and the codebook
excerpt on App 14 is read from docs/data/codebook_spec.csv. Every number on a main slide is checked against its
table by the number trace:

    python src/deck/build_deck.py
    python -I src/validation/number_trace.py --source deliverables/presentation/storyline.md \
        deliverables/presentation/STHM2026_AlphaHawk_Presentation.pptx

Design (Tom, D-085 item 9): neutral layout in light green and dark gray, Arial; colors from src/viz/style.py.
Counted slides S1 to S10 carry their number in the footer; title, references and appendix are not counted.
The file is byte-identical on a rebuild (fixed document properties and zip timestamps), and the same under the
conda interpreter used for run_all.py and under .venv (python-pptx 1.0.2, lxml 6.1.0 and 6.1.3; checked 2026-11-07).
"""

import io
import math
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

from src.utils import config as cfg  # noqa: E402
from src.utils.paths import (DELIVERABLES_DIR, DOCS_DIR, FIGURES_DIR, PROCESSED_DIR, REFERENCE_DIR,  # noqa: E402
                             TABLES_DIR)
from src.viz import style  # noqa: E402

STORYLINE = DELIVERABLES_DIR / "presentation" / "storyline.md"
OUT = DELIVERABLES_DIR / "presentation" / "STHM2026_AlphaHawk_Presentation.pptx"
FIXED_TIME = datetime(2026, 11, 17, 17, 0, 0)  # event start; keeps the file byte-identical on a rebuild

SLIDE_W, SLIDE_H = 13.333, 7.5
LEFT = 0.6
RIGHT = SLIDE_W - 0.6
CONTENT_W = RIGHT - LEFT
TOP = 1.45  # first content line under a two-line title
FONT = "Arial"
WHITE = "#ffffff"
ZEBRA = "#f4f6f5"
HEADER_FILL = "#e9ecea"
INK, INK2, MUTED, GREEN = style.INK, style.INK_SECONDARY, style.INK_MUTED, style.GREEN
TINT, GRAY_DARK = style.LIGHT_GREEN_TINT, style.GRAY_DARK
BODY = 14
SMALL = 12
TAG_SIZE = 11


# ---------------------------------------------------------------- helpers


def rgb(hex_color):
    return RGBColor.from_string(hex_color.lstrip("#"))


def tag(text):
    """The evidence tag after a claim block: E evidence, A assumption, J judgment."""
    return (f"  [{text}]", {"size": TAG_SIZE, "color": GREEN})


def label(text):
    return (f"{text}  ", {"color": GREEN})


def add_text(slide, x, y, w, h, paras, size=BODY, color=INK, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT,
             space_after=6, line_spacing=1.0, name=None):
    """A text box; paras is a list of paragraphs, each a string or a list of runs (text, options)."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.vertical_anchor = anchor
    for index, para in enumerate(paras):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.space_after = Pt(space_after)
        paragraph.line_spacing = line_spacing
        for run_spec in [para] if isinstance(para, (str, tuple)) else para:
            text, options = (run_spec, {}) if isinstance(run_spec, str) else run_spec
            run = paragraph.add_run()
            run.text = text
            font = run.font
            font.name = FONT
            font.size = Pt(options.get("size", size))
            font.bold = options.get("bold", False)
            font.italic = options.get("italic", False)
            font.color.rgb = rgb(options.get("color", color))
    if name:
        box.name = name
    return box


def add_box(slide, x, y, w, h, fill=TINT, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.05, name=None):
    box = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    box.fill.solid()
    box.fill.fore_color.rgb = rgb(fill)
    box.line.fill.background()
    box.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        box.adjustments[0] = radius
    if name:
        box.name = name
    return box


def add_table(slide, x, y, col_widths, rows, size=BODY, row_heights=None, fills=None, colors=None, bold=None,
              aligns=None, name=None):
    """A native table; rows[0] is the header. fills/colors/bold map (row, col) to cell styles."""
    fills, colors, bold, aligns = fills or {}, colors or {}, bold or {}, aligns or {}
    row_heights = row_heights or [0.45] * len(rows)
    shape = slide.shapes.add_table(len(rows), len(col_widths), Inches(x), Inches(y), Inches(sum(col_widths)),
                                   Inches(sum(row_heights)))
    table = shape.table
    table.first_row = False
    table.horz_banding = False
    for j, width in enumerate(col_widths):
        table.columns[j].width = Inches(width)
    for i, height in enumerate(row_heights):
        table.rows[i].height = Inches(height)
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            cell = table.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.1)
            cell.margin_top = cell.margin_bottom = Inches(0.05)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            default_fill = HEADER_FILL if i == 0 else (WHITE if i % 2 else ZEBRA)
            cell.fill.fore_color.rgb = rgb(fills.get((i, j), default_fill))
            frame = cell.text_frame
            frame.word_wrap = True
            paragraph = frame.paragraphs[0]
            paragraph.alignment = aligns.get(j, PP_ALIGN.LEFT)
            runs = [value] if isinstance(value, (str, tuple)) else value
            for run_spec in runs:
                text, options = (run_spec, {}) if isinstance(run_spec, str) else run_spec
                run = paragraph.add_run()
                run.text = text
                run.font.name = FONT
                run.font.size = Pt(options.get("size", size))
                run.font.bold = options.get("bold", bold.get((i, j), i == 0))
                run.font.color.rgb = rgb(options.get("color", colors.get((i, j), INK)))
    if name:
        shape.name = name
    return shape


def add_picture(slide, stem, x, y, w, name):
    picture = slide.shapes.add_picture(str(FIGURES_DIR / f"{stem}.png"), Inches(x), Inches(y), width=Inches(w))
    picture.name = name
    return picture


def add_title(slide, text, size=24):
    add_text(slide, LEFT, 0.38, CONTENT_W, 0.95, [[(text, {"bold": True})]], size=size, anchor=MSO_ANCHOR.TOP,
             space_after=0, line_spacing=0.95, name="Title")


def add_footer(slide, number=None):
    add_text(slide, LEFT, 7.05, 8.0, 0.25,
             [[("E", {"bold": True, "color": GREEN}), " evidence   ", ("A", {"bold": True, "color": GREEN}),
               " assumption   ", ("J", {"bold": True, "color": GREEN}), " judgment   Sources in the speaker notes"]],
             size=10, color=MUTED, space_after=0, name="Footer")
    if number is not None:
        add_text(slide, RIGHT - 1.5, 7.05, 1.5, 0.25, [str(number)], size=10, color=MUTED, align=PP_ALIGN.RIGHT,
                 space_after=0, name="Slide number")


def storyline_notes(path=STORYLINE):
    """Talk, 10:00 cut, speaker notes, talk-only points and sources per S<n>, read from the storyline."""
    keys = [("talk", "Say (draft"), ("cut", "10:00 cut ("), ("notes", "Speaker notes (not on the slide):"),
            ("talk_only", "In the talk only:"), ("sources", "Numbers and sources:")]
    sections, current = {}, None
    for line in Path(path).read_text().splitlines():
        head = re.match(r"## (S\d+)\.", line)
        if head:
            current = head.group(1)
            sections[current] = {}
            continue
        if line.startswith("## "):
            current = None
            continue
        if current is None:
            continue
        for key, prefix in keys:
            if line.startswith(prefix):
                body = line.split("):", 1)[1] if prefix.endswith("(") or prefix.startswith("Say") else line.split(":", 1)[1]
                sections[current][key] = body.strip().strip('"')
    return sections


def set_notes(slide, parts, chart_values=None):
    blocks = [f"Talk (full version): {parts['talk']}"]
    if "cut" in parts:
        blocks.append(f"10:00 cut: {parts['cut']}")
    if "notes" in parts:
        blocks.append(f"Speaker notes: {parts['notes']}")
    if "talk_only" in parts:
        blocks.append(f"In the talk only: {parts['talk_only']}")
    if chart_values:
        blocks.append(f"Chart (values printed on the figure): {chart_values}")
    blocks.append(f"Sources: {parts['sources']}")
    slide.notes_slide.notes_text_frame.text = "\n\n".join(blocks)


def new_slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])  # blank layout


# ---------------------------------------------------------------- slides


def title_slide(prs):
    slide = new_slide(prs)
    add_box(slide, 0, 0, SLIDE_W, SLIDE_H, fill=INK, shape=MSO_SHAPE.RECTANGLE, name="Background")
    add_text(slide, 0.8, 1.0, 11.5, 0.4, ["4th STHM Sport Analytics Competition 2026  |  Graduate division"],
             size=16, color=TINT, name="Event")
    add_text(slide, 0.8, 2.1, 11.6, 2.0,
             [[("No position bet: measure what the file misses, and test the extra days", {"bold": True})]],
             size=40, color=WHITE, line_spacing=0.95, name="Thesis")
    add_text(slide, 0.8, 4.35, 11.0, 1.0,
             ["Where to add college scouting attention for a club that picks late in every round. "
              "A recommendation to the general manager and the director of college scouting."],
             size=20, color="#c3c9c5", name="Subtitle")
    add_text(slide, 0.8, 6.3, 11.5, 0.4, ["Team AlphaHawk  |  Lehigh University  |  Alter Hall, Temple University  |  November 17, 2026"],
             size=14, color=TINT, name="Byline")
    slide.notes_slide.notes_text_frame.text = (
        "Title slide, not counted. Thesis line chosen by Tom (D-085 decision 1). Counted slides: 10 of 12.")


def s1(prs, notes):
    slide = new_slide(prs)
    add_title(slide, "Add 100 scout-days a year as a randomized pilot, and measure the prospects the public file "
                     "cannot")
    card_w, card_h, gap = 5.9, 2.85, CONTENT_W - 2 * 5.9
    for k, (head, big, big_label, body, tags) in enumerate([
        ("1  Test the days", "100", "additional scout-days a year",
         "They go to a random half of the listed school-years. A rule signed before the first draw ends them after "
         "one draft if nothing shows, and keeps or ends them after two or three drafts.", "J; error rates E on slide 8"),
        ("2  Measure the gap", "96", "prospects per draft (82 to 116) are missing a recorded 40-yd dash, vertical "
         "jump or broad jump",
         "On lists built from the 2022-26 rosters. About 31 a year ended up as picks in your range "
         "(154 picks over 2022-26). The analyst first counts how many the club already has; area scouts measure "
         "the rest before the final board.", "E for the counts, J for the action"),
    ]):
        x = LEFT + k * (card_w + gap)
        add_box(slide, x, TOP + 0.05, card_w, card_h, name=f"Card {k + 1}")
        add_text(slide, x + 0.25, TOP + 0.2, card_w - 0.5, 0.35, [[(head, {"bold": True, "color": GREEN})]],
                 size=18, name=f"Card {k + 1} head")
        add_text(slide, x + 0.25, TOP + 0.62, 1.25, 0.75, [[(big, {"bold": True})]], size=40, name=f"Card {k + 1} number")
        add_text(slide, x + 1.55, TOP + 0.68, card_w - 1.8, 0.75, [big_label], size=BODY, color=INK2,
                 name=f"Card {k + 1} number label")
        add_text(slide, x + 0.25, TOP + 1.5, card_w - 0.5, 1.35, [[body, tag(tags)]], size=BODY,
                 name=f"Card {k + 1} body")
    y = TOP + card_h + 0.3
    add_text(slide, LEFT, y, CONTENT_W, 0.85,
             [[label("Where"), "Not on one position, because the tests could not detect one that hides more. The days go to "
               "prospects in your range at a random half of school-years, so the club can test what they are "
               "worth; the spring measurements go to the prospects the file cannot measure. The split by position "
               "is on slide 6.", tag("J")]], name="Where line")
    add_text(slide, LEFT, y + 0.95, CONTENT_W, 0.85,
             [[label("Cost"), "USD 45,700 to 94,400 a year with a fixed-term scout who only adds days (25,700 to "
               "44,400 of it travel, lodging, meals; spring trips and analyst time not included). With no true gain the rule stops after 1.91 drafts on average "
               "(simulated, slide 8).", tag("E, A")]],
             name="Cost line")
    add_text(slide, LEFT, y + 1.85, CONTENT_W, 0.35,
             [[label("Dates"), "First draw June 2027; first end-only look June 2028; first keep decision June 2029.",
               tag("J")]], name="Dates line")
    add_footer(slide, 1)
    set_notes(slide, notes["S1"])


def s2(prs, notes):
    slide = new_slide(prs)
    add_title(slide, "The question is where one more scout-day tells you something the public record does not")
    add_box(slide, LEFT, TOP + 0.05, 5.8, 3.05, name="Client card")
    add_text(slide, LEFT + 0.25, TOP + 0.25, 5.3, 2.8, [
        [label("Client"), "A contender that picks late in every round (slots 20 to 32 within each round). A "
         "profile, no named club.", tag("J")],
        [label("Objective"), "Put each added scout-day where it adds the most information per day for players in "
         "that range. No ranking of information per day passed, so the days follow volume (slides 5, 6) and the "
         "pilot measures what they are worth (slides 7, 8).",
         tag("J")],
        [label("Unit"), "One additional scout-day.", tag("J")],
    ], space_after=10, name="Client text")
    add_text(slide, 6.75, TOP + 0.1, RIGHT - 6.75, 3.1, [
        [label("Data"), "8,968 Combine and pro-day records, 2000-26 (2021 = pro days). Not in the data: scouting "
         "spend, current coverage, roster needs, contracts, careers. Named assumptions bridge each gap: extra "
         "attention can change what the club knows (A-05), cost per day (A-06), patterns carry over to the next "
         "drafts (A-02).", tag("E, A")],
        [label("Today"), "What your department spends and where it scouts is not in the data, so the plan never "
         "cuts current coverage. It only adds days, and it counts what the club already measures before it "
         "measures more.", tag("E, J")],
    ], space_after=10, name="Data text")
    y = TOP + 3.4
    add_text(slide, LEFT, y, CONTENT_W, 0.3, [[("Approach", {"bold": True, "color": GREEN}), tag("J")]],
             name="Approach label")
    steps = ["Rebuild the data", "Test where the record says least, with rules fixed in advance and checked out "
             "of sample", "Allocate the days", "Design the test that answers what the data cannot"]
    step_w, step_gap = 2.9, (CONTENT_W - 4 * 2.9) / 3
    for k, step in enumerate(steps):
        x = LEFT + k * (step_w + step_gap)
        add_box(slide, x, y + 0.4, step_w, 1.05, fill=ZEBRA, name=f"Step {k + 1}")
        add_text(slide, x + 0.15, y + 0.5, 0.45, 0.6, [[(str(k + 1), {"bold": True, "color": GREEN})]], size=26,
                 name=f"Step {k + 1} number")
        add_text(slide, x + 0.6, y + 0.5, step_w - 0.75, 0.9, [step], size=13, anchor=MSO_ANCHOR.MIDDLE,
                 name=f"Step {k + 1} text")
    add_text(slide, LEFT, y + 1.65, CONTENT_W, 0.6,
             [["Draft selection and draft position are organizational outcomes (club choices). They do not directly "
               "measure NFL performance, career value or scouting efficiency, and the drafting team shows a "
               "selection, not how much anyone scouted or spent.", tag("E")]],
             size=SMALL, color=INK2, name="Caveat line")
    add_footer(slide, 2)
    set_notes(slide, notes["S2"])


def s3(prs, notes):
    slide = new_slide(prs)
    add_title(slide, "The supplied file codes 195 drafted players as undrafted, so the draft fields were rebuilt first")
    add_picture(slide, "deck_s3_drafted_rate", LEFT, TOP + 0.05, 7.8, "Chart drafted rate")
    x, w = 8.65, RIGHT - 8.65
    add_box(slide, x, TOP + 0.1, w, 1.05, name="Example card")
    add_text(slide, x + 0.2, TOP + 0.2, w - 0.4, 0.9,
             [["Example: the 11th pick of the 2024 draft is coded undrafted in the supplied file.", tag("E")]],
             anchor=MSO_ANCHOR.MIDDLE, name="Example")
    add_text(slide, x, TOP + 1.4, w, 4.2, [
        [label("Method"), "Matched on year, name and school to public draft records; 195 records corrected from "
         "undrafted to drafted; 11 picks copied from a namesake fixed, 8 of them set to undrafted; every raw value "
         "kept.", tag("E")],
        [label("Check"), "0 errors in 37 corrections checked against pinned draft pages; 95% upper bound 9% (24% when weighted to the "
         "strata).", tag("E")],
        [label("Missing values"), "DNP stays \"result not available\", never zero, and no player is dropped for "
         "a DNP. 5 rows excluded (1 duplicate, 4 implausible body data).", tag("E")],
    ], space_after=12, name="Method text")
    add_footer(slide, 3)
    set_notes(slide, notes["S3"], chart_values="drafted share of recorded participants per year, supplied coding "
              "vs corrected; gap 6.5 points in 2021, 10.0 in 2023, 11.7 in 2026; 317 to 464 records a year; net "
              "gap from 195 records corrected to drafted and 8 to undrafted.")


def s4(prs, notes):
    slide = new_slide(prs)
    add_title(slide, "Two in five recent picks in your range are missing at least one of the three common Combine "
                     "tests")
    add_picture(slide, "deck_s4_missing_common_tests", LEFT, TOP + 0.05, 7.8, "Chart missing tests")
    x, w = 8.65, RIGHT - 8.65
    add_text(slide, x, TOP + 0.05, w, 0.7, [[("0.48", {"bold": True, "color": GREEN})]], size=40, name="Callout")
    add_text(slide, x, TOP + 0.8, w, 1.6,
             [["In 2022-26 the file tells drafted from undrafted participants apart only about half as well when "
               "they miss one of these tests: their distance above a coin flip is 0.48 times that of participants "
               "with all three (post hoc split, corrected draft fields).", tag("E")]], name="Side note")
    add_text(slide, x, TOP + 2.45, w, 0.9,
             [["AUC (0.5 = coin flip, 1.0 = perfect separation): 0.618 [0.571, 0.662] without these results (n "
               "681) vs 0.745 [0.708, 0.782] with them (n 891)."]], size=11, color=INK2, name="AUC small type")
    add_text(slide, x, TOP + 3.45, w, 2.1,
             [["The flag is a fact about the file, not a verdict on the player. The data does not say why a result "
               "is missing. A web check (AI first pass, 8 rows re-checked by Tom) of a random 40 of the 78 such picks from 2025-26 found every missing number "
               "in a public "
               "pro-day or Combine report for 7 (17.5% [8.7, 31.9]), so for most such picks at least one missing number "
               "was in no public report the check found; at least one was found for 14 (35.0% [22.1, 50.5]).", tag("E, J")]],
             size=SMALL, color=INK2, name="Footnote")
    add_text(slide, LEFT, TOP + 4.75, 7.8, 0.45,
             [["Post hoc: the split by missing common tests came after the tests set in advance (slide 5); corrected "
               "draft fields.", tag("E")]], size=SMALL, color=INK2, name="Post hoc note")
    add_footer(slide, 4)
    set_notes(slide, notes["S4"], chart_values="share of client-range picks missing a recorded 40-yd dash, vertical "
              "jump or broad jump, by era with 95% Wilson intervals: 2000-16 22.2% [20.0, 24.6] of 1,292; 2017-21 "
              "23.6% [19.7, 28.1] of 385; 2022-26 38.5% [33.9, 43.4] of 400; single drafts as light dots.")


def s5(prs, notes):
    slide = new_slide(prs)
    add_title(slide, "Whether one position hides more from the Combine was tested in advance; no ranking passed, so "
                     "no position bet")
    verdict_style = {"holds": (GREEN, WHITE), "borderline": (TINT, INK), "fails": (GRAY_DARK, WHITE)}
    rows = [
        ["Claim", "Check", "Result", "Verdict"],
        ["More missing results in your range (post hoc)", "Both draft fields, 95% Wilson intervals",
         "38.5% of 400 vs 23.6% of 385 picks; intervals do not overlap (slide 4)", "holds"],
        ["The record separates worse in 2022-26", "Five baseline periods, two more models, blind replication",
         "-0.039 [-0.072, -0.007] vs 2000-16; the interval includes 0 for two of five baselines", "borderline"],
        ["One position hides more (fog ranking)", "Three tests set in advance",
         "Spread 0.052, below the 0.106 needed; the backtest and the second model fail too", "fails"],
        ["Top three groups for the days", "13 settings that could change them (slide 6)", "Same top three in 10",
         "holds"],
    ]
    fills, colors, bold = {}, {}, {}
    for i, row in enumerate(rows[1:], start=1):
        fills[(i, 3)], colors[(i, 3)] = verdict_style[row[3]]
        bold[(i, 3)] = True
    add_table(slide, LEFT, TOP + 0.1, [3.4, 3.5, 3.85, 1.38], rows, size=BODY, row_heights=[0.45] + [0.85] * 4,
              fills=fills, colors=colors, bold=bold, aligns={3: PP_ALIGN.CENTER}, name="Scorecard")
    add_text(slide, LEFT, TOP + 4.0, CONTENT_W, 0.3,
             [["Every verdict is evidence from the analysis data or a blind replication.", tag("E")]], size=SMALL,
             color=INK2, name="Tag line")
    add_text(slide, LEFT, TOP + 4.5, CONTENT_W, 0.8,
             [["Thresholds for the era change and the fog ranking were fixed in the method spec before the results; "
               "the missing-results split came after them (post hoc). Intervals are 95%, fixed-score "
               "bootstrap; refit intervals in App 5. Failing is reported on the slide, not in the appendix. Details: "
               "App 5 (era change), App 7 (backtest), App 8 (second model, stability).", tag("E, J")]],
             size=SMALL, color=INK2, name="Footer line")
    add_footer(slide, 5)
    set_notes(slide, notes["S5"])


def s6(prs, notes):
    slide = new_slide(prs)
    add_title(slide, "Without a tested ranking, the days follow your range's volume, and the top three hold in 10 of "
                     "the 13 settings that could change them")
    add_picture(slide, "deck_s6_scout_days", LEFT, TOP + 0.05, 7.8, "Chart scout-days")
    add_text(slide, LEFT, TOP + 4.75, 7.8, 0.6,
             [[label("Rule"), "Each extra day in a group is worth 90% of the one before; a proportional split without "
               "this number gives the same top three (App 9).", tag("A, E")]], size=12, name="Rule line")
    x, w = 8.65, RIGHT - 8.65
    add_text(slide, x, TOP + 0.05, w, 1.55, [
        [label("Stability"), "Same top three in 10 of the 13 settings that could change them; the other 12 cannot "
         "by construction. Third and fourth place tie in 49 of 96 grid scenarios (App 9).", tag("E")],
        [label("QB"), "Below the minimum volume in 96.4% of 2,000 draws: no added days, but QBs in your range "
         "missing a test get the spring measurement.", tag("E, J")],
    ], size=12, space_after=6, name="Side text")
    add_text(slide, x, TOP + 1.7, w, 0.95,
             [[("Spring workload (post hoc): ", {"bold": True, "color": GREEN}),
               "picks in your range missing a common test, 2022-26. Workload, not a ranking. The split sets each "
               "group's days; the draw on slide 7 picks the school-years.", tag("E, J")]],
             size=12, name="Workload caption")
    # Counts and Wilson intervals as in takers_share.csv (position_2022-2026, post hoc, D-038); traced by the manifest.
    rows = [["Group", "Days", "Missing", "Share [95%]"],
            ["OL", "19", "28 of 81", "35% [25, 45]"],
            ["DB", "18", "26 of 81", "32% [23, 43]"],
            ["DL", "18", "34 of 74", "46% [35, 57]"],
            ["WR", "15", "18 of 55", "33% [22, 46]"],
            ["RB", "12", "11 of 37", "30% [17, 46]"],
            ["TE", "9", "13 of 29", "45% [28, 62]"],
            ["LB", "9", "15 of 29", "52% [34, 69]"],
            ["QB", "0", "9 of 14", "64% [39, 84]"]]
    add_table(slide, x, TOP + 2.7, [0.75, 0.65, 1.1, 1.58], rows, size=12, row_heights=[0.32] + [0.3] * 8,
              aligns={1: PP_ALIGN.RIGHT, 2: PP_ALIGN.RIGHT, 3: PP_ALIGN.RIGHT}, name="Workload table")
    add_footer(slide, 6)
    set_notes(slide, notes["S6"], chart_values="days per group with 95% posterior intervals over 2,000 draws: OL "
              "19 [16, 21], DB 18 [17, 21], DL 18 [16, 20], WR 15 [13, 17], RB 12 [9, 14], TE 9 [6, 12], LB 9 "
              "[6, 12], QB 0.")


def s7(prs, notes):
    slide = new_slide(prs)
    add_title(slide, "A random half of your listed school-years gets the extra days, so the club can test whether "
                     "they sharpen its read of the draft")
    steps = [
        ("May to July", ["The list: about 231 draftable prospects in about 82 school-years per draft; each group's days come from the slide 6 split.",
                         tag("E, simulated on 2022-26 rosters; J for the split")]),
        ("Before fall visits", ["Group by school, block by list size and area-scout region, draw half with a "
                                "stored seed.",
                                tag("J")]),
        ("August to November", ["The fixed-term scout visits the treated school-years, about 41 per draft at 2.45 "
                                "days each.", tag("E, simulated")]),
        ("Day before the draft", ["Freeze the club's projected pick for every listed prospect, next to a published "
                                  "consensus board.", tag("J")]),
        ("After the draft", ["Compare the treated and control halves on the club's edge over the public board "
                             "(how close each projected pick came to the actual pick).", tag("J")]),
    ]
    step_w = 2.3
    step_gap = (CONTENT_W - 5 * step_w) / 4
    for k, (head, body) in enumerate(steps):
        x = LEFT + k * (step_w + step_gap)
        add_box(slide, x, TOP + 0.05, step_w, 2.3, fill=TINT if k in (2, 4) else ZEBRA, name=f"Flow {k + 1}")
        add_text(slide, x + 0.15, TOP + 0.15, step_w - 0.3, 0.35,
                 [[(f"{k + 1}  {head}", {"bold": True, "color": GREEN})]], size=13, name=f"Flow {k + 1} head")
        add_text(slide, x + 0.15, TOP + 0.55, step_w - 0.3, 1.75, [body], size=13, name=f"Flow {k + 1} text")
        if k < 4:
            arrow = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + step_w + 0.02), Inches(TOP + 1.05),
                                           Inches(step_gap - 0.04), Inches(0.3))
            arrow.fill.solid()
            arrow.fill.fore_color.rgb = rgb(GREEN)
            arrow.line.fill.background()
            arrow.name = f"Arrow {k + 1}"
    add_text(slide, LEFT, TOP + 2.55, CONTENT_W, 0.35,
             [[("What the pilot scores, in order", {"bold": True, "color": GREEN}), tag("J")]], size=14, name="Score label")
    score = [("After draft 1", "Did the grades of treated prospects change? The first link: extra day, grade, "
                               "board, call."),
             ("Every draft: primary outcome", "The club's edge over the public board, one read behind the draft-day "
                                              "call at your pick: trade up, trade down or wait."),
             ("Later", "The grade audit compares first grades with playing time, because player quality takes "
                       "seasons to show.")]
    col_w = (CONTENT_W - 2 * 0.25) / 3
    for k, (head, body) in enumerate(score):
        x = LEFT + k * (col_w + 0.25)
        add_box(slide, x, TOP + 2.95, col_w, 1.35, fill=TINT if k == 1 else ZEBRA, name=f"Score {k + 1}")
        add_text(slide, x + 0.15, TOP + 3.03, col_w - 0.3, 0.3, [[(f"{k + 1}  {head}", {"bold": True, "color": GREEN})]],
                 size=13, name=f"Score {k + 1} head")
        add_text(slide, x + 0.15, TOP + 3.38, col_w - 0.3, 0.9, [body], size=13, name=f"Score {k + 1} text")
    add_text(slide, LEFT, TOP + 4.5, CONTENT_W, 1.0, [
        [label("Limit"), "The pilot does not show that the club drafts better players.", tag("J")],
        [label("Protocol"), "Control prospects are never scouted less than today, and a riser at a control school "
         "can get any regular coverage; only the 100 additional days follow the draw.", tag("J")],
    ], size=13, space_after=6, name="Limit and protocol")
    add_footer(slide, 7)
    set_notes(slide, notes["S7"])


def s8(prs, notes):
    slide = new_slide(prs)
    add_title(slide, "The rule ends the days after one draft in half of the no-gain cases and wrongly keeps them in "
                     "12%")
    rows = [["True gain", "Days kept", "Ended after draft\u00a01", "Expected drafts"],
            ["none", "12.2%", "49.9%", "1.91"],
            ["0.15 SD", "69.5%", "15.2%", "2.14"],
            ["0.25 SD", "94.0%", "4.0%", "2.05"]]
    right = {j: PP_ALIGN.RIGHT for j in (1, 2, 3)}
    add_table(slide, LEFT, TOP + 0.1, [1.6, 1.5, 2.0, 1.7], rows, size=16, row_heights=[0.5, 0.55, 0.55, 0.55],
              fills={(1, 1): TINT}, bold={(1, 1): True}, aligns=right, name="Error table")
    add_text(slide, LEFT, TOP + 2.4, 6.8, 1.3,
             [["4,200 simulated pilots per row on the real 2022-26 rosters, within-school-year correlation 0.05, "
               "Monte Carlo SE of the keep share under 1 point. Assumed: the same gain for every treated prospect and "
               "no carry-over to control prospects; carry-over is not simulated and would lower the power (App 11).",
               tag("E, A")]],
             size=SMALL, color=INK2, name="Table footnote")
    add_box(slide, LEFT, TOP + 3.85, 6.8, 1.45, fill=ZEBRA, name="Rule card")
    add_text(slide, LEFT + 0.2, TOP + 3.98, 6.4, 1.25,
             [[label("Rule"), "After draft 1, end if the estimate is not positive. After draft 2, keep if the "
               "80% interval is above 0, end if it is below, run a third draft if it includes 0; after draft 3, "
               "keep only if the interval is above 0.", tag("J")]],
             name="Rule line")
    x, w = 7.85, RIGHT - 7.85
    add_text(slide, x, TOP + 0.1, w, 5.3, [
        [label("Scale"), "Under an assumed spread of the public board's error (App 10), 0.15 SD is about 1 draft "
         "slot at the club's pick 26 (0.6 to 2.0 across the assumed spreads) and about 6 at its pick 122 (2.8 to "
         "9.5).", tag("E, A")],
        [label("Value"), "At 0.15 SD a gain is worth at most about 0.11 of the club's own first-round pick per draft "
         "(0.06 to 0.18 across the assumed spreads; an upper bound in draft-pick value, not player value).",
         tag("E, A")],
        [label("Risk"), "A wrong keep costs up to USD 94,400 a year, or up to 169,400 as a full role after a keep decision, "
         "and the annual review can reverse it. A null result never cuts any group below its current coverage.",
         tag("E, J")],
    ], space_after=14, name="Side text")
    add_footer(slide, 8)
    set_notes(slide, notes["S8"])


def s9(prs, notes):
    slide = new_slide(prs)
    add_title(slide, "Four things this plan cannot tell you, and what the club should collect to close them")
    rows = [
        ["What is not known", "What it means for the plan", "What to collect"],
        [["Where you already scout and what it costs: not in the data.", tag("E")],
         ["The plan never cuts a group; it only adds.", tag("J")],
         ["The coverage log and actual costs.", tag("J")]],
        [["Whether drafted players became good players: draft position is an organizational outcome, not a measure "
          "of NFL performance, and the career check could not decide.", tag("E")],
         ["The pilot scores the market read.", tag("J")], ["Season outcomes of pilot prospects.", tag("J")]],
        [["Why a test result is missing: the file does not say. Possible reasons, none testable with this file: a "
          "change in what the file records, changes in how tests are run, more weight on film, interviews and "
          "medicals.", tag("E")],
         ["The flag is no verdict on talent.", tag("J")],
         ["The club's own pro-day and workout measurements.", tag("J")]],
        [["Whether patterns carry over: the file holds recorded Combine and pro-day participants, one season each, a "
          "subset of all draftable players, and 2021 is pro-day data. Changes since 2020 (the extra eligibility "
          "year, the one-time transfer rule, NIL, the 2024 realignment) are not tested here.", tag("E")],
         ["The plan re-runs every May with dated triggers.", tag("J")],
         ["The yearly file and the club's list.", tag("J")]],
    ]
    add_table(slide, LEFT, TOP + 0.1, [5.6, 3.4, 3.13], rows, size=BODY, row_heights=[0.45, 0.8, 1.05, 1.3, 1.05],
              name="Limitations table")
    add_text(slide, LEFT, TOP + 5.12, CONTENT_W, 0.4,
             [["The pilot tests one dose, and the scouts know which schools get the extra days. All information "
               "needs: App 13.", tag("A")]], size=SMALL, color=INK2, name="Footer line")
    add_footer(slide, 9)
    set_notes(slide, notes["S9"])


def s10(prs, notes):
    slide = new_slide(prs)
    add_title(slide, "Leadership signs three things now; the first end-only look is in June 2028 and the first keep "
                     "decision in June 2029")
    timeline = [
        ("Nov 2026", "GM approves the days and the fixed-term scout"),
        ("Nov 2026 to Apr 2027", "Analyst named, time log started, count of flagged prospects the club already "
                                 "measures, 2027 class measured at its pro days"),
        ("Jun to Jul 2027", "First draw (director signs)"),
        ("Aug to Nov 2027", "Pilot fall 1"),
        ("Jun 2028", "End-only look after draft 1"),
        ("Aug to Nov 2028", "Pilot fall 2"),
        ("Jun 2029", "Keep-or-end decision"),
        ("Jun 2030", "Only if a third draft is needed"),
    ]
    add_text(slide, LEFT, TOP, 5.6, 0.3, [[label("Timeline"), tag("J")]],
             name="Timeline label")
    y = TOP + 0.4
    # about 32 characters fit on one line at 12 pt; one line 0.36 in, each further line 0.155 in
    heights = [0.36 + 0.155 * (math.ceil(len(text) / 32) - 1) for _, text in timeline]
    span = sum(heights) + 0.02 * (len(heights) - 1)
    assert y + span < 5.55, "timeline runs into the ask band"
    line = slide.shapes.add_connector(1, Inches(LEFT + 0.08), Inches(y + 0.1), Inches(LEFT + 0.08),
                                      Inches(y + span - heights[-1] + 0.1))
    line.line.color.rgb = rgb(style.BASELINE)
    line.line.width = Pt(1.5)
    line.name = "Timeline line"
    for (date, text), height in zip(timeline, heights):
        dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(LEFT), Inches(y + 0.03), Inches(0.16), Inches(0.16))
        dot.fill.solid()
        dot.fill.fore_color.rgb = rgb(GREEN)
        dot.line.fill.background()
        add_text(slide, LEFT + 0.35, y, 1.95, height, [[(date, {"color": GREEN})]], size=12)
        add_text(slide, LEFT + 2.35, y, 3.35, height, [text], size=12)
        y += height + 0.02
    x, w = 6.6, RIGHT - 6.6
    add_text(slide, x, TOP, w, 3.95, [
        [label("Spring measurement"), "The analyst counts first; area scouts measure the rest at pro days and "
         "workouts the club already attends, outside the 100 fall days, so there is no budget line until the count "
         "is in. An extra trip day costs USD 257 to 444 in travel, lodging and meals.", tag("E, J")],
        [label("Three numbers to track"), "Days delivered against plan; the share of flagged prospects with a club "
         "measurement before the final board (target 90%); the club's edge over the public board, with the "
         "availability call next to it.", tag("J")],
        [label("Feasibility"), "On the past fall schedules, a route plan delivers about 81% (77% to 84%) of the "
         "planned days on site; 29% of treated school-years (21% to 39% across route draws) get no on-site day.",
         tag("E, A"), " So the June plan books whole days and rounds each treated school-year up to at least one; "
         "travel-only days are capped at 15% of the 100.", tag("J")],
        [label("Re-run"), "Every May the analyst re-runs the pipeline; dated triggers decide what moves (App 12).",
         tag("J")],
    ], size=13, space_after=8, name="Side text")
    add_box(slide, LEFT, 5.62, CONTENT_W, 1.3, fill=INK, radius=0.08, name="Ask band")
    add_text(slide, LEFT + 0.3, 5.74, CONTENT_W - 0.6, 0.6,
             [[("Today: ", {"bold": True, "color": TINT}),
               ("approve the 100 days and the fixed-term scout. Name the analyst who owns the log and the yearly "
                "re-run. Sign the decision rule before the first draw.", {"bold": True})]], size=17, color=WHITE, name="Ask")
    add_text(slide, LEFT + 0.3, 6.38, CONTENT_W - 0.6, 0.45,
             [["What would change the recommendation: a pilot result after the 2028 or 2029 draft, the club's "
               "coverage log, a change in what the Combine records.", ("  [J]", {"size": TAG_SIZE, "color": TINT})]],
             size=12, color="#c3c9c5", name="Ask small")
    add_footer(slide, 10)
    set_notes(slide, notes["S10"])


REFERENCES = [
    ("Data", [
        "NFL Combine Dataset (Isaak Sipple). NFL_Combine_Since_2000.xlsx, 8,968 records, 2000-2026. Supplied by the "
        "competition organizers.",
        "nflverse. draft_picks [data set; data from Pro-Football-Reference]. https://github.com/nflverse/nflverse-data "
        "(accessed November 2, 2026). Used to correct the supplied draft fields; derived columns only are shipped.",
        "Wikipedia contributors. \"<year> NFL draft\" articles, pinned revisions (accessed November 2026). Validation "
        "of 40 checked rows (37 of them recoded) only.",
        "CollegeFootballData.com (2026). College football data API: games, teams and venues. Accessed November 6, "
        "2026. Data provided by CollegeFootballData.com. Fall feasibility only.",
        "Public pro-day and Combine reports (school athletics pages, NFL.com, club pages, news reports). Web check "
        "of 40 picks (AI first pass, 8 rows re-checked by Tom); one URL per row in proday_check.csv.",
    ]),
    ("Research", [
        "Doyle, B. P., Stanelle, S. T., Riechman, S. E., & Mann, J. B. (2026). The NFL Scouting Combine explains "
        "within-position physical performance variance but is a poor predictor of draft outcomes. Journal of "
        "Strength and Conditioning Research. doi:10.1519/JSC.0000000000005654",
        "Langan, D., Higgins, J. P. T., Jackson, D., Bowden, J., Veroniki, A. A., Kontopantelis, E., Viechtbauer, "
        "W., & Simmonds, M. (2019). A comparison of heterogeneity variance estimators in simulated random-effects "
        "meta-analyses. Research Synthesis Methods, 10(1), 83-98. doi:10.1002/jrsm.1316. REML for the within-era "
        "pooling.",
        "Massey, C., & Thaler, R. H. (2013). The loser's curse: Decision making and market efficiency in the National "
        "Football League draft. Management Science, 59(7), 1479-1495. doi:10.1287/mnsc.1120.1657",
        "Pereles, Z. (2026, July 28). 2026 NFL Draft first-round pick contract tracker. CBS Sports (citing Spotrac). "
        "Context for the break-even only.",
        "Veroniki, A. A., Jackson, D., Viechtbauer, W., Bender, R., Bowden, J., Knapp, G., Kuss, O., Higgins, "
        "J. P. T., Langan, D., & Salanti, G. (2016). Methods to estimate the between-study variance and its "
        "uncertainty in meta-analysis. Research Synthesis Methods, 7(1), 55-79. doi:10.1002/jrsm.1164. Q-profile "
        "interval for the within-era pooling.",
    ]),
    ("Cost figures", [
        "General Services Administration (2026, September 10). Maximum per diem reimbursement rates for the "
        "Continental United States (CONUS). Federal Register, doc 2026-18439.",
        "Internal Revenue Service. Standard mileage rates. https://www.irs.gov/tax-professionals/standard-mileage-rates",
        "Bureau of Transportation Statistics (2025, July 15). First quarter 2025 average air fare decreases 1.2% from "
        "fourth quarter 2024.",
        "Stratton, N. (2018, May 4). 2018 NFL scouting salaries: Our survey breakdown. Succeed in Football.",
        "Bechta, J. (2011, April 12). Are NFL scouting departments underfunded? National Football Post.",
        "Rothstein, M. (2020, February 24). Life as an NFL scout: 3,000 nights in hotels, chain restaurants, lots of "
        "video. ESPN.",
    ]),
    ("College football changes (slide 9, dates only)", [
        "Christovich, A. (2020, August 21). NCAA fall sports DI athletes granted extra year of eligibility. Front "
        "Office Sports.",
        "Hosick, M. B. (2021, June 30). NCAA adopts interim name, image and likeness policy. NCAA.com.",
        "Kelley, K. (2024, June 30). College football realignment: Conference changes for 2024 take effect Monday. "
        "FBSchedules.",
        "NCAA (2021, April 15). NCAA DI Council adopts new transfer legislation. NCAA.com.",
    ]),
]


def references(prs):
    slide = new_slide(prs)
    add_title(slide, "References")
    col_w = (CONTENT_W - 0.4) / 2
    # Research holds five entries since D-098; Cost figures moves under Data so neither column overflows. The college
    # football dates for slide 9 (D-099) go under Research.
    data, research, cost, college = REFERENCES
    columns = [[data, cost], [research, college]]
    for k, groups in enumerate(columns):
        paras = []
        for head, items in groups:
            paras.append([(head, {"bold": True, "color": GREEN, "size": 13})])
            paras.extend([[item] for item in items])
        add_text(slide, LEFT + k * (col_w + 0.4), 1.2, col_w, 5.7, paras, size=10, space_after=5,
                 name=f"References {k + 1}")
    add_text(slide, LEFT, 7.05, CONTENT_W, 0.25,
             ["Matching, coverage and redistribution of every source: docs/logs/external_sources.md and the codebook "
              "section External sources."], size=10, color=MUTED, name="Footer")
    slide.notes_slide.notes_text_frame.text = "References slide, not counted (R-X2). Full list with access dates: " \
                                              "docs/logs/external_sources.md, docs/research/literature_brief.md."


APPENDIX = [
    ("App 1", "Objective formula, amendment 1 and the assumptions the deck names", "02_strategy_decision.md, "
     "assumptions_register.md"),
    ("App 2", "Draft-field reconciliation: match tiers, signed overrides, spot check", "recode_log.csv, "
     "a04_spot_check.csv"),
    ("App 3", "DNP handling and regime shifts, 2021 pro days, position crosswalk", "data_preparation.md, "
     "position_crosswalk.csv"),
    ("App 4", "How separation is measured: out-of-fold AUC, five comparison models", "methods_explained.md"),
    ("App 5", "Era change under five baselines, fixed-score and refit intervals", "takers_split_change.csv, "
     "fog_era_change.csv"),
    ("App 6", "With vs without the common battery, by era", "takers_split.csv, takers_split_interaction.csv"),
    ("App 7", "Backtest design and result, placebo", "backtest_rules.csv"),
    ("App 8", "Stability scorecard headline rows (all 37 in the table)", "robustness_scorecard.csv"),
    ("App 9", "Allocation: days per group, tornado, 96-scenario grid, retrospective and rule checks",
     "allocation_tornado.csv, allocation_rule_check.csv"),
    ("App 10", "Budget and what a gain is worth", "allocation_budget.csv, allocation_break_even.csv"),
    ("App 11", "Pilot error rates and fall feasibility", "pilot_cluster_oc.csv, pilot_fall_calendar.csv"),
    ("App 12", "Triggers and KPIs", "implementation_plan.md sections 3 and 4"),
    ("App 13", "Information needs", "implementation_plan.md section 6"),
    ("App 14", "Codebook excerpt and dataset conventions", "team_codebook.md"),
    ("App 15", "How AI was used and verified", "ai_usage_log.md"),
]


def appendix_index(prs):
    slide = new_slide(prs)
    add_title(slide, "Appendix: method details, stability checks and data forensics for questions")
    rows = [["Slide", "Content", "Main source"]] + [list(row) for row in APPENDIX]
    add_table(slide, LEFT, 1.2, [1.1, 7.0, 4.03], rows, size=12, row_heights=[0.34] * len(rows),
              bold={(i, 0): True for i in range(len(rows))}, name="Appendix index")
    add_text(slide, LEFT, 7.05, CONTENT_W, 0.25, ["Appendix slides are not counted and do not extend the talk."],
             size=10, color=MUTED, name="Footer")
    slide.notes_slide.notes_text_frame.text = "Appendix index, not counted (R-P5)."


# ---------------------------------------------------------------- appendix
# Every result on an appendix slide is read from its table at build time (selection, rounding and, where named,
# a mean or a count of table rows). Method settings and plan targets are quoted from the documents in the footer.


def table(name):
    return pd.read_csv(TABLES_DIR / f"{name}.csv")


def one(df, **filters):
    """The single row matching column == value for every filter."""
    mask = pd.Series(True, index=df.index)
    for column, value in filters.items():
        mask &= df[column] == value
    rows = df[mask]
    assert len(rows) == 1, (filters, len(rows))
    return rows.iloc[0]


def ci(lo, hi, fmt=".3f"):
    return f"[{lo:{fmt}}, {hi:{fmt}}]"


def era_label(era):
    """2000-2016 -> 2000-16, the deck's spelling."""
    start, end = str(era).split("-")
    return f"{start}-{end[2:]}"


def app_slide(prs, number, title, source):
    slide = new_slide(prs)
    add_text(slide, LEFT, 0.14, 3.0, 0.22, [[(f"App {number}", {"bold": True, "color": GREEN})]], size=11,
             space_after=0, name="Appendix number")
    add_title(slide, title, size=22)
    add_text(slide, LEFT, 7.05, CONTENT_W, 0.25, [f"Appendix, not counted. Source: {source}"], size=10, color=MUTED,
             space_after=0, name="Footer")
    slide.notes_slide.notes_text_frame.text = (f"App {number}, not counted (R-P5). Every number on this slide is read "
                                               f"from its table when the deck is built. Source: {source}")
    return slide


def register_status(assumption_id):
    """Status of an assumption, read from docs/logs/assumptions_register.md (text before any qualifier)."""
    for line in (DOCS_DIR / "logs" / "assumptions_register.md").read_text().splitlines():
        if line.startswith(f"| {assumption_id} |"):
            status = line.strip().strip("|").split("|")[-1].strip()
            status = status.split(" (")[0].split(" by ")[0].split(" with ")[0]
            return {"untested-indirect-uninformative": "untested; indirect check uninformative",
                    "tested-holds": "tested, holds"}.get(status, status)
    raise KeyError(assumption_id)


def app1(prs):
    slide = app_slide(prs, 1, "The signed objective ranked segments by fog above a volume floor; no ranking passed, so "
                              "the days follow volume", "docs/strategy/02_strategy_decision.md (D-013, amendment 1 "
                              "D-014); docs/logs/assumptions_register.md")
    add_text(slide, LEFT, TOP, 4.85, 5.4, [
        [label("Signed objective"), "Priority of segment s (position group x era): V = Stakes x Fog x Resolve (D-013).",
         tag("J")],
        [label("Amendment 1"), "Set before any result on clean data (D-014): fog ranks the segments; stakes, the shrunk "
         "client-range picks per year, is only a floor; Resolve became a test that can fail; the backtest builds on "
         "2017-21 and tests on 2022-26.", tag("J")],
        [label("Fog"), "2 x (1 - AUC) of a model that tells drafted from undrafted players on the Combine record "
         "(App 4).", tag("E")],
        [label("What happened"), "No fog ranking passed (App 5 to 8). Under A-13 the days follow client-range volume: "
         f"each extra day in a group is worth r = {cfg.ALLOC_R_BASE:g} of the one before (A-07).", tag("E, A")],
    ], size=13, space_after=10, name="Objective text")
    rows = [["ID", "Assumption the deck relies on", "Status"]]
    for assumption_id, text in [
        ("A-01", "Draft position reflects the league's view of a prospect at draft time."),
        ("A-02", "Patterns of the analysis period carry over to the next one to three drafts."),
        ("A-05", "Extra attention can change what the club knows about a prospect."),
        ("A-06", "A scout-day costs the same in every group (cost range in App 10)."),
        ("A-07", "Each extra day in a group is worth a fixed share r of the one before."),
        ("A-11", "The club can add about 100 scout-days per draft cycle."),
        ("A-12", "About three listed prospects per client-range pick; outcomes share a school-year correlation."),
        ("A-13", "With no passing ranking, a day yields the same information per client-range prospect in every group."),
        ("A-14", "Pick-value curve and outcome spread used to price a gain (App 10)."),
        ("A-15", "Pilot days fall from August to Thanksgiving, six days a week, travel inside the 100."),
    ]:
        rows.append([assumption_id, text, register_status(assumption_id)])
    add_table(slide, 5.65, TOP, [0.8, 4.85, 1.33], rows, size=12, row_heights=[0.36] + [0.48] * 10,
              bold={(i, 0): True for i in range(len(rows))}, name="Assumptions table")


def app2(prs):
    slide = app_slide(prs, 2, "The draft fields were rebuilt from public draft records in evidence tiers; a check against "
                              "pinned draft pages found no error in the recoded rows", "recode_log.csv, a04_spot_check.csv; X-01 in "
                              "docs/logs/external_sources.md; data/reference/draft_overrides.csv")
    recode = table("recode_log").set_index("rule_id")["rows_affected"]
    tiers = [("T1_exact", "Coded drafted; year and pick match, name and school agree"),
             ("T1_name", "Same, name agrees, school label differs"),
             ("T1_school", "Same, school agrees, name variant"),
             ("T2", "Year, full name and school match a pick"),
             ("T3", "Year, last name and school; nickname first name"),
             ("T4_signed", "Candidate reviewed and signed by Tom"),
             ("undrafted_copy", "Pick copied from a namesake; set to undrafted"),
             ("no_match", "No draft record matches; undrafted")]
    rows = [["Tier", "Rule", "Rows"]] + [[tier, rule, f"{recode[f'D-TIER-{tier}']:,d}"] for tier, rule in tiers]
    total = sum(recode[f"D-TIER-{tier}"] for tier, _ in tiers)
    rows.append(["All", "Every record has one tier", f"{total:,d}"])
    add_table(slide, LEFT, TOP, [1.6, 4.3, 0.9], rows, size=12, row_heights=[0.36] * len(rows),
              aligns={2: PP_ALIGN.RIGHT}, bold={(len(rows) - 1, j): True for j in range(3)}, name="Tier table")
    add_text(slide, LEFT, TOP + 0.36 * len(rows) + 0.2, 6.8, 1.0,
             [[f"Changes against the supplied coding: {recode['D-N_to_Y']} undrafted to drafted, {recode['D-Y_to_N']} "
               f"drafted to undrafted, {recode['D-pick_team_or_round_changed']} with pick, team or round changed. Every "
               "raw value is kept in a *_raw column.", tag("E")]], size=12, color=INK2, name="Recode line")
    spot = table("a04_spot_check").set_index("stratum")
    names = {"T2": "T2", "T3": "T3", "T4_signed": "T4 signed", "dl_top_undrafted": "Top-scored undrafted DL",
             "undrafted_copy": "Namesake copies", "all_recoded_unweighted": "All recodes",
             "all_recoded_weighted_bound": "All recodes, weighted"}
    rows = [["Stratum", "Checked", "Errors", "Upper 95%"]]
    for stratum, name in names.items():
        row = spot.loc[stratum]
        rows.append([name, f"{int(row.n_checked)} / {int(row.n_population)}", f"{int(row.n_errors)}",
                     f"{row.error_share_hi:.1%}"])
    x = 7.75
    add_table(slide, x, TOP, [2.3, 1.05, 0.75, 0.88], rows, size=12, row_heights=[0.36] * len(rows),
              aligns={1: PP_ALIGN.RIGHT, 2: PP_ALIGN.RIGHT, 3: PP_ALIGN.RIGHT}, name="Spot-check table")
    pooled = spot.loc["all_recoded_unweighted"]
    add_text(slide, x, TOP + 0.36 * len(rows) + 0.2, RIGHT - x, 1.8,
             [[f"Claude compared all 40 rows with pinned Wikipedia draft pages (validation only, X-02). Tom re-checked "
               f"{int(spot.drop(index=[i for i in spot.index if i.startswith('all_recoded')]).n_tom_checked.sum())} "
               f"of the 40 ({int(pooled.n_tom_checked)} of them recoded) and disagreed with {int(pooled.n_tom_disagree)}; "
               f"{int(pooled.n_school_flag)} drafted rows carry a school-label flag (not an error). Upper bound of "
               "the 95% Wilson interval; the weighted row sums the stratum bounds by population, a conservative "
               "bound for all recoded rows.", tag("E")]], size=12, color=INK2, name="Spot-check note")


def app3(prs):
    slide = app_slide(prs, 3, "Missing results follow recording regimes, so DNP stays \"not available\" and enters "
                              "the models only as indicators", "data/processed/nfl_combine_analysis_ready.csv (DNP "
                              "shares counted per era), recode_log.csv, data/reference/position_crosswalk.csv, "
                              "docs/data/data_preparation.md DQ-07 to DQ-10, DQ-14")
    data = pd.read_csv(PROCESSED_DIR / "nfl_combine_analysis_ready.csv", low_memory=False)
    tests = [("forty_yd_dash", "40-yd dash"), ("vertical_jump", "Vertical jump"), ("broad_jump", "Broad jump"),
             ("bench_press", "Bench press"), ("three_cone_drill", "3-cone drill"), ("shuttle_20yd", "20-yd shuttle")]
    eras = sorted(data["era"].unique())
    rows = [["DNP share"] + [f"{era_label(era)} (n {(data['era'] == era).sum():,d})" for era in eras]]
    for base, name in tests:
        shares = data.groupby("era")[f"dnp_{base}"].mean()
        rows.append([name] + [f"{shares[era]:.1%}" for era in eras])
    add_table(slide, LEFT, TOP, [1.9] + [1.7] * len(eras), rows, size=12, row_heights=[0.4] * len(rows),
              aligns={j: PP_ALIGN.RIGHT for j in range(1, len(eras) + 1)}, name="DNP table")
    recode = table("recode_log").set_index("rule_id")["rows_affected"]
    add_text(slide, LEFT, TOP + 0.4 * len(rows) + 0.25, 7.0, 2.3, [
        [label("Rule"), "DNP means the result is not available. It is never coded as 0, no player is dropped for it, "
         "and the models carry one DNP indicator per test. The data does not say why a player did not test.",
         tag("E")],
        [label("Flags"), f"{recode['F-flag_all_dnp']} rows with all six tests DNP are kept; "
         f"{recode['F-flag_forty_only_pre2017']} rows before 2017 with only a 40-yd result are flagged as a likely "
         "back-fill (a judgment from the pattern; the source does not say).", tag("E, J")],
    ], size=12, space_after=8, name="DNP text")
    crosswalk = pd.read_csv(REFERENCE_DIR / "position_crosswalk.csv")
    x = 8.05
    add_text(slide, x, TOP, RIGHT - x, 5.4, [
        [label("2021"), f"{int(data['is_proday_2021'].sum())} records are pro-day results (no Combine was held). "
         "Their z-scores are computed within 2021 only; the era baseline and the backtest have versions without 2021 "
         "(App 5, App 7).", tag("E")],
        [label("Positions"), f"{crosswalk['position_raw'].nunique()} raw labels change scheme over time (ILB and OLB "
         "to LB and EDGE from 2018, S to SAF and OG to G from 2024, generic OL, DL, DB in between). Four schemes: "
         f"fine ({crosswalk['position_fine'].nunique()} groups), primary ({crosswalk['position_primary'].nunique()} "
         f"incl. specialists, the main one), coarse ({crosswalk['position_coarse'].nunique()}), and pre-2018 OLBs "
         "moved to DL by weight. Results under each scheme: App 8.", tag("E")],
        [label("Exclusions"), f"{recode['X-ANY']} rows ({recode['X-DUPLICATE']} duplicate person, {recode['X-IMPLAUSIBLE-BODY']} "
         "implausible body records); "
         f"{recode['X-SPECIALIST-ANALYSIS']} specialists stay in the file and out of the test models.", tag("E")],
    ], size=12, space_after=10, name="Side text")


def app4(prs):
    slide = app_slide(prs, 4, "Separation is the out-of-fold AUC of a simple model that tells drafted from undrafted "
                              "players on the Combine record", "docs/methods/methods_explained.md (fog, out-of-fold "
                              "scoring, comparison models); fog_pooled_by_era.csv; robustness_scorecard.csv C1, C2; "
                              "src/utils/config.py FOG_MODELS")
    add_text(slide, LEFT, TOP, 5.6, 5.4, [
        [label("AUC"), "How often the model ranks a random drafted player above a random undrafted one: 0.5 is a coin "
         "flip, 1.0 is perfect. Fog = 2 x (1 - AUC).", tag("E")],
        [label("Out of fold"), "Five parts; the model learns on four and scores the fifth, repeated five times with a "
         "fixed seed. No player is scored by a model trained on that player.", tag("E")],
        [label("Intervals"), "2,000 bootstrap resamples of the scored players (fixed-score); headline changes also get "
         "a refit interval, where the model is refit in each resample (App 5).", tag("E")],
        [label("Assumption"), "Draft selection reflects the league's view (A-01). Where the measurements cannot "
         "reproduce it, the league used information they do not contain.", tag("A")],
    ], size=13, space_after=10, name="Method text")
    scorecard = table("robustness_scorecard").set_index("check_id")
    rows = [["Model", "Features", "Role"],
            ["M0", "Height and weight", "Body only; check C1"],
            ["M1", "Body and the six test z-scores", "Tests without DNP"],
            ["M2", "M1 plus six DNP indicators", "Main model"],
            ["MD", "Six DNP indicators only", "Participation only; check C2"],
            ["MC", "Body and the three common tests", "Common battery"]]
    x = 6.55
    add_table(slide, x, TOP, [0.75, 3.15, 2.08], rows, size=12, row_heights=[0.38] * len(rows),
              bold={(i, 0): True for i in range(len(rows))}, name="Model table")
    pooled = table("fog_pooled_by_era").query("outcome_field == 'drafted'")
    rows = [["AUC, all groups", "2000-16", "2017-21", "2022-26"]]
    for model in ("M1", "M2", "MC"):
        cells = [model]
        for era in ("2000-2016", "2017-2021", "2022-2026"):
            row = one(pooled, model=model, era=era)
            cells.append(f"{row.auc:.3f}")
        rows.append(cells)
    y = TOP + 0.38 * 6 + 0.25
    add_table(slide, x, y, [2.0, 1.33, 1.33, 1.33], rows, size=12, row_heights=[0.36] * len(rows),
              aligns={j: PP_ALIGN.RIGHT for j in (1, 2, 3)}, name="AUC table")
    n_era = {era: int(one(pooled, model="M2", era=era).n) for era in ("2000-2016", "2017-2021", "2022-2026")}
    add_text(slide, x, y + 0.36 * len(rows) + 0.15, RIGHT - x, 1.2,
             [[f"n {n_era['2000-2016']:,d}, {n_era['2017-2021']:,d} and {n_era['2022-2026']:,d} records. Tests add to "
               f"body size in {scorecard.loc['C1', 'estimate']:.0f} of 8 groups (C1) and to the participation pattern "
               f"in {scorecard.loc['C2', 'estimate']:.0f} of 8 (C2).", tag("E")]], size=12, color=INK2,
             name="AUC note")


def app5(prs):
    change = table("takers_split_change").query("subgroup == 'all' and model == 'M2' and period_to == '2022-2026'")
    corrected = change.query("outcome_field == 'drafted'")
    crossing = corrected[corrected["auc_diff_hi"] >= 0]["period_from"].map(era_label).tolist()
    slide = app_slide(prs, 5, f"The 2022-26 drop excludes zero against {len(corrected) - len(crossing)} of "
                              f"{len(corrected)} baselines; it does not against {len(crossing)} ({', '.join(crossing)})",
                      "takers_split_change.csv (subgroup all, model M2), fog_era_change.csv (pooled, M2)")
    rows = [["Baseline", "n", "AUC then", "AUC 2022-26", "Change [95%]", "Supplied field"]]
    for period in ("2000-2016", "2000-2010", "2011-2016", "2017-2021", "2017-2020"):
        row = one(change, period_from=period, outcome_field="drafted")
        raw = one(change, period_from=period, outcome_field="drafted_raw")
        rows.append([era_label(period), f"{int(row.n_from):,d}", f"{row.auc_from:.3f}", f"{row.auc_to:.3f}",
                     f"{row.auc_diff:+.3f} {ci(row.auc_diff_lo, row.auc_diff_hi)}",
                     f"{raw.auc_diff:+.3f} {ci(raw.auc_diff_lo, raw.auc_diff_hi)}"])
    add_table(slide, LEFT, TOP, [1.3, 0.85, 1.15, 1.35, 2.75, 2.75], rows, size=12, row_heights=[0.4] * len(rows),
              aligns={j: PP_ALIGN.RIGHT for j in range(1, 6)}, name="Baseline table")
    era = table("fog_era_change").query("scope == 'pooled' and era_from == '2000-2016' and era_to == '2022-2026' "
                                        "and outcome_field == 'drafted'")
    fixed = one(era, model="M2", interval_type="oof_score_bootstrap")
    refit = one(era, model="M2", interval_type="refit_oob_bootstrap")
    y = TOP + 0.4 * len(rows) + 0.3
    add_text(slide, LEFT, y, CONTENT_W, 2.4, [
        [label("Two intervals"), f"2000-16 to 2022-26, change {fixed.auc_diff:+.3f}: fixed-score "
         f"{ci(fixed.auc_diff_lo, fixed.auc_diff_hi)} (scores held, players resampled 2,000 times); refit "
         f"{ci(refit.auc_diff_lo, refit.auc_diff_hi)} (model refit in 500 resamples, out-of-bag AUC). The scorecard "
         "uses the wider one.", tag("E")],
        [label("Reading"), "The drop is borderline across baselines, so the deck shows it as one scorecard row and "
         "builds no priority on it. The supplied draft field shows a larger drop because it codes recent drafted "
         "players as undrafted (App 2).", tag("E, J")],
    ], size=13, space_after=10, name="Era text")


def app6(prs):
    slide = app_slide(prs, 6, "Rows missing a common test separate worse in every period; on bases with the same "
                              "recording regime their change does not differ", "takers_split.csv, "
                              "takers_split_interaction.csv (model M2, corrected field; post hoc, D-038, D-061)")
    split = table("takers_split").query("model == 'M2' and outcome_field == 'drafted'")
    rows = [["Period", "With all three: n", "AUC [95%]", "Missing one or more: n", "AUC [95%]"]]
    for period in ("2000-2016", "2017-2021", "2022-2026"):
        with_ = one(split, period=period, subgroup="with_battery")
        without = one(split, period=period, subgroup="without_battery")
        rows.append([era_label(period), f"{with_.n:,d}", f"{with_.auc:.3f} {ci(with_.auc_lo, with_.auc_hi)}",
                     f"{without.n:,d}", f"{without.auc:.3f} {ci(without.auc_lo, without.auc_hi)}"])
    add_table(slide, LEFT, TOP, [1.3, 1.9, 2.6, 2.6, 2.6], rows, size=12, row_heights=[0.4] * len(rows),
              aligns={j: PP_ALIGN.RIGHT for j in range(1, 5)}, name="Split table")
    inter = table("takers_split_interaction").query("outcome_field == 'drafted'")
    rows = [["Base to 2022-26", "Change, missing", "Change, all three", "Difference [95%]", "Same regime"]]
    for period in ("2000-2016", "2017-2020", "2017-2021"):
        row = one(inter, period_from=period)
        rows.append([era_label(period), f"{row.change_without:+.3f}", f"{row.change_with:+.3f}",
                     f"{row.interaction:+.3f} {ci(row.interaction_lo, row.interaction_hi)}",
                     "yes" if row.same_recording_regime else "no"])
    y = TOP + 0.4 * 4 + 0.35
    add_table(slide, LEFT, y, [2.0, 1.9, 1.9, 2.8, 1.5], rows, size=12, row_heights=[0.4] * len(rows),
              aligns={j: PP_ALIGN.RIGHT for j in range(1, 4)}, name="Interaction table")
    add_text(slide, LEFT, y + 0.4 * len(rows) + 0.3, CONTENT_W, 1.2,
             [["Three common tests: 40-yd dash, vertical jump, broad jump. Against 2000-16 the drop is larger for rows "
               "missing a test, but that base records tests differently, so it is not read as specific to them. "
               "Post hoc, so the slide 4 finding is the share of picks missing a test, not this contrast.", tag("E, J")]],
             size=12, color=INK2, name="Split note")


def app7(prs):
    slide = app_slide(prs, 7, "The fog rule failed its pre-registered backtest in every version; a placebo "
                              "shows the metric does not favor fog by construction", "backtest_rules.csv (method spec 10.1, pre-registered)")
    backtest = table("backtest_rules")
    names = {"primary": "Primary", "secondary": "Secondary", "primary_without_2021": "Without 2021"}
    rows = [["Version", "Field", "Train, test", "Fog top 3", "Volume top 3", "Fog", "Volume", "Random 95th",
             "Pctile", "Pass", "Placebo"]]
    for _, row in backtest.iterrows():
        rows.append([names[row.backtest], "corrected" if row.outcome_field == "drafted" else "supplied",
                     f"{era_label(row.train_years)}, {era_label(row.test_era)}", row.fog_top, row.volume_top,
                     f"{row.score_fog:.3f}", f"{row.score_volume:.3f}", f"{row.random_p95:.3f}",
                     f"{row.fog_percentile_in_random:.2f}", "yes" if row.fog_passes else "no",
                     f"{row.placebo_pass_rate:.3f}"])
    add_table(slide, LEFT, TOP, [1.35, 1.05, 1.6, 1.25, 1.3, 0.75, 0.85, 1.0, 0.75, 0.75, 0.88], rows, size=12,
              row_heights=[0.55] + [0.42] * (len(rows) - 1), aligns={j: PP_ALIGN.RIGHT for j in range(5, 11)},
              name="Backtest table")
    primary = one(backtest, backtest="primary", outcome_field="drafted")
    y = TOP + 0.55 + 0.42 * (len(rows) - 1) + 0.3
    add_text(slide, LEFT, y, CONTENT_W, 2.2, [
        [label("Metric"), "Share of the test window's client-range picks in the chosen three groups that a common "
         "test yardstick ranks low. The rule passes only if it beats the volume rule and the 95th percentile of all "
         f"{primary.random_n_sets} three-group sets of the {primary.n_eligible} groups above the floor (primary run).", tag("E")],
        [label("Placebo"), "Client-range labels shuffled within year; the rule passes in at most "
         f"{backtest['placebo_pass_rate'].max():.1%} of the shuffled runs, so the test cannot be won by "
         "construction and the failure is real.",
         tag("E")],
        [label("Reading"), "The rule beat plain volume in the primary run, but that was not the bar. So no "
         "position bet.", tag("J")],
    ], size=13, space_after=8, name="Backtest text")


def app8(prs):
    slide = app_slide(prs, 8, "Stability checks: the era drop holds under boosted trees and imputation; no "
                              "position ranking holds", "robustness_scorecard.csv (all 37 rows), resolve_test.csv, "
                              "resolve_power.csv, gbm_ceiling_summary.csv, grid_checks.csv, dl_split_test.csv, "
                              "doyle_check.csv")
    scorecard = table("robustness_scorecard").set_index("check_id")
    headline = [("V3", "Career-spread test (Resolve): foggier cells show more draft-order disagreement"),
                ("V3P", "Smallest coefficient the Resolve test could detect (80% power)"),
                ("V4", "Rank correlation of the fog order, logit vs boosted trees (0.70 needed)"),
                ("V4E", "Era drop under boosted trees"),
                ("V5F", "Position spread, fine scheme (estimate vs 95th null percentile)"),
                ("V5C", "Position spread, coarse scheme (estimate vs 95th null percentile)"),
                ("V5M", "Era drop under multiple imputation of missing tests"),
                ("DLS", "EDGE separates better than DT, 2022-26, AUC gap (post hoc)"),
                ("DOY", "Groups whose complete-case AUC is below the published bound (Doyle et al. 2026)")]
    rows = [["Check", "Claim", "n", "Estimate", "Interval or bar", "Verdict"]]
    for check_id, claim in headline:
        row = scorecard.loc[check_id]
        null_based = "permutation null" in str(row.interval_meaning)
        if pd.isna(row.estimate_lo):
            interval = "none"
        elif null_based:
            interval = f"null 95th {row.estimate_hi:.3f}"
        else:
            interval = ci(row.estimate_lo, row.estimate_hi)
        estimate = f"{row.estimate:.0f}" if row.estimate_of.startswith("count") else f"{row.estimate:.3f}"
        verdict = str(row.verdict).split(";")[0].split(" (")[0]
        rows.append([check_id, claim, f"{row.n:,.0f}", estimate, interval, verdict])
    add_table(slide, LEFT, TOP, [0.75, 5.0, 0.8, 1.05, 2.05, 2.48], rows, size=12,
              row_heights=[0.36] + [0.5] * (len(rows) - 1), aligns={j: PP_ALIGN.RIGHT for j in (2, 3, 4)},
              bold={(i, 0): True for i in range(len(rows))}, name="Scorecard table")
    y = TOP + 0.36 + 0.5 * (len(rows) - 1) + 0.2
    add_text(slide, LEFT, y, CONTENT_W, 0.7,
             [[f"The full scorecard has {len(scorecard)} rows, each with n, interval, a competing explanation and a "
               "decision link. The Resolve test used external career values for validation only (X-01); they are not "
               "shipped.", tag("E")]], size=12, color=INK2, name="Scorecard note")


def app9(prs):
    slide = app_slide(prs, 9, "The split is stable where it matters: the top three hold under the proportional rule, "
                              "the fine scheme and 10 of 13 settings", "allocation_tornado.csv, allocation.csv, "
                              "allocation_rule_check.csv, allocation_scheme_check.csv, allocation_retro.csv")
    rule = table("allocation_rule_check")
    base = rule.query("tornado_row == 0").set_index("position_primary")
    scheme = table("allocation_scheme_check").query("level == 'primary_sum'").set_index("position_primary")
    retro = table("allocation_retro").query("outcome_field == 'drafted'").set_index("position_primary")
    order = base.sort_values(["days_greedy", "weight"], ascending=False).index
    rows = [["Group", "Days [95%]", "Proportional", "Fine scheme", "2017-21 rule", "2022-26 target"]]
    for group in order:
        row = base.loc[group]
        rows.append([group, f"{row.days_greedy:.0f} {ci(row.days_greedy_lo, row.days_greedy_hi, '.0f')}",
                     f"{row.days_prop:.0f}", f"{scheme.loc[group, 'days']:.0f}",
                     f"{retro.loc[group, 'days_rule_2021']:.0f}", f"{retro.loc[group, 'days_target_2022_2026']:.0f}"])
    add_table(slide, LEFT, TOP, [0.85, 1.45, 1.4, 1.25, 1.3, 1.4], rows, size=12, row_heights=[0.4] * len(rows),
              aligns={j: PP_ALIGN.RIGHT for j in range(1, 6)}, bold={(i, 0): True for i in range(len(rows))},
              name="Days table")
    settings = rule.drop_duplicates("tornado_row")
    can = settings[settings["can_change_top3"]]
    moved = can[~can["top3_same_as_baseline_greedy"]]
    moved_text = "; ".join(f"{p.replace('_', ' ')} {s} ({t})" for p, s, t in
                           zip(moved["parameter"], moved["setting"], moved["top3_set_greedy"]))
    grid = table("allocation").groupby("scenario").agg(tie=("days_tie_3rd_4th", "any"), era=("weight_era", "first"))
    errors = retro[["abs_error_rule_2021", "abs_error_invite_mix", "abs_error_equal_split"]].mean()
    x = 8.4
    add_text(slide, x, TOP, RIGHT - x, 5.45, [
        [label("Tornado"), f"Same top three in {len(can) - len(moved)} of the {len(can)} settings that could change "
         f"them. Changed: {moved_text}.", tag("E")],
        [label("Grid"), f"Third and fourth place tie in {int(grid['tie'].sum())} of {len(grid)} scenarios, "
         f"{int(grid.query('era == \"2017-2021\"')['tie'].sum())} of them with 2017-21 weights.", tag("E")],
        [label("Retrospective"), "Built on 2017-21, the rule misses the 2022-26 split by "
         f"{errors['abs_error_rule_2021']:.1f} days per group on average, the invite mix by "
         f"{errors['abs_error_invite_mix']:.1f}, an equal split by {errors['abs_error_equal_split']:.1f}. One split, "
         "no interval: descriptive.", tag("E")],
        [label("Reading"), "Fine scheme: days of the fine groups summed to their primary group. Proportional: "
         "days in proportion to weight, no factor r.", tag("E")],
    ], size=12, space_after=8, name="Allocation text")


def app10(prs):
    budget = table("allocation_budget")
    pilot = budget.query("n_days == 100 and staffing != 'hired_full_role'")["cost_total"]
    breakeven = table("allocation_break_even").query("curve == 'flat' and effect_sd == 0.15")
    middle = one(breakeven, outcome_sd_log=0.30)
    slide = app_slide(prs, 10, f"A pilot cycle of 100 days costs USD {pilot.min():,.0f} to {pilot.max():,.0f}; at a "
                               f"0.30 spread a 0.15 SD gain is worth at most {middle.gain_in_late_first_picks:.2f} of "
                               "a late first-round pick", "allocation_budget.csv (X-05 cost sources), "
                               "allocation_break_even.csv (A-14), X-04 rookie contract, pilot_cluster_oc.csv")
    names = {"reassigned": "Reassigned scout", "hired": "Fixed-term hire", "hired_full_role": "Full role"}
    levels = {"low": "low, ground", "low_air": "low, air", "high": "high, air"}
    rows = [["Staffing, cost level", "Per day", "100 days", "2 cycles", "3 cycles", "150 days"]]
    for staffing, name in names.items():
        for level, level_name in levels.items():
            row = one(budget, staffing=staffing, level=level, n_days=100)
            row150 = one(budget, staffing=staffing, level=level, n_days=150)
            rows.append([f"{name}, {level_name}", f"{row.cost_per_day:,.0f}", f"{row.cost_total:,.0f}",
                         f"{row.cost_2_cycles:,.0f}", f"{row.cost_3_cycles:,.0f}", f"{row150.cost_total:,.0f}"])
    add_table(slide, LEFT, TOP, [2.75, 0.95, 1.1, 1.1, 1.1, 1.1], rows, size=12, row_heights=[0.36] * len(rows),
              aligns={j: PP_ALIGN.RIGHT for j in range(1, 6)}, name="Budget table")
    oc = one(table("pilot_cluster_oc"), effect_sd=0.0, icc=0.05, rho=0.0, zero_share=0.0)
    y = TOP + 0.36 * len(rows) + 0.15
    add_text(slide, LEFT, y, 8.1, 1.4,
             [[f"USD. Pilot cycles are quoted with the fixed-term hire (the default) or a reassigned scout (the fallback, travel, lodging and meals only); the full role (whole "
               "salary on the program) applies per cycle after a pass, and the 150-day option needs a second role. "
               f"With no true gain the rule stops after {oc.expected_drafts_fut0:.2f} drafts on average. Analyst time "
               "(the count, the time log and the yearly re-run) is not in these figures.",
               tag("E, A")]], size=12, color=INK2, name="Budget note")
    rows = [["Spread", "Slots, pick 26", "Late firsts", "Break-even (M)"]]
    for _, row in breakeven.sort_values("outcome_sd_log").iterrows():
        rows.append([f"{row.outcome_sd_log:.2f}", f"{row.slots_later_round1:.1f}", f"{row.gain_in_late_first_picks:.3f}",
                     f"{row.break_even_usd_per_pick1_reassigned_low / 1e6:.2f} to "
                     f"{row.break_even_usd_per_pick1_reassigned_high / 1e6:.2f}"])
    x = 8.95
    add_table(slide, x, TOP, [0.85, 0.95, 0.85, 1.13], rows, size=12, row_heights=[0.55] + [0.4] * (len(rows) - 1),
              aligns={j: PP_ALIGN.RIGHT for j in range(4)}, name="Break-even table")
    add_text(slide, x, TOP + 0.55 + 0.4 * (len(rows) - 1) + 0.15, RIGHT - x, 3.4,
             [[f"Gain of 0.15 SD, flat pick-value curve, spread = how far the club's draft-eve read misses today, in log "
               "points (A-14). An upper bound: the gain is credited to every own pick. Break-even: value of pick 1 "
               "above which one reassigned cycle (the fallback, low to high cost) pays for itself. The 2026 No. 1 pick's rookie "
               f"contract (USD {cfg.PICK1_CONTRACT_USD / 1e6:.1f}M, X-04) is {middle.anchor_ratio_reassigned_high:.0f} "
               "times the high-cost break-even at spread 0.30.", tag("E, A")]], size=12, color=INK2,
             name="Break-even note")


def app11(prs):
    oc = table("pilot_cluster_oc")
    base = dict(rho=0.0, zero_share=0.0, effect_sd=0.0)
    false_keep = oc.query("effect_sd == 0")["p_expand_total_fut0"]
    power_icc = [one(oc, **{**base, "effect_sd": 0.15, "icc": icc}).p_expand_total_fut0 for icc in (0.0, 0.20)]
    slide = app_slide(prs, 11, f"False keeps stay at {false_keep.min():.0%} to {false_keep.max():.0%} in every "
                               f"setting; power at 0.15 SD falls from {power_icc[0]:.0%} to {power_icc[1]:.0%} as the "
                               "school-year correlation rises", "pilot_cluster_oc.csv, pilot_cluster_icc.csv, "
                               "pilot_fall_calendar.csv; docs/methods/pilot_design.md")
    rows = [["Setting", "No gain: kept", "0.15 SD: kept", "0.25 SD: kept", "Drafts, no gain"]]
    settings = [("ICC 0", dict(icc=0.0, rho=0.0, zero_share=0.0)), ("ICC 0.05 (plan)", dict(icc=0.05, rho=0.0,
                zero_share=0.0)), ("ICC 0.10", dict(icc=0.10, rho=0.0, zero_share=0.0)),
                ("ICC 0.20", dict(icc=0.20, rho=0.0, zero_share=0.0)),
                ("ICC 0.05, covariate 0.5", dict(icc=0.05, rho=0.5, zero_share=0.0)),
                ("ICC 0.05, 30% unmovable", dict(icc=0.05, rho=0.0, zero_share=0.3))]
    for name, filters in settings:
        cells = [name]
        for effect in (0.0, 0.15, 0.25):
            cells.append(f"{one(oc, effect_sd=effect, **filters).p_expand_total_fut0:.1%}")
        cells.append(f"{one(oc, effect_sd=0.0, **filters).expected_drafts_fut0:.2f}")
        rows.append(cells)
    add_table(slide, LEFT, TOP, [2.5, 1.2, 1.2, 1.2, 1.2], rows, size=12, row_heights=[0.5] + [0.4] * (len(rows) - 1),
              aligns={j: PP_ALIGN.RIGHT for j in range(1, 5)}, name="Error table")
    icc = table("pilot_cluster_icc").query("estimator == 'reml_fixed_position_year'").set_index("population")["icc"]
    y = TOP + 0.5 + 0.4 * (len(rows) - 1) + 0.15
    add_text(slide, LEFT, y, 7.3, 2.45,
             [["Outcome per listed prospect: public consensus error minus club error (absolute log error against the "
               "actual pick, boards frozen the day before the draft); intent to treat; OLS with stratum dummies; "
               "standard errors clustered by school-year; 80% interval, each bound a one-sided test at 0.10. "
               f"Kept = the signed rule keeps the days. Observed ICC of the log pick in 2022-26: "
               f"{icc['all participants']:.3f} (all participants), {icc['simulated list']:.3f} (simulated list). "
               "Covariate: correlation of the outcome with a covariate fixed before the draw. Unmovable: share of "
               "prospects the days cannot move. "
               "Carry-over to control schools is not simulated; it lowers power and does not raise false keeps.",
               tag("E, A")]], size=12, color=INK2, name="Error note")
    calendar = table("pilot_fall_calendar").query("roster_year == 'pooled 2022-2026'").set_index("metric")
    calendar_years = table("pilot_fall_calendar").query("roster_year != 'pooled 2022-2026'")
    assert calendar_years.query("metric == 'days_used'").draws.nunique() == 1
    metrics = [("days_campus", "Campus days", ".1f"), ("days_game", "Game days", ".1f"),
               ("days_travel_only", "Travel-only days", ".1f"),
               ("share_planned_days_delivered_on_site", "Planned days on site", ".1%"),
               ("share_treated_school_years_seen_on_site", "Treated school-years seen on site", ".1%"),
               ("round_trip_flights", "Round-trip flights", ".1f"), ("miles_driven", "Miles driven", ",.0f")]
    rows = [["Mock fall, 2022-26", "Mean", "5th to 95th"]]
    for metric, name, fmt in metrics:
        row = calendar.loc[metric]
        rows.append([name, f"{row['mean']:{fmt}}", f"{row.p05:{fmt}} to {row.p95:{fmt}}"])
    x = 8.15
    add_table(slide, x, TOP, [2.35, 0.85, 1.38], rows, size=12, row_heights=[0.4] * len(rows),
              aligns={1: PP_ALIGN.RIGHT, 2: PP_ALIGN.RIGHT}, name="Calendar table")
    add_text(slide, x, TOP + 0.4 * len(rows) + 0.15, RIGHT - x, 1.6,
             [[f"Routes on the real fall schedules, {int(calendar_years.query('metric == \'days_used\'').draws.iloc[0])} draws per "
               f"roster year ({int(calendar.loc['days_used', 'draws']):,d} in all), "
               f"{int(calendar.loc['listed_school_years', 'mean'])} listed school-years, "
               f"{calendar.loc['listed_school_years_matched_share', 'mean']:.1%} matched to a schedule.",
               tag("E, A")]], size=12, color=INK2, name="Calendar note")
    pool = one(table("pilot_pool"), year="mean 2022-2026")
    add_text(slide, x, TOP + 0.4 * len(rows) + 1.0, RIGHT - x, 1.0,
             [[f"Why school-years: {pool.share_in_multi_segment_school_years:.0%} of participants (2022-26 mean) "
               "share a school-year with another position group, so treated and control prospects would otherwise "
               "share practices. Strata: list size per school-year, then area-scout region.", tag("E, J")]],
             size=12, color=INK2, name="School-year note")


def app12(prs):
    slide = app_slide(prs, 12, "Triggers are read each May and acted on at the June review; eight KPIs show "
                               "whether the plan is delivered", "docs/methods/implementation_plan.md sections 3 and 4 (D-067, "
                               "D-083, D-087)")
    rows = [["Trigger", "Rule", "Effect"],
            ["T3 floor", "A group is on the other side of the volume floor in two consecutive annual updates",
             "Enters or leaves the split"],
            ["T4 pilot", "The signed decision rule (slide 8)", "Keep the days as a randomized program, or end them"],
            ["T5 coverage", "Dormant until the club's coverage log covers a cycle", "Group goes on the reduce list"],
            ["T6 drift", "Client-range picks outside the 90% predictive interval in two drafts in a row, same direction",
             "Group flagged for the June review"],
            ["T7 environment", "The Combine changes its tests, a new position scheme, or a new draft length",
             "Re-run battery and crosswalk first"]]
    add_table(slide, LEFT, TOP, [1.55, 3.4, 1.95], rows, size=12, row_heights=[0.36] + [0.68] * 5,
              bold={(i, 0): True for i in range(len(rows))}, name="Trigger table")
    add_text(slide, LEFT, TOP + 0.36 + 0.68 * 5 + 0.15, 6.9, 0.9,
             [["T1 and T2 (volume up or down) are retired: the days follow the latest weights each year, and only the "
               "floor needs two updates in a row.", tag("J")]], size=12, color=INK2, name="Trigger note")
    rows = [["KPI", "What", "Target"],
            ["K1", "Additional days delivered against plan", "90% or more"],
            ["K2", "Planned days delivered to treated school-years", "80% or more"],
            ["K3", "Flagged prospects with a club measurement before the final board", "90% of the list"],
            ["K4", "Time log complete; travel-only and film shares", "95% logged; 15% and 25% caps"],
            ["K5", "Club's edge over the public board (primary pilot outcome)", "Reported each draft"],
            ["K6", "Grade audit: first grades against later playing time", "Lagged"],
            ["K7", "Days table, top-three stability, drift flags", "Annual re-run"],
            ["K8", "Regular days per school-year by pilot arm", "No gap between arms"]]
    x = 7.7
    add_table(slide, x, TOP, [0.6, 2.6, 1.63], rows, size=12, row_heights=[0.36] + [0.6] * 8,
              bold={(i, 0): True for i in range(len(rows))}, name="KPI table")


def app13(prs):
    slide = app_slide(prs, 13, "Eight pieces of information the club should collect before it adds or cuts attention",
                      "docs/methods/implementation_plan.md section 6 (R-A5)")
    rows = [["#", "Collect", "What it changes"],
            ["I1", "Current scout-days per group and school (existing coverage)", "Makes \"additional\" relative to a "
             "known base; allows reductions (T5)"],
            ["I2", "Actual cost per scout-day by region and travel mode", "Replaces the cost range; a different cost "
             "for WR or DL can change the top three"],
            ["I3", "The club's past grades and projections with the public board of the same dates", "Outcome spread, "
             "covariate and school-year correlation for the pilot; the grade audit"],
            ["I4", "Club measurements for prospects missing a common test, and how many the club already has",
             "Closes the gap slide 4 points to; sets the spring workload"],
            ["I5", "Undrafted free-agent signings and outcomes of listed prospects", "Outcomes beyond the drafted"],
            ["I6", "Season outcomes in the first contract years, from a licensed source", "Validates priorities "
             "against playing time, not draft position"],
            ["I7", "Prospects missing from the Combine and pro-day records", "The data holds recorded participants "
             "only"],
            ["I8", "Days per prospect and grade change per extra day, from the time log", "Estimates A-07 and A-10 "
             "instead of grids"]]
    add_table(slide, LEFT, TOP, [0.6, 5.9, 5.63], rows, size=12, row_heights=[0.36] + [0.6] * 8,
              bold={(i, 0): True for i in range(len(rows))}, name="Information table")
    add_text(slide, LEFT, TOP + 0.36 + 0.6 * 8 + 0.15, CONTENT_W, 0.4,
             [["None of these is in the supplied data: no scouting spend, coverage, roster needs, contracts or "
               "careers.", tag("E")]], size=12, color=INK2, name="Information note")


def app14(prs):
    slide = app_slide(prs, 14, "Codebook excerpt: the variables behind the deck, with their missing-value rules",
                      "deliverables/codebook/team_codebook.xlsx and .md (docs/data/codebook_spec.csv); "
                      "data/processed/nfl_combine_analysis_ready.csv")
    spec = pd.read_csv(DOCS_DIR / "data" / "codebook_spec.csv").set_index("variable")
    variables = ["drafted", "drafted_raw", "forty_yd_dash", "dnp_forty_yd_dash", "has_common_battery",
                 "in_client_band", "position_primary"]
    rows = [["Variable", "Source", "Definition (first sentence)", "Missing values"]]
    for variable in variables:
        row = spec.loc[variable]
        first = str(row.definition).split(". ")[0].rstrip(".") + "."
        rows.append([variable, str(row.source_variable), first, str(row.missing_convention)])
    heights = [0.34] + [0.9 if v == "position_primary" else 0.6 for v in variables]
    add_table(slide, LEFT, TOP - 0.1, [2.25, 1.75, 5.6, 2.53], rows, size=11, row_heights=heights,
              bold={(i, 0): True for i in range(len(rows))}, name="Codebook table")
    data_columns = pd.read_csv(PROCESSED_DIR / "nfl_combine_analysis_ready.csv", nrows=0).columns
    recode = table("recode_log")
    add_text(slide, LEFT, TOP - 0.1 + sum(heights) + 0.2, CONTENT_W, 0.55,
             [[f"The analysis-ready file has {len(data_columns)} columns, each defined under the same name. Raw values "
               f"stay in *_raw columns; {len(recode)} recode, flag and exclusion rules are logged with their row counts.",
               tag("E")]], size=12, color=INK2, name="Codebook note")


def app15(prs):
    slide = app_slide(prs, 15, "AI supported coding, drafting and review; every adopted output was re-run or checked "
                               "in this repository", "docs/logs/ai_usage_log.md (one row per substantive "
                               "contribution)")
    scorecard = table("robustness_scorecard").set_index("check_id")
    rows = [["Tool", "Used for", "How it was verified"],
            ["Claude Code (Claude Opus, Sonnet agents); Claude (claude.ai)", "Pipeline and analysis code, drafts of "
             "documents and slides; reviewer agents for rules, data, methods and a simulated judging panel; first pass "
             "of both web checks (draft pages, pro-day reports); a research brief on scouting cost",
             "Every number re-computed by the scripts; tests and a byte-identical rebuild; review findings re-run "
             "before adoption; Tom re-checked 10 and 8 rows of the web checks"],
            ["DeepSeek, Qwen", "Blind ideation, competing explanations, critique of drafts; Qwen: football check of the position crosswalk",
             "Ideas tested against the data before use; packets held schema, aggregates and code only"],
            ["Codex", "Blind replication of the core metric from a written spec; code review",
             f"Matched {scorecard.loc['V2', 'estimate']:.0f} of {scorecard.loc['V2', 'n']:.0f} comparisons on the "
             "supplied field (V2)"],
            ["ChatGPT, Grok, Gemini", "ChatGPT: plain-language pass on the talk and a jury on the deck; Grok: a jury "
             "on the deck; Gemini: research brief on scouting operations and cost per day",
             "Juries got a sanitized deck, and each point was checked against the deck and the tables before a change; "
             "the talk pass got no data, every number came back from the tables; cost sources cited and checked"]]
    add_table(slide, LEFT, TOP, [2.4, 4.85, 4.88], rows, size=12, row_heights=[0.36, 1.35, 0.8, 0.8, 1.05],
              bold={(i, 0): True for i in range(len(rows))}, name="AI table")
    add_text(slide, LEFT, TOP + 4.5, CONTENT_W, 1.3, [
        [label("Data rule"), "Outside AI tools get schema, aggregates, method text and code, never raw rows or "
         "third-party values. Audits found small deviations (external values in two packets: 12 college spellings, one count, one match statistic and one school-crosswalk note; one documentation "
         "pass in the full repository); each is logged with its correction (R-G4).", tag("E")],
        [label("Decisions"), "Tom made every analytical and organizational decision, logged in the decision log. AI "
         "tools proposed options, wrote code and drafts, and checked them.", tag("E")],
    ], size=12, space_after=6, name="AI text")


APPENDIX_BUILDERS = (app1, app2, app3, app4, app5, app6, app7, app8, app9, app10, app11, app12, app13, app14, app15)


# ---------------------------------------------------------------- build


def normalize_zip(path):
    """Rewrite the package with fixed timestamps so a rebuild is byte-identical."""
    source = zipfile.ZipFile(io.BytesIO(path.read_bytes()))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            item = zipfile.ZipInfo(info.filename, date_time=FIXED_TIME.timetuple()[:6])
            item.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(item, source.read(info.filename))
    path.write_bytes(buffer.getvalue())


def main():
    notes = storyline_notes()
    assert set(notes) == {f"S{i}" for i in range(1, 11)}, sorted(notes)
    for slide_id, parts in notes.items():
        assert {"talk", "sources"} <= set(parts), (slide_id, sorted(parts))
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(SLIDE_W), Inches(SLIDE_H)
    title_slide(prs)
    for build in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        build(prs, notes)
    references(prs)
    appendix_index(prs)
    for build in APPENDIX_BUILDERS:
        build(prs)
    props = prs.core_properties
    props.title = "No position bet: measure what the file misses, and test the extra days"
    props.author = props.last_modified_by = "Team AlphaHawk"
    props.subject = "STHM Sport Analytics Competition 2026"
    props.keywords = props.comments = props.category = ""
    props.revision = 1
    props.created = props.modified = FIXED_TIME
    prs.save(OUT)
    normalize_zip(OUT)
    counted = sum(1 for slide in prs.slides if any(s.name == "Slide number" for s in slide.shapes))
    assert counted == 10, counted
    appendix = sum(1 for slide in prs.slides if any(s.name == "Appendix number" for s in slide.shapes))
    assert appendix == len(APPENDIX) == 15, appendix
    print(f"{OUT.relative_to(DELIVERABLES_DIR.parent)}: {len(prs.slides)} slides, {counted} counted")


if __name__ == "__main__":
    main()
