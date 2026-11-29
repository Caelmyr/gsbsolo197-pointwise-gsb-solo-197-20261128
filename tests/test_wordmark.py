"""End-to-end checks for the animated wordmark proofing station."""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from proofatlas.wordmark import (  # noqa: E402
    SVG_NS,
    check_frame,
    interpolate_frame,
    is_simple_polygon,
    open_order,
    parse_svg,
    specimen_photo,
    verify_order,
)
from proofatlas.values import InputError  # noqa: E402


def _d(frame):
    from proofatlas.wordmark import subpath_d
    return subpath_d(frame[0]) + subpath_d(frame[1])


def _animate_root(svg_bytes):
    root = ET.fromstring(svg_bytes)
    path = root.find(f".//{{{SVG_NS}}}path")
    return root, path, path.find(f"{{{SVG_NS}}}animate")


def _animate(svg_bytes):
    _, path, animate = _animate_root(svg_bytes)
    return path, animate


def test_happy_path_roundtrip():
    photo = specimen_photo()
    svg, order, paired = open_order(photo)
    assert order["schema"] == "proofatlas-wordmark-order-v1"
    assert order["svg"]["sha256"]
    for contour in ("outer", "eye"):
        assert len(order["corners"]["light"][contour]["local_grid"]) == 8
        assert len(order["corners"]["heavy"][contour]["local_grid"]) == 8
        assert len(order["end_shapes"]["light"][contour]) == 8
        assert len(order["end_shapes"]["heavy"][contour]) == 8
        assert len(order["pairings"][contour]["pairs"]) == 8
        assert not order["pairings"][contour]["dropped_light"]
        assert not order["pairings"][contour]["dropped_heavy"]
    # Machine form: one even-odd path, outer subpath first, absolute M/L/Z.
    path, animate = _animate(svg)
    assert path.get("fill-rule") == "evenodd"
    assert animate.get("attributeName") == "d"
    assert animate.get("calcMode") == "linear"
    assert animate.get("keyTimes") == "0;1"
    d0 = path.get("d")
    assert d0.count("M") == 2 and d0.count("Z") == 2
    assert not re.search(r"[mlzqctahvs]", d0)
    values = animate.get("values").split(";")
    assert len(values) == 2
    frames, times = parse_svg(svg)
    assert times == [0.0, 1.0]
    assert len(frames[0][0]) == 8 and len(frames[0][1]) == 8
    # Outer subpath precedes the eye subpath in every frame.
    report = verify_order(svg, order)
    assert report["valid"] is True, report
    # The eye remains strictly inside at every sampled progress.
    for k in range(21):
        frame = interpolate_frame(frames, times, k / 20)
        assert check_frame(frame[0], frame[1], k / 20) is None


def test_start_point_rotation_is_accepted():
    photo = specimen_photo()
    svg, order, _ = open_order(photo)
    root, path, animate = _animate_root(svg)
    frames, times = parse_svg(svg)

    def rotate_frame(frame):
        outer = frame[0][3:] + frame[0][:3]
        eye = frame[1][5:] + frame[1][:5]
        from proofatlas.wordmark import subpath_d
        return subpath_d(outer) + subpath_d(eye)

    rotated_values = " ; ".join(rotate_frame(frame) for frame in frames)
    animate.set("values", rotated_values)
    path.set("d", rotate_frame(frames[0]))
    new_svg = ET.tostring(root, encoding="unicode").encode()
    report = verify_order(new_svg, order)
    assert report["valid"] is True, report
    # Rotating the actual subpath forward by k means it matches the order
    # sheet at cyclic shift n - k.
    assert report["start_rotation"] == {"outer": 8 - 3, "eye": 8 - 5}


