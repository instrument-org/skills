#!/usr/bin/env python3
"""Cut the subject out of a photo, as a PNG with nothing behind it, and draw a picture to check it by.

Uses rembg (no GPU required). The model finds what stands out and can leave out
part of what was asked for: a crate around the pots, a table under the lamp.
The check picture shows the photo with everything left out in magenta, under a
grid of pixel positions, to read the missing part's outline off for --keep. The
outline can be rough: the cut follows the edge in the photo closest to it.
"""

import argparse
import io
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing, prepare_output

# ONNX Runtime sends usage data to Microsoft by default, and reads this once,
# when it is first imported.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

GRID_LINES = 13
# The photo is shrunk to this on its longest side to look for an outline's edges.
MATTING_SIDE = 1280
# How far off an outline read from the grid may be, as a share of the longest side.
OUTLINE_SLACK = 0.03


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
    """A mask of what the outlines hold."""
    from PIL import Image, ImageDraw

    mask = Image.new("L", size)
    for points in outlines:
        ImageDraw.Draw(mask).polygon(points, fill=255)
    return mask


def follow_edges(photo, shape, keep, drop):
    """Put back what `keep` holds and take out what `drop` does, the cut along each outline following the edge in the photo closest to it."""
    import contextlib

    import numpy as np
    from PIL import Image, ImageChops
    from pymatting import estimate_alpha_cf
    from scipy.ndimage import distance_transform_edt

    small = photo.copy()
    small.thumbnail((MATTING_SIDE, MATTING_SIDE), Image.Resampling.BOX)
    scale = small.width / photo.width

    def fitted(outlines):
        return np.asarray(inside([[(x * scale, y * scale) for x, y in o] for o in outlines], small.size)) > 0

    def depth(mask):
        # How far in each pixel is, the photo's own border not counted as an edge.
        return distance_transform_edt(np.pad(mask, 1, mode="edge"))[1:-1, 1:-1]

    def core(outlines, slack):
        # What each outline holds however far off it is, down to the middle of a thin one.
        cores = np.zeros((small.height, small.width), bool)
        for one in outlines:
            how_deep = depth(fitted([one]))
            cores |= how_deep > min(slack, how_deep.max() / 2)
        return cores

    model = np.asarray(shape.resize(small.size, Image.Resampling.BOX)) / 255
    kept, dropped = fitted(keep), fitted(drop)
    band = OUTLINE_SLACK * max(small.size)
    surely_in = core(keep, band) | (depth(model > 0.95) > 4)
    surely_out = (model < 0.05) & (depth(~kept) > band / 2)
    if drop:
        surely_in &= depth(~dropped) > band / 2
        surely_out |= core(drop, band / 2)
    if not surely_in.any():
        sys.exit(
            "Nothing to cut out: the model found no subject, and no --keep outline "
            f"lies inside the {photo.width}x{photo.height} photo."
        )
    if not surely_out.any():
        # An outline all around the photo leaves no background to tell the edge from.
        return Image.composite(
            Image.new("L", photo.size), ImageChops.lighter(shape, inside(keep, photo.size)), inside(drop, photo.size)
        )
    known = np.where(surely_out, 0.0, np.where(surely_in, 1.0, 0.5))
    # It prints a warning for each step size it tries.
    with contextlib.redirect_stdout(io.StringIO()):
        found = estimate_alpha_cf(np.asarray(small) / 255, known)
    near_drop = depth(~dropped) <= band / 2 if drop else np.zeros_like(dropped)
    found = np.where(near_drop, found, np.maximum(found, model))
    found = Image.fromarray((found.clip(0, 1) * 255).round().astype(np.uint8))
    # Away from the outlines the model's mask stands, at the photo's own size.
    ours = Image.fromarray((((known == 0.5) | kept | dropped) * 255).astype(np.uint8))
    return Image.composite(
        found.resize(photo.size, Image.Resampling.BICUBIC),
        shape,
        ours.resize(photo.size, Image.Resampling.NEAREST),
    )


def without_fringe(photo, shape):
    """The photo with the background's color taken out of its half see-through edges."""
    import numpy as np
    from PIL import Image
    from pymatting import estimate_foreground_ml

    subject = estimate_foreground_ml(np.asarray(photo) / 255, np.asarray(shape) / 255)
    cut = Image.fromarray((subject.clip(0, 1) * 255).round().astype(np.uint8))
    cut.putalpha(shape)
    return cut


def in_rgb(picture):
    """The picture as RGB, and the color profile that names its colors."""
    from PIL import ImageCms

    # A phone's photo names its colors in a profile, and looks dull without it.
    profile = picture.info.get("icc_profile")
    if not profile or picture.mode in ("RGB", "RGBA", "P"):
        return picture.convert("RGB"), profile
    # A profile for ink or gray says nothing about RGB, so the colors move to sRGB by it.
    named = ImageCms.ImageCmsProfile(io.BytesIO(profile))
    return ImageCms.profileToProfile(picture, named, ImageCms.createProfile("sRGB"), outputMode="RGB"), None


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
        help="Rough outline of a part to keep whatever the model says, in the photo's pixels; repeat for more",
    )
    parser.add_argument(
        "--drop",
        action="append",
        default=[],
        type=outline,
        metavar='"X,Y X,Y X,Y"',
        help="Rough outline of a part to leave out whatever the model says; repeat for more",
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
    upright = ImageOps.exif_transpose(source)
    upright.info["icc_profile"] = source.info.get("icc_profile")
    photo, profile = in_rgb(upright)
    cut = remove(photo, session=session, alpha_matting=args.alpha_matting).convert("RGBA")
    if args.keep or args.drop:
        cut = without_fringe(photo, follow_edges(photo, cut.getchannel("A"), args.keep, args.drop))
    if upright.has_transparency_data:
        # What was see-through already stays so.
        cut.putalpha(ImageChops.multiply(cut.getchannel("A"), upright.convert("RGBA").getchannel("A")))
    cut.save(out, icc_profile=profile)

    check = out.with_name(f"{out.stem}-check.jpg")
    draw_check(photo, cut, check)
    print(f"{out}\nLook at {check}: magenta is what was left out.")


if __name__ == "__main__":
    main()
