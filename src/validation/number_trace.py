"""Number trace (Phase 6, D-087; R-S4): every number on a slide traces to a table.

Not part of run_all.py: it checks deliverables, so it runs before each deck draft is shared and at gate 6.
The manifest deliverables/presentation/number_manifest.csv has one row per displayed number:

    slide       S1 to S10 (counted slides), or P1 for the executive summary page
    displayed   the text as shown, e.g. 38.5%, 0.618, 44,400, two
    table       a file in outputs/tables, a path from the project root, or "config" (src/utils/config.py)
    column      the column (or config name) read into v; empty when the expression uses d alone
    filter      a pandas query on the table; empty keeps every row
    rounding    a Python format spec (.1%, .3f, ,d, ...) or "word" (2 -> two)
    expression  Python on v (the column: a scalar for one row, else a Series), d (the filtered table),
                t(name) (another table), np and cfg; empty means v
    note        free text

Three checks:
1. value: the recomputed, formatted value equals displayed (failure).
2. presence: displayed appears in the slide's text in each --source (failure). A source is the storyline (.md, one
   section per "## S<n>.") or the built deck (.pptx: slide 1 is the title, slide n + 1 is S<n>; notes included).
   A portrait .pptx is a page document (the executive summary, D-091): page n is P<n>, with its own manifest.
3. sweep: numbers in the slide text that the manifest does not list for that slide (information only). Years,
   year ranges, IDs such as A-05, D-084, K3 or T4, and appendix slide numbers (App 9) are ignored. The storyline's
   "10:00 cut" lines are skipped: they repeat numbers of the full talk. Pages the manifest does not name (the
   references page) are not swept.

Usage: python -I src/validation/number_trace.py [--source deliverables/presentation/storyline.md ...]
Exit code 1 if a value or presence check fails.
"""

import argparse
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.utils import config as cfg  # noqa: E402
from src.utils.paths import DELIVERABLES_DIR, PROJECT_ROOT, TABLES_DIR  # noqa: E402

MANIFEST = DELIVERABLES_DIR / "presentation" / "number_manifest.csv"
STORYLINE = DELIVERABLES_DIR / "presentation" / "storyline.md"
WORDS = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight",
         9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}
# Storyline lines that are not slide content: sources, planning notes and Q&A pointers.
SKIP_LINE_PREFIXES = ("Numbers and sources:", "Likely questions:", "Message:", "10:00 cut", "In the talk only:")
NUMBER_RE = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?%?")
IGNORE_RES = [
    re.compile(r"\b(?:19|20)\d{2}(?:\s?(?:-|to)\s?(?:\d{2}|(?:19|20)\d{2}))?\b"),  # years and year ranges
    re.compile(r"\b(?:AI|DQ|A|D|I|K|P|R|S|T|V|X|C|M|Q)-?\d+(?:-\d+)?\b"),  # IDs and slide or appendix numbers
    re.compile(r"\bApp \d+\b"),  # appendix slides App 1 to App 15 (storyline v1.4)
    re.compile(r"\b\d+:\d{2}\b"),  # times
    re.compile(r"#\d+"),  # pick labels such as #11
    re.compile(r"^\s*\d+\.\s", flags=re.MULTILINE),  # list markers
    re.compile(r"about \d+ words"),  # length of the spoken draft
]


@lru_cache(maxsize=None)
def load_table(name):
    path = Path(name)
    path = PROJECT_ROOT / path if len(path.parts) > 1 else TABLES_DIR / path
    return pd.read_csv(path, low_memory=False)


def format_value(value, rounding):
    if isinstance(value, (pd.Series, np.ndarray)):
        raise ValueError(f"expression returned {len(value)} values; narrow the filter or reduce the expression")
    if rounding == "word":
        return WORDS[int(value)]
    if not rounding:
        return str(value)
    if rounding.endswith("d"):
        value = int(round(float(value)))
    return format(value, rounding)


