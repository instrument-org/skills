#!/usr/bin/env python3
"""Convert, resize and compress pictures, iPhone HEIC included, with their colors kept and upright."""

import argparse
import io
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageCms, ImageColor, ImageOps

HEIC = (".heic", ".heif")
FORMATS = {"jpg": "JPEG", "png": "PNG", "webp": "WEBP"}
ORIENTATION, GPS = 0x0112, 0x8825
# A TIFF keeps its layout and color profile beside what a camera or person wrote:
# make, model, which way up, software, date, artist, copyright, and the camera and place blocks.
WRITTEN_TIFF_TAGS = {0x010F, 0x0110, ORIENTATION, 0x0131, 0x0132, 0x013B, 0x8298, 0x8769, GPS}
HEIC_ALPHA = (b"urn:mpeg:hevc:2015:auxid:1", b"urn:mpeg:mpegB:cicp:systems:auxiliary:alpha")


def heic_profile(data):
    """The color profile a HEIC photo holds, which FFmpeg leaves behind."""
    at = data.find(b"colrprof")
    if at < 4:
        return None
    size = struct.unpack(">I", data[at - 4 : at])[0]
    return data[at + 8 : at - 4 + size]


def heic_exif(data):
    """The camera and date a HEIC photo holds, which FFmpeg leaves behind."""
    at = data.find(b"Exif\0\0MM\0*")
    if at < 0:
        at = data.find(b"Exif\0\0II*\0")
    exif = Image.Exif()
    if at >= 0:
        try:
            exif.load(data[at : at + 65536])
        except Exception:
            return Image.Exif()
        # The decoded picture is upright already.
        exif.pop(ORIENTATION, None)
    return exif


def open_heic(path):
    if not shutil.which("ffmpeg"):
        sys.exit("A HEIC photo needs ffmpeg, which is not on PATH.")
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "photo.png"
        done = subprocess.run(
            [
                *("ffmpeg", "-v", "error", "-i", str(path)),
                *("-frames:v", "1", "-update", "1", str(out)),
            ],
            capture_output=True,
            text=True,
        )
        if done.returncode or not out.exists():
            sys.exit(f"{path}: ffmpeg could not read it.\n{done.stderr.strip()}")
        image = Image.open(out)
        image.load()
    data = path.read_bytes()
    if any(name in data for name in HEIC_ALPHA):
        print(
            f"  {path.name}: its see-through parts are lost; export it as PNG to keep them",
            file=sys.stderr,
        )
    image.info = {"icc_profile": heic_profile(data)}
    return image, heic_exif(data)


def open_upright(path):
    """The picture the way up it is meant to be seen, with its metadata and how many frames it had."""
    if path.suffix.lower() in HEIC:
        image, exif = open_heic(path)
        return image, exif, 1
    image = Image.open(path)
    frames = getattr(image, "n_frames", 1)
    exif = image.getexif()
    if image.format == "TIFF":
        for tag in set(exif) - WRITTEN_TIFF_TAGS:
            del exif[tag]
    profile = image.info.get("icc_profile")
    image = ImageOps.exif_transpose(image)
    image.info["icc_profile"] = profile
    exif.pop(ORIENTATION, None)
    return image, exif, frames


def in_srgb(image):
    """The same colors in sRGB, which every screen and website reads the same way."""
    profile = image.info.get("icc_profile")
    alpha = None
    if image.mode.startswith("I;16"):
        # 65535 shades to 255; Pillow's own conversion turns all above 255 white.
        image = image.convert("I").point(lambda shade: shade * (1 / 256)).convert("L")
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        image = image.convert("RGBA")
        alpha = image.getchannel("A")
        image = image.convert("RGB")
    elif image.mode not in ("RGB", "CMYK", "L"):
        image = image.convert("RGB")
    if profile:
        try:
            image = ImageCms.profileToProfile(
                image,
                ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                ImageCms.createProfile("sRGB"),
                outputMode="RGB",
            )
        except ImageCms.PyCMSError as error:
            print(f"  its color profile could not be read ({error})", file=sys.stderr)
    image = image.convert("RGB")
    if alpha and alpha.getextrema()[0] < 255:
        image.putalpha(alpha)
    return image


