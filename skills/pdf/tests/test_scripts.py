"""Tests for pdf skill Python scripts."""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def darkline(*args: str) -> list[dict]:
    """darkline's JSON records for a command, skipping the test where darkline is not installed."""
    program = shutil.which("darkline")
    if not program:
        pytest.skip("darkline is not installed")
    result = subprocess.run([program, *args, "--json", "-q"], capture_output=True, text=True, check=True)
    return [json.loads(line) for line in result.stdout.splitlines() if line.strip()]


def run(
    script: str,
    *args: str,
    input_text: str | None = None,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        cwd=cwd,
        env=env,
        text=True,
    )


class TestCreatePdf:
    def test_creates_pdf_with_metadata_from_content(self, tmp_path):
        pytest.importorskip("reportlab")
        pytest.importorskip("pypdf")
        out = tmp_path / "created.pdf"
        result = run(
            "create-pdf.py",
            "--content",
            "# Hello\n\nTest paragraph.",
            "--output",
            str(out),
            "--title",
            "Quarterly report",
            "--author",
            "Instrument",
        )
        assert result.returncode == 0
        assert out.exists()
        assert out.stat().st_size > 100
        from pypdf import PdfReader

        metadata = PdfReader(str(out)).metadata
        assert metadata.title == "Quarterly report"
        assert metadata.author == "Instrument"

    def test_creates_the_folder_it_writes_into(self, tmp_path):
        out = tmp_path / "report" / "final" / "created.pdf"

        result = run("create-pdf.py", "--content", "Hello", "--output", str(out))

        assert result.returncode == 0, result.stderr
        assert out.exists()

    def test_escapes_heading_and_body_text(self, tmp_path):
        pytest.importorskip("reportlab")
        pytest.importorskip("pypdf")
        from pypdf import PdfReader

        out = tmp_path / "escaped.pdf"
        result = run(
            "create-pdf.py",
            "--content",
            "# R&D <2026>\n\nMargin \N{EM DASH} stable.",
            "--output",
            str(out),
        )

        assert result.returncode == 0
        text = PdfReader(str(out)).pages[0].extract_text()
        assert "R&D <2026>" in text
        assert "Margin \N{EM DASH} stable." in text

    def test_embeds_markdown_image(self, tmp_path):
        pytest.importorskip("reportlab")
        pytest.importorskip("PIL")
        pytest.importorskip("pypdf")
        from PIL import Image

        image = tmp_path / "chart.png"
        Image.new("RGB", (120, 80), "blue").save(image)
        out = tmp_path / "with-image.pdf"
        result = run(
            "create-pdf.py",
            "--content",
            f"# Report\n\n![Chart]({image})",
            "--output",
            str(out),
        )
        assert result.returncode == 0
        from pypdf import PdfReader

        assert len(PdfReader(str(out)).pages[0].images) == 1

    def test_embeds_markdown_image_relative_to_task_root(self, tmp_path):
        pytest.importorskip("reportlab")
        pytest.importorskip("PIL")
        pytest.importorskip("pypdf")
        from PIL import Image
        from pypdf import PdfReader

        task = tmp_path / "task"
        attachments = task / "attachments"
        attachments.mkdir(parents=True)
        Image.new("RGB", (120, 80), "blue").save(attachments / "chart.png")

        result = run(
            "create-pdf.py",
            "--content",
            "![Chart](attachments/chart.png)",
            "--output",
            "report.pdf",
            cwd=task,
        )

        assert result.returncode == 0
        assert len(PdfReader(str(task / "report.pdf")).pages[0].images) == 1

    def test_resolves_images_relative_to_markdown_file_first(self, tmp_path):
        pytest.importorskip("reportlab")
        pytest.importorskip("PIL")
        pytest.importorskip("pypdf")
        from PIL import Image
        from pypdf import PdfReader

        source = tmp_path / "source"
        source.mkdir()
        Image.new("RGB", (16, 16), "blue").save(source / "chart.png")
        markdown = source / "report.md"
        markdown.write_text("![Chart](chart.png)")

        task = tmp_path / "task"
        task.mkdir()
        Image.new("RGB", (16, 16), "red").save(task / "chart.png")
        out = task / "report.pdf"

        result = run(
            "create-pdf.py",
            "--input",
            str(markdown),
            "--output",
            str(out),
            cwd=task,
        )

        assert result.returncode == 0
        embedded = PdfReader(str(out)).pages[0].images[0].image.convert("RGB")
        assert embedded.getpixel((0, 0)) == (0, 0, 255)

    def test_falls_back_to_task_root_for_markdown_file_images(self, tmp_path):
        pytest.importorskip("reportlab")
        pytest.importorskip("PIL")
        pytest.importorskip("pypdf")
        from PIL import Image
        from pypdf import PdfReader

        source = tmp_path / "source"
        source.mkdir()
        markdown = source / "report.md"
        markdown.write_text("![Chart](attachments/chart.png)")

        task = tmp_path / "task"
        attachments = task / "attachments"
        attachments.mkdir(parents=True)
        Image.new("RGB", (16, 16), "red").save(attachments / "chart.png")
        out = task / "report.pdf"

        result = run(
            "create-pdf.py",
            "--input",
            str(markdown),
            "--output",
            str(out),
            cwd=task,
        )

        assert result.returncode == 0
        embedded = PdfReader(str(out)).pages[0].images[0].image.convert("RGB")
        assert embedded.getpixel((0, 0)) == (255, 0, 0)

    def test_embeds_svg_image_as_vectors(self, tmp_path):
        pytest.importorskip("reportlab")
        pytest.importorskip("svglib")
        pytest.importorskip("pypdf")
        svg = tmp_path / "box.svg"
        svg.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50">'
            '<rect width="100" height="50" fill="red"/></svg>'
        )
        out = tmp_path / "with-svg.pdf"
        result = run(
            "create-pdf.py",
            "--content",
            f"![Box]({svg})",
            "--output",
            str(out),
        )
        assert result.returncode == 0, result.stderr
        from PIL import Image
        from pypdf import PdfReader

        assert len(PdfReader(str(out)).pages[0].images) == 0
        darkline("render", str(out), "-p", "1", "-o", str(tmp_path / "page.png"))
        with Image.open(tmp_path / "page.png") as page:
            assert (255, 0, 0) in {pixel[:3] for pixel in page.convert("RGB").getdata()}

    def test_fails_loudly_on_malformed_svg(self, tmp_path):
        pytest.importorskip("reportlab")
        pytest.importorskip("svglib")
        svg = tmp_path / "broken.svg"
        svg.write_text("<svg><rect>")
        out = tmp_path / "broken.pdf"

        result = run(
            "create-pdf.py",
            "--content",
            f"![Broken]({svg})",
            "--output",
            str(out),
        )

        assert result.returncode != 0
        assert "Could not render SVG" in result.stderr
        assert not out.exists()

    def test_rejects_svg_entities(self, tmp_path):
        pytest.importorskip("reportlab")
        pytest.importorskip("svglib")
        svg = tmp_path / "entity.svg"
        svg.write_text(
            '<!DOCTYPE svg [<!ENTITY payload "unsafe">]>'
            '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50">'
            "<text>&payload;</text></svg>",
            encoding="utf-8",
        )
        out = tmp_path / "entity.pdf"

        result = run(
            "create-pdf.py",
            "--content",
            f"![Entity]({svg})",
            "--output",
            str(out),
        )

        assert result.returncode != 0
        assert "EntitiesForbidden" in result.stderr
        assert not out.exists()

    @pytest.mark.parametrize("size", [(4000, 1000), (1000, 4000)])
    def test_fits_large_raster_images_on_page(self, tmp_path, size):
        pytest.importorskip("reportlab")
        pytest.importorskip("PIL")
        from PIL import Image

        image = tmp_path / "large.png"
        Image.new("RGB", size, "blue").save(image)
        out = tmp_path / "fitted.pdf"

        result = run(
            "create-pdf.py",
            "--content",
            f"![Large]({image})",
            "--output",
            str(out),
        )

        assert result.returncode == 0
        [images] = darkline("images", str(out))
        x0, y0, x1, y1 = images["placements"][0]["bbox"]
        assert x1 - x0 <= 468.1
        assert y1 - y0 <= 648.1
        assert x0 >= 0
        assert y0 >= 0
        assert x1 <= 612
        assert y1 <= 792

    def test_fails_loudly_on_missing_image(self, tmp_path):
        pytest.importorskip("reportlab")
        out = tmp_path / "broken.pdf"
        result = run(
            "create-pdf.py",
            "--content",
            "![Chart](does-not-exist.svg)",
            "--output",
            str(out),
        )
        assert result.returncode != 0
        assert "Image not found" in result.stderr
        assert not out.exists()


