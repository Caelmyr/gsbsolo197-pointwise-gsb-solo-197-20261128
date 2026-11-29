"""End-to-end checks for the Code 128 overprint station (stdlib unittest only).

Run from the repository root with:  python -m unittest discover -s tests
"""

import unittest

import numpy as np

from proofatlas import overprint
from proofatlas.code128 import (
    START_B, START_C, SWITCH_TO_B, SWITCH_TO_C, checksum, decode,
    decode_ambiguous, encode, encode_all, self_check, symbol_modules,
    stop_modules, validate_ticket,
)
from proofatlas.label_sheet import BLUE, RED, build_sheet
from proofatlas.operations import TOOLS
from proofatlas.values import InputError

TICKET = "GSB19718"


def layout_options(sheet):
    layout = sheet["layout"]
    options = {
        key: layout[key]
        for key in (
            "sample_row", "sample_col", "ruler_row", "ruler_wrap_row", "ruler_col",
            "ruler_split", "green_row", "oldprint_row", "oldprint_col",
            "print_row", "print_col",
        )
    }
    options["left_margin"] = layout["left_margin"]
    options["min_right_margin"] = layout["min_right_margin"]
    return options


class Code128Tests(unittest.TestCase):
    def test_table_invariants_and_anchors(self):
        self_check()
        self.assertEqual(len(symbol_modules(0)), 11)
        self.assertEqual(len(stop_modules()), 13)
        # Independently worked weighted checksum references.
        self.assertEqual(checksum([START_C, 12, 34]), 82)
        self.assertEqual(checksum([START_B, 33, 34]), 102)

    def test_round_trips(self):
        for ticket in ["A", "Z", "9", "00", "A1", "AB12", "ABC123", "PROOF7788",
                       "12AB34CD", "12345", "1234", "GSB19718", "HELLO007WORLD"]:
            result = encode(ticket)
            self.assertEqual(decode(result["modules"]), ticket)
            for alternative in encode_all(ticket):
                self.assertEqual(decode(alternative["modules"]), ticket)

    def test_code_c_packing_and_switches(self):
        result = encode("AB1234")
        self.assertEqual(result["symbols"][:6], [START_B, 33, 34, SWITCH_TO_C, 12, 34])
        # An all-digit even run may open directly in Code C.
        self.assertEqual(encode("1234")["symbols"][0], START_C)
        # A single letter never carries a dangling switch.
        self.assertNotIn(encode("A1")["symbols"][-2], (SWITCH_TO_B, SWITCH_TO_C))

    def test_validation_rejects_bad_alphabet(self):
        with self.assertRaises(InputError):
            validate_ticket("lowercase")
        with self.assertRaises(InputError):
            validate_ticket("A-B")

    def test_avoid_black_chooses_compliant_encoding(self):
        encodings = encode_all(TICKET)
        black_sets = [{i for i, bit in enumerate(e["modules"]) if bit} for e in encodings]
        avoidable = sorted(set.union(*black_sets) - set.intersection(*black_sets))
        self.assertTrue(avoidable)
        target = avoidable[0]
        chosen = encode(TICKET, avoid_black={target})
        self.assertNotIn(target, {i for i, bit in enumerate(chosen["modules"]) if bit})
        self.assertEqual(decode(chosen["modules"]), TICKET)
        with self.assertRaises(InputError):
            encode(TICKET, avoid_black={min(set.intersection(*black_sets))})

    def test_ambiguity_and_exclusion(self):
        exact = encode(TICKET)["modules"]
        self.assertEqual(decode_ambiguous(exact, [False] * len(exact)), [TICKET])
        # A hand-built partial strip admits both single-letter tickets.
        a, b = encode("A")["modules"], encode("B")["modules"]
        differing = [i for i in range(len(a)) if a[i] != b[i]]
        mask = [i in differing for i in range(len(a))]
        candidates = decode_ambiguous(a, mask)
        self.assertIn("A", candidates)
        self.assertIn("B", candidates)
        # A bitwise-complement of a legal strip excludes every ticket.
        self.assertEqual(decode_ambiguous([not bit for bit in exact], [False] * len(exact)), [])

    def test_corruption_rejected(self):
        modules = encode(TICKET)["modules"].copy()
        modules[5] = not modules[5]
        with self.assertRaises(InputError):
            decode(modules)