def open_picture(path):
    """A picture ready to edit: upright, and with its colors in sRGB."""
    image, _, _ = open_upright(Path(path))
    return in_srgb(image)


def encode(image, kind, quality, exif):
    kept = {"exif": exif.tobytes()} if len(exif) else {}
    options = {
        "jpg": {"quality": quality, "optimize": True, "progressive": True},
        "webp": {"quality": quality, "method": 6},
        "png": {"optimize": True},
    }[kind]
    held = io.BytesIO()
    image.save(held, FORMATS[kind], **options, **kept)
    return held.getvalue()


def fit(image, kind, quality, limit, exif):
    """The best quality under `limit` bytes, and a smaller picture where quality alone cannot get there."""
    while True:
        steps = [quality] if kind == "png" else range(quality, min(quality, 60) - 1, -5)
        for step in steps:
            data = encode(image, kind, step, exif)
            if limit is None or len(data) < limit:
                return data, image, step
        if max(image.size) < 200:
            sys.exit("No size keeps that under the limit; raise --max-kb.")
        image = image.resize(
            [max(1, round(side * 0.9)) for side in image.size],
            Image.Resampling.LANCZOS,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pictures", nargs="+", type=Path, help="Pictures to convert")
    parser.add_argument(
        "--output", type=Path, required=True, help="Folder to write into"
    )
    parser.add_argument(
        "--to", choices=FORMATS, default="jpg", help="Format to write (default: jpg)"
    )
    parser.add_argument(
        "--max-side", type=int, help="Longest side in pixels; never enlarges"
    )
    parser.add_argument(
        "--max-kb", type=int, help="Largest file, in KB: lowers quality, then size"
    )
    parser.add_argument(
        "--quality", type=int, default=90, help="JPEG and WebP quality (default: 90)"
    )
    parser.add_argument(
        "--background",
        default="#FFFFFF",
        help="Color behind see-through parts in a JPEG (default: #FFFFFF)",
    )
    parser.add_argument(
        "--keep-location",
        action="store_true",
        help="Keep where a photo was taken; it is left out otherwise",
    )
    parser.add_argument(
        "--overwrite", action="store_true", help="Replace files already there"
    )
    args = parser.parse_args()

    try:
        background = ImageColor.getrgb(args.background)
    except ValueError as error:
        parser.error(str(error))
    outputs = [args.output / f"{path.stem}.{args.to}" for path in args.pictures]
    for path, output in zip(args.pictures, outputs):
        if not path.is_file():
            parser.error(f"{path} is not a file")
        if outputs.count(output) > 1:
            parser.error(f"two pictures would both be {output.name}; run them apart")
        if output.exists() and (
            not args.overwrite or os.path.samefile(output, path)
        ):
            parser.error(f"{output} is there already")
    args.output.mkdir(parents=True, exist_ok=True)

    for path, output in zip(args.pictures, outputs):
        image, exif, frames = open_upright(path)
        before = image.size
        image = in_srgb(image)
        if not args.keep_location:
            exif.pop(GPS, None)
        if args.max_side:
            image.thumbnail((args.max_side, args.max_side), Image.Resampling.LANCZOS)
        if args.to == "jpg" and image.mode == "RGBA":
            behind = Image.new("RGBA", image.size, background)
            image = Image.alpha_composite(behind, image).convert("RGB")
        limit = args.max_kb * 1000 if args.max_kb else None
        data, image, quality = fit(image, args.to, args.quality, limit, exif)
        output.write_bytes(data)
        notes = "" if args.to == "png" else f", quality {quality}"
        if frames > 1:
            notes += f", the first of its {frames} frames"
        print(
            f"{path.name} {before[0]}x{before[1]} -> {output} "
            f"{image.width}x{image.height}, {len(data) / 1000:.0f} KB{notes}"
        )


if __name__ == "__main__":
    main()
