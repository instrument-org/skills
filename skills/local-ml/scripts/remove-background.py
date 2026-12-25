#!/usr/bin/env python3
"""Cut the subject out of a photo, as a PNG with nothing behind it, and draw a picture to check it by.

Uses rembg (no GPU required). The model finds what stands out and can leave out
part of what was asked for: a crate around the pots, a table under the lamp.
The check picture shows the photo with everything left out in magenta, under a
grid of pixel positions, to draw the missing part's outline from for --keep.
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing, prepare_output

# ONNX Runtime sends usage data to Microsoft by default, and reads this once,
# when it is first imported.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

GRID_LINES = 13


def outline(text):
    """An outline given as "x,y x,y x,y", in the photo's pixels."""
    try:
        points = [tuple(float(n) for n in point.split(",")) for point in text.split()]
        if len(points) < 3 or any(len(point) != 2 for point in points):
            raise ValueError
    except ValueError:
        raise argparse.ArgumentTypeError(
            f'"{text}" is not three or more points as "x,y x,y x,y"'
        ) from None
    return points


def inside(outlines, size):
    """A mask of what the outlines hold, its edges smoothed."""
    from PIL import Image, ImageDraw

    finer = 4
    mask = Image.new("L", (size[0] * finer, size[1] * finer))
    for points in outlines:
        ImageDraw.Draw(mask).polygon(
            [(x * finer, y * finer) for x, y in points], fill=255
        )
    return mask.resize(size, Image.Resampling.BOX)


def draw_check(photo, cut, path):
    from PIL import Image, ImageDraw, ImageFont

    left_out = Image.blend(photo, Image.new("RGB", photo.size, "magenta"), 0.5)
    check = Image.composite(photo, left_out, cut.getchannel("A"))
    draw = ImageDraw.Draw(check)
    step = max(50, round(max(photo.size) / GRID_LINES / 50) * 50)
    font = ImageFont.load_default(max(12, step // 6))
    for at in range(step, photo.width, step):
        draw.line([at, 0, at, photo.height], fill="white")
        draw.text((at + 2, 0), str(at), fill="white", font=font, stroke_width=2, stroke_fill="black")
    for at in range(step, photo.height, step):
        draw.line([0, at, photo.width, at], fill="white")
        draw.text((2, at), str(at), fill="white", font=font, stroke_width=2, stroke_fill="black")
    check.save(path, quality=90)


def main():
    parser = argparse.ArgumentParser(description="Remove image background")
    parser.add_argument("input", help="Input image (PNG, JPG, WEBP)")
    parser.add_argument("--output", help="Output PNG path (default: <input>-nobg.png)")
    parser.add_argument(
        "--keep",
        action="append",
        default=[],
        type=outline,
        metavar='"X,Y X,Y X,Y"',
        help="Outline of a part to keep whatever the model says, in the photo's pixels; repeat for more",
    )
    parser.add_argument(
        "--drop",
        action="append",
        default=[],
        type=outline,
        metavar='"X,Y X,Y X,Y"',
        help="Outline of a part to leave out whatever the model says; repeat for more",
    )
    parser.add_argument(
        "--model",
        default="u2net",
        choices=["u2net", "u2net_human_seg", "isnet-general-use",
                 "birefnet-general", "birefnet-general-lite"],
        help="u2net: about 2 GB of memory (default). "
             "birefnet-general and birefnet-general-lite: best edges for hair "
             "and fur, but need about 9 GB of memory free, so only on a "
             "computer with 16 GB or more. "
             "u2net_human_seg: people. isnet-general-use: about 4 GB.",
    )
    parser.add_argument(
        "--alpha-matting",
        action="store_true",
        help="Refine edges to reduce halos/fringing (slower; helps u2net/isnet).",
    )
    args = parser.parse_args()

    try:
        from rembg import remove, new_session
        from PIL import Image, ImageChops, ImageOps
    except ImportError:
        sys.exit(missing("Required packages missing", 'pip install "rembg[cpu]" Pillow "numba>=0.60"', "background"))

    out = Path(args.output or os.path.splitext(args.input)[0] + "-nobg.png")
    prepare_output(args.input, str(out))
    session = new_session(args.model)

    source = Image.open(args.input)
    # A phone's photo names its colors in a profile, and looks dull without it.
    profile = source.info.get("icc_profile")
    photo = ImageOps.exif_transpose(source).convert("RGB")
    cut = remove(photo, session=session, alpha_matting=args.alpha_matting).convert("RGBA")
    shape = cut.getchannel("A")
    if args.keep:
        kept = inside(args.keep, photo.size)
        shape = ImageChops.lighter(shape, kept)
        cut = Image.composite(photo.convert("RGBA"), cut, kept)
    if args.drop:
        shape = ImageChops.darker(shape, ImageChops.invert(inside(args.drop, photo.size)))
    cut.putalpha(shape)
    cut.save(out, icc_profile=profile)

    check = out.with_name(f"{out.stem}-check.jpg")
    draw_check(photo, cut, check)
    print(f"{out}\nLook at {check}: magenta is what was left out.")


if __name__ == "__main__":
    main()
