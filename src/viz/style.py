"""Deck chart style (D-085 item 9): neutral layout in light green and dark gray, Arial, at least 14 pt.

Colors were checked with the dataviz validator (scripts/validate_palette.js) on a white surface, 2026-11-06:
- GREEN with GRAY_DARK, the two-series pair of S3 and S4: CVD Delta E 13.0 (target 8), normal vision 16.7
  (floor 15), both at least 3:1 on white. GRAY_DARK is a deliberate de-emphasis gray, so the chroma check does not
  apply to it; both series carry direct labels.
- S6 uses GREEN alone (one series; the tier ramp was dropped with the tier colors, D-087).
Text uses INK, INK_SECONDARY and INK_MUTED (14.7:1, 7.5:1 and 4.8:1 on white), never a series color.
"""

import matplotlib as mpl

SURFACE = "#ffffff"
INK = "#24292d"  # primary text, the dark gray of the deck
INK_SECONDARY = "#4f565b"
INK_MUTED = "#6b7378"
GRID = "#e3e7e4"
BASELINE = "#c3c9c5"
GREEN = "#2a8a55"  # the accent series
GREEN_WASH = "#2a8a55"  # used at WASH_ALPHA for area fills
WASH_ALPHA = 0.12
GRAY_DARK = "#4f565b"  # the reference series
GRAY_CONTEXT = "#a3a9ad"  # small context marks only (e.g. single drafts), always with a label
LIGHT_GREEN_TINT = "#e6f2ea"  # slide accents, never a data mark

FONT = "Arial"
SIZE_TICK = 14
SIZE_LABEL = 15
SIZE_ANNOTATION = 14
FIGSIZE = (7.8, 4.6)  # inches; the deck places the PNG at this size, so 14 pt stays 14 pt on the slide
DPI = 300
ES_FIGSIZE = (3.0, 1.85)  # executive-summary figure, placed at this size on the Letter page
ES_SIZE = 7.5


def apply():
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": [FONT, "Helvetica", "DejaVu Sans"],
        "font.size": SIZE_TICK,
        "axes.edgecolor": BASELINE,
        "axes.labelcolor": INK_SECONDARY,
        "axes.labelsize": SIZE_LABEL,
        "axes.linewidth": 1.0,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": False,
        "axes.facecolor": SURFACE,
        "figure.facecolor": SURFACE,
        "grid.color": GRID,
        "grid.linewidth": 1.0,
        "xtick.color": INK_MUTED,
        "ytick.color": INK_MUTED,
        "xtick.labelcolor": INK_SECONDARY,
        "ytick.labelcolor": INK_SECONDARY,
        "xtick.labelsize": SIZE_TICK,
        "ytick.labelsize": SIZE_TICK,
        "legend.frameon": False,
        "legend.fontsize": SIZE_TICK,
        "lines.solid_capstyle": "round",
        "lines.solid_joinstyle": "round",
        "svg.fonttype": "none",  # text stays text in the SVG
        "svg.hashsalt": "sthm2026",  # stable ids, so rebuilds are byte-identical
    })


def save(fig, stem, figures_dir):
    """PNG (for the deck) and SVG, without a creation date, so a rebuild gives the same bytes."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(figures_dir / f"{stem}.png", dpi=DPI, metadata={"Software": None})
    fig.savefig(figures_dir / f"{stem}.svg", metadata={"Date": None, "Creator": None})
