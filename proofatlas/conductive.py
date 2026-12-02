"""Reusable conductive ink strip station for one shared band and one shared source.

The same printed conductive band serves the numbered-folder read head (load R1) and
the stockroom low-voltage probe (load R2).  Both instruments connect in turn on the
same source setting, so a single printed width has to be justified from one band and
one electromotive force.  Every conclusion here is read from native dial photographs:
the engraved 0 V, half-volt and 1 V marks and the three pointer rows are recognised by
their own colour against the actual dial face, never by substituted plate colours.
"""
import numpy as np

from .colour import luminance_from_frame, rgb_lab
from .values import InputError, integer, member, rounded, sequence, value_range


# Job-card constants for this conductive ink batch.
WIDTH_MIN = 0.25
WIDTH_MAX = 1.00
RESISTIVITY = 0.20                      # r = 0.20 / w, kilo-ohm with w in millimetres
E_MIN = 0.95
E_MAX = 1.05
READER_LOAD = 0.40                      # read head R, kilo-ohm
PROBE_LOAD = 0.80                       # low-voltage probe R, kilo-ohm
READER_MIN_VOLT = 0.60
PROBE_MAX_VOLT = 0.55
PURPOSES = ("reader", "probe")
GUIDE_SCHEMA = "proofatlas-conductive-v1"

DEFAULT_MARK_ROW = 14
DEFAULT_MARK_COLUMNS = {"zero": 18, "half": 118, "one": 218}
DEFAULT_NEEDLE_ROWS = {"open": 30, "reader": 46, "probe": 62}
DEFAULT_LABEL_POINTS = {"strip": [28, 80], "load": [236, 80]}
DEFAULT_MARK_CUE = 18.0
DEFAULT_LABEL_DELTA = 14.0
SEARCH_HALF_WIDTH = 2                  # native columns searched around a pointed position


def _xy(raw, label, height, width):
    coords = sequence(raw, label, 2, 2)
    x = integer(coords[0], label + " column", 0, width - 1)
    y = integer(coords[1], label + " row", 0, height - 1)
    return [x, y]


def _geometry(options, frame):
    height, width = frame.shape
    mark_row = integer(options.get("mark_row", DEFAULT_MARK_ROW), "Scale mark row", 0, height - 1)
    columns = options.get("mark_columns", DEFAULT_MARK_COLUMNS)
    if not isinstance(columns, dict) or set(columns) != set(DEFAULT_MARK_COLUMNS):
        raise InputError("Provide zero, half and one volt mark columns.")
    mark_columns = {
        name: integer(columns[name], f"{name} mark column", 0, width - 1) for name in DEFAULT_MARK_COLUMNS
    }
    rows = options.get("needle_rows", DEFAULT_NEEDLE_ROWS)
    if not isinstance(rows, dict) or set(rows) != set(DEFAULT_NEEDLE_ROWS):
        raise InputError("Provide open, reader and probe pointer rows.")
    needle_rows = {name: integer(rows[name], f"{name} pointer row", 0, height - 1) for name in DEFAULT_NEEDLE_ROWS}
    points = options.get("label_points", DEFAULT_LABEL_POINTS)
    if not isinstance(points, dict) or set(points) != set(DEFAULT_LABEL_POINTS):
        raise InputError("Provide the strip number and load label points.")
    label_points = {name: _xy(points[name], f"{name} label", height, width) for name in DEFAULT_LABEL_POINTS}
    raw_needles = options.get("pointer_columns")
    if raw_needles is None:
        raise InputError("Point at the three pointer positions on the native dial photograph.")
    if not isinstance(raw_needles, dict) or set(raw_needles) != set(DEFAULT_NEEDLE_ROWS):
        raise InputError("Provide open, reader and probe pointer columns.")
    pointer_columns = {
        name: integer(raw_needles[name], f"{name} pointer column", 0, width - 1) for name in DEFAULT_NEEDLE_ROWS
    }
    return {
        "mark_row": mark_row, "mark_columns": mark_columns, "needle_rows": needle_rows,
        "label_points": label_points, "pointer_columns": pointer_columns,
    }


def _face_colour(frame, row):
    lab = rgb_lab(frame.rgb)
    measured = frame.valid[row]
    if not measured.any():
        raise InputError("The scale row has no original measured pixels on this photograph.")
    return np.median(lab[row][measured], axis=0)


