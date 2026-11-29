"""Exhibition-label barcode overprint station for the proof stock ledger.

The station works entirely from registered image evidence on a module grid:

1. :func:`read_original` recovers the factory ticket from the sample strip at
   the named anchor, reads the black/white Code 128 width ruler (values 0..106,
   11 modules each from the first black module, 13-module stop), locates the two
   green registration dots that define the usable paper span, and records the
   red/blue old print cells (the scanner treats both colours as white).
2. :func:`compose_plate` lays a real, scannable Code 128 print of the same
   ticket at the print anchor with the fixed 10-module left margin and at least
   a 10-module right margin, keeping every preserved colour cell visible.
3. :func:`read_print` decodes the actual printed strip under the green ruler
   and returns a strict verdict: the ticket is only proven when every legal
   ticket consistent with the read is the same one; the original signature is
   only proven when both colour marks still show their original colour.

Clamped (unknown) cells never force a bit.  When more than one legal ticket
remains consistent the verdict is "pending"; when none remain it is "rejected".
"""

from dataclasses import dataclass

import numpy as np

from .code128 import (
    WIDTHS, STOP_WIDTHS, checksum, decode, decode_ambiguous,
    encode, symbol_modules, stop_modules, validate_ticket,
)
from .colour import luminance_from_frame
from .values import InputError, integer, text_value

# Colour classification thresholds in raw RGB (the sheet uses separable inks).
BLACK_LUMA = 90
MIN_CHROMA = 35

COLOUR_MARKS = ("red", "blue")


def _luma(pixel):
    return float(0.2126 * pixel[0] + 0.7152 * pixel[1] + 0.0722 * pixel[2])


def _classify(pixel):
    """Return one of black / red / blue / green / paper for a single pixel."""
    r, g, b = (int(v) for v in pixel)
    luma = _luma(pixel)
    chroma = max(r, g, b) - min(r, g, b)
    if luma <= BLACK_LUMA and chroma < MIN_CHROMA:
        return "black"
    if chroma >= MIN_CHROMA:
        if g >= r * 1.12 and g >= b * 1.12:
            return "green"
        if r >= g * 1.25 and r >= b * 1.25:
            return "red"
        if b >= r * 1.25 and b >= g * 1.12:
            return "blue"
    return "paper"


def _find_first_black(rgb, row, start, end):
    for column in range(start, end + 1):
        if _classify(rgb[row, column]) == "black":
            return column
    raise InputError("No black module found where the width ruler begins.")


def _read_ruler_row(rgb, row, anchor_col, values, widths):
    """Read consecutive 11-module ruler entries on one raster row."""
    cursor = _find_first_black(rgb, row, anchor_col,
                               min(rgb.shape[1] - 1, anchor_col + 4))
    first_black = cursor
    for value in values:
        bits = [
            _classify(rgb[row, cursor + offset]) == "black"
            for offset in range(11)
        ]
        runs = []
        current = bits[0]
        length = 0
        for bit in bits:
            if bit == current:
                length += 1
            else:
                runs.append(length)
                current, length = bit, 1
        runs.append(length)
        widths[value] = tuple(runs)
        if widths[value] != WIDTHS[value]:
            raise InputError(
                f"The ruler value {value} does not match the standard Code 128 pattern."
            )
        cursor += 11
    return first_black


def read_ruler(rgb, anchor_row, anchor_col, *, wrap_row=None, split=60, max_value=105):
    """Decode the black/white ruler into the machine's Code 128 width table.

    Eleven-module entries are read for values 0..105 from each entry's first
    black module.  When the ruler wraps onto ``wrap_row``, the first row holds
    values 0..split-1 and the second holds the remaining values followed by the
    value-106 stop pattern of 13 modules.  The recovered table is cross-checked
    against the standard Code 128 structure.
    """
    height, width = rgb.shape[:2]
    if not (0 <= anchor_row < height and 0 <= anchor_col < width):
        raise InputError("The width ruler anchor lies outside the photograph.")
    table = {}
    if wrap_row is None:
        first_black = _read_ruler_row(rgb, anchor_row, anchor_col, range(max_value + 1), table)
        stop_row = anchor_row
        stop_cursor = anchor_col + 11 * (max_value + 1)
    else:
        first_black = _read_ruler_row(rgb, anchor_row, anchor_col, range(split), table)
        _read_ruler_row(rgb, wrap_row, anchor_col, range(split, max_value + 1), table)
        stop_row = wrap_row
        stop_cursor = anchor_col + 11 * (max_value + 1 - split)
    stop_bits = [
        _classify(rgb[stop_row, stop_cursor + offset]) == "black"
        for offset in range(13)
    ]
    stop_runs = []
    current = stop_bits[0]
    length = 0
    for bit in stop_bits:
        if bit == current:
            length += 1
        else:
            stop_runs.append(length)
            current, length = bit, 1
    stop_runs.append(length)
    if tuple(stop_runs) != tuple(STOP_WIDTHS):
        raise InputError("The ruler does not finish with the 13-module stop pattern.")
    return {"widths": table, "stop": tuple(stop_runs), "first_black_col": first_black}


