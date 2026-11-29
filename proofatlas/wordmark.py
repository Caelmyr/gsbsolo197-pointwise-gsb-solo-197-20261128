"""Animated wordmark proofing station.

Two 36 x 34 original plates (light then heavy) sit inside one registered
photograph.  Each plate is an outer ring wrapped around a white eye; both the
outer edge and the eye edge carry eight straight corners, marked red (outer)
or blue (eye).  The station:

* reads the vivid red / bright blue corner marks from both plates;
* walks the light corners in their original contour order and pairs each one
  with a same-colour heavy corner (no added corners, no reverse walk),
  recording every pair and every mark that has to be let go;
* opens a display-ready SVG whose two even-odd subpaths animate with linear
  d interpolation from the light geometry to the heavy geometry;
* reopens a returned SVG against the original order sheet and verifies the end
  shapes, the signed corner correspondence and the whole journey, returning a
  concrete progress point when something actually fails.
"""
from dataclasses import dataclass
from io import BytesIO
import json
import math
import re
import xml.etree.ElementTree as ET

import numpy as np
from scipy.ndimage import label

from .store import hash_data
from .values import InputError

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

LIGHT_GRID = (8, 8, 36, 34)       # left, top, width, height
HEAVY_GRID = (52, 8, 36, 34)
CORNERS_PER_CONTOUR = 8
MIN_PAIRS = 3
MAX_SAMPLE_STEPS = 192
DEFAULT_MATCH_LIMIT = 12.0
COORD_TOLERANCE = 0.6

# A mark is red/blue once its channel lead clears both grey paper and the
# opposite colour.  Vivid scarlet and bright cyan-blue clear this easily;
# dimmer distractor dots do not.
RED_LEAD = 70.0
BLUE_LEAD = 60.0
MIN_COMPONENT_PIXELS = 1


# ---------------------------------------------------------------------------
# Small geometry primitives
# ---------------------------------------------------------------------------