def _cue_scan(frame, row, expected, cue):
    """Find the native coloured cue nearest the pointed column, keeping its real colour."""
    height, width = frame.shape
    lab = rgb_lab(frame.rgb)
    face = _face_colour(frame, row)
    distance = np.linalg.norm(lab[row] - face, axis=-1)
    columns = np.arange(width)
    search = frame.valid[row] & (np.abs(columns - expected) <= SEARCH_HALF_WIDTH)
    hit = search & (distance >= cue)
    if not hit.any():
        return None
    centre = float(np.average(columns[hit], weights=distance[hit]))
    nearest = int(round(centre))
    return {
        "pointed_column": int(expected), "centre_column": rounded(centre, 4),
        "nearest_column": nearest, "within_half_column": bool(abs(centre - expected) <= 0.5 + 1e-9),
        "cue_pixels": int(hit.sum()), "native_rgb": frame.rgb[row, nearest].astype(int).tolist(),
    }


def _label_rgb(frame, point):
    x, y = point
    if not frame.valid[y, x]:
        return None
    return frame.rgb[y, x].astype(int).tolist()


def _read_dial(frame, geom, cue):
    marks = {
        name: _cue_scan(frame, geom["mark_row"], column, cue)
        for name, column in geom["mark_columns"].items()
    }
    needles = {
        name: _cue_scan(frame, row, geom["pointer_columns"][name], cue)
        for name, row in geom["needle_rows"].items()
    }
    labels = {name: _label_rgb(frame, point) for name, point in geom["label_points"].items()}
    return {"marks": marks, "needles": needles, "labels": labels}


def _missing(reading):
    return [name for name, item in reading.items() if item is None]


def _misaligned(reading):
    return [name for name, item in reading.items() if item is not None and not item["within_half_column"]]


def _volts(column, zero_centre, span):
    return (column - zero_centre) / span


def _resistance_interval(load, emf, emf_tolerance, volt, volt_tolerance):
    """r = R*(E/V - 1), monotone increasing in E and decreasing in V."""
    low = load * ((emf - emf_tolerance) / (volt + volt_tolerance) - 1.0)
    high = load * ((emf + emf_tolerance) / (volt - volt_tolerance) - 1.0)
    return low, high


def _width_interval(resistance_low, resistance_high):
    return RESISTIVITY / resistance_high, RESISTIVITY / resistance_low


def _intersect(first, second):
    low = max(first[0], second[0])
    high = min(first[1], second[1])
    return (low, high) if low <= high + 1e-12 else None


def reader_full_range_window():
    """Widths that keep V_reader >= 0.60 V across the whole allowed source range."""
    threshold = READER_MIN_VOLT * RESISTIVITY / (READER_LOAD * (E_MIN - READER_MIN_VOLT))
    return max(WIDTH_MIN, threshold), WIDTH_MAX


def probe_full_range_window():
    """Widths that keep V_probe <= 0.55 V across the whole allowed source range."""
    threshold = PROBE_MAX_VOLT * RESISTIVITY / (PROBE_LOAD * (E_MAX - PROBE_MAX_VOLT))
    return WIDTH_MIN, min(WIDTH_MAX, threshold)


def _load_envelope(width, load):
    """Worst and best terminal voltage for a printed width over the source range."""
    resistance = RESISTIVITY / width
    values = tuple(emf * load / (load + resistance) for emf in (E_MIN, E_MAX))
    return min(values), max(values)


def _common_guidance(geom, cue, dial, frame, constants):
    zero_item = dial["marks"]["zero"]
    one_item = dial["marks"]["one"]
    zero = zero_item["centre_column"] if zero_item is not None else None
    one = one_item["centre_column"] if one_item is not None else None
    span = (one - zero) if zero is not None and one is not None else None
    return {
        "schema": GUIDE_SCHEMA,
        "grid": list(frame.shape),
        "orientation": frame.metadata.orientation,
        "source_scale_mm": frame.metadata.mm_per_pixel,
        "mark_row": geom["mark_row"],
        "mark_columns": geom["mark_columns"],
        "needle_rows": geom["needle_rows"],
        "label_points": geom["label_points"],
        "pointer_columns": geom["pointer_columns"],
        "mark_cue": cue,
        "zero_centre_column": rounded(zero, 4) if zero is not None else None,
        "one_centre_column": rounded(one, 4) if one is not None else None,
        "scale_span_columns": rounded(span, 4) if span is not None else None,
        "origin_label_rgb": dial["labels"],
        **constants,
    }


