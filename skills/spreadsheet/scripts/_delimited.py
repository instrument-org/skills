"""Reading a CSV or TSV without changing its values."""

import csv
import io
import re

# Digits that are a code rather than an amount, which reading as a number
# changes: one that starts with a zero, a phone number, a part number such as
# 12E4, and one with more digits than a workbook's numbers have.
CODE = re.compile(r"(?:0\d+|\+\d{7,}|\d+[eE]\d+|-?\d{16,})", re.ASCII)

DECIMAL_COMMA = re.compile(r"[+-]?(?:\d{1,3}(?:\.\d{3})+|\d+),\d+", re.ASCII)
DECIMAL_POINT = re.compile(r"[+-]?\d*\.\d+", re.ASCII)
COMMA_NUMBER = re.compile(r"[+-]?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?", re.ASCII)
THOUSANDS_POINTS = re.compile(r"[+-]?[1-9]\d{0,2}(?:\.\d{3})+", re.ASCII)


def read_text(path: str) -> str:
    with open(path, "rb") as f:
        data = f.read()
    if data.startswith(b"\xff\xfe"):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def separator_of(text: str) -> str:
    """The separator that splits the most of the first rows into the same number of fields."""
    sample = text[:64_000]
    best = (0, 1, ",")
    for separator in (",", ";", "\t", "|"):
        widths = [len(row) for row in csv.reader(io.StringIO(sample, newline=""), delimiter=separator) if row]
        if len(text) > len(sample) and len(widths) > 1:
            widths.pop()  # it may be cut short
        fields = widths[0] if widths else 1
        rows = widths.count(fields)
        if fields > 1 and (rows, fields) > best[:2]:
            best = (rows, fields, separator)
    return best[2]


def read_rows(path: str) -> list[list[str]]:
    """Every field as the file has it."""
    text = read_text(path)
    separator = "\t" if path.lower().endswith(".tsv") else separator_of(text)
    return list(csv.reader(io.StringIO(text, newline=""), delimiter=separator))


def read_frame(path: str, as_text: bool = False):
    """A frame with numbers where a column is all numbers and the file's own text elsewhere, or everywhere with as_text."""
    import pandas as pd

    text = read_text(path)
    separator = "\t" if path.lower().endswith(".tsv") else separator_of(text)
    written = pd.read_csv(
        io.StringIO(text, newline=""), sep=separator, dtype=str, keep_default_na=False, na_values=[""]
    )
    if as_text:
        return written

    codes = set()
    has_comma = has_point = False
    for name in written.columns:
        for value in written[name].dropna():
            value = value.strip()
            if CODE.fullmatch(value):
                codes.add(name)
            elif DECIMAL_COMMA.fullmatch(value):
                has_comma = True
            elif DECIMAL_POINT.fullmatch(value) and not THOUSANDS_POINTS.fullmatch(value):
                has_point = True
    is_comma = separator == ";" and has_comma and not has_point
    options = {"decimal": ",", "thousands": "."} if is_comma else {}
    frame = pd.read_csv(io.StringIO(text, newline=""), sep=separator, **options)
    for name in frame.columns:
        column = frame[name]
        numbers = written[name][column.notna()]
        # pandas drops every point from 02.01.2026 and calls it a number.
        is_misread = is_comma and not all(COMMA_NUMBER.fullmatch(str(value).strip()) for value in numbers)
        # A blank or an "N/A" among numbers is a blank, but "NA" among words is a word.
        if name in codes or is_misread or not (pd.api.types.is_numeric_dtype(column) and len(numbers)):
            frame[name] = written[name]
    return frame