def find_green_span(rgb, green_row, search_start=0, search_end=None):
    """Locate the two green registration dots; return inclusive usable span."""
    search_end = rgb.shape[1] - 1 if search_end is None else search_end
    dots = [
        column for column in range(search_start, search_end + 1)
        if _classify(rgb[green_row, column]) == "green"
    ]
    if len(dots) < 2:
        raise InputError("Both green registration dots must be visible on the registration row.")
    return dots[0], dots[-1]


def _scanner_bits(rgb, valid, row, start, module_count):
    """Read a strip treating red and blue as white and clamping unknown cells."""
    bits, unknown = [], []
    for offset in range(module_count):
        column = start + offset
        if not valid[row, column]:
            bits.append(False)
            unknown.append(offset)
            continue
        kind = _classify(rgb[row, column])
        # The scanner reads only black; red and blue print reads as paper white.
        bits.append(kind == "black")
    return bits, unknown


def read_original(rgb, valid, options):
    """Read the factory sample strip, ruler, green span and old colour prints."""
    height, width = rgb.shape[:2]
    sample_row = integer(options.get("sample_row", 8), "Sample strip row", 0, height - 1)
    sample_col = integer(options.get("sample_col", 8), "Sample strip column", 0, width - 1)
    ruler_row = integer(options.get("ruler_row", 8), "Ruler row", 0, height - 1)
    ruler_col = integer(options.get("ruler_col", 39), "Ruler column", 0, width - 1)
    wrap_row_value = options.get("ruler_wrap_row")
    wrap_row = integer(wrap_row_value, "Ruler wrap row", 0, height - 1) if wrap_row_value is not None else None
    ruler_split = integer(options.get("ruler_split", 60), "Ruler wrap split", 1, 105)
    green_row = integer(options.get("green_row", 25), "Green registration row", 0, height - 1)
    ruler = read_ruler(rgb, ruler_row, ruler_col, wrap_row=wrap_row, split=ruler_split)
    oldprint_row = integer(options.get("oldprint_row", 8), "Old print row", 0, height - 1)
    oldprint_col = integer(options.get("oldprint_col", 21), "Old print column", 0, width - 1)

    left_green, right_green = find_green_span(rgb, green_row)
    usable_modules = right_green - left_green + 1

    # The factory strip is fully known.  Locate its real stop pattern within
    # the usable paper span and derive the total module count from it.
    integer(options.get("print_col", 30), "Print anchor column", sample_col, width - 1)
    search_end = min(right_green, width - 1)
    stop_col = _locate_stop(rgb, valid, sample_row, sample_col, search_end)
    module_count = stop_col + 13 - sample_col
    bits, unknown = _scanner_bits(rgb, valid, sample_row, sample_col, module_count)
    if unknown:
        raise InputError("The factory sample strip must be fully observed; no clamped cells allowed.")
    ticket = decode(bits)

    colours = {}
    for name, column in zip(COLOUR_MARKS, (oldprint_col, oldprint_col + 1)):
        observed = bool(valid[oldprint_row, column])
        colours[name] = {
            "column": column, "observed": observed,
            "class": _classify(rgb[oldprint_row, column]) if observed else None,
        }
    return {
        "ticket": ticket,
        "module_count": module_count,
        "usable_modules": usable_modules,
        "left_green": left_green, "right_green": right_green,
        "ruler_first_black": ruler["first_black_col"],
        "ruler_stop": list(ruler["stop"]),
        "old_colour_prints": colours,
        "both_colours_present": all(
            item["observed"] and item["class"] == name for item, name in
            ((colours["red"], "red"), (colours["blue"], "blue"))
        ),
    }