def _source_checks(frame, geom, cue):
    """Read every native cue and classify structural failures versus missing evidence."""
    dial = _read_dial(frame, geom, cue)
    missing_marks = _missing(dial["marks"])
    missing_needles = _missing(dial["needles"])
    missing_labels = [name for name, rgb in dial["labels"].items() if rgb is None]
    problems = []
    if missing_marks or missing_needles or missing_labels:
        problems.append({
            "status": "pending",
            "reason": "Required native cue could not be measured: "
                      + ", ".join(missing_marks + missing_needles + missing_labels) + ".",
        })
    if not problems:
        for name in _misaligned(dial["marks"]):
            problems.append({"status": "rejected", "reason": f"The {name} scale mark is beyond the half-column allowance."})
        for name in _misaligned(dial["needles"]):
            problems.append({"status": "rejected", "reason": f"The {name} pointer is beyond the half-column allowance."})
    zero = dial["marks"]["zero"]
    one = dial["marks"]["one"]
    half = dial["marks"]["half"]
    span = None
    half_consistent = None
    if zero is not None and one is not None:
        span = one["centre_column"] - zero["centre_column"]
        if span <= 0:
            problems.append({"status": "rejected", "reason": "The real zero and one volt columns do not give a positive scale."})
        elif half is not None:
            expected_half = zero["centre_column"] + span / 2.0
            half_consistent = bool(abs(half["centre_column"] - expected_half) <= 0.5 + 1e-9)
            if not half_consistent:
                problems.append({"status": "rejected", "reason": "The half-volt mark does not agree with this photograph's own zero and one volt columns."})
    return dial, span, half_consistent, problems


def _observed_electrics(dial, span):
    """Open pointer reads the real E; loaded pointers share that same source."""
    zero = dial["marks"]["zero"]["centre_column"]
    column_tolerance = 1.0 / span                  # both pointer and zero each allow half a column
    open_centre = dial["needles"]["open"]["centre_column"]
    emf = _volts(open_centre, zero, span)
    rows = []
    resistances = {}
    for name, load in (("reader", READER_LOAD), ("probe", PROBE_LOAD)):
        needle = dial["needles"][name]["centre_column"]
        volt = _volts(needle, zero, span)
        low, high = _resistance_interval(load, emf, column_tolerance, volt, column_tolerance)
        resistances[name] = (low, high)
        rows.append({
            "load": name, "load_kohm": load, "nearest_column": dial["needles"][name]["nearest_column"],
            "voltage": rounded(volt, 6), "voltage_tolerance": rounded(column_tolerance, 6),
            "resistance_kohm_low": rounded(low, 6), "resistance_kohm_high": rounded(high, 6),
        })
    return emf, column_tolerance, rows, resistances


def _decision(problems, *, rejected_extra=()):
    all_problems = list(problems) + list(rejected_extra)
    if any(item["status"] == "rejected" for item in all_problems):
        reason = next(item["reason"] for item in all_problems if item["status"] == "rejected")
        return {"status": "rejected", "usable": False, "reason": reason}
    if all_problems:
        return {"status": "pending", "usable": False, "reason": all_problems[0]["reason"]}
    return None


def _planes(frame, dial):
    light, valid = luminance_from_frame(frame)
    detected = np.zeros(frame.shape, dtype=bool)
    uncertain = np.zeros(frame.shape, dtype=bool)
    for group in (dial["marks"], dial["needles"]):
        for item in group.values():
            if item is None:
                continue
            centre = item["nearest_column"]
            detected[:, centre] = valid[:, centre]
            for column in range(centre - SEARCH_HALF_WIDTH, centre + SEARCH_HALF_WIDTH + 1):
                if 0 <= column < frame.shape[1]:
                    uncertain[:, column] = valid[:, column]
    return {"main": light, "support": valid, "selection": detected, "uncertain": uncertain}


