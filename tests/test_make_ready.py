"""Tests for the letterpress make-ready packing bench."""
import numpy as np
import pytest

from proofatlas.frame import Frame, Scene
from proofatlas.make_ready import (
    BED_LAYOUT, BED_ORIGIN, BED_PITCH, HEIGHT_ROW, HEIGHT_X0, HEIGHT_STEP,
    PRESSURE_ROWS, PRESSURE_X0, STRIP_ROW, STRIP_TICKS, STRIP_THICKNESS,
    INFLUENCE, PRESS_MIN, PRESS_MAX, SHALLOW_FEED, DEEP_FEED,
    contact_solution, make_ready_order, packing_plans, returned_strip_check,
    zero_offset_window,
)

WIDTH, HEIGHT = 240, 170
PAPER = (214, 208, 192)
RED = (190, 40, 46)
BLUE = (42, 78, 184)
BLACK = (28, 28, 30)
RULER_GAP = 20

COLOURS = ["red", "red", "blue", "black", "blue", "black", "black"]
HEIGHT_TICKS = [8, 5, 7, 1, 7, 1, 3]
BITE = np.array([0.85, 0.55, 0.75, 0.15, 0.75, 0.15, 0.35])
PACK_TICKS = [0, 8, 0, 0, 8, 0, 0]
PACK = np.array(PACK_TICKS, dtype=float) * 0.05


def put(image, x, y, colour):
    if 0 <= y < HEIGHT and 0 <= x < WIDTH:
        image[y, x] = colour


def square(image, cx, cy, colour, half=2):
    for yy in range(cy - half, cy + half + 1):
        for xx in range(cx - half, cx + half + 1):
            put(image, xx, yy, colour)


def bed_photo():
    image = np.full((HEIGHT, WIDTH, 3), PAPER, dtype=np.uint8)
    x0, y0 = BED_ORIGIN
    for (row, col), colour in zip(BED_LAYOUT, COLOURS):
        square(image, x0 + col * BED_PITCH, y0 + row * BED_PITCH,
               {"red": RED, "blue": BLUE, "black": BLACK}[colour])
    for i, ticks in enumerate(HEIGHT_TICKS):
        for k in range(ticks):
            put(image, HEIGHT_X0 + i * 28 + k * HEIGHT_STEP, HEIGHT_ROW, BLACK)
    for sx in (150, 186):
        for k in range(STRIP_TICKS):
            put(image, sx + k * HEIGHT_STEP, 40, BLACK)
    return image


def return_photo(shallow, deep, invalid_rows=()):
    image = np.full((HEIGHT, WIDTH, 3), PAPER, dtype=np.uint8)
    for i, ticks in enumerate(PACK_TICKS):
        for k in range(ticks):
            put(image, HEIGHT_X0 + i * 28 + k * HEIGHT_STEP, STRIP_ROW, BLACK)
    for row, values in ((PRESSURE_ROWS[0], shallow), (PRESSURE_ROWS[1], deep)):
        if values is None:
            continue
        for i, ticks in enumerate(values):
            for k in range(ticks):
                put(image, PRESSURE_X0 + i * RULER_GAP + k, row, BLACK)
    valid = np.ones((HEIGHT, WIDTH), dtype=bool)
    for row in invalid_rows:
        valid[row, :] = False
    return image, valid


def make_frame(rgb, valid=None, name="fixture"):
    scene = Scene.read({
        "name": name, "captured_at": "2026-11-29T09:00:00+00:00", "orientation": "upright",
        "light_mode": "reflected", "instrument": "bench", "specimen_kind": "proof-register",
        "specimen_part": "proof-field", "mm_per_pixel": 0.1, "notes": "test",
    }, synthetic=True)
    return Frame(rgb, np.ones((HEIGHT, WIDTH), dtype=bool) if valid is None else valid, scene)


def pressure_ticks(feed):
    return [int(round(v * 20)) for v in contact_solution(BITE, PACK, feed)["pressure"]]


def guide_from(order):
    guide = dict(order["guidance"])
    guide["groups"] = order["groups"]
    return guide


def test_influence_matrix_is_symmetric_positive_definite():
    assert np.allclose(INFLUENCE, INFLUENCE.T)
    assert np.all(np.linalg.eigvalsh(INFLUENCE) > 0)
    assert INFLUENCE[0, 0] == pytest.approx(1.0)