class StationTests(unittest.TestCase):
    def setUp(self):
        self.sheet = build_sheet(TICKET)
        self.options = layout_options(self.sheet)

    def test_read_original_recovers_ticket_and_marks(self):
        reading = overprint.read_original(self.sheet["rgb"], self.sheet["valid"], self.options)
        self.assertEqual(reading["ticket"], TICKET)
        self.assertTrue(reading["both_colours_present"])
        self.assertEqual(reading["ruler_stop"], [2, 3, 3, 1, 1, 1, 2])
        self.assertGreaterEqual(
            reading["usable_modules"],
            reading["module_count"] + self.options["left_margin"] + self.options["min_right_margin"],
        )

    def test_plate_respects_margins_and_keeps_colours(self):
        printed, plate, _ = overprint.compose_plate(
            self.sheet["rgb"], self.sheet["valid"], self.options
        )
        self.assertEqual(plate.ticket, TICKET)
        self.assertEqual(plate.start_col, self.options["print_col"] - 10)
        self.assertGreaterEqual(plate.right_margin, 10)
        verdict = overprint.read_print(printed, self.sheet["valid"], self.options)
        self.assertTrue(verdict["fully_proven"])
        self.assertEqual(verdict["ticket"], TICKET)

    def test_unknown_cells_can_still_prove_ticket(self):
        printed, plate, _ = overprint.compose_plate(
            self.sheet["rgb"], self.sheet["valid"], self.options
        )
        common = set.intersection(
            *({i for i, bit in enumerate(e["modules"]) if bit} for e in encode_all(TICKET))
        )
        valid = self.sheet["valid"].copy()
        valid[plate.row, plate.start_col + min(common)] = False
        verdict = overprint.read_print(printed, valid, self.options)
        self.assertEqual(verdict["ticket_verdict"], "proven")
        self.assertEqual(verdict["ticket"], TICKET)

    def test_pending_when_two_tickets_remain(self):
        sheet = build_sheet("A")
        options = layout_options(sheet)
        printed, plate, _ = overprint.compose_plate(sheet["rgb"], sheet["valid"], options)
        a, b = encode("A")["modules"], encode("B")["modules"]
        differing = [i for i in range(len(a)) if a[i] != b[i]]
        valid = sheet["valid"].copy()
        for offset in differing:
            valid[plate.row, plate.start_col + offset] = False
        verdict = overprint.read_print(printed, valid, options)
        self.assertEqual(verdict["ticket_verdict"], "pending")
        self.assertIsNone(verdict["ticket"])
        self.assertIn("A", verdict["candidate_tickets"])
        self.assertIn("B", verdict["candidate_tickets"])

    def test_corrupted_strip_is_rejected(self):
        printed, plate, _ = overprint.compose_plate(
            self.sheet["rgb"], self.sheet["valid"], self.options
        )
        corrupted = printed.copy()
        offset = 20
        column = plate.start_col + offset
        if plate.modules[offset]:
            corrupted[plate.row, column] = np.array([238, 236, 228], dtype=np.uint8)
        else:
            corrupted[plate.row, column] = np.array([20, 20, 22], dtype=np.uint8)
        verdict = overprint.read_print(corrupted, self.sheet["valid"], self.options)
        self.assertEqual(verdict["ticket_verdict"], "rejected")
        self.assertFalse(verdict["fully_proven"])

    def test_faded_colour_mark_fails_signature_but_not_ticket(self):
        faded = build_sheet(TICKET, faded=("red",))
        options = layout_options(faded)
        printed, _, _ = overprint.compose_plate(faded["rgb"], faded["valid"], options)
        verdict = overprint.read_print(printed, faded["valid"], options)
        self.assertEqual(verdict["ticket_verdict"], "proven")
        self.assertEqual(verdict["signature_verdict"], "rejected")
        self.assertFalse(verdict["fully_proven"])
        self.assertEqual(verdict["signature"]["red"]["class"], "paper")

    def test_same_row_colour_marks_are_preserved_by_encoding_choice(self):
        encodings = encode_all(TICKET)
        module_count = len(encodings[0]["modules"])
        pair = next(
            offset for offset in range(module_count - 1)
            if any(not e["modules"][offset] and not e["modules"][offset + 1] for e in encodings)
        )
        rgb = self.sheet["rgb"].copy()
        row = self.options["print_row"]
        start = self.options["print_col"] - 10
        red_col, blue_col = start + pair, start + pair + 1
        rgb[row, red_col] = RED
        rgb[row, blue_col] = BLUE
        options = dict(self.options)
        options["oldprint_row"] = row
        options["oldprint_col"] = red_col
        printed, plate, _ = overprint.compose_plate(rgb, self.sheet["valid"], options)
        self.assertEqual(overprint._classify(printed[row, red_col]), "red")
        self.assertEqual(overprint._classify(printed[row, blue_col]), "blue")
        verdict = overprint.read_print(printed, self.sheet["valid"], options)
        self.assertEqual(verdict["ticket"], TICKET)
        self.assertEqual(verdict["signature_verdict"], "proven")

    def test_extract_and_render_actual_print_strip(self):
        printed, plate, _ = overprint.compose_plate(
            self.sheet["rgb"], self.sheet["valid"], self.options
        )
        extracted = overprint.extract_print_strip(printed, self.sheet["valid"], self.options)
        self.assertEqual(extracted["module_count"], len(plate.modules))
        self.assertEqual(extracted["bits"], plate.modules)
        self.assertEqual(extracted["unknown_modules"], [])
        self.assertEqual(decode(extracted["bits"]), TICKET)
        png = overprint.render_strip_png(plate.modules)
        self.assertTrue(png.startswith(b"\x89PNG"))


class RegistrationTests(unittest.TestCase):
    def test_station_tools_registered(self):
        for name in ("label-original", "label-plate", "label-receipt"):
            self.assertIn(name, TOOLS)

    def test_frame_operations_keep_grid_contract(self):
        from proofatlas.frame import Frame, Scene

        scene = Scene.read(
            {
                "name": "station", "captured_at": "2026-11-29T08:00:00+00:00",
                "orientation": "upright", "light_mode": "reflected", "instrument": "camera",
                "specimen_kind": "proof-register", "specimen_part": "proof-field",
                "mm_per_pixel": 0.1, "notes": "",
            },
            synthetic=True,
        )
        sheet = build_sheet(TICKET)
        frame = Frame(sheet["rgb"], sheet["valid"], scene)
        options = layout_options(sheet)
        for handler in (overprint.original_reading, overprint.plate_layout):
            report, arrays = handler(frame, options)
            self.assertEqual(arrays["main"].shape, frame.shape)
            self.assertEqual(arrays["selection"].shape, frame.shape)
            self.assertTrue(np.issubdtype(arrays["selection"].dtype, np.bool_))
            self.assertIn("title", report)


if __name__ == "__main__":
    unittest.main()
