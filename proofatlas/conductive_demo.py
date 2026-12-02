"""Procedural conductive strip dial photographs for repeatable station exercises.

The teaching images are ordinary registered photographs at 272 x 96 pixels.  The
engraved zero, half-volt and one volt marks sit on one native row, three pointer rows
carry the open-circuit, read head and probe indications, and a strip number badge plus
a load label badge carry the original RGB evidence used to recognise a returned strip.
"""
from datetime import datetime, timedelta, timezone

import numpy as np
from PIL import Image, ImageDraw

from .frame import Frame, Scene


WIDTH, HEIGHT = 272, 96
DIAL_SOURCE = "proofatlas-conductive-dial-v1"
DIAL_LABEL = "C-197 · Conductive strip station"

FACE = (236, 232, 219)
TICK = (43, 52, 66)          # native engraved scale colour
POINTER = (178, 44, 38)      # native pointer colour
LOAD_BADGE = (62, 96, 142)

# (name, open E, r, strip badge RGB, pointer columns)
SESSIONS = [
    ("C-197 original trial dial", 1.00, 0.460, (196, 118, 64), (218, 112, 146)),
    ("C-197 alternate pointing trial", 1.00, 0.460, (196, 118, 64), (218, 118, 149)),
    ("C-197 same-band reprint return", 1.00, 0.200, (196, 118, 64), (218, 151, 178)),
    ("C-197 wide-band reprint return", 1.00, 0.800, (196, 118, 64), (218, 85, 118)),
    ("C-197 new source-setting return", 1.02, 0.220, (196, 118, 64), (222, 150, 178)),
]

MARK_ROW = 14
MARK_COLUMNS = (18, 118, 218)
NEEDLE_ROWS = (30, 46, 62)
STRIP_POINT = (28, 80)
LOAD_POINT = (236, 80)


def dial_photo(index):
    name, emf, resistance, strip_badge, pointers = SESSIONS[index]
    chart = np.full((HEIGHT, WIDTH, 3), FACE, dtype=float)
    y, x = np.indices((HEIGHT, WIDTH))
    # Deterministic, fully supported photographic grain so every pixel stays an original.
    grain = 1.7 * np.sin(x / 9.0) + 2.0 * np.cos((x + y) / 13.0) + 1.3 * np.sin(y / 7.0)
    chart += grain[..., None]

    # A faint native scale track, then the three engraved ticks.
    track = (y >= MARK_ROW - 4) & (y <= MARK_ROW + 4) & (x >= MARK_COLUMNS[0] - 6) & (x <= MARK_COLUMNS[-1] + 6)
    chart[track] += np.array([-14, -13, -11])
    for column in MARK_COLUMNS:
        tick = (abs(x - column) <= 1) & (y >= MARK_ROW - 5) & (y <= MARK_ROW + 5)
        chart[tick] = TICK

    # The three native pointers, each a short vertical needle.
    for row, column in zip(NEEDLE_ROWS, pointers, strict=True):
        needle = (abs(x - column) <= 1) & (y >= row - 5) & (y <= row + 5)
        chart[needle] = POINTER

    image = Image.fromarray(np.rint(chart.clip(0, 255)).astype(np.uint8))
    pen = ImageDraw.Draw(image)
    # Solid badge blocks carry the RGB evidence sampled at the registered label points;
    # the human-readable captions sit outside the blocks so the sample pixels stay pure.
    pen.rectangle((14, 72, 46, 88), fill=strip_badge)
    pen.text((50, 77), "C-197 strip", fill=(40, 34, 26))
    pen.rectangle((222, 72, 254, 88), fill=LOAD_BADGE)
    pen.text((150, 77), "R40 / R80 loads", fill=(28, 34, 46))
    pen.text((60, 4), name[:38], fill=(58, 62, 54))
    return np.asarray(image)


def dial_frames():
    when = datetime(2026, 12, 1, 8, 30, tzinfo=timezone.utc)
    frames = []
    for index, (name, _emf, _resistance, _badge, _pointers) in enumerate(SESSIONS):
        native = np.ones((HEIGHT, WIDTH), dtype=bool)
        scene = Scene.read({
            "name": name,
            "captured_at": (when + timedelta(minutes=index * 7)).isoformat(),
            "orientation": "upright", "light_mode": "reflected",
            "instrument": "C-197 bench dial camera",
            "specimen_kind": "proof-register", "specimen_part": "whole-specimen",
            "mm_per_pixel": 0.05,
            "notes": "Procedural conductive strip dial; native engraved marks, pointers and label badges only.",
        }, synthetic=True)
        frames.append(Frame(dial_photo(index), native, scene))
    return frames