def test_bare_bed_contact_obeys_physical_rules():
    result = contact_solution(BITE, np.zeros(7), 0.0)
    assert np.all(result["pressure"] >= 0)
    inactive = ~result["active"]
    # every inactive island's bed still sinks to at least its bite
    assert np.all(result["sink"][inactive] >= BITE[inactive] - 1e-9)


def test_order_reads_bites_colours_and_proposes_plans():
    report, _ = make_ready_order(make_frame(bed_photo()), {"worksheet_label": "T"})
    assert [item["colour"] for item in report["islands"]] == COLOURS
    assert [item["height_ticks"] for item in report["islands"]] == HEIGHT_TICKS
    assert [item["original_bite"] for item in report["islands"]] == pytest.approx(BITE, abs=1e-9)
    assert len(report["original_strips"]) == 2
    plans, both = packing_plans(BITE, COLOURS)
    assert len(plans) == 6
    assert all(plan["feasible"] for plan in plans)
    # no plan clears the red group, blue group and every black island together
    assert both == []
    chosen = next(plan for plan in report["packing_plans"] if plan["positions"] == [2, 5])
    assert chosen["retains_both_groups"] is False  # black islands are not all clear
    assert chosen["red_group_clear"] and chosen["blue_group_clear"]
    assert chosen["black_islands_clear"] is False


def test_pressure_is_monotone_in_feed():
    previous = contact_solution(BITE, PACK, -0.18)["pressure"]
    for feed in np.linspace(-0.12, 0.18, 16):
        current = contact_solution(BITE, PACK, feed)["pressure"]
        assert np.all(current >= previous - 1e-9)
        previous = current


def test_zero_offset_window_contains_true_offset():
    z = 0.05
    shallow_tick = int(round(contact_solution(BITE, PACK, z + SHALLOW_FEED)["pressure"][1] * 20))
    deep_tick = int(round(contact_solution(BITE, PACK, z + DEEP_FEED)["pressure"][0] * 20))
    shallow_window = zero_offset_window(BITE, PACK, 1, shallow_tick, SHALLOW_FEED)
    deep_window = zero_offset_window(BITE, PACK, 0, deep_tick, DEEP_FEED)
    assert shallow_window and deep_window
    assert shallow_window[0] <= z <= shallow_window[1]
    assert deep_window[0] <= z <= deep_window[1]


def _return_options(guide, **extra):
    options = {"make_ready_finding": guide, "retained_group": "red",
               "pressure_ruler_starts": [PRESSURE_X0 + i * RULER_GAP for i in range(7)]}
    options.update(extra)
    return options


def test_consistent_return_is_accepted():
    order, _ = make_ready_order(make_frame(bed_photo()), {})
    z = 0.05
    shallow = pressure_ticks(z + SHALLOW_FEED)
    deep = pressure_ticks(z + DEEP_FEED)
    rgb, valid = return_photo(shallow, deep)
    report, _ = returned_strip_check(make_frame(rgb, valid, "return"), _return_options(guide_from(order)))
    assert report["decision"]["status"] == "accept"
    assert report["decision"]["usable"] is True


def test_missing_pressure_row_requires_retake():
    order, _ = make_ready_order(make_frame(bed_photo()), {})
    shallow = pressure_ticks(SHALLOW_FEED)
    deep = pressure_ticks(DEEP_FEED)
    rgb, valid = return_photo(shallow, deep, invalid_rows=(PRESSURE_ROWS[0],))
    report, _ = returned_strip_check(make_frame(rgb, valid, "return"), _return_options(guide_from(order)))
    assert report["decision"]["status"] == "retake"


def test_tampered_ticks_that_share_no_zero_are_rejected():
    order, _ = make_ready_order(make_frame(bed_photo()), {})
    shallow = pressure_ticks(SHALLOW_FEED)
    shallow[1] = 17  # island 2 (the shallow tested island) becomes physically unreachable
    deep = pressure_ticks(DEEP_FEED)
    rgb, valid = return_photo(shallow, deep)
    report, _ = returned_strip_check(make_frame(rgb, valid, "return"), _return_options(guide_from(order)))
    assert report["decision"]["status"] == "reject"
    assert report["zero_offset"]["shared_window"] is None


def test_normal_run_window_bounds():
    result = contact_solution(BITE, PACK, 0.0)
    for pressure in result["pressure"]:
        if pressure > 1e-9:
            assert PRESS_MIN <= pressure <= PRESS_MAX
    assert STRIP_THICKNESS == pytest.approx(0.4)
