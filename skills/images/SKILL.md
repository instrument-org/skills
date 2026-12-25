---
name: images
description: "Load it first for photos from a phone (HEIC): converted any other way they come out dull. Also resizes, compresses, converts and edits pictures, puts a product on a plain background, and reads or makes barcodes and QR codes."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`. HEIC photos also need the `ffmpeg` command."
---

# Images

Run `convert.py` to change a picture's format, size or weight. Write a short Pillow program for anything else, on top of the same functions.

## Convert, resize, compress

```bash
python <images-skill-path>/scripts/convert.py "<path to IMG_2041.HEIC>" "<path to lobby.png>" --output web --max-side 1600 --max-kb 400
```

One command takes every picture of the job. `--to` is `jpg`, `png` or `webp`. Each comes out upright, in the colors it had, never enlarged, and without the place it was taken unless `--keep-location` is given; the camera and date stay.

A phone's photo is in wider colors than a website shows, named by a profile inside the file. Saving it without that profile dulls it, and FFmpeg drops the profile, so for a program of your own open photos as below rather than with another tool.

## Edit

```python
import sys

sys.path.insert(0, sys.argv[1])
from convert import open_picture
from pathlib import Path
from PIL import Image, ImageChops

picture = open_picture(sys.argv[2])
```

Run it with the folder the functions are in, the picture and the file to write: `python <job>/edit.py "<images-skill-path>/scripts" "<path to picture>" <job>/out.jpg`. `open_picture` gives RGBA when some of the picture is see-through and RGB otherwise.

`python` has Pillow and `zxing-cpp` for a program of your own once this skill is loaded.

**A product on a plain background.** When it is cut out already, or on white, never remove the background again: that adds halos. Crop to the product and center that, so the empty margin in the file does not push it off; a cut-out loses a soft shadow when its see-through parts are made all or nothing:

```python
if picture.mode == "RGBA":
    solid = picture.getchannel("A").point(lambda a: 255 if a > 200 else 0)
    picture.putalpha(solid)
else:
    from_white = ImageChops.difference(picture, Image.new("RGB", picture.size, "white"))
    solid = from_white.convert("L").point(lambda far: 255 if far > 12 else 0)
product = picture.crop(solid.getbbox()).convert("RGBA")
side, margin = 1200, 0.12
room = round(side * (1 - 2 * margin))
scale = room / max(product.size)
product = product.resize([round(s * scale) for s in product.size], Image.Resampling.LANCZOS)
square = Image.new("RGBA", (side, side), "white")
square.alpha_composite(product, ((side - product.width) // 2, (side - product.height) // 2))
square.convert("RGB").save(sys.argv[3], quality=92)
```

A busy background is cut out first with the `local-ml` skill, which also sharpens a small photo made larger; resizing only stretches it.

**Codes.** `zxingcpp` reads and makes every common kind:

```python
import zxingcpp

for code in zxingcpp.read_barcodes(Image.open("shelf.jpg")):
    print(code.format.name, code.text, code.position)

code = zxingcpp.create_barcode("https://example.com", zxingcpp.BarcodeFormat.QRCode)
Image.fromarray(zxingcpp.write_barcode_to_image(code, scale=10)).save("code.png")
Path("code.svg").write_text(zxingcpp.write_barcode_to_svg(code), encoding="utf-8")
```

A label it cannot read, such as one partly covered, has its number printed under the bars: read that from the picture, and say which ones came that way. Read every code you make back out of the finished page or picture.

## Before handing it over

Open each result and look at it, at full size where it was compressed. Measure what an eye gets wrong: that a white background is `(255, 255, 255)` at the corners and under the product, the size in pixels, the size of the file.

## Scripts

Complete options are in [`reference.md`](reference.md).

- `convert.py`: Convert, resize and compress pictures, iPhone HEIC included, with their colors kept and upright.
