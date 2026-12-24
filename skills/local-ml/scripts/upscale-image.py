#!/usr/bin/env python3
"""Enlarge a small, blurry or heavily compressed photo to 2 or 4 times its size.

Uses Swin2SR, which sharpens edges and removes JPEG blocks while keeping to
what is in the photo, faces included. It cannot recover detail that was never
captured: small text that is unreadable stays unreadable.

Runs on the CPU, and time grows with the photo's area. The first tile gives
an estimate, printed before the rest.

First run downloads the model (~53 MB).
"""

import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing, prepare_output

# ONNX Runtime sends usage data to Microsoft by default, and reads this once,
# when it is first imported.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

MODEL = "Xenova/swin2SR-realworld-sr-x4-64-bsrgan-psnr"
REVISION = "d0e9926970c93e472ce2392373d72597fc849027"
MODEL_SCALE = 4
# The model works on windows of 8 pixels. Each tile is read with a margin that
# is cut off afterward, so no seam shows where tiles meet.
TILE = 192
MARGIN = 16
MAX_OUTPUT_PIXELS = 100_000_000


def tiles(width, height):
    """Yields each tile as (core box, box read with its margin)."""
    for top in range(0, height, TILE):
        for left in range(0, width, TILE):
            right, bottom = min(left + TILE, width), min(top + TILE, height)
            yield (left, top, right, bottom), (
                max(left - MARGIN, 0), max(top - MARGIN, 0),
                min(right + MARGIN, width), min(bottom + MARGIN, height),
            )


def enlarge(pixels, run):
    """Enlarges an RGB float array by MODEL_SCALE, one tile at a time."""
    import numpy as np

    height, width = pixels.shape[:2]
    result = np.zeros((height * MODEL_SCALE, width * MODEL_SCALE, 3), dtype="uint8")
    boxes = list(tiles(width, height))
    started = time.time()
    for index, (core, read) in enumerate(boxes):
        part = pixels[read[1]:read[3], read[0]:read[2]]
        rows, columns = part.shape[:2]
        padded = np.pad(part, ((0, -rows % 8), (0, -columns % 8), (0, 0)), "symmetric")
        output = run(padded.transpose(2, 0, 1)[None])[0].transpose(1, 2, 0)
        top, left = (core[1] - read[1]) * MODEL_SCALE, (core[0] - read[0]) * MODEL_SCALE
        box = [edge * MODEL_SCALE for edge in core]
        result[box[1]:box[3], box[0]:box[2]] = (
            output[top:top + box[3] - box[1], left:left + box[2] - box[0]].clip(0, 1) * 255
        ).round().astype("uint8")
        if index == 0 and len(boxes) > 4:
            seconds = (time.time() - started) * (len(boxes) - 1)
            print(f"About {max(1, round(seconds))} seconds to go", file=sys.stderr)
    return result


def main():
    parser = argparse.ArgumentParser(description="Enlarge a photo with a super-resolution model")
    parser.add_argument("input", help="Input image (PNG, JPG, WEBP)")
    parser.add_argument("--output", help="Output path, .png or .jpg (default: <input>-enlarged.png)")
    parser.add_argument("--scale", type=int, default=4, choices=[2, 4],
                        help="Times the original width and height (default: 4). 2 takes as "
                             "long, and comes out a little sharper")
    args = parser.parse_args()

    try:
        import numpy as np
        import onnxruntime
        from huggingface_hub import hf_hub_download
        from PIL import Image, ImageOps
    except ImportError:
        sys.exit(missing("Required packages missing", "pip install onnxruntime huggingface_hub Pillow", "upscale"))

    output = args.output or f"{os.path.splitext(args.input)[0]}-enlarged.png"
    prepare_output(args.input, output)

    image = ImageOps.exif_transpose(Image.open(args.input))
    profile = image.info.get("icc_profile")
    size = (image.width * args.scale, image.height * args.scale)
    if image.width * image.height * MODEL_SCALE**2 > MAX_OUTPUT_PIXELS:
        sys.exit(f"The photo is already {image.width} x {image.height}. Resize it instead.")
    alpha = None
    if "A" in image.getbands() or "transparency" in image.info:
        image = image.convert("RGBA")
        alpha = image.getchannel("A").resize(size, Image.Resampling.LANCZOS)

    session = onnxruntime.InferenceSession(
        hf_hub_download(MODEL, "onnx/model.onnx", revision=REVISION),
        providers=["CPUExecutionProvider"],
    )
    name = session.get_inputs()[0].name
    pixels = np.asarray(image.convert("RGB"), dtype="float32") / 255
    result = Image.fromarray(enlarge(pixels, lambda tile: session.run(None, {name: tile})[0]))
    if result.size != size:
        result = result.resize(size, Image.Resampling.LANCZOS)

    is_jpeg = output.lower().endswith((".jpg", ".jpeg"))
    if alpha is not None and not is_jpeg:
        result.putalpha(alpha)
    result.save(output, icc_profile=profile, **({"quality": 92} if is_jpeg else {}))
    print(f"{output} ({size[0]} x {size[1]})")


if __name__ == "__main__":
    main()
