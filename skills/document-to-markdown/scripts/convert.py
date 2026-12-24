#!/usr/bin/env python3
"""Convert a local document to Markdown for analysis or reuse."""

import argparse
from functools import partial
from io import BytesIO
import os
from pathlib import Path
import re
import sys
from xml.etree import ElementTree
from zipfile import ZipFile, is_zipfile


SUPPORTED_EXTENSIONS = frozenset(
    {
        ".csv",
        ".docx",
        ".epub",
        ".json",
        ".msg",
        ".pdf",
        ".pptx",
        ".tsv",
        ".txt",
        ".xls",
        ".xlsx",
        ".xml",
    },
)


def relative_path(path: Path) -> str:
    try:
        return str(path.relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def missing_package() -> str:
    if "INSTRUMENT_WORK" in os.environ:
        return "MarkItDown is not installed. Reload this skill to retry setup."
    script = Path(__file__).resolve()
    return (
        "MarkItDown is not installed. Run: "
        f'uv run --project "{script.parent.parent}" python "{script}" ...'
    )


def show_formulas_and_errors(workbook: Path) -> tuple[BytesIO | None, int]:
    """Count the formula cells saved with no result, and return a copy of the workbook that holds each one's formula, and each error such as `#DIV/0!`, as text. The copy is None when the workbook has neither.

    pandas prints an error cell as if it were empty. openpyxl, pandas and most other libraries write a formula without computing it. An empty result marked `t="str"`, as `=""` gives, was computed.
    """
    uncalculated = 0
    rewritten = {}
    with ZipFile(workbook) as source:
        for name in source.namelist():
            if not re.fullmatch(r"xl/worksheets/[^/]+\.xml", name):
                continue
            data = source.read(name)
            # Skip parsing a sheet with no formula and no error. A writer may prefix its tags, as in `<x:f>`.
            if not re.search(rb"""<([\w.-]+:)?f[\s>/]|\st\s*=\s*["']e["']""", data):
                continue
            sheet = ElementTree.fromstring(data)
            for cell in sheet.iterfind(".//{*}c"):
                formula = cell.find("{*}f")
                value = cell.find("{*}v")
                saved = value.text if value is not None else None
                if cell.get("t") == "e" and saved:
                    text = saved
                elif formula is None or cell.get("t") == "str" or saved:
                    continue
                else:
                    # A cell that shares another's formula carries no text of its own.
                    text = f"={formula.text}" if formula.text else "(formula)"
                    uncalculated += 1
                namespace = cell.tag.removesuffix("c")
                reference = cell.get("r")
                cell.clear()
                if reference:
                    cell.set("r", reference)
                cell.set("t", "str")
                ElementTree.SubElement(cell, f"{namespace}v").text = text
                rewritten[name] = sheet
        if not rewritten:
            return None, 0
        copy = BytesIO()
        with ZipFile(copy, "w") as target:
            for name in source.namelist():
                target.writestr(
                    name,
                    ElementTree.tostring(rewritten[name]) if name in rewritten else source.read(name),
                )
    copy.seek(0)
    return copy, uncalculated


def keep_blank_cells_blank() -> None:
    """Have MarkItDown's workbook converters print a blank cell as blank and text such as `N/A` as itself. They call pandas with no options, which prints both as NaN."""
    import pandas

    to_html = pandas.DataFrame.to_html

    def blank_to_html(sheet, **options):
        # na_rep reaches neither a blank among dates nor a heading pandas made up for a blank cell.
        html = to_html(sheet, na_rep="", **options)
        return re.sub(r"<(t[dh])>(?:NaT|Unnamed: \d+)</", r"<\1></", html)

    pandas.DataFrame.to_html = blank_to_html
    pandas.read_excel = partial(pandas.read_excel, keep_default_na=False, na_values=[""])


def show_errors_in_xls() -> None:
    """Have pandas read an error in an .xls workbook, such as `#DIV/0!`, as its text."""
    import xlrd

    open_workbook = xlrd.open_workbook

    def open_with_errors_as_text(*args, **options):
        book = open_workbook(*args, **options)
        for sheet in book.sheets():
            for row in range(sheet.nrows):
                for column, cell in enumerate(sheet.row(row)):
                    if cell.ctype == xlrd.XL_CELL_ERROR:
                        text = xlrd.error_text_from_code.get(cell.value, "#ERROR")
                        sheet.put_cell(row, column, xlrd.XL_CELL_TEXT, text, cell.xf_index)
        return book

    xlrd.open_workbook = open_with_errors_as_text


def main():
    parser = argparse.ArgumentParser(
        description="Convert a local document to Markdown",
    )
    parser.add_argument("input", help="Local input file")
    parser.add_argument("--output", required=True, help="Markdown output path")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing output file",
    )
    args = parser.parse_args()

    input_path = Path(args.input).expanduser().resolve()
    output_path = Path(args.output).expanduser().resolve()

    if not input_path.is_file():
        sys.exit(f"Input file not found: {input_path}")
    if input_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        sys.exit(
            f"Unsupported input type: {input_path.suffix or '(none)'}. "
            f"Supported: {supported}",
        )
    if input_path == output_path:
        sys.exit("Output path must differ from the input file")
    if output_path.exists() and not args.force:
        sys.exit(
            f"Output file already exists: {output_path}. "
            "Use --force to overwrite it",
        )

    try:
        from markitdown import MarkItDown
    except ImportError:
        sys.exit(missing_package())

    converter = MarkItDown(enable_plugins=False)
    uncalculated = 0
    try:
        workbook = None
        if input_path.suffix.lower() in {".xls", ".xlsx"}:
            keep_blank_cells_blank()
            show_errors_in_xls()
            # MarkItDown goes by content, so a file whose name is wrong for what it holds converts too.
            if is_zipfile(input_path):
                workbook, uncalculated = show_formulas_and_errors(input_path)
        if workbook:
            result = converter.convert_stream(workbook, file_extension=".xlsx")
        else:
            result = converter.convert_local(str(input_path))
    except Exception as error:
        sys.exit(f"Conversion failed: {error}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(result.text_content, encoding="utf-8")
    print(f"Converted: {relative_path(input_path)} -> {relative_path(output_path)}")
    if uncalculated:
        recalculate = (
            "copy the workbook into the work folder, run `office recalc` on the copy, and convert the copy; "
            "a formula still shown after that is one LibreOffice cannot compute, so report it"
            if "INSTRUMENT_WORK" in os.environ
            else "open the workbook in Excel or LibreOffice, save it, and convert it again"
        )
        print(
            f"{uncalculated} formula cell(s) in the workbook have no saved result, so the Markdown "
            f"shows the formula where its value belongs. For the values, {recalculate}.",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
