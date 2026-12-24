"""Tests for MarkItDown skill scripts."""

import os
import re
import struct
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def run(script: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        env={**os.environ, **(env or {})},
        text=True,
    )


@pytest.fixture(scope="session")
def sample_docx(tmp_path_factory) -> Path:
    from docx import Document

    path = tmp_path_factory.mktemp("docx") / "sample.docx"
    document = Document()
    document.add_heading("Quarterly Update", level=1)
    document.add_paragraph("The launch is on track.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Projects"
    table.cell(1, 1).text = "12"
    document.save(path)
    return path


@pytest.fixture(scope="session")
def sample_pdf(tmp_path_factory) -> Path:
    from reportlab.pdfgen.canvas import Canvas

    path = tmp_path_factory.mktemp("pdf") / "sample.pdf"
    canvas = Canvas(str(path))
    canvas.drawString(72, 720, "Quarterly Update PDF")
    canvas.save()
    return path


@pytest.fixture(scope="session")
def sample_pptx(tmp_path_factory) -> Path:
    from pptx import Presentation

    path = tmp_path_factory.mktemp("pptx") / "sample.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[0])
    slide.shapes.title.text = "Quarterly Update Slides"
    presentation.save(path)
    return path


@pytest.fixture(scope="session")
def sample_xlsx(tmp_path_factory) -> Path:
    from openpyxl import Workbook

    path = tmp_path_factory.mktemp("xlsx") / "sample.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Metric", "Value"])
    sheet.append(["Projects", 12])
    workbook.save(path)
    return path


class TestConvert:
    def test_converts_text_file(self, tmp_path):
        source = tmp_path / "notes.txt"
        source.write_text("A short note for analysis.")
        output = tmp_path / "nested" / "notes.md"

        result = run("convert.py", str(source), "--output", str(output))

        assert result.returncode == 0
        assert output.read_text() == "A short note for analysis."
        assert "Converted:" in result.stdout

    @pytest.mark.parametrize(
        ("fixture_name", "expected_text"),
        [
            ("sample_docx", "Quarterly Update"),
            ("sample_pdf", "Quarterly Update PDF"),
            ("sample_pptx", "Quarterly Update Slides"),
            ("sample_xlsx", "Projects"),
        ],
    )
    def test_converts_office_and_pdf_content(
        self,
        request,
        fixture_name,
        expected_text,
        tmp_path,
    ):
        source = request.getfixturevalue(fixture_name)
        output = tmp_path / "update.md"

        result = run("convert.py", str(source), "--output", str(output))

        assert result.returncode == 0
        content = output.read_text()
        assert expected_text in content

    def test_rejects_urls_as_non_local_inputs(self, tmp_path):
        result = run(
            "convert.py",
            "https://example.com/document.pdf",
            "--output",
            str(tmp_path / "document.md"),
        )

        assert result.returncode != 0
        assert "Input file not found" in result.stderr

    def test_rejects_unsupported_file_types(self, tmp_path):
        source = tmp_path / "archive.zip"
        source.write_bytes(b"not an archive")

        result = run("convert.py", str(source), "--output", str(tmp_path / "archive.md"))

        assert result.returncode != 0
        assert "Unsupported input type" in result.stderr

    def test_does_not_overwrite_existing_output_without_force(self, tmp_path):
        source = tmp_path / "notes.txt"
        source.write_text("New note")
        output = tmp_path / "notes.md"
        output.write_text("Existing note")

        result = run("convert.py", str(source), "--output", str(output))

        assert result.returncode != 0
        assert output.read_text() == "Existing note"

    def test_force_overwrites_existing_output(self, tmp_path):
        source = tmp_path / "notes.txt"
        source.write_text("New note")
        output = tmp_path / "notes.md"
        output.write_text("Existing note")

        result = run("convert.py", str(source), "--output", str(output), "--force")

        assert result.returncode == 0
        assert output.read_text() == "New note"


def edit_sheet(workbook: Path, target: Path, edit) -> Path:
    """Copy a workbook to `target`, passing the XML of its first sheet through `edit`."""
    with ZipFile(workbook) as source, ZipFile(target, "w") as copy:
        for name in source.namelist():
            data = source.read(name)
            copy.writestr(name, edit(data) if name == "xl/worksheets/sheet1.xml" else data)
    return target


