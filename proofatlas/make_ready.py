"""Letterpress make-ready packing bench: original make-ready sheets and returned strip checks.

The bed carries seven type islands on a fixed five-by-five layout.  A make-ready
order reads each island's original bite and the two original packing strips from an
original bed photograph, proposes actual packing positions that keep coloured groups
printing clear, and later verifies the pressure-sensitive return strips against the
same clamping zero position.
"""
from itertools import combinations
import math

import numpy as np

from .colour import rgb_luma
from .values import InputError, integer, rounded, sequence, text_value, value_range

ISLAND_COUNT = 7
# Occupied cells (row, column) of the 5x5 bed, numbered top-to-bottom, left-to-right.
BED_LAYOUT = ((0, 0), (0, 2), (0, 4), (2, 0), (2, 2), (2, 4), (4, 2))
BED_ORIGIN = (24, 24)          # (x, y) of the top-left 5x5 bed cell centre
BED_PITCH = 18                 # pixels between adjacent bed cells
HEIGHT_ROW = 118               # row carrying the seven original height rulers
HEIGHT_X0 = 15                 # first ruler tick column
HEIGHT_STEP = 2                # pixels between ruler ticks
STRIP_ROW = 134                # returned packing thickness rulers
PRESSURE_ROWS = (146, 154)     # shallow and deep pressure-sensitive return rows
PRESSURE_X0 = 15
PRESSURE_STEP = 3
PRESSURE_TICKS = 20            # pressure reading = round(20 * pressure)
TICK_THICKNESS = 0.05          # one copper tick = 0.05 unit
STRIP_TICKS = 8                # each original packing strip is eight copper ticks
STRIP_THICKNESS = STRIP_TICKS * TICK_THICKNESS
BITE_FACTOR = 0.10
BITE_OFFSET = 0.05
PRESS_MIN = 0.18
PRESS_MAX = 0.85
ZERO_LIMIT = 0.18
SHALLOW_FEED = -0.12           # shallow pass, measured at island 2
DEEP_FEED = 0.12               # deep pass, measured at island 1
SOLID_DARK = 0.25              # linear-light threshold for a solid square centre or tick


def influence_matrix():
    """Bed-felt influence a_ij = 0.8/(1+r^2/9), plus 0.2 self-sink at the loaded island."""
    n = ISLAND_COUNT
    matrix = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            ri, ci = BED_LAYOUT[i]
            rj, cj = BED_LAYOUT[j]
            distance = math.hypot(ri - rj, ci - cj)
            matrix[i, j] = 0.8 / (1.0 + distance * distance / 9.0)
            if i == j:
                matrix[i, j] += 0.2
    return matrix


INFLUENCE = influence_matrix()


def bed_centres():
    """Pixel (x, y) centre of each island's solid square, in numbering order."""
    x0, y0 = BED_ORIGIN
    return [(x0 + col * BED_PITCH, y0 + row * BED_PITCH) for row, col in BED_LAYOUT]


def _solid(value):
    return value <= SOLID_DARK


def read_bed_colours(frame):
    """Read the solid square centre colour of every island, classifying red/blue/black."""
    light = rgb_luma(frame.rgb)
    colours = []
    pixels = []
    for index, (x, y) in enumerate(bed_centres(), 1):
        if not frame.valid[y, x]:
            raise InputError(f"Island {index} bed centre at ({x}, {y}) is outside the measured support.")
        r, g, b = (int(channel) for channel in frame.rgb[y, x])
        pixels.append([r, g, b])
        if r > g + 25 and r > b + 25 and r >= 90:
            colours.append("red")
        elif b > r + 25 and b > g + 15 and b >= 90:
            colours.append("blue")
        elif _solid(float(light[y, x])):
            colours.append("black")
        else:
            raise InputError(f"Island {index} bed centre is not a clear red, blue or black solid.")
    return colours, pixels


def _ruler_ticks(frame, row, x0, step, maximum, label, *, contiguous=True):
    """Count solid tick marks along a horizontal ruler.

    Contiguous rulers stop at the first non-solid tick (height, packing and
    pressure scales all read a run of solid marks from their own start).  When
    ``contiguous`` is False an unsupported pixel is skipped instead of ending the run.
    """
    height, width = frame.shape
    if not (0 <= row < height):
        raise InputError(f"{label} row {row} lies outside the photograph.")
    light = rgb_luma(frame.rgb)
    count = 0
    for tick in range(maximum):
        x = x0 + tick * step
        if not (0 <= x < width):
            raise InputError(f"{label} tick column {x} lies outside the photograph.")
        if not frame.valid[row, x]:
            if contiguous:
                break
            continue  # an unsupported pressure tick is simply absent from this reading
        solid = _solid(float(light[row, x]))
        if contiguous and not solid:
            break
        if solid:
            count += 1
    return count


