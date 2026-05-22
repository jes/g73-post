#!/usr/bin/env python3
"""
Expand G73 canned drilling cycles into explicit G0/G1 moves.

Supported G73 words:
- X/Y: hole position
- Z: final drill depth
- R: retract plane
- Q: peck increment
- F: drilling feedrate

Usage:
    python g73_to_g1.py input.nc output.nc
    python g73_to_g1.py input.nc output.nc --chip-break 0.5
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path


WORD_RE = re.compile(r"([A-Z])([-+]?\d*\.?\d+)")
PAREN_COMMENT_RE = re.compile(r"\([^)]*\)")
TOL = 1e-9


def strip_comments(line: str) -> str:
    """Remove common G-code comments, preserving command text."""
    no_paren = PAREN_COMMENT_RE.sub("", line)
    return no_paren.split(";", 1)[0]


def parse_words(line: str) -> dict[str, float]:
    words: dict[str, float] = {}
    for letter, value in WORD_RE.findall(line.upper()):
        words[letter] = float(value)
    return words


def fmt(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text if text != "-0" else "0"


def almost_equal(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return False
    return abs(a - b) <= TOL


def expand_g73_line(
    line: str,
    current_xyz: dict[str, float | None],
    current_feed: float | None,
    chip_break: float,
) -> tuple[list[str], float | None]:
    clean = strip_comments(line).upper()
    words = parse_words(clean)

    z_final = words.get("Z")
    peck = words.get("Q")
    retract_plane = words.get("R")
    feed = words.get("F", current_feed)

    if z_final is None or peck is None or retract_plane is None or feed is None:
        # Keep unsupported/partial G73 lines untouched.
        return [line], current_feed

    safe_original = line.strip().replace("(", "[").replace(")", "]")
    out: list[str] = [f"(expanded from: {safe_original})"]

    target_x = words.get("X", current_xyz["X"])
    target_y = words.get("Y", current_xyz["Y"])
    move_xy_parts: list[str] = []
    if target_x is not None and not almost_equal(target_x, current_xyz["X"]):
        move_xy_parts.append(f"X{fmt(target_x)}")
        current_xyz["X"] = target_x
    if target_y is not None and not almost_equal(target_y, current_xyz["Y"]):
        move_xy_parts.append(f"Y{fmt(target_y)}")
        current_xyz["Y"] = target_y
    if move_xy_parts:
        out.append("G0 " + " ".join(move_xy_parts))

    if not almost_equal(current_xyz["Z"], retract_plane):
        out.append(f"G0 Z{fmt(retract_plane)}")
        current_xyz["Z"] = retract_plane

    if abs(peck) <= TOL:
        return out, feed

    direction = -1.0 if z_final < retract_plane else 1.0
    peck_step = abs(peck) * direction
    bottom_depth = retract_plane

    while True:
        next_depth = bottom_depth + peck_step
        if direction < 0 and next_depth < z_final:
            next_depth = z_final
        elif direction > 0 and next_depth > z_final:
            next_depth = z_final

        out.append(f"G1 Z{fmt(next_depth)} F{fmt(feed)}")

        if almost_equal(next_depth, z_final):
            break

        retract = next_depth - (direction * chip_break)
        if direction < 0 and retract > retract_plane:
            retract = retract_plane
        elif direction > 0 and retract < retract_plane:
            retract = retract_plane

        out.append(f"G0 Z{fmt(retract)}")
        bottom_depth = next_depth

    if not almost_equal(next_depth, retract_plane):
        out.append(f"G0 Z{fmt(retract_plane)}")
        current_xyz["Z"] = retract_plane
    else:
        current_xyz["Z"] = next_depth

    return out, feed


def process_file(input_path: Path, output_path: Path, chip_break: float) -> None:
    lines = input_path.read_text(encoding="utf-8").splitlines()
    output_lines: list[str] = []

    current_xyz: dict[str, float | None] = {"X": None, "Y": None, "Z": None}
    current_feed: float | None = None

    for line in lines:
        clean = strip_comments(line).upper()
        words = parse_words(clean)

        if "F" in words:
            current_feed = words["F"]

        if "G73" in clean:
            expanded, current_feed = expand_g73_line(
                line=line,
                current_xyz=current_xyz,
                current_feed=current_feed,
                chip_break=chip_break,
            )
            output_lines.extend(expanded)
            continue

        # Track position state from any non-G73 line.
        for axis in ("X", "Y", "Z"):
            if axis in words:
                current_xyz[axis] = words[axis]

        output_lines.append(line.rstrip())

    output_path.write_text("\n".join(output_lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Expand G73 canned drilling cycles into explicit G0/G1 moves."
    )
    parser.add_argument("input_file", type=Path, help="Input G-code file (.nc/.gcode)")
    parser.add_argument("output_file", type=Path, help="Output G-code file")
    parser.add_argument(
        "--chip-break",
        type=float,
        default=0.5,
        help="Retract distance between pecks (default: 0.5 in current units)",
    )
    args = parser.parse_args()

    if args.chip_break < 0:
        raise SystemExit("--chip-break must be >= 0")
    if not args.input_file.exists():
        raise SystemExit(f"Input file not found: {args.input_file}")

    process_file(args.input_file, args.output_file, chip_break=args.chip_break)


if __name__ == "__main__":
    main()