def conductive_plan(frame, options):
    """Save a reusable width plan from an original trial strip dial photograph."""
    cue = value_range(options.get("mark_cue", DEFAULT_MARK_CUE), "Native mark colour cue", 1.0, 120.0)
    geom = _geometry(options, frame)
    dial, span, half_consistent, problems = _source_checks(frame, geom, cue)
    constants = {
        "resistivity_kohm_mm": RESISTIVITY, "width_min_mm": WIDTH_MIN, "width_max_mm": WIDTH_MAX,
        "source_min_volt": E_MIN, "source_max_volt": E_MAX,
        "loads": {"reader": {"load_kohm": READER_LOAD, "minimum_volt": READER_MIN_VOLT},
                  "probe": {"load_kohm": PROBE_LOAD, "maximum_volt": PROBE_MAX_VOLT}},
    }
    emf = emf_tolerance = None
    electric_rows = []
    common = None
    width_interval = None
    emf_in_range = False
    if not problems:
        emf, emf_tolerance, electric_rows, resistances = _observed_electrics(dial, span)
        emf_in_range = E_MIN <= emf <= E_MAX
        if not emf_in_range:
            problems.append({"status": "rejected", "reason": f"The open pointer reads E={rounded(emf, 4)} V, outside the 0.95 to 1.05 V source setting."})
        common = _intersect(resistances["reader"], resistances["probe"])
        if common is None:
            problems.append({"status": "rejected", "reason": "The two loaded pointers cannot be explained by one band resistance on the shared source."})
        else:
            width_interval = _width_interval(common[0], common[1])
            if _intersect(width_interval, (WIDTH_MIN, WIDTH_MAX)) is None:
                problems.append({"status": "rejected", "reason": "The common band resistance implies a print width outside the 0.25 to 1.00 mm ink specification."})

    reader_window = reader_full_range_window()
    probe_window = probe_full_range_window()
    full_range = _intersect(reader_window, probe_window)
    width_windows = {
        "reader_guaranteed_mm": [rounded(reader_window[0], 6), rounded(reader_window[1], 6)],
        "probe_guaranteed_mm": [rounded(probe_window[0], 6), rounded(probe_window[1], 6)],
        "single_width_covers_full_source_range": full_range is not None,
    }

    selected_width = commitment = None
    envelope = []
    fallback = None
    if not problems:
        commitment = member(options.get("commitment", "reader"), PURPOSES, "Committed instrument purpose")
        selected_width = value_range(options.get("print_width", 0.93), "Conductive band print width", WIDTH_MIN, WIDTH_MAX)
        window = reader_window if commitment == "reader" else probe_window
        if not (window[0] <= selected_width <= window[1]):
            problems.append({
                "status": "rejected",
                "reason": f"The chosen {selected_width:.3f} mm width cannot guarantee the {commitment} purpose over the full source range.",
            })
        else:
            yielded = "probe" if commitment == "reader" else "reader"
            for name, load in (("reader", READER_LOAD), ("probe", PROBE_LOAD)):
                low, high = _load_envelope(selected_width, load)
                envelope.append({
                    "load": name, "load_kohm": load,
                    "minimum_output_volt": rounded(low, 6), "maximum_output_volt": rounded(high, 6),
                    "promise": ("kept" if (
                        name == commitment and (
                            (name == "reader" and low >= READER_MIN_VOLT)
                            or (name == "probe" and high <= PROBE_MAX_VOLT)
                        )
                    ) else "yielded" if name == yielded else "checked"),
                })
            fallback = {
                "status": "fallback_width",
                "committed_purpose": commitment,
                "yielded_purpose": yielded,
                "print_width_mm": rounded(selected_width, 6),
                "reason": "No single width satisfies both purposes across the full source range; one purpose is committed and the other is explicitly yielded.",
            }

    decision = _decision(problems) or {
        "status": "ready", "usable": True,
        "reason": "The original dial shares one band and one source; print the saved width and keep the recorded promises.",
    }
    statistics = {
        "shared_source_explains_both_loads": bool(common is not None and not any(p["status"] == "rejected" for p in problems)),
        "single_width_satisfies_both_purposes": full_range is not None,
        "open_circuit_source_volt": rounded(emf, 6) if emf is not None else None,
        "source_volt_tolerance": rounded(emf_tolerance, 6) if emf_tolerance is not None else None,
        "observed_source_within_setting": emf_in_range,
        "half_volt_mark_consistent": half_consistent,
        "committed_purpose": commitment,
        "print_width_mm": rounded(selected_width, 6) if selected_width is not None else None,
    }
    if width_interval is not None:
        statistics["observed_width_interval_mm"] = [rounded(width_interval[0], 6), rounded(width_interval[1], 6)]
    guidance = _common_guidance(geom, cue, dial, frame, constants)
    guidance.update({
        "commitment": commitment, "print_width_mm": selected_width,
        "reader_window_mm": width_windows["reader_guaranteed_mm"],
        "probe_window_mm": width_windows["probe_guaranteed_mm"],
        "full_range_single_width": full_range is not None,
    })
    report = {
        "title": "Conductive strip station plan",
        "annotation": [geom["label_points"]["strip"], geom["label_points"]["load"]],
        "statistics": statistics,
        "decision": decision,
        "fallback": fallback,
        "width_windows": width_windows,
        "scale_marks": dial["marks"],
        "pointer_readings": electric_rows,
        "native_labels": dial["labels"],
        "print_envelope": envelope,
        "guidance": guidance,
        "legend": "Native dial colours only. The open pointer is the real source; both loaded pointers must share one band resistance before a width is saved.",
    }
    return report, _planes(frame, dial)