def compute(row):
    """The formatted value of one manifest row."""
    if row["table"] == "config":
        v, d = getattr(cfg, row["column"]), None
    else:
        d = load_table(row["table"])
        if row["filter"]:
            d = d.query(row["filter"])
        if d.empty:
            raise ValueError(f"filter matches no row: {row['filter']}")
        v = None
        if row["column"]:
            v = d[row["column"]]
            v = v.iloc[0] if len(v) == 1 else v
    namespace = {"v": v, "d": d, "t": load_table, "np": np, "cfg": cfg}
    value = eval(row["expression"] or "v", {"__builtins__": {"len": len, "round": round, "abs": abs}}, namespace)
    return format_value(value, row["rounding"])


def storyline_slides(path):
    """Slide text per S<n> from the storyline, without the source, message and Q&A lines."""
    sections, current = {}, None
    for line in Path(path).read_text().splitlines():
        head = re.match(r"## (S\d+)\.", line)
        if head:
            current = head.group(1)
            sections[current] = []
        elif line.startswith("## "):
            current = None
        elif current and not line.startswith(SKIP_LINE_PREFIXES):
            sections[current].append(line)
    return {slide: "\n".join(lines) for slide, lines in sections.items()}


def pptx_slides(path):
    """Slide text per S<n> from the built deck (shapes, tables and speaker notes), or per P<n> for a portrait page
    document such as the executive summary."""
    from pptx import Presentation

    prs = Presentation(path)
    pages = prs.slide_height > prs.slide_width
    slides = {}
    for index, slide in enumerate(prs.slides, start=1):
        parts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text_frame.text)
            if getattr(shape, "has_table", False) and shape.has_table:
                parts.extend(cell.text for r in shape.table.rows for cell in r.cells)
        if slide.has_notes_slide:
            parts.append(slide.notes_slide.notes_text_frame.text)
        if pages:
            slides[f"P{index}"] = "\n".join(parts)
        elif index >= 2:
            slides[f"S{index - 1}"] = "\n".join(parts)
    return slides


def slide_texts(path):
    path = Path(path)
    if path.suffix == ".md":
        return storyline_slides(path)
    if path.suffix == ".pptx":
        return pptx_slides(path)
    raise SystemExit(f"unsupported source {path.suffix}: use the storyline (.md) or the deck (.pptx)")


def contains(text, displayed):
    if displayed.isalpha():
        return re.search(rf"\b{re.escape(displayed)}\b", text, flags=re.IGNORECASE) is not None
    return re.search(rf"(?<![\w.]){re.escape(displayed)}(?![\d]|[.,]\d)", text) is not None


def unlisted_numbers(text, listed):
    for pattern in IGNORE_RES:
        text = pattern.sub(" ", text)
    found = [m.group(0).rstrip(",") for m in NUMBER_RE.finditer(text)]
    listed = set(listed) | {x.rstrip("%") for x in listed}
    return sorted({x for x in found if x not in listed and x.rstrip("%") not in listed})


def run(sources, manifest_path=MANIFEST):
    manifest_df = pd.read_csv(manifest_path, dtype=str, keep_default_na=False)
    failures = []
    for _, row in manifest_df.iterrows():
        try:
            got = compute(row)
        except Exception as error:  # report every broken row, not only the first
            got = f"error: {error}"
        if got != row["displayed"]:
            failures.append(("value", row["slide"], row["displayed"], got, row["table"], row["column"]))
    for source in sources:
        texts = slide_texts(source)
        for _, row in manifest_df.iterrows():
            if not contains(texts.get(row["slide"], ""), row["displayed"]):
                failures.append(("presence", row["slide"], row["displayed"], f"not in {Path(source).name}",
                                 row["table"], row["column"]))
        for slide, text in texts.items():
            if slide.startswith("P") and slide not in set(manifest_df["slide"]):
                continue
            extra = unlisted_numbers(text, manifest_df.query("slide == @slide")["displayed"])
            if extra:
                print(f"info {Path(source).name} {slide}: numbers not in the manifest: {', '.join(extra)}")
    return manifest_df, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", nargs="*", default=[str(STORYLINE)])
    parser.add_argument("--manifest", default=str(MANIFEST))
    args = parser.parse_args()
    manifest_df, failures = run(args.source, Path(args.manifest))
    for kind, slide, displayed, got, table, column in failures:
        print(f"FAIL {kind:8s} {slide:4s} displayed {displayed!r}: {got} ({table} {column})")
    print(f"{len(manifest_df)} manifest rows, {len(failures)} failures")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