class TestRecipes:
    def test_places_svg_as_vector_content_with_svglib(self, tmp_path):
        pytest.importorskip("reportlab")
        pytest.importorskip("svglib")
        pytest.importorskip("pypdf")
        from pypdf import PdfReader
        from reportlab.graphics import renderPDF
        from reportlab.pdfgen import canvas
        from svglib.svglib import svg2rlg

        svg = tmp_path / "chart.svg"
        svg.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" viewBox="0 0 100 50">'
            '<rect width="100" height="50" fill="red"/></svg>'
        )
        out = tmp_path / "chart-page.pdf"

        drawing = svg2rlg(str(svg))
        scale = min(504 / drawing.width, 315 / drawing.height)
        drawing.scale(scale, scale)
        document = canvas.Canvas(str(out), pagesize=(612, 792))
        renderPDF.draw(drawing, document, 54, 792 - 72 - drawing.height * scale)
        document.save()

        page = PdfReader(str(out)).pages[0]
        assert (float(page.mediabox.width), float(page.mediabox.height)) == (612, 792)
        assert len(page.images) == 0
        assert b" re" in page.get_contents().get_data() or b" l" in page.get_contents().get_data()


class TestOverlayForm:
    @pytest.fixture
    def blank_form(self, tmp_path):
        pytest.importorskip("reportlab")
        if not shutil.which("darkline"):
            pytest.skip("darkline is not installed")
        from reportlab.pdfgen import canvas

        path = tmp_path / "blank-form.pdf"
        document = canvas.Canvas(str(path), pagesize=(300, 200))
        document.drawString(20, 160, "Name:")
        document.rect(70, 150, 180, 20)
        document.save()
        return path

    def test_places_flattened_text(self, blank_form, tmp_path):
        fields = tmp_path / "fields.json"
        fields.write_text(
            json.dumps(
                {
                    "fields": [
                        {
                            "page": 1,
                            "box": [74, 31, 170, 16],
                            "text": "Alice Example",
                            "fontSize": 10,
                        }
                    ]
                }
            )
        )
        output = tmp_path / "filled.pdf"

        result = run("overlay-form.py", str(blank_form), str(fields), str(output))

        assert result.returncode == 0, result.stderr
        assert "Alice Example" in darkline("text", str(output))[0]["text"]

    def test_validate_only_does_not_write_output(self, blank_form, tmp_path):
        fields = tmp_path / "fields.json"
        fields.write_text(
            json.dumps(
                {"fields": [{"page": 1, "box": [70, 30, 180, 20], "text": "Alice"}]}
            )
        )

        result = run(
            "overlay-form.py", str(blank_form), str(fields), "--validate-only"
        )

        assert result.returncode == 0
        assert result.stdout.strip() == "Validated 1 field(s)"

    @pytest.mark.parametrize(
        ("fields", "message"),
        [
            (
                [
                    {"page": 1, "box": [10, 10, 40, 20], "text": "First"},
                    {"page": 1, "box": [20, 15, 40, 20], "text": "Second"},
                ],
                "overlaps another field",
            ),
            (
                [{"page": 1, "box": [290, 10, 20, 20], "text": "Outside"}],
                "extends outside page",
            ),
        ],
    )
    def test_rejects_invalid_boxes(self, blank_form, tmp_path, fields, message):
        fields_path = tmp_path / "fields.json"
        fields_path.write_text(json.dumps({"fields": fields}))
        output = tmp_path / "filled.pdf"

        result = run(
            "overlay-form.py", str(blank_form), str(fields_path), str(output)
        )

        assert result.returncode != 0
        assert message in result.stderr
        assert not output.exists()