def _identity_checks(current_dial, guide):
    limit = value_range(guide.get("verify_label_delta", DEFAULT_LABEL_DELTA), "Label colour Delta-E limit", 0.1, 80.0)
    origin = guide.get("origin_label_rgb", {})
    checks = []
    matched = True
    for name in DEFAULT_LABEL_POINTS:
        original = origin.get(name)
        current = current_dial["labels"].get(name)
        if original is None or current is None:
            delta = None
            ok = False
        else:
            delta = float(np.linalg.norm(np.asarray(rgb_lab(np.asarray([[current]], dtype=np.uint8))[0])
                                         - rgb_lab(np.asarray([[original]], dtype=np.uint8))[0]))
            ok = delta <= limit
        matched = matched and ok
        checks.append({
            "label": name, "point": guide["label_points"][name], "original_rgb": original,
            "current_rgb": current, "delta_e": rounded(delta, 4) if delta is not None else None,
            "match": bool(ok),
        })
    return checks, matched, limit


def conductive_verify(frame, options):
    """Re-read an independently imported reprint dial against the saved reusable plan."""
    guide = options.get("conductive_finding")
    if not isinstance(guide, dict) or guide.get("schema") != GUIDE_SCHEMA:
        raise InputError("Choose a saved conductive strip plan as the original finding.")
    if guide.get("grid") != list(frame.shape) or guide.get("orientation") != frame.metadata.orientation:
        raise InputError("Use a receipt photograph with the same dial raster and orientation.")
    if abs(float(guide.get("source_scale_mm", 0)) / frame.metadata.mm_per_pixel - 1) > 0.005:
        raise InputError("Use the saved dial detector spacing.")
    cue = value_range(options.get("mark_cue", guide.get("mark_cue", DEFAULT_MARK_CUE)), "Native mark colour cue", 1.0, 120.0)
    geom = {
        "mark_row": guide["mark_row"], "mark_columns": guide["mark_columns"],
        "needle_rows": guide["needle_rows"], "label_points": guide["label_points"],
        "pointer_columns": options.get("pointer_columns") or guide.get("pointer_columns"),
    }
    if not isinstance(geom["pointer_columns"], dict):
        raise InputError("Point at the three pointer positions on the current receipt photograph.")
    geom["pointer_columns"] = {
        name: integer(geom["pointer_columns"][name], f"{name} pointer column", 0, frame.shape[1] - 1)
        for name in DEFAULT_NEEDLE_ROWS
    }
    dial, span, half_consistent, problems = _source_checks(frame, geom, cue)
    identity, identity_matched, label_limit = _identity_checks(dial, guide)
    if not identity_matched and not any(p["status"] == "pending" for p in problems):
        problems.append({"status": "rejected", "reason": "The strip number or load label colour does not identify the current specimen as the original saved strip."})

    emf = emf_tolerance = None
    electric_rows = []
    common = None
    width_interval = None
    residuals = []
    commitment = guide.get("commitment")
    selected_width = guide.get("print_width_mm")
    width_fit = False
    observed_promises = []
    if not problems:
        emf, emf_tolerance, electric_rows, resistances = _observed_electrics(dial, span)
        if not E_MIN <= emf <= E_MAX:
            problems.append({"status": "rejected", "reason": f"The current open pointer reads E={rounded(emf, 4)} V, outside the allowed source setting."})
        common = _intersect(resistances["reader"], resistances["probe"])
        if common is None:
            problems.append({"status": "rejected", "reason": "The current loaded pointers exclude any common band and source explanation."})
        else:
            width_interval = _width_interval(common[0], common[1])
            in_print_range = _intersect(width_interval, (WIDTH_MIN, WIDTH_MAX))
            if in_print_range is None:
                problems.append({"status": "rejected", "reason": "The current band implies a width outside the conductive ink specification."})
            common_resistance = (common[0] + common[1]) / 2.0
            zero = dial["marks"]["zero"]["centre_column"]
            for name, load in (("reader", READER_LOAD), ("probe", PROBE_LOAD)):
                predicted_voltage = emf * load / (load + common_resistance)
                predicted_column = zero + predicted_voltage * span
                observed_column = dial["needles"][name]["nearest_column"]
                residual = observed_column - predicted_column
                residuals.append({
                    "load": name, "predicted_column": rounded(predicted_column, 4),
                    "observed_column": observed_column, "residual_column": rounded(residual, 4),
                    "within_half_column": bool(abs(residual) <= 0.5 + 1e-9),
                })
                if abs(residual) > 0.5 + 1e-9:
                    problems.append({"status": "rejected", "reason": f"The {name} pointer cannot be reproduced from one shared band resistance."})
            window = reader_full_range_window() if commitment == "reader" else probe_full_range_window()
            if in_print_range is not None:
                # The half-column allowance can widen the inferred interval beyond a single
                # printable value, so the whole band is a valid reprint when every printable
                # state inside it remains in the ink range and still overlaps the promise window.
                printable = _intersect(width_interval, (WIDTH_MIN, WIDTH_MAX))
                window_overlap = _intersect(width_interval, window)
                width_fit = printable is not None and window_overlap is not None
                if not width_fit:
                    problems.append({
                        "status": "rejected",
                        "reason": f"The current width interval {[rounded(width_interval[0], 4), rounded(width_interval[1], 4)]} mm has no printable state inside the saved {commitment} guarantee window.",
                    })
            observed = {row["load"]: row["voltage"] for row in electric_rows}
            observed_promises = [
                {"load": "reader", "observed_volt": observed.get("reader"),
                 "required_volt": READER_MIN_VOLT, "kept": observed.get("reader") is not None and observed["reader"] >= READER_MIN_VOLT},
                {"load": "probe", "observed_volt": observed.get("probe"),
                 "required_volt": PROBE_MAX_VOLT, "kept": observed.get("probe") is not None and observed["probe"] <= PROBE_MAX_VOLT},
            ]

    decision = _decision(problems) or {
        "status": "verified", "usable": True,
        "reason": f"Every state compatible with this photograph honours the saved {commitment} purpose; the yielded purpose remains recorded on the plan.",
    }
    statistics = {
        "identity_matches_original": bool(identity_matched),
        "half_volt_mark_consistent": half_consistent,
        "shared_source_explains_both_loads": common is not None,
        "open_circuit_source_volt": rounded(emf, 6) if emf is not None else None,
        "source_volt_tolerance": rounded(emf_tolerance, 6) if emf_tolerance is not None else None,
        "observed_source_within_setting": emf is not None and E_MIN <= emf <= E_MAX,
        "committed_purpose": commitment,
        "saved_plan_width_mm": selected_width,
        "observed_width_interval_mm": [rounded(width_interval[0], 6), rounded(width_interval[1], 6)] if width_interval is not None else None,
        "commitment_window_holds_across_interval": width_fit,
        "label_delta_limit": label_limit,
    }
    verify_guidance = dict(guide)
    verify_guidance["verify_label_delta"] = label_limit
    verify_guidance["last_verify_status"] = decision["status"]
    report = {
        "title": "Conductive strip receipt verify",
        "annotation": [guide["label_points"]["strip"], guide["label_points"]["load"]],
        "statistics": statistics,
        "decision": decision,
        "identity_checks": identity,
        "scale_marks": dial["marks"],
        "pointer_readings": electric_rows,
        "model_residuals": residuals,
        "observed_promises": observed_promises,
        "native_labels": dial["labels"],
        "guidance": verify_guidance,
        "legend": "The current photograph supplies its own open-circuit source and pointers. Planned widths and previous source readings are never substituted for this re-read.",
    }
    return report, _planes(frame, dial)
