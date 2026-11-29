"""Command-line entry point for the animated wordmark proofing station.

Untrusted photographs and returned SVGs are read by path; run with ``-I`` so no
imports resolve from the data's own directory.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from .wordmark import open_order, specimen_photo, verify_order
from .values import InputError


def _read_photo(path):
    with Image.open(path) as image:
        if image.format not in {"PNG", "TIFF", "JPEG", "WEBP"}:
            raise InputError("Choose a PNG, TIFF, JPEG or WebP registered photograph.")
        rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise InputError("The photograph must decode to a three-channel colour image.")
    return rgb


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    open_cmd = sub.add_parser("open", help="open a wordmark order from a registered photograph")
    open_cmd.add_argument("photo", type=Path, help="registered photograph with the two 36x34 plates")
    open_cmd.add_argument("--out-dir", type=Path, required=True, help="directory for the SVG and order sheet")
    open_cmd.add_argument("--match-limit", type=float, default=12.0, help="max local px corner pairing distance")

    check = sub.add_parser("verify", help="reopen a returned SVG against its original order sheet")
    check.add_argument("svg", type=Path)
    check.add_argument("order", type=Path)
    check.add_argument("--steps", type=int, default=48)

    sample = sub.add_parser("specimen", help="write a procedural specimen photograph for self-checks")
    sample.add_argument("photo", type=Path)

    args = parser.parse_args(argv)
    try:
        if args.command == "specimen":
            Image.fromarray(specimen_photo()).save(args.photo)
            print(f"wrote {args.photo}")
            return 0
        if args.command == "open":
            rgb = _read_photo(args.photo)
            svg, order, _ = open_order(rgb, {"match_limit": args.match_limit})
            args.out_dir.mkdir(parents=True, exist_ok=True)
            svg_path = args.out_dir / "wordmark-proof.svg"
            order_path = args.out_dir / "wordmark-order.json"
            svg_path.write_bytes(svg)
            order_path.write_text(json.dumps(order, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps({
                "svg": str(svg_path), "order": str(order_path),
                "outer_pairs": len(order["pairings"]["outer"]["pairs"]),
                "eye_pairs": len(order["pairings"]["eye"]["pairs"]),
                "dropped": {
                    contour: len(order["pairings"][contour]["dropped_light"])
                    + len(order["pairings"][contour]["dropped_heavy"])
                    for contour in ("outer", "eye")
                },
            }, ensure_ascii=False, indent=2))
            return 0
        report = verify_order(args.svg.read_bytes(), json.loads(args.order.read_text(encoding="utf-8")),
                              steps=args.steps)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["valid"] else 1
    except InputError as exc:
        parser.exit(2, f"wordmark station rejected the input: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