def draw_pdf(path: Path, pages: list[list[tuple[float, float, float, str]]]) -> Path:
    """Write a Letter PDF whose pages hold `(x, baseline from top, size, text)` strings."""
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=(612, 792))
    for lines in pages:
        for x, top, size, text in lines:
            c.setFont("Helvetica", size)
            c.drawString(x, 792 - top, text)
        c.showPage()
    c.save()
    return path


# A body of evenly spaced lines reaching most of the way down a Letter page.
FULL_PAGE = [(72, 90 + 14 * i, 10, f"Line {i} of an ordinary paragraph") for i in range(44)]


class TestCheckPdf:
    @pytest.fixture(autouse=True)
    def _deps(self):
        pytest.importorskip("reportlab")
        if not shutil.which("darkline"):
            pytest.skip("darkline is not installed")

    @pytest.mark.parametrize(
        ("name", "lines"),
        [
            ("ordinary page", FULL_PAGE),
            ("title over a tight subtitle", [(72, 90, 26, "Priya Raman"), (72, 110, 10.5, "Senior Product Designer")] + FULL_PAGE[3:]),
            ("label column on the content's baseline", [(72, 90, 8, "SCOPE"), (180, 90, 10, "Up to 16 pages and 10 projects")] + FULL_PAGE[2:]),
        ],
    )
    def test_passes_sound_layouts(self, tmp_path, name, lines):
        pdf = draw_pdf(tmp_path / "ok.pdf", [lines])
        result = run("check-pdf.py", str(pdf), "--pages", "1")
        assert result.returncode == 0, result.stdout
        assert result.stdout.strip().endswith("pass")

    def test_fails_lines_printed_over_each_other(self, tmp_path):
        lines = FULL_PAGE + [(72, 96, 10, "Week 2 Build the site and migrate")]
        result = run("check-pdf.py", str(draw_pdf(tmp_path / "x.pdf", [lines])))
        assert result.returncode == 1
        assert "FAIL overlap: page 1" in result.stdout

    @staticmethod
    def schedule(note_baseline):
        """A row with a date, a small note under it and a large time beside both, over a full page of text."""
        row = [(72, 40, 18, "June 18"), (72, note_baseline, 10, "Early start so we are back before dark")]
        return row + [(300, 48, 24, "8:30"), (400, 46, 15, "9:05")] + FULL_PAGE[2:]

    def test_passes_a_small_note_beside_larger_type(self, tmp_path):
        pdf = draw_pdf(tmp_path / "x.pdf", [self.schedule(53)])
        # The case holds only while darkline reads the note and the times as one line.
        [page] = darkline("text", str(pdf), "--detail", "words")
        assert any("dark 8:30" in line["text"] for line in page["lines"])

        result = run("check-pdf.py", str(pdf))

        assert result.returncode == 0, result.stdout

    def test_fails_a_small_note_printed_over_the_line_above_it(self, tmp_path):
        result = run("check-pdf.py", str(draw_pdf(tmp_path / "x.pdf", [self.schedule(46)])))
        assert "FAIL overlap: page 1: 1 pair of lines print over each other, e.g. 'June 18' / 'Early start" in result.stdout

    def test_passes_a_figure_set_in_the_gap_between_two_others(self, tmp_path):
        """Labels over a chart's bars, each at its own bar's height."""
        labels = [(80, 40, 24, "$437"), (215, 40, 24, "$432"), (154, 56, 24, "$41")]
        pdf = draw_pdf(tmp_path / "x.pdf", [labels + FULL_PAGE[2:]])
        [page] = darkline("text", str(pdf), "--detail", "words")
        assert any(line["text"] == "$437 $432" for line in page["lines"])

        assert "FAIL overlap" not in run("check-pdf.py", str(pdf)).stdout

    def test_fails_text_off_the_page(self, tmp_path):
        lines = FULL_PAGE + [(560, 300, 10, "a line that runs past the right edge")]
        result = run("check-pdf.py", str(draw_pdf(tmp_path / "x.pdf", [lines])))
        assert "FAIL off-page: page 1" in result.stdout

    def test_fails_type_too_small_to_read(self, tmp_path):
        lines = FULL_PAGE + [(72, 760, 5, "fine print")]
        result = run("check-pdf.py", str(draw_pdf(tmp_path / "x.pdf", [lines])))
        assert "FAIL tiny-type: page 1: 5.0pt" in result.stdout

    def test_fails_a_one_pager_that_spills_onto_a_second_page(self, tmp_path):
        pdf = draw_pdf(tmp_path / "x.pdf", [FULL_PAGE, [(72, 90, 10, "Reply to confirm scope.")]])
        result = run("check-pdf.py", str(pdf), "--pages", "1")
        assert "FAIL page-count: document: 2 pages, asked for 1" in result.stdout
        assert "FAIL stranded: page 2" in result.stdout

    def test_fails_a_one_pager_that_stops_partway_down_only_when_asked_for_one_page(self, tmp_path):
        pdf = draw_pdf(tmp_path / "x.pdf", [FULL_PAGE[:20]])
        assert "FAIL empty-band: page 1" in run("check-pdf.py", str(pdf), "--pages", "1").stdout
        assert run("check-pdf.py", str(pdf)).returncode == 0

    @pytest.mark.parametrize("picture_page", [1, 2])
    def test_a_picture_fills_a_page_as_text_does(self, tmp_path, picture_page):
        from reportlab.pdfgen import canvas

        path = tmp_path / "picture.pdf"
        c = canvas.Canvas(str(path), pagesize=(612, 792))
        for page in range(1, picture_page + 1):
            c.drawString(72, 700, f"Heading of page {page}")
            if page == picture_page:
                c.circle(306, 350, 250, fill=1)
            c.showPage()
        c.save()

        result = run("check-pdf.py", str(path), "--pages", str(picture_page))

        assert result.returncode == 0, result.stdout + result.stderr

    def test_a_page_border_does_not_fill_a_page(self, tmp_path):
        from reportlab.pdfgen import canvas

        path = tmp_path / "bordered.pdf"
        c = canvas.Canvas(str(path), pagesize=(612, 792))
        c.setFillColorRGB(0.95, 0.93, 0.88)
        c.rect(20, 20, 572, 752, fill=1)
        c.setFillColorRGB(0, 0, 0)
        c.drawString(72, 700, "Two lines on a tinted sheet")
        c.save()

        assert "FAIL empty-band: page 1" in run("check-pdf.py", str(path), "--pages", "1").stdout

    # A sidebar or rule that stops at the bottom margin, and one that runs off the page.
    @pytest.mark.parametrize("bottom", [0, 72])
    @pytest.mark.parametrize("width", [1, 187])
    def test_a_sidebar_or_a_rule_does_not_fill_a_page_but_a_picture_beside_it_does(self, tmp_path, width, bottom):
        from reportlab.pdfgen import canvas

        def check(name, picture):
            path = tmp_path / name
            c = canvas.Canvas(str(path), pagesize=(612, 792))
            c.setFillColorRGB(0.13, 0.2, 0.27)
            c.rect(187 - width, bottom, width, 792 - bottom, stroke=0, fill=1)
            c.drawString(230, 700, "Two lines beside it")
            if picture:
                c.lines([(230, 120, 540, 120), (230, 120, 230, 600), (230, 140, 540, 580)])
            c.save()
            return run("check-pdf.py", str(path), "--pages", "1")

        assert "FAIL empty-band: page 1" in check("blank.pdf", False).stdout
        chart = check("chart.pdf", True)
        assert chart.returncode == 0, chart.stdout + chart.stderr


