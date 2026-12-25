#!/usr/bin/env python3
"""Check chart series colors, or add to them, so they stay distinct in grayscale and to color-blind readers."""

import argparse
import importlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
contrast = importlib.import_module("check-contrast")
shades = importlib.import_module("generate-palette")

# Color-blind vision at full severity, applied to linear RGB. Machado, Oliveira
# and Fernandes, "A Physiologically-based Model for Simulation of Color Vision
# Deficiency", 2009.
VISIONS = {
    "normal": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "protan": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deutan": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "tritan": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}

# Least OKLab distance times 100 between any two series, by vision, and least
# difference in gray lightness between neighbors.
MIN_DISTANCE = {"normal": 15, "protan": 7, "deutan": 7, "tritan": 7}
MIN_GRAY = 8
MIN_CONTRAST = 3
# What a color added to the series is picked from, in OKLCH.
LIGHTNESSES = [step / 100 for step in range(44, 85, 4)]
HUES = range(0, 360, 10)
CHROMAS = (0.13, 0.17)


def to_oklab(linear):
    """OKLab of a linear RGB color, scaled so lightness runs 0 to 100."""
    rgb = tuple(shades.linear_to_srgb(min(1, max(0, v))) * 255 for v in linear)
    lightness, chroma, hue = shades.rgb_to_oklch(rgb)
    radians = math.radians(hue)
    return (
        100 * lightness,
        100 * chroma * math.cos(radians),
        100 * chroma * math.sin(radians),
    )


def describe(rgb, backgrounds):
    linear = [shades.srgb_to_linear(value / 255) for value in rgb]
    return {
        "hex": shades.to_hex(rgb),
        "contrast": min(contrast.contrast_ratio(rgb, b) for b in backgrounds),
        "gray": 100 * contrast.relative_luminance(rgb) ** (1 / 3),
        "seen": {
            vision: to_oklab(
                [sum(m * v for m, v in zip(row, linear)) for row in matrix]
            )
            for vision, matrix in VISIONS.items()
        },
    }


def margins(first, second, neighbors):
    """Each difference between two series, with the least it may be."""
    found = {
        vision: (math.dist(first["seen"][vision], second["seen"][vision]), minimum)
        for vision, minimum in MIN_DISTANCE.items()
    }
    if neighbors:
        found["gray"] = (abs(first["gray"] - second["gray"]), MIN_GRAY)
    return found


def problems(series):
    found = [
        f"{color['hex']}: contrast with the background is "
        f"{color['contrast']:.1f}:1, needs {MIN_CONTRAST}:1"
        for color in series
        if color["contrast"] < MIN_CONTRAST
    ]
    for index, first in enumerate(series):
        for other in range(index + 1, len(series)):
            second = series[other]
            for name, (value, minimum) in margins(
                first, second, other == index + 1
            ).items():
                if value < minimum:
                    found.append(
                        f"{first['hex']} and {second['hex']}: {name} difference is "
                        f"{value:.1f}, needs {minimum}"
                    )
    return found


def candidates(backgrounds):
    found = {}
    for lightness in LIGHTNESSES:
        for hue in HUES:
            for chroma in CHROMAS:
                rgb, _ = shades.gamut_map(lightness, chroma, hue)
                color = describe(rgb, backgrounds)
                if color["contrast"] >= MIN_CONTRAST:
                    found[color["hex"]] = color
    return list(found.values())


def tightest(color, place, series):
    """How far `color`, drawn at `place`, clears its closest requirement against the rest."""
    return min(
        (
            value / minimum
            for index, other in enumerate(series)
            if index != place
            for value, minimum in margins(
                other, color, abs(index - place) == 1
            ).values()
        ),
        default=color["contrast"],
    )


def extend(series, count, backgrounds):
    """Add colors until there are `count`, then swap each added one for a better candidate while one exists."""
    pool = candidates(backgrounds) if len(series) < count else []
    if len(series) < count and not pool:
        sys.exit(
            f"No color reaches {MIN_CONTRAST}:1 on "
            + (
                "every background given; pick a set for each one on its own."
                if len(backgrounds) > 1
                else "that background; use a lighter or darker one."
            )
        )
    given = len(series)
    series = list(series)
    while len(series) < count:
        place = len(series)
        series.append(max(pool, key=lambda color: tightest(color, place, series)))
    for _ in range(4):
        for place in range(given, len(series)):
            series[place] = max(
                pool, key=lambda color: tightest(color, place, series)
            )
    return series


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "colors",
        nargs="*",
        help="Series colors in hex, in the order they are drawn; none to have all of them picked",
    )
    parser.add_argument(
        "--count", type=int, default=0, help="Add colors until there are this many"
    )
    parser.add_argument(
        "--background",
        action="append",
        help="Chart background (default: #FFFFFF); repeat it for colors that work on each",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    args = parser.parse_args()

    try:
        backgrounds = [
            shades.parse_hex(color) for color in args.background or ["#FFFFFF"]
        ]
        series = [
            describe(shades.parse_hex(color), backgrounds) for color in args.colors
        ]
    except ValueError as error:
        parser.error(str(error))
    if not series and not args.count:
        parser.error("give the series colors, or --count to have them picked")
    series = extend(series, args.count, backgrounds)
    found = problems(series)

    if args.json:
        colors = [color["hex"] for color in series]
        print(json.dumps({"colors": colors, "problems": found}, indent=2))
    else:
        for color in series:
            against = "  ".join(
                f"{contrast.contrast_ratio(shades.parse_hex(color['hex']), b):.1f}:1 on {shades.to_hex(b)}"
                for b in backgrounds
            )
            print(f"{color['hex']}  gray {color['gray']:.0f}  {against}")
        print("\n".join(["FAIL", *found]) if found else "PASS")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