def _locate_stop(rgb, valid, row, start, end):
    target = tuple(stop_modules())
    for column in range(start, end - len(target) + 2):
        window = [
            valid[row, column + offset] and _classify(rgb[row, column + offset]) == "black"
            for offset in range(len(target))
        ]
        if window == list(target):
            return column
    raise InputError("Could not locate the Code 128 stop pattern on the sample strip.")


@dataclass(frozen=True)
class Plate:
    ticket: str
    modules: list
    symbols: list
    checksum: int
    start_col: int
    row: int
    preserved: dict
    right_margin: int
    start_set: str


def compose_plate(rgb, valid, options):
    """Compose a real Code 128 print of the factory ticket on the sheet."""
    reading = read_original(rgb, valid, options)
    ticket = text_value(options.get("ticket", reading["ticket"]), "Ticket number", 80)
    validate_ticket(ticket)
    height, width = rgb.shape[:2]
    row = integer(options.get("print_row", 8), "Print row", 0, height - 1)
    print_col = integer(options.get("print_col", 30), "Print anchor column", 0, width - 1)
    left_margin = integer(options.get("left_margin", 10), "Left blank margin", 0, width)
    min_right = integer(options.get("min_right_margin", 10), "Minimum right margin", 0, width)
    start_col = print_col - left_margin

    left_green, right_green = reading["left_green"], reading["right_green"]
    oldprint_row = integer(options.get("oldprint_row", 8), "Old print row", 0, height - 1)
    oldprint_col = integer(options.get("oldprint_col", 21), "Old print column", 0, width - 1)

    # Colour cells that share the print row and lie inside the print footprint
    # are the only ones the plate could overwrite; cells on other rows are
    # untouched and remain visible.
    colour_cells = {}
    for name, column in zip(COLOUR_MARKS, (oldprint_col, oldprint_col + 1)):
        if oldprint_row == row and valid[oldprint_row, column] and \
                _classify(rgb[oldprint_row, column]) == name:
            colour_cells[name] = column
    # First choose any legal encoding that fits the usable span and margins.
    candidate = encode(ticket)
    module_count = candidate["module_count"]
    if start_col < left_green:
        raise InputError("The print would cross the left green registration bound.")
    end_col = start_col + module_count - 1
    right_margin = right_green - end_col
    if right_margin < min_right:
        raise InputError(
            f"The print leaves only {right_margin} right modules; at least {min_right} are required."
        )

    # Convert preserved colour columns to module indices the encoder must keep white.
    forbidden = {column - start_col for column in colour_cells.values()
                 if start_col <= column <= end_col and row == oldprint_row}
    chosen = encode(ticket, avoid_black=forbidden) if forbidden else candidate
    if chosen["module_count"] != module_count:
        # Re-validate margins if the avoidance picked a longer encoding.
        end_col = start_col + chosen["module_count"] - 1
        right_margin = right_green - end_col
        if right_margin < min_right:
            raise InputError("Preserving the colour marks cannot fit inside the required margins.")

    printed = rgb.copy()
    preserved = {}
    for offset, is_black in enumerate(chosen["modules"]):
        column = start_col + offset
        if is_black:
            printed[row, column] = np.array([20, 20, 22], dtype=np.uint8)
    for name, column in colour_cells.items():
        kind = _classify(printed[row, column])
        preserved[name] = {"column": column, "class_after": kind,
                           "still_visible": kind == name}
    plate = Plate(
        ticket=ticket, modules=list(chosen["modules"]), symbols=list(chosen["symbols"]),
        checksum=chosen["checksum"], start_col=start_col, row=row, preserved=preserved,
        right_margin=right_margin, start_set=chosen["start_set"],
    )
    return printed, plate, reading


def extract_print_strip(rgb, valid, options):
    """Return the actual printed strip as a scanner bit string.

    Red and blue modules are returned as white (the scanner cannot see them);
    unsupported detector cells are listed separately as unknown rather than
    forced to a bit.  The strip spans start..inclusive-stop under the green
    registration ruler.
    """
    height, width = rgb.shape[:2]
    row = integer(options.get("print_row", 8), "Print row", 0, height - 1)
    print_col = integer(options.get("print_col", 30), "Print anchor column", 0, width - 1)
    start_col = print_col - integer(options.get("left_margin", 10), "Left margin", 0, width)
    green_row = integer(options.get("green_row", 25), "Green registration row", 0, height - 1)
    _, right_green = find_green_span(rgb, green_row)
    stop_col = _locate_stop(rgb, valid, row, start_col, right_green)
    module_count = stop_col + 13 - start_col
    bits, unknown = _scanner_bits(rgb, valid, row, start_col, module_count)
    return {
        "row": row, "start_col": start_col, "module_count": module_count,
        "bits": bits, "unknown_modules": unknown,
        "module_columns": [start_col + offset for offset in range(module_count)],
    }


