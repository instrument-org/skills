import io
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageCms

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "convert.py"
sys.path.insert(0, str(SCRIPT.parent))
import convert  # noqa: E402


def run(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True
    )


def with_location(path):
    """A photo stored on its side, with the GPS position of a home in it."""
    exif = Image.Exif()
    exif[convert.ORIENTATION] = 6
    exif[0x010F] = "Acme"
    exif.get_ifd(convert.GPS)[1] = "N"
    picture = Image.new("RGB", (400, 300), "white")
    picture.paste((220, 20, 20), (0, 200, 100, 300))
    picture.save(path, exif=exif)


def test_turns_a_photo_upright_and_leaves_out_where_it_was_taken(tmp_path):
    with_location(tmp_path / "patio.jpg")

    result = run(tmp_path / "patio.jpg", "--output", tmp_path / "web")

    assert result.returncode == 0, result.stderr
    made = Image.open(tmp_path / "web" / "patio.jpg")
    assert made.size == (300, 400)
    assert made.getpixel((10, 10))[0] > 200 and made.getpixel((10, 10))[1] < 60
    assert convert.ORIENTATION not in made.getexif()
    assert not made.getexif().get_ifd(convert.GPS)
    assert made.getexif()[0x010F] == "Acme"


def test_keeps_the_location_when_asked(tmp_path):
    with_location(tmp_path / "patio.jpg")

    run(tmp_path / "patio.jpg", "--output", tmp_path / "web", "--keep-location")

    made = Image.open(tmp_path / "web" / "patio.jpg")
    assert made.getexif().get_ifd(convert.GPS)[1] == "N"


def test_keeps_under_a_size_and_a_weight(tmp_path):
    Image.effect_noise((1600, 1000), 90).convert("RGB").save(tmp_path / "lobby.png")

    result = run(
        tmp_path / "lobby.png",
        *("--output", tmp_path / "web", "--max-side", 1200, "--max-kb", 200),
    )

    made = tmp_path / "web" / "lobby.jpg"
    assert result.returncode == 0, result.stderr
    assert made.stat().st_size < 200_000
    assert max(Image.open(made).size) <= 1200


def test_never_enlarges(tmp_path):
    Image.new("RGB", (300, 200)).save(tmp_path / "small.png")

    run(tmp_path / "small.png", "--output", tmp_path / "web", "--max-side", 1600)

    assert Image.open(tmp_path / "web" / "small.jpg").size == (300, 200)


def test_puts_see_through_parts_on_the_background(tmp_path):
    Image.new("RGBA", (40, 40), (0, 0, 0, 0)).save(tmp_path / "logo.png")

    run(tmp_path / "logo.png", "--output", tmp_path / "jpg", "--background", "#FF0000")
    run(tmp_path / "logo.png", "--output", tmp_path / "webp", "--to", "webp")

    assert Image.open(tmp_path / "jpg" / "logo.jpg").getpixel((20, 20))[0] > 250
    assert Image.open(tmp_path / "webp" / "logo.webp").getextrema()[3] == (0, 0)


def test_opens_a_picture_in_the_colors_its_profile_gives(tmp_path):
    # An sRGB profile with red and blue swapped names the same numbers as another color.
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    swapped = srgb.replace(b"rXYZ", b"****").replace(b"bXYZ", b"rXYZ").replace(b"****", b"bXYZ")
    Image.new("RGB", (4, 4), (200, 60, 60)).save(tmp_path / "a.png", icc_profile=swapped)

    red, green, blue = convert.open_picture(tmp_path / "a.png").getpixel((1, 1))

    assert blue > 180 and red < 80 and green < 80


def test_finds_the_profile_and_the_camera_in_a_heic():
    profile = b"x" * 40
    exif = Image.Exif()
    exif[0x010F] = "Acme"
    exif[convert.ORIENTATION] = 6
    data = (
        b"ftypheic"
        + struct.pack(">I", 12 + len(profile))
        + b"colrprof"
        + profile
        + b"more"
        + exif.tobytes()
    )

    assert convert.heic_profile(data) == profile
    assert dict(convert.heic_exif(data)) == {0x010F: "Acme"}
    assert convert.heic_profile(b"ftypheic") is None


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_reads_a_heic_through_ffmpeg(tmp_path, monkeypatch):
    # FFmpeg reads a picture by what is in it, so a PNG stands in for a HEIC.
    held = io.BytesIO()
    Image.new("RGB", (64, 48), (10, 120, 200)).save(held, "PNG")
    (tmp_path / "IMG_1.HEIC").write_bytes(held.getvalue())

    result = run(tmp_path / "IMG_1.HEIC", "--output", tmp_path / "web")

    assert result.returncode == 0, result.stderr
    assert Image.open(tmp_path / "web" / "IMG_1.jpg").size == (64, 48)


@pytest.mark.parametrize(
    "extra, message",
    [
        ((), "is there already"),
        (("--overwrite",), None),
    ],
)
def test_writes_over_a_file_only_when_told(tmp_path, extra, message):
    Image.new("RGB", (30, 20)).save(tmp_path / "a.png")
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "a.jpg").write_text("mine")

    result = run(tmp_path / "a.png", "--output", tmp_path / "web", *extra)

    assert (result.returncode == 0) == (message is None)
    assert message is None or message in result.stderr


def test_never_writes_over_the_picture_it_reads(tmp_path):
    Image.new("RGB", (30, 20)).save(tmp_path / "a.png")
    before = (tmp_path / "a.png").read_bytes()

    result = run(
        tmp_path / "a.png", "--output", tmp_path, "--to", "png", "--overwrite"
    )

    assert result.returncode != 0
    assert (tmp_path / "a.png").read_bytes() == before


def test_refuses_two_pictures_with_one_name(tmp_path):
    (tmp_path / "b").mkdir()
    for folder in (tmp_path, tmp_path / "b"):
        Image.new("RGB", (30, 20)).save(folder / "a.png")

    result = run(tmp_path / "a.png", tmp_path / "b" / "a.png", "--output", tmp_path / "web")

    assert "two pictures would both be a.jpg" in result.stderr


def test_writes_a_low_quality_when_asked(tmp_path):
    Image.new("RGB", (400, 300), "teal").save(tmp_path / "wall.png")

    result = run(tmp_path / "wall.png", "--output", tmp_path / "web", "--quality", 40)

    assert result.returncode == 0, result.stderr
    assert "quality 40" in result.stdout


def test_scales_sixteen_bit_gray(tmp_path):
    Image.new("I;16", (40, 30), 30000).save(tmp_path / "scan.png")

    assert convert.open_picture(tmp_path / "scan.png").getpixel((5, 5)) == (117, 117, 117)


def test_leaves_a_tiff_file_s_own_tags_behind(tmp_path):
    Image.new("CMYK", (400, 300)).save(
        tmp_path / "print.tif",
        compression="tiff_lzw",
        tiffinfo={0x010F: "Acme", convert.ORIENTATION: 6, 700: b"x" * 90000},
    )

    result = run(tmp_path / "print.tif", "--output", tmp_path / "web")

    assert result.returncode == 0, result.stderr
    made = Image.open(tmp_path / "web" / "print.jpg")
    assert made.size == (300, 400)
    assert made.getexif()[0x010F] == "Acme"
    assert (tmp_path / "web" / "print.jpg").stat().st_size < 10000