def _cross(a, b, c):
    """Signed cross product of (b - a) x (c - a)."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def polygon_area(points):
    """Signed shoelace area (positive for clockwise in the y-down raster)."""
    total = 0.0
    for index, (x, y) in enumerate(points):
        nx, ny = points[(index + 1) % len(points)]
        total += x * ny - nx * y
    return total / 2.0


def on_segment(a, b, p, eps=1e-9):
    if abs(_cross(a, b, p)) > eps * max(1.0, math.dist(a, b)):
        return False
    return (min(a[0], b[0]) - eps <= p[0] <= max(a[0], b[0]) + eps
            and min(a[1], b[1]) - eps <= p[1] <= max(a[1], b[1]) + eps)


def segments_intersect(a, b, c, d):
    """Proper intersection or any endpoint landing on the other segment."""
    if on_segment(a, b, c) or on_segment(a, b, d) or on_segment(c, d, a) or on_segment(c, d, b):
        return True
    c1, c2 = _cross(a, b, c), _cross(a, b, d)
    c3, c4 = _cross(c, d, a), _cross(c, d, b)
    return ((c1 > 0) != (c2 > 0)) and ((c3 > 0) != (c4 > 0))


def is_simple_polygon(points):
    """Simple closed polyline: no self contact, foldback, overlap or collapse."""
    n = len(points)
    if n < 3:
        return False
    if any(math.dist(points[i], points[(i + 1) % n]) <= 1e-9 for i in range(n)):
        return False
    for i in range(n):
        a, b = points[i], points[(i + 1) % n]
        for j in range(i + 1, n):
            c, d = points[j], points[(j + 1) % n]
            adjacent = (i == 0 and j == n - 1) or (j == i + 1)
            if adjacent:
                # Adjacent edges share exactly their common vertex; collinear
                # overlap or a doubled-back edge is a failure.
                shared = b if j == i + 1 else a
                other_c, other_d = (c, d) if j == i + 1 else (d, c)
                if on_segment(a, b, other_c) and other_c != shared:
                    return False
                if on_segment(c, d, (b if j == i + 1 else a)) and (b if j == i + 1 else a) != shared:
                    return False
                continue
            if segments_intersect(a, b, c, d):
                return False
    return True


def point_strictly_inside(polygon, point):
    """Winding-independent strict containment; boundary points are outside."""
    n = len(polygon)
    inside = False
    px, py = point
    for i in range(n):
        ax, ay = polygon[i]
        bx, by = polygon[(i + 1) % n]
        if on_segment((ax, ay), (bx, by), point):
            return False
        if (ay > py) != (by > py):
            crossing = ax + (py - ay) * (bx - ax) / (by - ay)
            if crossing > px:
                inside = not inside
    return inside


def eye_strictly_inside(outer, eye):
    """The whole white eye stays strictly inside the outer ring."""
    n = len(outer)
    for point in eye:
        if not point_strictly_inside(outer, point):
            return False
    # Also reject an eye edge touching an outer edge between its vertices.
    for i, p in enumerate(eye):
        q = eye[(i + 1) % len(eye)]
        for j in range(n):
            a, b = outer[j], outer[(j + 1) % n]
            if segments_intersect(p, q, a, b):
                return False
    return True


# ---------------------------------------------------------------------------
# Reading the two original plates out of the photograph
# ---------------------------------------------------------------------------

def _grid_bounds(grid, frame_shape):
    left, top, width, height = grid
    rows, cols = frame_shape[:2]
    if left < 0 or top < 0 or left + width > cols or top + height > rows:
        raise InputError("The registered original grids do not fit inside the photograph.")
    return left, top, left + width, top + height


def _colour_components(rgb, grid, kind):
    left, top, right, bottom = _grid_bounds(grid, rgb.shape)
    crop = rgb[top:bottom, left:right].astype(np.int16)
    red_lead = crop[:, :, 0] - np.maximum(crop[:, :, 1], crop[:, :, 2])
    blue_lead = crop[:, :, 2] - np.maximum(crop[:, :, 0], crop[:, :, 1])
    if kind == "red":
        mask = red_lead >= RED_LEAD
    else:
        mask = blue_lead >= BLUE_LEAD
    groups, count = label(mask, structure=np.ones((3, 3), dtype=int))
    components = []
    for index in range(1, count + 1):
        ys, xs = np.nonzero(groups == index)
        if len(xs) < MIN_COMPONENT_PIXELS:
            continue
        centroid = (float(xs.mean()) + left, float(ys.mean()) + top)
        components.append({"centroid": centroid, "pixels": int(len(xs))})
    return components


def _centroids(components, kind, plate):
    if len(components) != CORNERS_PER_CONTOUR:
        raise InputError(
            f"The {plate} plate must carry exactly {CORNERS_PER_CONTOUR} {kind} corner marks; "
            f"found {len(components)}."
        )
    points = [item["centroid"] for item in components]
    if len({(round(x, 6), round(y, 6)) for x, y in points}) != len(points):
        raise InputError(f"Two {kind} corner marks on the {plate} plate share a position.")
    return points


def order_contour(points):
    """Order corners around their centroid, clockwise in the y-down raster."""
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    ordered = sorted(points, key=lambda p: math.atan2(p[1] - cy, p[0] - cx))
    if polygon_area(ordered) < 0:
        ordered.reverse()
    if not is_simple_polygon(ordered):
        raise InputError("The detected corners do not form a simple contour in original order.")
    return ordered


def read_plates(rgb, options=None):
    """Read and order the red/blue corner marks of both original plates.

    Contours are returned in each plate's local grid coordinates (the grids'
    right/down positive convention), so light and heavy corners can be paired
    directly; ``origin`` carries the photo-space offset used for SVG output.
    """
    options = options or {}
    grids = {
        "light": tuple(options.get("light_grid", LIGHT_GRID)),
        "heavy": tuple(options.get("heavy_grid", HEAVY_GRID)),
    }
    plates = {}
    for plate, grid in grids.items():
        if len(grid) != 4 or any(not isinstance(v, (int, np.integer)) or v <= 0 for v in grid[2:]):
            raise InputError(f"The {plate} original grid must be left, top, width, height in pixels.")
        left, top = grid[0], grid[1]
        red_photo = order_contour(_centroids(_colour_components(rgb, grid, "red"), "red", plate))
        blue_photo = order_contour(_centroids(_colour_components(rgb, grid, "blue"), "blue", plate))
        red = [(x - left, y - top) for x, y in red_photo]
        blue = [(x - left, y - top) for x, y in blue_photo]
        if not eye_strictly_inside(red, blue):
            raise InputError(f"The white eye of the {plate} plate is not strictly inside its outer ring.")
        plates[plate] = {
            "grid": list(grid), "origin": (left, top),
            "outer": red, "eye": blue,
            "outer_photo": red_photo, "eye_photo": blue_photo,
        }
    return plates


# ---------------------------------------------------------------------------
# Order-preserving cyclic pairing (no added corners, no reverse walk)
# ---------------------------------------------------------------------------

def _order_preserving_pairs(light, heavy, limit):
    """Best forward, order-preserving alignment over every cyclic shift.

    Returns (pairs, dropped_light, dropped_heavy, cost).  Pairs keep the light
    contour order; heavy indices strictly increase, so the walk never reverses
    and no corner is ever invented.
    """
    n, m = len(light), len(heavy)
    best = None
    for shift in range(m):
        rotated = heavy[shift:] + heavy[:shift]
        # dp[i][j]: best cost pairing light[:i] with rotated[:j].
        inf = float("inf")
        dp = [[inf] * (m + 1) for _ in range(n + 1)]
        choice = [[0] * (m + 1) for _ in range(n + 1)]
        dp[0][0] = 0.0
        for i in range(n + 1):
            for j in range(m + 1):
                if i == 0 and j == 0:
                    continue
                if i > 0 and dp[i - 1][j] + limit < dp[i][j]:
                    dp[i][j], choice[i][j] = dp[i - 1][j] + limit, 1       # drop light corner
                if j > 0 and dp[i][j - 1] + limit < dp[i][j]:
                    dp[i][j], choice[i][j] = dp[i][j - 1] + limit, 2       # drop heavy corner
                if i > 0 and j > 0:
                    distance = math.dist(light[i - 1], rotated[j - 1])
                    if distance <= limit and dp[i - 1][j - 1] + distance < dp[i][j]:
                        dp[i][j], choice[i][j] = dp[i - 1][j - 1] + distance, 3
        if not math.isfinite(dp[n][m]):
            continue
        candidate_key = (dp[n][m], -_pair_count(choice, n, m))
        if best is None or candidate_key < (best[3], -len(best[0])):
            pairs_rev, li, hj = [], n, m
            dropped_l, dropped_h = [], []
            while li > 0 or hj > 0:
                move = choice[li][hj]
                if move == 0:  # defensive: an unreachable cell cannot backtrack
                    pairs_rev = None
                    break
                if move == 1:
                    dropped_l.append(li - 1)
                    li -= 1
                elif move == 2:
                    dropped_h.append((hj - 1 + shift) % m)
                    hj -= 1
                else:
                    pairs_rev.append((li - 1, (hj - 1 + shift) % m))
                    li -= 1
                    hj -= 1
            if pairs_rev is None:
                continue
            pairs = list(reversed(pairs_rev))
            # In rotated space the DP already guarantees strictly increasing
            # heavy order; reject a cyclic re-entry that would walk backwards
            # around the original heavy contour.
            rotated_positions = [(idx - shift) % m for _, idx in pairs]
            if any(rotated_positions[k] >= rotated_positions[k + 1]
                   for k in range(len(rotated_positions) - 1)):
                continue
            best = (pairs, sorted(dropped_l), sorted(dropped_h), dp[n][m])
    return best


def _pair_count(choice, n, m):
    count = 0
    while n > 0 or m > 0:
        move = choice[n][m]
        if move == 3:
            count += 1
            n, m = n - 1, m - 1
        elif move == 1:
            n -= 1
        else:
            m -= 1
    return count


def pair_contour(light, heavy, limit):
    n, m = len(light), len(heavy)
    result = _order_preserving_pairs(light, heavy, limit)
    if result is None:
        raise InputError("The corners cannot be paired while keeping the original contour order.")
    pairs, dropped_l, dropped_h, cost = result
    if len(pairs) < MIN_PAIRS:
        raise InputError(
            f"Only {len(pairs)} corners could be paired within {limit:g} px; loosen the match limit "
            "or re-check the original marks."
        )
    pairing = {
        "pairs": [
            {
                "light_index": li, "heavy_index": hi,
                "light": [round(light[li][0], 3), round(light[li][1], 3)],
                "heavy": [round(heavy[hi][0], 3), round(heavy[hi][1], 3)],
                "distance": round(math.dist(light[li], heavy[hi]), 3),
            }
            for li, hi in pairs
        ],
        "dropped_light": [
            {"index": index, "at": [round(light[index][0], 3), round(light[index][1], 3)]}
            for index in dropped_l
        ],
        "dropped_heavy": [
            {"index": index, "at": [round(heavy[index][0], 3), round(heavy[index][1], 3)]}
            for index in dropped_h
        ],
        "match_cost": round(cost, 3),
    }
    return pairing, pairs


# ---------------------------------------------------------------------------
# Display-ready SVG with linear d interpolation
# ---------------------------------------------------------------------------

def _fmt(value):
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return text or "0"


def subpath_d(points):
    parts = [f"M{_fmt(points[0][0])},{_fmt(points[0][1])}"]
    parts.extend(f"L{_fmt(x)},{_fmt(y)}" for x, y in points[1:])
    parts.append("Z")
    return "".join(parts)


def render_svg(plates, pairings, size):
    """One even-odd path: outer subpath first, eye second, absolute M/L/Z.

    Pairing works in local grid coordinates; SVG geometry is written in the
    photograph's absolute coordinates by adding each plate's grid origin.
    """
    def photo_points(plate, contour, indices):
        origin_x, origin_y = plates[plate]["origin"]
        return [(x + origin_x, y + origin_y)
                for index in indices
                for x, y in [plates[plate][contour][index]]]

    light_outer = photo_points("light", "outer", pairings["outer_light"])
    heavy_outer = photo_points("heavy", "outer", pairings["outer_heavy"])
    light_eye = photo_points("light", "eye", pairings["eye_light"])
    heavy_eye = photo_points("heavy", "eye", pairings["eye_heavy"])

    light_d = subpath_d(light_outer) + subpath_d(light_eye)
    heavy_d = subpath_d(heavy_outer) + subpath_d(heavy_eye)
    width, height = size

    svg = (
        f'<svg xmlns="{SVG_NS}" width="{width}" height="{height}" viewBox="0 0 {width} {height}">\n'
        '  <path fill="#111111" fill-rule="evenodd" d="' + light_d + '">\n'
        '    <animate attributeName="d" dur="3s" repeatCount="indefinite" '
        'calcMode="linear" keyTimes="0;1" values="' + light_d + " ; " + heavy_d + '"/>\n'
        '  </path>\n</svg>\n'
    )
    return svg.encode("utf-8"), {
        "light": {"outer": light_outer, "eye": light_eye},
        "heavy": {"outer": heavy_outer, "eye": heavy_eye},
    }


def open_order(rgb, options=None):
    """Full order: detect, pair, render the SVG and seal an order sheet."""
    options = options or {}
    limit = float(options.get("match_limit", DEFAULT_MATCH_LIMIT))
    if not 0.0 < limit <= 60.0:
        raise InputError("The corner match limit must be between 0 and 60 px.")
    plates = read_plates(rgb, options)

    outer_pairing, outer_pairs = pair_contour(plates["light"]["outer"], plates["heavy"]["outer"], limit)
    eye_pairing, eye_pairs = pair_contour(plates["light"]["eye"], plates["heavy"]["eye"], limit)

    svg_bytes, paired = render_svg(
        plates,
        {
            "outer_light": [li for li, _ in outer_pairs],
            "outer_heavy": [hi for _, hi in outer_pairs],
            "eye_light": [li for li, _ in eye_pairs],
            "eye_heavy": [hi for _, hi in eye_pairs],
        },
        (rgb.shape[1], rgb.shape[0]),
    )

    def corner_book(plate, contour):
        return {
            "local_grid": [[round(x, 3), round(y, 3)] for x, y in plates[plate][contour]],
            "photo": [[round(x, 3), round(y, 3)] for x, y in plates[plate][contour + "_photo"]],
        }

    order = {
        "schema": "proofatlas-wordmark-order-v1",
        "grids": {"light": plates["light"]["grid"], "heavy": plates["heavy"]["grid"]},
        "image": {"width": int(rgb.shape[1]), "height": int(rgb.shape[0])},
        "match_limit": limit,
        "corners": {
            plate: {contour: corner_book(plate, contour) for contour in ("outer", "eye")}
            for plate in ("light", "heavy")
        },
        "end_shapes": {
            plate: {
                contour: [[round(x, 3), round(y, 3)] for x, y in paired[plate][contour]]
                for contour in ("outer", "eye")
            }
            for plate in ("light", "heavy")
        },
        "pairings": {"outer": outer_pairing, "eye": eye_pairing},
        "svg": {"filename": "wordmark-proof.svg", "sha256": hash_data(svg_bytes)},
        "rules": {
            "fill_rule": "evenodd", "subpath_order": ["outer", "eye"],
            "commands": "absolute M, L, Z", "interpolation": "linear d keyTimes/values",
        },
    }
    # The machine must pass its own inspection before the order leaves.
    self_check = verify_order(svg_bytes, order)
    if not self_check["valid"]:
        raise RuntimeError(f"Internal wordmark self-check failed: {self_check['reason']}")
    return svg_bytes, order, paired


# ---------------------------------------------------------------------------
# Reopening a returned SVG
# ---------------------------------------------------------------------------

_PATH_TOKEN = re.compile(r"[MLZmlz]|-?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?")
_NUMBER = re.compile(r"-?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?")


def _fail(stage, progress, reason, **extra):
    report = {"valid": False, "stage": stage, "progress": progress, "reason": reason}
    report.update(extra)
    return report


def parse_d_attribute(d_text):
    """Two absolute subpaths, each M ... L ... Z; nothing else is accepted."""
    tokens = _PATH_TOKEN.findall(d_text)
    if "".join(tokens) != re.sub(r"[\s,]+", "", d_text):
        raise InputError("The path d attribute may only contain absolute M, L and Z commands.")
    subpaths, current = [], []
    expect_move = True
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == "M":
            if not expect_move or current:
                raise InputError("Each subpath starts with exactly one M command.")
            index += 1
            if index + 1 >= len(tokens) or not _NUMBER.fullmatch(tokens[index]) or not _NUMBER.fullmatch(tokens[index + 1]):
                raise InputError("Each path command needs two numeric coordinates.")
            x, y = float(tokens[index]), float(tokens[index + 1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise InputError("Path coordinates must be finite numbers.")
            current.append((x, y))
            index += 2
            expect_move = False
        elif token == "L":
            if expect_move:
                raise InputError("A subpath must start with an M command.")
            index += 1
            if index + 1 >= len(tokens) or not _NUMBER.fullmatch(tokens[index]) or not _NUMBER.fullmatch(tokens[index + 1]):
                raise InputError("Each path command needs two numeric coordinates.")
            x, y = float(tokens[index]), float(tokens[index + 1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise InputError("Path coordinates must be finite numbers.")
            current.append((x, y))
            index += 2
        elif token == "Z":
            if len(current) < 3:
                raise InputError("Each subpath needs at least three corners before Z.")
            subpaths.append(current)
            current = []
            expect_move = True
            index += 1
        else:
            raise InputError("Only absolute M, L and Z path commands are supported.")
    if current or len(subpaths) != 2:
        raise InputError("The machine path must contain exactly two closed subpaths.")
    return subpaths


def parse_svg(svg_bytes):
    if not isinstance(svg_bytes, (bytes, bytearray)) or not svg_bytes or len(svg_bytes) > 4 * 1024**2:
        raise InputError("Provide a nonempty wordmark SVG of at most 4 MiB.")
    lowered = svg_bytes.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        raise InputError("The SVG must not contain a DOCTYPE or custom entity declarations.")
    # Defence in depth even though a DOCTYPE is already refused: no entity refs.
    if re.search(rb"&(?!#\d+;|#x[0-9a-fA-F]+;|amp;|lt;|gt;|quot;|apos;)", svg_bytes):
        raise InputError("The SVG must not use XML entity references.")
    try:
        root = ET.fromstring(svg_bytes)
    except ET.ParseError as exc:
        raise InputError("The returned file is not a well-formed SVG.") from exc
    if root.tag != f"{{{SVG_NS}}}svg":
        raise InputError("The returned file is not an SVG document in the supported namespace.")
    paths = [node for node in root.iter() if node.tag == f"{{{SVG_NS}}}path"]
    if len(paths) != 1:
        raise InputError("The machine uses exactly one even-odd fill path.")
    path = paths[0]
    if any(node.tag.startswith("{") and not node.tag.startswith(f"{{{SVG_NS}}}") for node in root.iter()):
        raise InputError("All SVG elements must use the supported SVG namespace.")
    if path.get("transform") is not None or any(node.get("transform") is not None for node in root.iter()):
        raise InputError("Transformed geometry cannot be reopened against the original order.")
    fill_rule = (path.get("fill-rule") or "").lower()
    if fill_rule != "evenodd":
        raise InputError("The path must declare fill-rule evenodd.")
    d_text = path.get("d")
    if not d_text:
        raise InputError("The path has no d attribute.")
    frames = [parse_d_attribute(d_text)]

    animates = [node for node in path if node.tag == f"{{{SVG_NS}}}animate"]
    foreign = [node for node in root.iter() if node.tag not in (
        f"{{{SVG_NS}}}svg", f"{{{SVG_NS}}}path", f"{{{SVG_NS}}}animate")]
    if foreign:
        raise InputError("The SVG may only contain the machine path and its d animation.")
    if len(animates) != 1:
        raise InputError("The path needs one animate element for its d attribute.")
    animate = animates[0]
    if animate.get("attributeName") != "d":
        raise InputError("The animate element must target the d attribute.")
    if (animate.get("calcMode") or "linear").lower() != "linear":
        raise InputError("The d animation must use calcMode linear.")
    times_text = animate.get("keyTimes")
    values_text = animate.get("values")
    if not times_text or not values_text:
        raise InputError("The d animation needs keyTimes and values.")
    try:
        key_times = [float(part) for part in times_text.replace(";", ",").split(",") if part.strip()]
    except ValueError as exc:
        raise InputError("keyTimes must be numeric.") from exc
    if any(not math.isfinite(value) or not 0.0 <= value <= 1.0 for value in key_times):
        raise InputError("keyTimes must be finite values between 0 and 1.")
    if len(key_times) < 2 or key_times[0] != 0.0 or key_times[-1] != 1.0:
        raise InputError("keyTimes must start at 0 and end at 1.")
    if any(key_times[i] >= key_times[i + 1] for i in range(len(key_times) - 1)):
        raise InputError("keyTimes must be strictly increasing.")
    value_parts = [part.strip() for part in values_text.split(";")]
    if len(value_parts) != len(key_times):
        raise InputError("values and keyTimes must list the same number of frames.")
    for part in value_parts[1:]:
        frames.append(parse_d_attribute(part))
    counts = {(len(frame[0]), len(frame[1])) for frame in frames}
    if len(counts) != 1:
        raise InputError("Every animation frame must keep the same two subpaths and corner counts.")
    return frames, key_times


def _same_cycle(actual, expected, tolerance):
    n = len(actual)
    if n != len(expected):
        return None
    for shift in range(n):
        if all(math.dist(actual[(i + shift) % n], expected[i]) <= tolerance for i in range(n)):
            return shift
    return None


def check_frame(outer, eye, progress):
    if not is_simple_polygon(outer):
        return _fail("geometry", progress, "The outer ring is not a simple closed line (touch, foldback, overlap or collapse).",
                     contour="outer")
    if not is_simple_polygon(eye):
        return _fail("geometry", progress, "The eye is not a simple closed line (touch, foldback, overlap or collapse).",
                     contour="eye")
    if not eye_strictly_inside(outer, eye):
        return _fail("geometry", progress, "The white eye is not strictly inside the outer ring at this progress.")
    return None


def interpolate_frame(frames, times, progress):
    """Linear d interpolation at an arbitrary normalized progress."""
    if progress <= times[0]:
        segment, u = 0, 0.0
    elif progress >= times[-1]:
        segment, u = len(times) - 2, 1.0
    else:
        segment = next(k for k in range(len(times) - 1) if times[k] <= progress <= times[k + 1])
        span = times[segment + 1] - times[segment]
        u = 0.0 if span == 0 else (progress - times[segment]) / span
    before, after = frames[segment], frames[segment + 1]
    return [
        [
            [(1 - u) * a[0] + u * b[0], (1 - u) * a[1] + u * b[1]]
            for a, b in zip(before[contour], after[contour])
        ]
        for contour in (0, 1)
    ]


def verify_order(svg_bytes, order, *, steps=48, tolerance=COORD_TOLERANCE):
    """Verify a returned SVG against the original order sheet."""
    if not isinstance(order, dict) or order.get("schema") != "proofatlas-wordmark-order-v1":
        raise InputError("Attach the original wordmark order sheet (proofatlas-wordmark-order-v1).")
    end_shapes = order.get("end_shapes")
    if not isinstance(end_shapes, dict):
        raise InputError("The order sheet is missing its signed end shapes.")
    try:
        frames, key_times = parse_svg(svg_bytes)
    except InputError as exc:
        return _fail("svg-structure", None, str(exc))

    paired = order.get("pairings", {})
    expected_ends = {}
    for contour in ("outer", "eye"):
        entry = paired.get(contour)
        if not isinstance(entry, dict) or not entry.get("pairs"):
            return _fail("order-sheet", None, f"The order sheet has no signed {contour} corner pairs.")
        if contour not in end_shapes.get("light", {}) or contour not in end_shapes.get("heavy", {}):
            return _fail("order-sheet", None, f"The order sheet end shapes omit the {contour} contour.")
        expected_ends[contour] = (end_shapes["light"][contour], end_shapes["heavy"][contour])

    first, last = frames[0], frames[-1]
    shifts = {}
    for contour_index, contour in enumerate(("outer", "eye")):
        expected_light, expected_heavy = expected_ends[contour]
        shift = _same_cycle(first[contour_index], expected_light, tolerance)
        if shift is None:
            return _fail("end-shape", 0.0,
                         f"The starting {contour} subpath does not match the signed light corners.",
                         contour=contour)
        shifts[contour] = shift
        if _same_cycle(last[contour_index], expected_heavy, tolerance) is None:
            return _fail("end-shape", 1.0,
                         f"The ending {contour} subpath does not match the signed heavy corners.",
                         contour=contour)
        start_area = polygon_area(first[contour_index])
        if any(polygon_area(frame[contour_index]) * start_area <= 0 for frame in frames[1:]):
            return _fail("correspondence", None,
                         f"The {contour} walk reverses its signed contour orientation.",
                         contour=contour)

    # Keyframes themselves must hold, in declared order.
    for time, frame in zip(key_times, frames):
        failure = check_frame(frame[0], frame[1], round(time, 6))
        if failure:
            failure["check"] = "keyframe"
            return failure

    # Dense linear sweep between keyframes; then bisect the first bad moment.
    # Each segment's left keyframe was already checked, so it is a known-good
    # anchor for the bisection even when the first sample fails.
    steps = max(8, min(int(steps), MAX_SAMPLE_STEPS))
    for segment in range(len(key_times) - 1):
        start_t, end_t = key_times[segment], key_times[segment + 1]
        last_good = start_t
        for k in range(1, steps + 1):
            progress = start_t + (end_t - start_t) * k / steps
            frame = interpolate_frame(frames, key_times, progress)
            failure = check_frame(frame[0], frame[1], round(progress, 6))
            if failure:
                low, high = last_good, progress
                for _ in range(18):
                    middle = (low + high) / 2
                    probe = interpolate_frame(frames, key_times, middle)
                    if check_frame(probe[0], probe[1], middle):
                        high = middle
                    else:
                        low = middle
                frame = interpolate_frame(frames, key_times, high)
                precise = check_frame(frame[0], frame[1], round(high, 6))
                precise["check"] = "linear-interpolation"
                precise["bisect_bounds"] = [round(low, 6), round(high, 6)]
                return precise
            last_good = progress

    return {
        "valid": True,
        "stage": "complete",
        "progress": 1.0,
        "keyframes": len(key_times),
        "sampled_steps_per_segment": steps,
        "start_rotation": {"outer": shifts["outer"], "eye": shifts["eye"]},
        "signed_pairs": {
            contour: len(order["pairings"][contour]["pairs"]) for contour in ("outer", "eye")
        },
        "reason": "End shapes, signed corner correspondence and the full linear journey all hold; "
                  "the white eye stays strictly inside the outer ring.",
    }


# ---------------------------------------------------------------------------
# Procedural specimen photograph (station self-check / bench demo)
# ---------------------------------------------------------------------------

def specimen_photo(seed=7127):
    """Build a registered photograph containing the light and heavy plates."""
    rng = np.random.default_rng(seed)
    width, height = 96, 48
    photo = np.full((height, width, 3), [232, 228, 218], dtype=np.uint8)

    def draw(grid, outer, eye, scarlet, blue):
        left, top, _, _ = grid
        # Single-pixel marks: the detector keys on the vivid/bright channel
        # lead, not on blob size, so one pixel is a valid original corner.
        for points, colour in ((outer, scarlet), (eye, blue)):
            for x, y in points:
                photo[top + y, left + x] = colour

    light_outer = [(6, 4), (28, 4), (33, 10), (33, 24), (28, 30), (6, 30), (2, 24), (2, 10)]
    light_eye = [(12, 11), (22, 11), (26, 15), (26, 21), (22, 25), (12, 25), (9, 21), (9, 15)]
    # Heavy plate: a genuine deformation, still eight straight corners each.
    heavy_outer = [(5, 5), (29, 3), (34, 11), (32, 25), (27, 31), (7, 29), (1, 23), (3, 9)]
    heavy_eye = [(13, 12), (23, 10), (27, 16), (25, 22), (21, 26), (11, 24), (8, 20), (10, 14)]

    draw(LIGHT_GRID, light_outer, light_eye, (228, 26, 32), (24, 138, 236))
    draw(HEAVY_GRID, heavy_outer, heavy_eye, (228, 26, 32), (24, 138, 236))

    # Distractor dots that must never be mistaken for vivid/bright corners.
    for _ in range(10):
        x, y = int(rng.integers(0, width)), int(rng.integers(0, height))
        photo[y, x] = (int(rng.integers(60, 150)),) * 3
    photo[40, 20] = (150, 96, 96)
    photo[42, 70] = (96, 120, 150)
    return photo