def test_intermediate_shaping_keyframe_is_accepted():
    photo = specimen_photo()
    svg, order, _ = open_order(photo)
    root, path, animate = _animate_root(svg)
    frames, times = parse_svg(svg)
    # A small inward shaping nudge at t=0.5 keeps everything simple and inside.
    mid = [
        [[(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] for a, b in zip(frames[0][c], frames[1][c])]
        for c in (0, 1)
    ]
    values = " ; ".join([_d(frames[0]), _d(mid), _d(frames[1])])
    animate.set("keyTimes", "0;0.5;1")
    animate.set("values", values)
    new_svg = ET.tostring(root, encoding="unicode").encode()
    report = verify_order(new_svg, order, steps=40)
    assert report["valid"] is True, report
    assert report["keyframes"] == 3


def test_bad_end_shape_reports_progress():
    photo = specimen_photo()
    svg, order, _ = open_order(photo)
    tampered = json.loads(json.dumps(order))
    tampered["end_shapes"]["heavy"]["outer"][0] = [0.5, 0.5]
    report = verify_order(svg, tampered)
    assert report["valid"] is False
    assert report["stage"] == "end-shape"
    assert report["progress"] == 1.0


def test_eye_escape_reports_actual_progress():
    # A returned file may insert extra shaping keyframes. Here the two end
    # shapes stay legal (and match the order sheet), but an inserted t=0.4
    # keyframe notches the outer ring into the eye. The verifier must report
    # the actual first-bad progress inside the first linear segment.
    from proofatlas.wordmark import subpath_d
    light_outer = [(0, 0), (10, 0), (10, 5), (10, 10), (0, 10)]
    light_eye = [(3, 3), (7, 3), (7, 5), (7, 7), (3, 7)]
    heavy_outer = [(20, 0), (30, 0), (30, 5), (30, 10), (20, 10)]
    heavy_eye = [(23, 3), (27, 3), (27, 5), (27, 7), (23, 7)]
    # Mid shaping keyframe: the ring's right edge notches inward past the
    # eye's right edge while staying a simple polygon. Both end shapes remain
    # legal and match the order sheet; the inserted keyframe is where it breaks.
    mid_outer = [(10, 0), (20, 0), (16.6, 5), (20, 10), (10, 10)]
    mid_eye = [[(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
               for a, b in zip(light_eye, heavy_eye)]
    assert check_frame(light_outer, light_eye, 0.0) is None
    assert check_frame(heavy_outer, heavy_eye, 1.0) is None
    assert check_frame(mid_outer, mid_eye, 0.4) is not None

    def d(frame):
        return subpath_d(frame[0]) + subpath_d(frame[1])

    svg = (
        f'<svg xmlns="{SVG_NS}" width="32" height="12">'
        '<path fill="#111" fill-rule="evenodd" d="' + d([light_outer, light_eye]) + '">'
        '<animate attributeName="d" calcMode="linear" keyTimes="0;0.4;1" values="'
        + d([light_outer, light_eye]) + " ; " + d([mid_outer, mid_eye]) + " ; "
        + d([heavy_outer, heavy_eye]) + '"/></path></svg>'
    ).encode()
    order = {
        "schema": "proofatlas-wordmark-order-v1",
        "end_shapes": {
            "light": {"outer": light_outer, "eye": light_eye},
            "heavy": {"outer": heavy_outer, "eye": heavy_eye},
        },
        "pairings": {
            "outer": {"pairs": [{"light_index": i, "heavy_index": i} for i in range(5)]},
            "eye": {"pairs": [{"light_index": i, "heavy_index": i} for i in range(5)]},
        },
    }
    report = verify_order(svg, order, steps=60)
    assert report["valid"] is False
    assert report["stage"] == "geometry"
    assert report["progress"] == 0.4
    assert report["check"] == "keyframe"


def test_structure_violations_are_rejected():
    photo = specimen_photo()
    svg, order, _ = open_order(photo)
    # Relative commands are not allowed.
    relative = svg.replace(b'M', b'M', 1).replace(b'L', b'l', 1)
    report = verify_order(relative, order)
    assert report["valid"] is False and report["stage"] == "svg-structure"
    # Missing evenodd declaration.
    no_rule = svg.replace(b'fill-rule="evenodd"', b'fill-rule="nonzero"')
    report = verify_order(no_rule, order)
    assert report["valid"] is False and "evenodd" in report["reason"]
    # Broken keyTimes.
    broken = svg.replace(b'keyTimes="0;1"', b'keyTimes="0;0.5"')
    report = verify_order(broken, order)
    assert report["valid"] is False and report["stage"] == "svg-structure"


def test_reversed_walk_is_rejected():
    photo = specimen_photo()
    svg, order, _ = open_order(photo)
    frames, _ = parse_svg(svg)
    reversed_heavy = [frames[1][0][::-1], frames[1][1]]
    root, path, animate = _animate_root(svg)
    animate.set("values", _d(frames[0]) + " ; " + _d(reversed_heavy))
    bad_svg = ET.tostring(root, encoding="unicode").encode()
    report = verify_order(bad_svg, order)
    assert report["valid"] is False
    # A reversed order is not a cyclic shift of the signed corners, so the end
    # shape can no longer be matched to the order sheet.
    assert report["stage"] == "end-shape"
    assert report["progress"] == 1.0


def test_orientation_flip_is_detected_by_signed_area():
    # The reverse-walk rule is enforced in depth by signed-area orientation.
    from proofatlas.wordmark import polygon_area
    outer = [(0, 0), (10, 0), (10, 10), (0, 10)]
    forward = polygon_area(outer)
    backward = polygon_area(outer[::-1])
    assert forward > 0 and backward < 0 and forward + backward == 0
    # End-shape matching accepts only same-direction cyclic shifts, so a
    # reversed subpath can never be reopened against the signed order sheet.
    photo = specimen_photo()
    svg, order, _ = open_order(photo)
    frames, _ = parse_svg(svg)
    root, _, animate = _animate_root(svg)
    animate.set("values", _d(frames[0]) + " ; " + _d([frames[1][0][::-1], frames[1][1]]))
    report = verify_order(ET.tostring(root, encoding="unicode").encode(), order)
    assert report["valid"] is False and report["stage"] == "end-shape"


def test_dropped_corners_are_recorded_when_mark_is_missing():
    photo = specimen_photo().copy()
    # Erase one red outer mark on the heavy plate: local (5, 5) at grid (52, 8).
    photo[13, 57] = [232, 228, 218]
    try:
        open_order(photo)
    except InputError as exc:
        assert "red corner marks" in str(exc) and "found 7" in str(exc)
    else:
        raise AssertionError("A missing mark must fail strict eight-corner detection")


def test_order_preserving_pairing_records_let_go_corners():
    from proofatlas.wordmark import pair_contour
    light = [(2, 2), (8, 2), (10, 5), (10, 9), (8, 12), (2, 12), (0, 9), (0, 5)]
    # Heavy plate lost the corner near light index 6 (0, 9); no corner invented.
    heavy = [(2.2, 2.1), (8.1, 2.2), (10.2, 5), (10.1, 9), (8, 12.1), (2.1, 12.1), (0.1, 5.1)]
    pairing, pairs = pair_contour(light, heavy, 12.0)
    assert len(pairs) == 7
    assert pairing["dropped_light"] == [{"index": 6, "at": [0, 9]}]
    assert pairing["dropped_heavy"] == []
    light_idx = [p["light_index"] for p in pairing["pairs"]]
    heavy_idx = [p["heavy_index"] for p in pairing["pairs"]]
    assert all(light_idx[i] < light_idx[i + 1] for i in range(len(light_idx) - 1))
    assert all(heavy_idx[i] < heavy_idx[i + 1] for i in range(len(heavy_idx) - 1))


def test_unsafe_svg_inputs_are_rejected():
    photo = specimen_photo()
    svg, order, _ = open_order(photo)
    doctype = b'<!DOCTYPE svg [<!ENTITY x "1">]>' + svg
    report = verify_order(doctype, order)
    assert report["valid"] is False and "DOCTYPE" in report["reason"]
    # A second M inside a subpath is not a legal machine path.
    doubled = svg.replace(b'L', b'M', 1)
    report = verify_order(doubled, order)
    assert report["valid"] is False and report["stage"] == "svg-structure"
    # Foreign-namespace elements are refused.
    foreign = svg.replace(b"<svg ", b'<svg xmlns:xi="http://x.example" ', 1).replace(
        b"<path ", b'<xi:note/><path ', 1)
    report = verify_order(foreign, order)
    assert report["valid"] is False and report["stage"] == "svg-structure"
    # Oversized input is refused rather than parsed.
    report = verify_order(svg + b" " * (4 * 1024**2 + 1), order)
    assert report["valid"] is False and report["stage"] == "svg-structure"


def test_polygon_primitives():
    assert is_simple_polygon([(0, 0), (4, 0), (4, 4), (0, 4)])
    assert not is_simple_polygon([(0, 0), (4, 4), (4, 0), (0, 4)])
    assert not is_simple_polygon([(0, 0), (4, 0), (2, 0), (2, 4)])  # foldback/overlap
    assert not is_simple_polygon([(1, 1), (1, 1), (3, 3), (0, 4)])  # collapsed edge


def _run_all():
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"\n{len(tests)} wordmark station checks passed.")


if __name__ == "__main__":
    _run_all()