class TestWorkbooks:
    @pytest.fixture
    def workbook(self, tmp_path) -> Path:
        """A workbook as openpyxl writes it, its formulas with no saved result."""
        from datetime import date

        from openpyxl import Workbook

        path = tmp_path / "sales.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Sales"
        sheet.append(["Region", "Units", "Price", "Total", "When", None])
        sheet.append(["North", 120, 2.5, "=B2*C2", date(2026, 1, 5), "N/A"])
        sheet.append(["South", None, 3.25, "=B3*C3", None, None])
        sheet.append(["Total", "=SUM(B2:B3)", None, "=SUM(D2:D3)", None, None])
        workbook.save(path)
        return path

    def test_shows_a_formula_with_no_saved_result_and_blank_cells_as_blank(self, workbook, tmp_path):
        output = tmp_path / "sales.md"

        result = run("convert.py", str(workbook), "--output", str(output), env={"INSTRUMENT_WORK": "/work"})

        assert result.returncode == 0, result.stderr
        assert output.read_text().splitlines() == [
            "## Sales",
            "| Region | Units | Price | Total | When |  |",
            "| --- | --- | --- | --- | --- | --- |",
            "| North | 120 | 2.50 | =B2\\*C2 | 2026-01-05 | N/A |",
            "| South |  | 3.25 | =B3\\*C3 |  |  |",
            "| Total | =SUM(B2:B3) |  | =SUM(D2:D3) |  |  |",
        ]
        assert "4 formula cell(s)" in result.stderr
        assert "office recalc" in result.stderr

    def test_keeps_saved_results_empty_text_included(self, workbook, tmp_path):
        def save_results(data):
            data = re.sub(rb"(<f>B2\*C2</f>)<v ?/?>(?:</v>)?", rb"\1<v>300</v>", data)
            data = re.sub(rb"(<f>SUM\(B2:B3\)</f>)<v ?/?>(?:</v>)?", rb"\1<v>120</v>", data)
            return re.sub(rb"<c r=\"D([34])\">", rb'<c r="D\1" t="str">', data)

        computed = edit_sheet(workbook, tmp_path / "computed.xlsx", save_results)
        output = tmp_path / "computed.md"

        result = run("convert.py", str(computed), "--output", str(output))

        assert result.returncode == 0, result.stderr
        assert "formula cell(s)" not in result.stderr
        text = output.read_text()
        assert "300" in text
        assert "SUM" not in text

    def test_shows_error_cells_as_their_error(self, workbook, tmp_path):
        def save_errors(data):
            data = re.sub(rb'<c r="D2">(<f>B2\*C2</f>)<v ?/?>(?:</v>)?', rb'<c r="D2" t="e">\1<v>#DIV/0!</v>', data)
            return re.sub(rb'<c r="D3">.*?</c>', b'<c r="D3" t="e"><v>#N/A</v></c>', data)

        source = edit_sheet(workbook, tmp_path / "errors.xlsx", save_errors)
        output = tmp_path / "errors.md"

        result = run("convert.py", str(source), "--output", str(output))

        assert result.returncode == 0, result.stderr
        assert "| North | 120 | 2.50 | #DIV/0! |" in output.read_text()
        assert "| South |  | 3.25 | #N/A |" in output.read_text()
        assert "2 formula cell(s)" in result.stderr

    def test_shows_error_cells_in_xls_as_their_error(self, tmp_path):
        def record(kind, data):
            return struct.pack("<HH", kind, len(data)) + data

        # A BIFF2 sheet: the text "Total" in A1, #DIV/0! (code 7) in A2.
        source = tmp_path / "errors.xls"
        source.write_bytes(
            record(0x0009, struct.pack("<HH", 2, 0x10))
            + record(0x0004, struct.pack("<HH3xB", 0, 0, 5) + b"Total")
            + record(0x0005, struct.pack("<HH3xBB", 1, 0, 7, 1))
            + record(0x000A, b"")
        )
        output = tmp_path / "errors.md"

        result = run("convert.py", str(source), "--output", str(output))

        assert result.returncode == 0, result.stderr
        assert output.read_text().splitlines()[1:] == ["| Total |", "| --- |", "| #DIV/0! |"]

    @pytest.mark.parametrize("name", ["prefixed.xlsx", "misnamed.xls"])
    def test_finds_formulas_whatever_the_tag_prefix_or_file_name(self, workbook, tmp_path, name):
        def prefix(data):
            return re.sub(rb"<(/?)(?=[a-zA-Z])", rb"<\1x:", data).replace(b"xmlns=", b"xmlns:x=")

        source = edit_sheet(workbook, tmp_path / name, prefix)
        output = tmp_path / "formulas.md"

        result = run("convert.py", str(source), "--output", str(output))

        assert result.returncode == 0, result.stderr
        assert "=SUM(B2:B3)" in output.read_text()
        assert "4 formula cell(s)" in result.stderr

    def test_converts_a_csv_named_as_a_workbook(self, tmp_path):
        source = tmp_path / "export.xlsx"
        source.write_text("a,b\n1,2\n3,4\n")
        output = tmp_path / "export.md"

        result = run("convert.py", str(source), "--output", str(output))

        assert result.returncode == 0, result.stderr
        assert "| 3 | 4 |" in output.read_text()


class TestMissingPackage:
    @pytest.mark.parametrize(
        ("env", "message"),
        [
            ({"INSTRUMENT_WORK": "/work"}, "MarkItDown is not installed. Reload this skill to retry setup.\n"),
            (
                {},
                "MarkItDown is not installed. Run: uv run --project "
                f'"{SCRIPTS.parent}" python "{SCRIPTS / "convert.py"}" ...\n',
            ),
        ],
    )
    def test_says_what_works_where_it_runs(self, tmp_path, monkeypatch, env, message):
        monkeypatch.delenv("INSTRUMENT_WORK", raising=False)
        source = tmp_path / "notes.txt"
        source.write_text("A note")
        hidden = tmp_path / "hidden"
        hidden.mkdir()
        (hidden / "markitdown.py").write_text("raise ImportError")

        result = run(
            "convert.py", str(source), "--output", str(tmp_path / "notes.md"),
            env={**env, "PYTHONPATH": str(hidden)},
        )

        assert result.returncode == 1
        assert result.stderr == message
