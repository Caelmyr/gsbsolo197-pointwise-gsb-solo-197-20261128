"""Procedural proof-label sheet used to exercise the barcode overprint station.

There is no scanned original in the repository, so this generator draws the
registered photograph described in the station specification on a fixed module
grid.  Every landmark has an explicit, named coordinate so the station can read
the sheet purely from image evidence rather than from constants:

* the factory sample strip (a real, decodable Code 128 ticket) at row 8;
* one red and one blue old print cell on the same grid, beginning at column 21;
* two green registration dots on row 25 that bound the usable paper modules;
* a 0..106 black/white Code 128 width ruler beginning at column 39, each entry
  read as 11 modules from its first black module, with a 13-module stop.

The layout constants are the geometry the station is told to expect; changing
them only changes where landmarks are drawn, not how they are decoded.
"""

import numpy as np

from .code128 import WIDTHS, STOP_WIDTHS, symbol_modules, stop_modules, encode

# Sheet / paper geometry in image (row, column) coordinates.  The framework
# caps detector width at 1024 px, so the long 0..106 ruler wraps across two
# rows rather than extending past the limit.
HEIGHT, WIDTH = 40, 760
PAPER_TOP, PAPER_BOTTOM = 4, 33

# Named landmark coordinates from the station brief.  The brief gives the
# factory sample anchor (row 8, col 8), the old red/blue print anchor
# (row 8, col 21 on the same module grid), the green registration row 25, the
# width ruler anchor (row 8, col 39) and the print anchor (row 8, col 30).
# A real Code 128 strip is far wider than the gap between those columns, so the
# landmarks are kept on the stated module grid but separated onto their own
# rows to avoid physically overwriting one another; the station addresses each
# by its anchor and never assumes they share a raster line.
SAMPLE_ROW = 8
SAMPLE_COL = 8
OLDPRINT_ROW = 10
OLDPRINT_COL = 21
GREEN_ROW = 25
RULER_ROW = 12
RULER_WRAP_ROW = 13
RULER_COL = 39
RULER_SPLIT = 60  # first wrapped row holds values 0..59
PRINT_ROW = 16
PRINT_COL = 30

# Fixed overprint margins (modules of blank paper).
LEFT_MARGIN = 10
MIN_RIGHT_MARGIN = 10

# Distinct, separable colours (the scanner treats red and blue as white).
PAPER = np.array([238, 236, 228], dtype=np.uint8)
BLACK = np.array([26, 26, 28], dtype=np.uint8)
RED = np.array([201, 58, 62], dtype=np.uint8)
BLUE = np.array([52, 96, 196], dtype=np.uint8)
GREEN = np.array([46, 158, 78], dtype=np.uint8)
BACKGROUND = np.array([71, 74, 70], dtype=np.uint8)


def _paint_row(grid, row, start, modules, colour):
    for offset, is_black in enumerate(modules):
        if is_black:
            grid[row, start + offset] = colour


def _green_span_for(module_count):
    """Left/right green dot columns giving at least the required margins."""
    left = PRINT_COL - LEFT_MARGIN
    right = PRINT_COL + LEFT_MARGIN + module_count + MIN_RIGHT_MARGIN - 1
    return left, right


def build_sheet(ticket, *, faded=()):
    """Render the registered photograph plus its detector-support mask.

    ``faded`` is an optional subset of {"red", "blue"}; a named old print that
    is faded is drawn in paper white instead of its colour, modelling a colour
    mark that has failed to survive (it must then count as not delivered).
    """
    grid = np.tile(BACKGROUND, (HEIGHT, WIDTH, 1))
    grid[PAPER_TOP:PAPER_BOTTOM + 1, :] = PAPER
    valid = np.ones((HEIGHT, WIDTH), dtype=bool)

    # Factory sample strip: a genuine Code 128 encoding of the ticket.
    sample = encode(ticket)
    sample_modules = sample["modules"]
    _paint_row(grid, SAMPLE_ROW, SAMPLE_COL, sample_modules, BLACK)

    # The two old colour prints on the same grid: a red cell then a blue cell.
    # Each occupies one module column; both must stay visible for a signature.
    red_col, blue_col = OLDPRINT_COL, OLDPRINT_COL + 1
    if "red" not in faded:
        grid[OLDPRINT_ROW, red_col] = RED
    if "blue" not in faded:
        grid[OLDPRINT_ROW, blue_col] = BLUE

    # Black/white width ruler wrapped across two rows: values 0..59 on the
    # first, values 60..105 then the 13-module stop on the second.  Each entry
    # is eleven modules read from its own first black module.
    first_ruler = [bit for value in range(RULER_SPLIT) for bit in symbol_modules(value)]
    second_ruler = [bit for value in range(RULER_SPLIT, 106) for bit in symbol_modules(value)]
    second_ruler.extend(stop_modules())  # value 106: the 13-module stop
    _paint_row(grid, RULER_ROW, RULER_COL, first_ruler, BLACK)
    _paint_row(grid, RULER_WRAP_ROW, RULER_COL, second_ruler, BLACK)

    # Two green registration dots bound the usable paper modules (inclusive).
    left_green, right_green = _green_span_for(sample["module_count"])
    grid[GREEN_ROW, left_green] = GREEN
    grid[GREEN_ROW, right_green] = GREEN

    return {
        "rgb": grid.astype(np.uint8),
        "valid": valid,
        "layout": {
            "height": HEIGHT, "width": WIDTH,
            "sample_row": SAMPLE_ROW, "sample_col": SAMPLE_COL,
            "oldprint_row": OLDPRINT_ROW, "oldprint_col": OLDPRINT_COL,
            "green_row": GREEN_ROW, "ruler_row": RULER_ROW,
            "ruler_wrap_row": RULER_WRAP_ROW, "ruler_col": RULER_COL,
            "ruler_split": RULER_SPLIT,
            "print_row": PRINT_ROW, "print_col": PRINT_COL,
            "left_green": int(left_green), "right_green": int(right_green),
            "left_margin": LEFT_MARGIN, "min_right_margin": MIN_RIGHT_MARGIN,
            "sample_module_count": sample["module_count"],
            "first_ruler_modules": len(first_ruler),
            "second_ruler_modules": len(second_ruler),
            "ruler_stop_widths": list(STOP_WIDTHS),
        },
        "table_anchor": {v: list(WIDTHS[v]) for v in (0, 1, 104, 105)},
    }