def read_bites(frame):
    """Original bite of each island: black tick count * 0.10 + 0.05."""
    ticks = [
        _ruler_ticks(frame, HEIGHT_ROW, HEIGHT_X0 + i * 28, HEIGHT_STEP, 12, f"Island {i + 1} height ruler")
        for i in range(ISLAND_COUNT)
    ]
    return [BITE_OFFSET + count * BITE_FACTOR for count in ticks], ticks


def read_strip_inventory(frame):
    """The two original packing strips in the upper right, eight copper ticks each."""
    height, width = frame.shape
    light = rgb_luma(frame.rgb)
    found = []
    # scan the upper-right region row by row; each strip is one run of eight solid ticks
    for row in range(0, HEIGHT_ROW):
        candidate_x = [x for x in range(width // 2, width - STRIP_TICKS * HEIGHT_STEP + 1)]
        marks = np.zeros(width, dtype=bool)
        for x in candidate_x:
            columns = [x + k * HEIGHT_STEP for k in range(STRIP_TICKS)]
            marks[x] = all(frame.valid[row, cx] and _solid(float(light[row, cx])) for cx in columns)
        for x in candidate_x:
            if marks[x] and not marks[x - 1]:
                found.append({"start_x": x, "row": row, "ticks": STRIP_TICKS,
                              "thickness": STRIP_THICKNESS})
    if len(found) != 2:
        raise InputError(f"The original photograph must show exactly two eight-tick packing strips; found {len(found)}.")
    return found


def contact_solution(bite, pack, feed, matrix=INFLUENCE, tolerance=1e-9):
    """Solve the bed contact problem by enumerating the seven-island active set.

    Active (solid-pressed) islands satisfy ``M p = bite + pack + feed`` on the
    active set with strictly positive pressure.  An inactive island keeps zero
    pressure while the bed still sinks to at least ``bite + feed``; when it
    carries real packing the bed must not penetrate that strip (gap >= 0).
    The felt matrix is positive definite, so the maximal feasible active set is
    the unique physical solution.
    """
    b = np.asarray(bite, dtype=float)
    t = np.asarray(pack, dtype=float)
    if b.shape != (ISLAND_COUNT,) or t.shape != (ISLAND_COUNT,):
        raise InputError("The bed model expects seven islands.")
    solid_level = b + t + feed
    feasible = []
    for size in range(ISLAND_COUNT + 1):
        for active_tuple in combinations(range(ISLAND_COUNT), size):
            active = list(active_tuple)
            inactive = [i for i in range(ISLAND_COUNT) if i not in active]
            pressure = np.zeros(ISLAND_COUNT)
            if active:
                trial = np.linalg.solve(matrix[np.ix_(active, active)], solid_level[active])
                if np.any(trial <= tolerance):
                    continue
                pressure[active] = trial
            sink = matrix @ pressure
            gap = solid_level - sink
            if any(sink[i] < b[i] + feed - tolerance for i in inactive):
                continue
            if any(gap[i] < -tolerance for i in inactive if t[i] > tolerance):
                continue
            feasible.append((size, pressure, sink, gap,
                             np.array([i in active for i in range(ISLAND_COUNT)])))
    if not feasible:
        return None
    largest = max(item[0] for item in feasible)
    maximal = [item for item in feasible if item[0] == largest]
    if len(maximal) > 1:
        # Grazing contact can re-label a zero-pressure island; the genuinely
        # loaded solution carries the greatest total pressure.
        maximal.sort(key=lambda item: float(item[1].sum()), reverse=True)
        if abs(maximal[0][1].sum() - maximal[-1][1].sum()) <= 1e-9:
            raise InputError("The bed contact model is ambiguous for this packing arrangement.")
    _, pressure, sink, gap, active = maximal[0]
    return {"pressure": pressure, "sink": sink, "gap": gap, "active": active}


def _in_window(pressure):
    return PRESS_MIN <= pressure <= PRESS_MAX


def packing_plans(bite, colours, matrix=INFLUENCE):
    """Place the two strips on two distinct coloured islands and evaluate every option."""
    coloured = [i for i, colour in enumerate(colours) if colour in ("red", "blue")]
    red = [i for i, colour in enumerate(colours) if colour == "red"]
    blue = [i for i, colour in enumerate(colours) if colour == "blue"]
    black = [i for i, colour in enumerate(colours) if colour == "black"]
    if len(coloured) < 2:
        raise InputError("The bed needs at least two red or blue islands to seat the two strips.")
    plans = []
    for first, second in combinations(coloured, 2):
        pack = np.zeros(ISLAND_COUNT)
        pack[first] = STRIP_THICKNESS
        pack[second] = STRIP_THICKNESS
        result = contact_solution(bite, pack, 0.0, matrix)
        if result is None:
            plans.append({
                "positions": [first + 1, second + 1],
                "colours": [colours[first], colours[second]],
                "pack_thickness": [rounded(float(v), 4) for v in pack],
                "pressure": None,
                "active_islands": [],
                "red_group_clear": False,
                "blue_group_clear": False,
                "black_islands_clear": False,
                "retains_both_groups": False,
                "feasible": False,
            })
            continue
        pressure = result["pressure"]
        red_clear = bool(red) and all(_in_window(pressure[i]) for i in red)
        blue_clear = bool(blue) and all(_in_window(pressure[i]) for i in blue)
        black_clear = all(_in_window(pressure[i]) for i in black)
        plans.append({
            "positions": [first + 1, second + 1],
            "colours": [colours[first], colours[second]],
            "pack_thickness": [rounded(float(v), 4) for v in pack],
            "pressure": [rounded(float(v), 4) for v in pressure],
            "active_islands": [i + 1 for i, on in enumerate(result["active"]) if on],
            "red_group_clear": red_clear,
            "blue_group_clear": blue_clear,
            "black_islands_clear": black_clear,
            "retains_both_groups": red_clear and blue_clear and black_clear,
            "feasible": True,
        })
    both = [plan for plan in plans if plan["retains_both_groups"]]
    return plans, both


def force_at(bite, pack, feed, island, matrix=INFLUENCE):
    result = contact_solution(bite, pack, feed, matrix)
    if result is None:
        return None
    return float(result["pressure"][island])


def zero_offset_window(bite, pack, island, ticks, extra, matrix=INFLUENCE):
    """Zero offsets z in [-0.18, 0.18] for which round(20*force(z+extra)) == ticks."""
    low_tick = (ticks - 0.5) / PRESSURE_TICKS
    high_tick = (ticks + 0.5) / PRESSURE_TICKS
    grid = np.linspace(-ZERO_LIMIT, ZERO_LIMIT, 721)
    forces = np.array([force_at(bite, pack, z + extra, island, matrix) for z in grid])
    valid = np.isfinite(forces)
    inside = valid & (forces >= low_tick) & (forces < high_tick)
    if not inside.any():
        return None
    return rounded(float(grid[inside].min()), 4), rounded(float(grid[inside].max()), 4)


def read_pressure_row(frame, row, starts=None):
    """Read one pressure-sensitive return row; a fully missing row returns None.

    ``starts`` gives the independent ruler start column for each island, defaulting
    to the fixed bench grid x = 15 + 3i where each ruler is read from its own start.
    """
    height, width = frame.shape
    if not (0 <= row < height):
        raise InputError(f"Pressure return row {row} lies outside the photograph.")
    if starts is None:
        starts = [PRESSURE_X0 + island * PRESSURE_STEP for island in range(ISLAND_COUNT)]
    readings = []
    supported = 0
    for island, x in enumerate(starts):
        if not (0 <= x < width) or not frame.valid[row, x]:
            readings.append(None)
            continue
        supported += 1
        readings.append(_ruler_ticks(frame, row, x, 1, 18,
                                     f"Pressure row {row} island {island + 1}", contiguous=True))
    if supported == 0:
        return None  # the whole strip is missing from this photograph
    return readings


def make_ready_order(frame, options):
    """Open the original make-ready order from an original bed photograph.

    Reads the seven island colours and bites plus the two original packing
    strips, then evaluates every way of seating the strips on two distinct
    coloured islands.  Plans that keep both the red and blue groups clear are
    listed first so the user can choose which group to retain.
    """
    colours, centre_pixels = read_bed_colours(frame)
    bite, height_ticks = read_bites(frame)
    strips = read_strip_inventory(frame)
    plans, both = packing_plans(bite, colours)
    ordered = sorted(plans, key=lambda plan: (not plan["retains_both_groups"], plan["positions"]))
    red = [i + 1 for i, colour in enumerate(colours) if colour == "red"]
    blue = [i + 1 for i, colour in enumerate(colours) if colour == "blue"]
    black = [i + 1 for i, colour in enumerate(colours) if colour == "black"]
    label = text_value(options.get("worksheet_label", "Make-ready order"), "Make-ready note", 80)
    statistics = {
        "islands": ISLAND_COUNT,
        "red_islands": len(red),
        "blue_islands": len(blue),
        "black_islands": len(black),
        "original_strips": len(strips),
        "strip_thickness": STRIP_THICKNESS,
        "feasible_plans": sum(1 for plan in plans if plan["feasible"]),
        "plans_retaining_both_groups": len(both),
    }
    islands = [
        {"island": i + 1, "colour": colours[i], "bed_centre": bed_centres()[i],
         "bed_centre_rgb": centre_pixels[i], "height_ticks": height_ticks[i],
         "original_bite": rounded(bite[i], 4)}
        for i in range(ISLAND_COUNT)
    ]
    report = {
        "title": "Letterpress make-ready order",
        "statistics": statistics,
        "islands": islands,
        "original_strips": strips,
        "packing_plans": ordered,
        "groups": {"red_islands": red, "blue_islands": blue, "black_islands": black},
        "guidance": {
            "worksheet_label": label,
            "grid": list(frame.shape),
            "orientation": frame.metadata.orientation,
            "source_scale_mm": frame.metadata.mm_per_pixel,
            "colours": colours,
            "original_bite": [rounded(value, 4) for value in bite],
            "height_ticks": height_ticks,
            "strip_inventory": strips,
            "bed_centres": bed_centres(),
        },
        "legend": "Read directly from the original bed photograph; choose a plan to retain the red or blue group.",
    }
    support = frame.valid.copy()
    marked = np.zeros(frame.shape, dtype=bool)
    for x, y in bed_centres():
        marked[y, x] = support[y, x]
    return report, {"main": np.where(support, rgb_luma(frame.rgb), np.nan),
                    "support": support, "selection": marked, "uncertain": np.zeros(frame.shape, dtype=bool)}


def _actual_pack(frame):
    """Read each island's actual returned packing thickness in copper ticks at y=134."""
    ticks = [
        _ruler_ticks(frame, STRIP_ROW, HEIGHT_X0 + i * 28, HEIGHT_STEP, 12,
                     f"Island {i + 1} returned packing ruler")
        for i in range(ISLAND_COUNT)
    ]
    return ticks, [count * TICK_THICKNESS for count in ticks]


def _common_zero(pack, bite, shallow, deep, matrix):
    """Intersect the zero-offset windows implied by the two pressure rows.

    Each row tests one designated island (shallow -> island 2, deep -> island 1).
    A row whose tested reading is absent cannot contribute a window.
    """
    windows = []
    detail = []
    for row_name, ticks, island, extra in (
        ("shallow", shallow, 1, SHALLOW_FEED),
        ("deep", deep, 0, DEEP_FEED),
    ):
        observed = None if ticks is None else ticks[island]
        if observed is None:
            detail.append({"row": row_name, "tested_island": island + 1, "observed_ticks": None,
                           "zero_window": None, "usable": False})
            windows.append(None)
            continue
        window = zero_offset_window(bite, pack, island, observed, extra, matrix)
        detail.append({"row": row_name, "tested_island": island + 1, "observed_ticks": observed,
                       "zero_window": list(window) if window else None,
                       "usable": window is not None})
        windows.append(window)
    if any(window is None for window in windows):
        return None, detail
    low = max(window[0] for window in windows)
    high = min(window[1] for window in windows)
    if low > high + 1e-9:
        return None, detail
    return (rounded(low, 4), rounded(high, 4)), detail


def returned_strip_check(frame, options):
    """Verify the pressure-sensitive return strips against a saved make-ready order."""
    guide = options.get("make_ready_finding")
    if not isinstance(guide, dict):
        raise InputError("Choose a saved make-ready order to verify the return against.")
    if guide.get("grid") != list(frame.shape) or guide.get("orientation") != frame.metadata.orientation:
        raise InputError("Use a return photograph on the same detector grid and orientation.")
    bite = [value_range(value, "Saved original bite", 0.0, 2.0) for value in guide["original_bite"]]
    colours = guide["colours"]
    chosen = options.get("retained_group")
    if chosen not in ("red", "blue", "both"):
        raise InputError("State which colour group the chosen packing plan retains.")
    pack_ticks, pack = _actual_pack(frame)
    raw_starts = options.get("pressure_ruler_starts")
    if raw_starts is None:
        starts = None
    else:
        starts = [integer(value, "Pressure ruler start column", 0, frame.shape[1] - 1)
                  for value in sequence(raw_starts, "Pressure ruler start columns", ISLAND_COUNT, ISLAND_COUNT)]
    shallow = read_pressure_row(frame, PRESSURE_ROWS[0], starts)
    deep = read_pressure_row(frame, PRESSURE_ROWS[1], starts)
    shallow_missing = shallow is None or shallow[1] is None
    deep_missing = deep is None or deep[0] is None
    zero_window, zero_detail = _common_zero(pack, bite, shallow, deep, INFLUENCE)
    result = contact_solution(bite, pack, 0.0)
    decision = "accept"
    reasons = []
    # A missing strip cannot be judged at all: retake takes precedence over every reject test.
    if shallow_missing or deep_missing:
        decision = "retake"
        reasons.append("A required pressure-sensitive strip or its tested island reading is missing; retake that impression.")
    elif zero_window is None:
        decision = "reject"
        reasons.append("The two pressure strips cannot share one clamping zero position inside the allowed offset.")
    if result is None:
        if decision != "retake":
            decision = "reject"
        reasons.append("The returned packing has no feasible contact arrangement on the bed.")
        normal_pressure = [None] * ISLAND_COUNT
        active = []
    else:
        normal_pressure = [rounded(float(v), 4) for v in result["pressure"]]
        active = [i + 1 for i, on in enumerate(result["active"]) if on]
        if decision != "retake":
            # the pressure window binds every committed island that actually carries pressure
            out_of_window = [i + 1 for i in range(ISLAND_COUNT)
                             if result["pressure"][i] > 1e-9 and not _in_window(float(result["pressure"][i]))]
            if out_of_window:
                decision = "reject"
                reasons.append(f"Normal-run pressure leaves the 0.18-0.85 window at committed islands {out_of_window}.")
            groups = guide.get("groups", {})
            red = [i - 1 for i in groups.get("red_islands", [])]
            blue = [i - 1 for i in groups.get("blue_islands", [])]
            if chosen in ("red", "both") and any(not _in_window(float(result["pressure"][i])) for i in red):
                decision = "reject"
                reasons.append("The red group is not pressed clear in the normal run.")
            if chosen in ("blue", "both") and any(not _in_window(float(result["pressure"][i])) for i in blue):
                decision = "reject"
                reasons.append("The blue group is not pressed clear in the normal run.")
    report = {
        "title": "Returned make-ready strip verification",
        "decision": {"status": decision, "usable": decision == "accept",
                     "reason": " ".join(reasons) if reasons else "The returned strips match one clamping zero and the retained group prints clear."},
        "statistics": {"decision": decision, "zero_offset_found": zero_window is not None,
                       "shallow_row_missing": shallow_missing, "deep_row_missing": deep_missing},
        "returned_packing": [
            {"island": i + 1, "copper_ticks": pack_ticks[i], "thickness": rounded(pack[i], 4)}
            for i in range(ISLAND_COUNT)
        ],
        "pressure_rows": {"shallow": shallow, "deep": deep},
        "zero_offset": {"shared_window": list(zero_window) if zero_window else None, "rows": zero_detail},
        "normal_run": {"pressure": normal_pressure, "active_islands": active,
                       "pressure_window": [PRESS_MIN, PRESS_MAX]},
        "retained_group": chosen,
        "legend": "Accept only when both strips share a clamping zero and the retained colour group is clear in the normal run.",
    }
    support = frame.valid.copy()
    marked = np.zeros(frame.shape, dtype=bool)
    mark_starts = starts if starts is not None else [PRESSURE_X0 + i * PRESSURE_STEP for i in range(ISLAND_COUNT)]
    for i in range(ISLAND_COUNT):
        x = HEIGHT_X0 + i * 28
        marked[STRIP_ROW, x] = support[STRIP_ROW, x]
        for row in PRESSURE_ROWS:
            x = mark_starts[i]
            if 0 <= x < frame.shape[1]:
                marked[row, x] = support[row, x]
    return report, {"main": np.where(support, rgb_luma(frame.rgb), np.nan),
                    "support": support, "selection": marked, "uncertain": np.zeros(frame.shape, dtype=bool)}