def render_strip_png(modules, *, scale=4, height_px=40):
    """Render a black/white module string as an unscaled bar image (PNG bytes)."""
    from io import BytesIO
    from PIL import Image

    modules = [bool(bit) for bit in modules]
    image = Image.new("RGB", (len(modules) * scale, height_px), (250, 250, 247))
    for offset, is_black in enumerate(modules):
        if is_black:
            for x in range(offset * scale, (offset + 1) * scale):
                for y in range(height_px):
                    image.putpixel((x, y), (20, 20, 22))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def read_print(rgb, valid, options):
    """Decode the actual printed strip under the green ruler and adjudicate."""
    height, width = rgb.shape[:2]
    row = integer(options.get("print_row", 8), "Print row", 0, height - 1)
    print_col = integer(options.get("print_col", 30), "Print anchor column", 0, width - 1)
    left_margin = integer(options.get("left_margin", 10), "Left blank margin", 0, width)
    start_col = print_col - left_margin
    green_row = integer(options.get("green_row", 25), "Green registration row", 0, height - 1)
    left_green, right_green = find_green_span(rgb, green_row)
    stop_col = _locate_stop(rgb, valid, row, start_col, right_green)
    module_count = stop_col + 13 - start_col
    bits, unknown = _scanner_bits(rgb, valid, row, start_col, module_count)
    unknown_mask = [offset in set(unknown) for offset in range(module_count)]

    # Structural validity: every observed symbol must be a legal Code 128 pattern.
    observed_legal = _observed_patterns_legal(bits, unknown_mask)
    candidates = decode_ambiguous(bits, unknown_mask) if observed_legal else []

    if len(candidates) == 1:
        ticket_verdict = "proven"
        ticket = candidates[0]
    elif not candidates:
        ticket_verdict = "rejected"
        ticket = None
    else:
        ticket_verdict = "pending"
        ticket = None

    oldprint_row = integer(options.get("oldprint_row", 8), "Old print row", 0, height - 1)
    oldprint_col = integer(options.get("oldprint_col", 21), "Old print column", 0, width - 1)
    signature = {}
    for name, column in zip(COLOUR_MARKS, (oldprint_col, oldprint_col + 1)):
        observed = bool(valid[oldprint_row, column])
        kind = _classify(rgb[oldprint_row, column]) if observed else None
        # A colour that should show but has faded to paper white is not delivered.
        signature[name] = {"column": column, "observed": observed, "class": kind,
                           "intact": observed and kind == name}
    signature_intact = all(item["intact"] for item in signature.values())
    signature_verdict = "proven" if signature_intact else "rejected"

    return {
        "ticket_verdict": ticket_verdict,
        "ticket": ticket,
        "candidate_tickets": candidates,
        "unknown_modules": unknown,
        "module_count": module_count,
        "observed_patterns_legal": observed_legal,
        "signature_verdict": signature_verdict,
        "signature": signature,
        "left_green": left_green, "right_green": right_green,
        "usable_modules": right_green - left_green + 1,
        "fully_proven": ticket_verdict == "proven" and signature_verdict == "proven",
    }


def _observed_patterns_legal(bits, unknown_mask):
    """Check that every fully observed 11-module window is a real Code 128 symbol."""
    known_patterns = {tuple(symbol_modules(value)) for value in range(106)}
    known_patterns.add(tuple(stop_modules()))
    length = len(bits)
    if length < 24 or (length - 13) % 11:
        return False
    for offset in range(0, length - 13, 11):
        window = tuple(bits[offset:offset + 11])
        window_unknown = any(unknown_mask[offset:offset + 11])
        if not window_unknown and window not in known_patterns:
            return False
    stop_window = tuple(bits[length - 13:])
    stop_unknown = any(unknown_mask[length - 13:])
    if not stop_unknown and stop_window != tuple(stop_modules()):
        return False
    return True