class TestRedact:
    """Words removed from the text of a page and from pictures of text, and a file only once they are gone."""

    @pytest.fixture(autouse=True)
    def _deps(self):
        pytest.importorskip("reportlab")
        if not shutil.which("darkline"):
            pytest.skip("darkline is not installed")

    @staticmethod
    def picture(path: Path, lines: list[str], size=(1224, 1584)) -> Path:
        from PIL import Image, ImageDraw, ImageFont

        image = Image.new("L", size, 255)
        draw = ImageDraw.Draw(image)
        for i, line in enumerate(lines):
            draw.text((100, 30 + 90 * i), line, fill=0, font=ImageFont.load_default(40))
        image.save(path)
        return path

    @classmethod
    def scan(cls, path: Path, pages: list[list[str]]) -> Path:
        """A PDF whose pages are pictures of text, skipping the test where nothing here can read one."""
        from reportlab.pdfgen import canvas

        c = canvas.Canvas(str(path), pagesize=(612, 792))
        for i, lines in enumerate(pages):
            c.drawImage(str(cls.picture(path.with_name(f"{path.stem}-{i}.png"), lines)), 0, 0, 612, 792)
            c.showPage()
        c.save()
        cls.read(path)
        return path

    @staticmethod
    def read(path: Path) -> list[str]:
        """What OCR reads on each page."""
        result = subprocess.run(["darkline", "ocr", str(path), "--force", "--json", "-q"], capture_output=True, text=True)
        if "no OCR engine" in result.stdout + result.stderr:
            pytest.skip("no OCR engine here")
        assert result.returncode == 0, result.stderr
        return [json.loads(line)["text"] for line in result.stdout.splitlines()]

    @pytest.fixture
    def script(self):
        spec = importlib.util.spec_from_file_location("redact", SCRIPTS / "redact.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_removes_words_from_scanned_pages(self, tmp_path):
        source = self.scan(
            tmp_path / "scan.pdf",
            [["Signed by Jane Doe", "Witnessed by Carol Reed"], ["Nothing private here"], ["Paid to Omar Haddad", "Sent on to JANE DOE"]],
        )
        out = tmp_path / "redacted" / "scan.pdf"

        result = run("redact.py", str(source), "--text", "Jane Doe", "--output", str(out))

        assert result.returncode == 0, result.stderr
        assert '"Jane Doe": 2 removed (page 1: 1, page 3: 1)' in result.stdout
        assert "Read by OCR, which can miss or misread a word, so render and look at them: pages 1-3." in result.stdout
        first, second, third = self.read(out)
        assert "doe" not in (first + third).lower()
        # A box belongs to its own page only.
        assert "Signed by" in first and "Carol Reed" in first
        assert second == "Nothing private here"
        assert "Omar Haddad" in third and "Sent on to" in third

    def test_removes_words_from_a_small_image_on_a_page_of_text(self, tmp_path):
        from reportlab.pdfgen import canvas

        source = tmp_path / "contract.pdf"
        c = canvas.Canvas(str(source), pagesize=(612, 792))
        c.setTitle("Jane Doe")
        c.drawString(72, 700, "Contract with Jane Doe, SSN 123-45-6789, of Water Street.")
        c.drawImage(str(self.picture(tmp_path / "stamp.png", ["Received Jane Doe 987-65-4321"], (800, 120))), 72, 300, 200, 30)
        c.save()
        self.read(source)
        out = tmp_path / "out.pdf"

        result = run("redact.py", str(source), "--text", "jane doe", "--regex", r"\d{3}-\d{2}-\d{4}", "--output", str(out))

        assert result.returncode == 0, result.stderr
        assert '"jane doe": 2 removed (page 1: 2)' in result.stdout
        assert '"\\d{3}-\\d{2}-\\d{4}": 2 removed (page 1: 2)' in result.stdout
        text = darkline("text", str(out))[0]["text"]
        assert "Contract with" in text and "of Water Street." in text
        seen = self.read(out)[0]
        assert "Received" in seen
        assert not any(left in text + seen for left in ("Jane", "Doe", "6789", "4321"))
        assert darkline("info", str(out))[0]["title"] != "Jane Doe"

    def test_removes_the_ink_under_a_scan_with_a_hidden_text_layer(self, tmp_path):
        from reportlab.pdfgen import canvas

        source = tmp_path / "searchable.pdf"
        c = canvas.Canvas(str(source), pagesize=(612, 792))
        c.drawImage(str(self.picture(tmp_path / "page.png", ["Signed by Jane Doe"])), 0, 0, 612, 792)
        hidden = c.beginText(50, 740)
        hidden.setTextRenderMode(3)
        hidden.textOut("Signed by Jane Doe")
        c.drawText(hidden)
        c.save()
        self.read(source)
        out = tmp_path / "out.pdf"

        result = run("redact.py", str(source), "--text", "Jane Doe", "--output", str(out))

        assert result.returncode == 0, result.stderr
        assert self.read(out) == ["Signed by"]
        assert darkline("find", str(out), "Jane")[0]["count"] == 0

    @pytest.mark.parametrize("hidden_text", [False, True])
    def test_removes_the_pixels_under_an_area_from_the_copy_it_covers(self, tmp_path, hidden_text):
        from PIL import Image, ImageDraw
        from reportlab.pdfgen import canvas

        picture = tmp_path / "rows.png"
        rows = Image.new("L", (600, 600), 244)
        for i in range(6):
            ImageDraw.Draw(rows).rectangle((0, i * 100, 600, i * 100 + 99), fill=40 + i * 30)
        rows.save(picture)
        source = tmp_path / "in.pdf"
        c = canvas.Canvas(str(source), pagesize=(612, 792))
        c.drawImage(str(picture), 100, 450, 300, 300)
        c.drawImage(str(picture), 100, 50, 300, 300)
        if hidden_text:
            # The first row of the upper copy, and the second of the lower.
            for name, y in (("Jane", 725), ("Jane", 275)):
                words = c.beginText(120, y)
                words.setTextRenderMode(3)
                words.textOut(name)
                c.drawText(words)
        c.save()
        out, folder = tmp_path / "out.pdf", tmp_path / "pictures"
        what = ["--text", "Jane"] if hidden_text else ["--area", "1:100,42,300,50", "--area", "1:100,492,300,50"]

        result = run("redact.py", str(source), *what, "--no-ocr", "--output", str(out))

        assert result.returncode == 0, result.stderr
        darkline("images", str(out), "--extract", str(folder))
        copies = [Image.open(path).convert("L") for path in folder.iterdir()]
        shades = [[copy.getpixel((60 if hidden_text else 300, i * 100 + 50)) for i in range(6)] for copy in copies]
        assert sorted(shades) == [[0, 70, 100, 130, 160, 190], [40, 0, 100, 130, 160, 190]]

    def test_removes_a_kind_of_text_from_a_scan(self, tmp_path):
        source = self.scan(tmp_path / "scan.pdf", [["Write to jane@acme.com today", "Card 4111 1111 1111 1111", "Order 4111 1111 1111 1112"]])
        out = tmp_path / "out.pdf"

        result = run("redact.py", str(source), "--pattern", "email", "--pattern", "card", "--output", str(out))

        assert result.returncode == 0, result.stderr
        [seen] = self.read(out)
        assert "acme" not in seen
        assert "1111 1111 1111\n" not in seen
        assert "Write to" in seen and "today" in seen and "1111 1112" in seen

    @pytest.mark.parametrize("scanned", [False, True])
    def test_writes_nothing_when_a_term_matches_nowhere(self, tmp_path, scanned):
        lines = ["Signed by Jane Doe"]
        path = tmp_path / "in.pdf"
        source = self.scan(path, [lines]) if scanned else draw_pdf(path, [[(72, 90, 12, lines[0])]])
        out = tmp_path / "redacted" / "out.pdf"

        result = run("redact.py", str(source), "--text", "Jane Doe", "--text", "Carol Reed", "--output", str(out))

        assert result.returncode == 1
        assert '"Jane Doe": 1 found\n"Carol Reed": 0 found\nNothing written: no match for "Carol Reed"' in result.stderr
        assert ("in the pictures on page 1, where OCR may have misread it" in result.stderr) == scanned
        assert not out.parent.exists()

    def test_says_which_pages_to_look_at_where_there_is_no_ocr(self, tmp_path):
        from reportlab.pdfgen import canvas

        source = tmp_path / "in.pdf"
        c = canvas.Canvas(str(source), pagesize=(612, 792))
        c.drawString(72, 700, "Signed by Jane Doe")
        c.showPage()
        c.drawImage(str(self.picture(tmp_path / "page.png", ["Jane Doe"])), 0, 0, 612, 792)
        c.save()
        out = tmp_path / "out.pdf"
        blind = tmp_path / "bin"
        blind.mkdir()
        (blind / "darkline").write_text(
            "#!/bin/sh\n"
            """[ "$1" = ocr ] && { echo '{"error":{"code":"unsupported","message":"OCR failed: no OCR engine"}}'; exit 6; }\n"""
            f"""exec "{shutil.which("darkline")}" "$@"\n"""
        )
        (blind / "darkline").chmod(0o755)
        env = {**os.environ, "PATH": f"{blind}{os.pathsep}{os.environ['PATH']}"}
        args = [str(source), "--text", "Jane Doe", "--output", str(out)]

        refused = run("redact.py", *args, env=env)
        assert refused.returncode == 1
        assert "there are pictures on page 2 and nothing here to read them with" in refused.stderr
        assert not out.exists()

        written = run("redact.py", *args, "--no-ocr", "--area", "2:40,0,200,60", env=env)
        assert written.returncode == 0, written.stderr
        assert "Pictures not read: page 2. Render and look at them." in written.stdout
        assert darkline("text", str(out))[0]["text"].strip() == "Signed by"

    def test_never_writes_over_its_input(self, tmp_path):
        source = draw_pdf(tmp_path / "in.pdf", [[(72, 90, 12, "Jane Doe")]])
        before = source.read_bytes()

        result = run("redact.py", str(source), "--text", "Jane", "--output", str(source))

        assert result.returncode == 1
        assert source.read_bytes() == before

    @pytest.mark.parametrize(
        ("lines", "text", "found"),
        [
            (["Signed Jo hnson, twice"], "Johnson", ["Jo hnson,"]),
            (["Signed JaneDoe, twice"], "Jane Doe", ["JaneDoe,"]),
            (["Signed Jane", "Doe and John-", "son here"], "Jane Doe", ["Jane Doe"]),
            (["Signed Jane", "Doe and John-", "son here"], "Johnson", ["John- son"]),
            (["We can not feel easy"], "Ann", []),
            (["We can not feel easy"], "Lee", []),
            (["The O\u2019Brien harbors"], "o'brien harbor", ["O'Brien harbors"]),
        ],
    )
    def test_finds_text_whatever_spaces_ocr_read(self, script, lines, text, found):
        page = self.read_page(script, lines)
        assert [page.said(ids) for ids in sorted(page.search_text(text))] == found

    @pytest.mark.parametrize(
        ("line", "found"),
        [("SSN 123-45-6789.", ["123-45-6789."]), ("SSN 123 -45- 6789", ["123 -45- 6789"]), ("12 15 1931", [])],
    )
    def test_finds_a_number_whatever_spaces_ocr_read_beside_its_hyphens(self, script, line, found):
        page = self.read_page(script, [line])
        assert [page.said(ids) for ids in page.search_regex(re.compile(r"\d{3}-\d{2}-\d{4}|\d{6}"))] == found

    @staticmethod
    def read_page(script, lines):
        """A page as OCR would give it, whose words can be read back by number."""

        class Page(script.ReadPage):
            def said(self, ids):
                words = {i: word for line in self.lines for i, word in line}
                return " ".join(words[i] for i in ids)

        words = [[{"text": w, "quad": [[0, 0], [9, 0], [9, 9], [0, 9]]} for w in line.split()] for line in lines]
        return Page({"page": 1, "width": 612, "height": 792, "lines": [{"words": line} for line in words]})


class TestMissing:
    """What a script says when what it needs is not there, word for word."""

    @pytest.fixture
    def bare(self, tmp_path) -> dict[str, str]:
        """An environment with no darkline on PATH and no reportlab to import."""
        hidden = tmp_path / "hidden"
        hidden.mkdir()
        (hidden / "reportlab.py").write_text("raise ImportError")
        env = {k: v for k, v in os.environ.items() if k != "INSTRUMENT_WORK"}
        return {**env, "PATH": str(hidden), "PYTHONPATH": str(hidden)}

    def test_inside_instrument(self, bare, tmp_path):
        env = {**bare, "INSTRUMENT_WORK": str(tmp_path)}
        install = "darkline is missing. It comes with Instrument, which puts it on PATH as it starts: restart Instrument, then run this again.\n"
        assert run("check-pdf.py", "x.pdf", env=env).stderr == install
        assert run("overlay-form.py", "x.pdf", "f.json", "o.pdf", env=env).stderr == install
        (tmp_path / "x.pdf").touch()
        assert run("redact.py", str(tmp_path / "x.pdf"), "--text", "x", "--output", "o.pdf", env=env).stderr == install
        assert (
            run("create-pdf.py", "--content", "x", "--output", str(tmp_path / "x.pdf"), env=env).stderr
            == "reportlab is missing; the PDF skill dependencies were not installed\n"
        )

    def test_outside_instrument(self, bare, tmp_path):
        assert "https://github.com/anomalyco/darkline/releases" in run("check-pdf.py", "x.pdf", env=bare).stderr
        assert (
            f'uv run --project "{SCRIPTS.parent}" python "{SCRIPTS / "create-pdf.py"}"'
            in run("create-pdf.py", "--content", "x", "--output", str(tmp_path / "x.pdf"), env=bare).stderr
        )