def _frame_options(frame, options, prefix=""):
    """Pass only the station anchor keys through to the plain functions."""
    keys = (
        "sample_row", "sample_col", "ruler_row", "ruler_wrap_row", "ruler_col",
        "ruler_split", "green_row", "oldprint_row", "oldprint_col",
        "print_row", "print_col", "left_margin", "min_right_margin", "ticket",
    )
    chosen = dict(options)
    return {key: chosen[prefix + key] for key in keys if prefix + key in chosen} or chosen


def original_reading(frame, options):
    """Frame operation: read the factory ticket, ruler and old colour prints."""
    params = _frame_options(frame, options)
    reading = read_original(np.asarray(frame.rgb), frame.valid, params)
    light, _ = luminance_from_frame(frame)
    # Highlight the recovered factory strip cells as the selected evidence.
    selection = np.zeros(frame.shape, dtype=bool)
    sample_row = integer(params.get("sample_row", 8), "Sample row", 0, frame.shape[0] - 1)
    sample_col = integer(params.get("sample_col", 8), "Sample col", 0, frame.shape[1] - 1)
    selection[sample_row, sample_col:sample_col + reading["module_count"]] = True
    report = {
        "title": "Barcode overprint original reading",
        "statistics": {
            "usable_modules": reading["usable_modules"],
            "sample_module_count": reading["module_count"],
            "both_colour_prints_present": reading["both_colours_present"],
        },
        "factory_ticket": reading["ticket"],
        "green_span": [reading["left_green"], reading["right_green"]],
        "old_colour_prints": reading["old_colour_prints"],
        "legend": "Reads the factory Code 128 sample, the 0..106 width ruler and the two colour marks.",
    }
    arrays = {
        "main": light, "support": frame.valid,
        "selection": selection, "uncertain": np.zeros(frame.shape, dtype=bool),
    }
    return report, arrays


def plate_layout(frame, options):
    """Frame operation: compose the actual overprint plate and report its layout."""
    params = _frame_options(frame, options)
    printed, plate, reading = compose_plate(np.asarray(frame.rgb), frame.valid, params)
    light, _ = luminance_from_frame(frame)
    selection = np.zeros(frame.shape, dtype=bool)
    for offset, is_black in enumerate(plate.modules):
        if is_black:
            selection[plate.row, plate.start_col + offset] = True
    report = {
        "title": "Barcode overprint plate",
        "statistics": {
            "module_count": len(plate.modules),
            "right_margin_modules": plate.right_margin,
            "preserved_colour_cells": sum(1 for item in plate.preserved.values() if item["still_visible"]),
        },
        "ticket": plate.ticket,
        "symbols": plate.symbols,
        "checksum": plate.checksum,
        "start_set": plate.start_set,
        "start_col": plate.start_col,
        "row": plate.row,
        "preserved": plate.preserved,
        "factory_ticket": reading["ticket"],
        "legend": "A real checksummed Code 128 print laid inside the green ruler with the colour marks kept visible.",
    }
    arrays = {
        "main": light, "support": frame.valid,
        "selection": selection, "uncertain": np.zeros(frame.shape, dtype=bool),
    }
    return report, arrays


def printed_reading(frame, options):
    """Frame operation: adjudicate the actual printed strip and original signature."""
    params = _frame_options(frame, options)
    verdict = read_print(np.asarray(frame.rgb), frame.valid, params)
    light, _ = luminance_from_frame(frame)
    print_row = integer(params.get("print_row", 8), "Print row", 0, frame.shape[0] - 1)
    start = integer(params.get("print_col", 30), "Print anchor", 0, frame.shape[1] - 1) \
        - integer(params.get("left_margin", 10), "Left margin", 0, frame.shape[1])
    selection = np.zeros(frame.shape, dtype=bool)
    for offset in verdict["unknown_modules"]:
        selection[print_row, start + offset] = True
    report = {
        "title": "Barcode overprint receipt verdict",
        "statistics": {
            "ticket_verdict": verdict["ticket_verdict"],
            "signature_verdict": verdict["signature_verdict"],
            "candidate_count": len(verdict["candidate_tickets"]),
            "unknown_module_count": len(verdict["unknown_modules"]),
            "fully_proven": verdict["fully_proven"],
        },
        "ticket": verdict["ticket"],
        "candidate_tickets": verdict["candidate_tickets"],
        "signature": verdict["signature"],
        "usable_modules": verdict["usable_modules"],
        "legend": "Proven only when every legal read shares one ticket and both colour marks survive.",
    }
    arrays = {
        "main": light, "support": frame.valid,
        "selection": selection, "uncertain": selection,
    }
    return report, arrays
