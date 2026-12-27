#!/usr/bin/env python3
"""Edit cells, formulas, and rows in an existing Excel spreadsheet.

Setting cells and adding rows changes only those cells: everything else in the
workbook stays as it was, including what openpyxl cannot keep. --delete-row
saves through openpyxl, so it stops when that would lose something.

Values are read as Excel reads typing: 2026-03-01 is a date, 8% is 0.08, 00712 is
text. An added row takes the formats of the row above, and its formulas in the
columns the array leaves out or gives as null.

Examples:
  python scripts/edit.py book.xlsx --output new.xlsx --set-cell "A1=Hello" --set-cell "Costs!B4=0.08"
  python scripts/edit.py book.xlsx --output new.xlsx --set-formula "C2=SUM(A2:B2)"
  python scripts/edit.py book.xlsx --output new.xlsx --sheet Data --add-row '["2026-03-01", 30, "=B9*2"]'
  python scripts/edit.py new.xlsx --overwrite --delete-row 7
"""

import argparse
import copy
import io
import json
import math
import re
import sys
import zipfile
from datetime import datetime
from decimal import Decimal
from functools import cached_property
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing, recalculation

try:
    from lxml import etree
    from openpyxl.formula.translate import Translator
    from openpyxl.styles.numbers import BUILTIN_FORMATS, is_date_format
    from openpyxl.utils import get_column_letter
    from openpyxl.utils.cell import coordinate_to_tuple, range_boundaries
    from openpyxl.utils.datetime import MAC_EPOCH, WINDOWS_EPOCH, to_excel

    from _workbook import (
        SQUARE_FRAME,
        features,
        lost_by_openpyxl,
        parse,
        relationships,
        sheet_parts,
        workbook_part,
    )
except ImportError as error:
    sys.exit(missing(error.name or "openpyxl"))

NUMBER = re.compile(r"[+-]?((0|[1-9]\d*)(\.\d*)?|\.\d+)([eE][+-]?\d+)?")
PHONE = re.compile(r"\+\d{7,}")
DATE = re.compile(r"\d{4}-\d\d-\d\d([T ]\d\d:\d\d(:\d\d)?)?")
TIME = re.compile(r"\d{1,3}:[0-5]\d(:[0-5]\d)?")
NOT_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
CELL = re.compile(r"\$?([A-Za-z]{1,3})\$?([1-9]\d*)")
# A cell or range in a formula, with the sheet it names.
REFERENCE = re.compile(
    r"(?:(?<![\w.\]])('(?:[^']|'')+'|[\w.]+)!|(?<![\w$:.!]))\$?([A-Z]{1,3})\$?(\d+)"
    r"(?::\$?([A-Z]{1,3})\$?(\d+))?(?![\w(!.])"
)


def xml(root):
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def covers(ref, row, column):
    left, top, right, bottom = range_boundaries(ref)
    return left <= column <= right and top <= row <= bottom


def references(formula):
    """Each reference in a formula, as (sheet or None, (left, top, right, bottom), is a range)."""
    for sheet, left, top, right, bottom in REFERENCE.findall(formula):
        name = sheet[1:-1].replace("''", "'") if sheet.startswith("'") else sheet
        corner = f"{left}{top}"
        ref = f"{corner}:{right}{bottom}" if right else corner
        yield name or None, range_boundaries(ref), bool(right)


class Sheet:
    """One worksheet's XML, edited in place."""

    def __init__(self, name, part, data):
        self.name = name
        self.part = part
        self.root = parse(data)
        self.ns = f"{{{etree.QName(self.root).namespace}}}"
        self.data = self.root.find(f"{self.ns}sheetData")
        if self.data is None:
            sys.exit(f'"{name}" is a chart or macro sheet, which has no cells. Nothing was saved.')
        # Excel lets a file leave out the addresses of cells that follow on.
        row_number = 0
        for row in self.data.iterfind(f"{self.ns}row"):
            row_number = int(row.get("r") or row_number + 1)
            row.set("r", str(row_number))
            column = 0
            for cell in row.iterfind(f"{self.ns}c"):
                column = coordinate_to_tuple(cell.get("r"))[1] if cell.get("r") else column + 1
                cell.set("r", f"{get_column_letter(column)}{row_number}")

    def rows(self):
        return self.data.findall(f"{self.ns}row")

    def cell(self, row_number, column):
        """The cell element at an address, made where there is none."""
        row = None
        for candidate in self.rows():
            number = int(candidate.get("r"))
            if number == row_number:
                row = candidate
            if number >= row_number:
                break
        if row is None:
            row = etree.Element(f"{self.ns}row", r=str(row_number))
            before = sum(1 for other in self.rows() if int(other.get("r")) < row_number)
            self.data.insert(before, row)
        row.attrib.pop("spans", None)

        cells = row.findall(f"{self.ns}c")
        for cell in cells:
            if coordinate_to_tuple(cell.get("r"))[1] == column:
                return cell
        cell = etree.Element(f"{self.ns}c", r=f"{get_column_letter(column)}{row_number}")
        row.insert(sum(1 for c in cells if coordinate_to_tuple(c.get("r"))[1] < column), cell)
        return cell

    def refuse_covered(self, row, column):
        """Stop on a cell whose value belongs to another cell."""
        address = f"{get_column_letter(column)}{row}"
        for merged in self.root.iterfind(f"{self.ns}mergeCells/{self.ns}mergeCell"):
            ref = merged.get("ref")
            if covers(ref, row, column) and ref.split(":")[0] != address:
                sys.exit(f"{address} is inside the merged cells {ref}. Set {ref.split(':')[0]}.")
        for formula in self.data.iterfind(f"{self.ns}row/{self.ns}c/{self.ns}f[@ref]"):
            ref = formula.get("ref")
            if formula.get("t") != "shared" and ":" in ref and covers(ref, row, column):
                owner = formula.getparent().get("r")
                sys.exit(f"{address} is filled by the array formula in {owner} ({ref}).")

    def split_shared_formula(self, formula):
        """Give each cell that shares a formula its own text, so one can change alone."""
        shared = [
            f
            for f in self.data.iterfind(f"{self.ns}row/{self.ns}c/{self.ns}f[@t='shared']")
            if f.get("si") == formula.get("si")
        ]
        owner = next((f for f in shared if f.text), None)
        for f in shared:
            if owner is not None and f is not owner:
                origin, target = owner.getparent().get("r"), f.getparent().get("r")
                f.text = Translator(f"={owner.text}", origin).translate_formula(target)[1:]
        for f in shared:
            for name in ("t", "si", "ref"):
                f.attrib.pop(name, None)

    def cells(self, row_number):
        """A row's cells, by column."""
        return {
            coordinate_to_tuple(cell.get("r"))[1]: cell
            for row in self.rows()
            if int(row.get("r")) == row_number
            for cell in row.iterfind(f"{self.ns}c")
        }

    def formula(self, cell):
        """A cell's own formula text; None where it has none or shares an array's."""
        formula = cell.find(f"{self.ns}f")
        if formula is None or formula.get("t") in ("array", "dataTable"):
            return None
        if formula.get("t") == "shared":
            self.split_shared_formula(formula)
        return formula.text

    def continued(self, cell):
        """A cell's formula as the cell below would have it."""
        row, column = coordinate_to_tuple(cell.get("r"))
        below = f"{get_column_letter(column)}{row + 1}"
        text = self.formula(cell)
        return text and Translator(f"={text}", cell.get("r")).translate_formula(below)[1:]

    def is_header(self, row_number):
        """Whether a row is all text, with nothing or only a title above it."""
        filled = [cell for cell in self.cells(row_number).values() if len(cell)]
        above = sum(1 for cell in self.cells(row_number - 1).values() if len(cell))
        return above <= 1 and len(filled) > above and all(
            cell.get("t") in ("s", "inlineStr") for cell in filled
        )

    def write(self, row, column, value=None, formula=None):
        self.refuse_covered(row, column)
        for text in (value, formula):
            if isinstance(text, str) and (found := NOT_XML.search(text)):
                sys.exit(
                    f"The text for {get_column_letter(column)}{row} holds the control character "
                    f"{found[0]!r}, which a workbook cannot store. Take it out. Nothing was saved."
                )
        cell = self.cell(row, column)
        old = cell.find(f"{self.ns}f")
        if old is not None and old.get("t") == "shared":
            self.split_shared_formula(old)
        for name in ("f", "v", "is"):
            for child in cell.findall(f"{self.ns}{name}"):
                cell.remove(child)
        for name in ("t", "cm", "vm"):
            cell.attrib.pop(name, None)

        def add(name, text, parent=cell):
            child = etree.Element(f"{self.ns}{name}")
            child.text = text
            parent.insert(0, child)
            return child

        if formula is not None:
            add("f", formula)
        elif isinstance(value, bool):
            cell.set("t", "b")
            add("v", str(int(value)))
        elif isinstance(value, (int, float)) and math.isfinite(value):
            add("v", repr(value))
        elif value is not None:
            cell.set("t", "inlineStr")
            text = add("t", str(value), add("is", None))
            text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")

        dimension = self.root.find(f"{self.ns}dimension")
        if dimension is not None:
            left, top, right, bottom = range_boundaries(dimension.get("ref"))
            dimension.set(
                "ref",
                f"{get_column_letter(min(left, column))}{min(top, row)}"
                f":{get_column_letter(max(right, column))}{max(bottom, row)}",
            )

    def last_row(self):
        """The last row holding a value or a formula; 0 on an empty sheet."""
        return max(
            (
                int(row.get("r"))
                for row in self.rows()
                if any(len(cell) for cell in row.iterfind(f"{self.ns}c"))
            ),
            default=0,
        )


class Book:
    """A workbook's package, holding the parts an edit changes."""

    def __init__(self, data):
        self.archive = zipfile.ZipFile(io.BytesIO(data))
        self.parts = sheet_parts(self.archive)
        self.workbook = workbook_part(self.archive)
        self.sheets = {}
        self.changed = {}

    def sheet(self, name=None):
        if name is None:
            view = parse(self.archive.read(self.workbook)).find("{*}bookViews/{*}workbookView")
            active = int(view.get("activeTab", 0)) if view is not None else 0
            name = list(self.parts)[min(active, len(self.parts) - 1)]
        match = next((n for n in self.parts if n.casefold() == name.casefold()), None)
        if match is None:
            sys.exit(f'No sheet named "{name}". Sheets: {", ".join(self.parts)}. Nothing was saved.')
        if match not in self.sheets:
            part = self.parts[match]
            self.sheets[match] = Sheet(match, part, self.archive.read(part))
        return self.sheets[match]

    def part(self, name):
        """A part's XML, saved when an edit changes it."""
        if name not in self.changed:
            self.changed[name] = parse(self.archive.read(name))
        return self.changed[name]

    def workbook_target(self, kind):
        targets = relationships(self.archive, self.workbook).values()
        return next((part for found, part in targets if found == kind), None)

    def tables(self, sheet):
        """The sheet's tables, with the edits already made."""
        return [
            self.part(part)
            for kind, part in relationships(self.archive, sheet.part).values()
            if kind == "table"
        ]

    @cached_property
    def epoch(self):
        properties = parse(self.archive.read(self.workbook)).find("{*}workbookPr")
        since_1904 = properties is not None and properties.get("date1904") in ("1", "true")
        return MAC_EPOCH if since_1904 else WINDOWS_EPOCH

    @cached_property
    def shared_strings(self):
        part = self.workbook_target("sharedStrings")
        items = parse(self.archive.read(part)).iterfind("{*}si") if part else ()
        return ["".join(item.itertext("{*}t")) for item in items]

    def text(self, cell):
        """The text a cell holds; None for a number, a formula or an empty cell."""
        if cell is None or not len(cell) or cell.find("{*}f") is not None:
            return None
        if cell.get("t") == "s":
            return self.shared_strings[int(cell.findtext("{*}v"))]
        return "".join(cell.itertext("{*}t")) if cell.get("t") == "inlineStr" else None

    def number_format(self, cell):
        part = self.workbook_target("styles")
        styles = self.part(part).findall("{*}cellXfs/{*}xf") if part else []
        if not styles:
            return "General"
        number = int(styles[int(cell.get("s", 0))].get("numFmtId", 0))
        for custom in self.part(part).iterfind("{*}numFmts/{*}numFmt"):
            if int(custom.get("numFmtId")) == number:
                return custom.get("formatCode")
        # Chinese, Japanese and Korean Excel keep their own dates at these numbers.
        if 27 <= number <= 36 or 50 <= number <= 58:
            return "yyyy/m/d"
        return BUILTIN_FORMATS.get(number, "General")

    def set_number_format(self, cell, number):
        """Give a cell a built-in number format, keeping the rest of its style."""
        part = self.workbook_target("styles")
        formats = self.part(part).find("{*}cellXfs") if part else None
        if formats is None:
            sys.exit(f"This workbook has no styles, so {cell.get('r')} cannot show a date or percent.")
        styles = formats.findall("{*}xf")
        style = copy.deepcopy(styles[int(cell.get("s", 0))])
        style.set("numFmtId", str(number))
        style.set("applyNumberFormat", "1")
        same = [i for i, old in enumerate(styles) if dict(old.attrib) == dict(style.attrib)
                and [etree.tostring(e) for e in old] == [etree.tostring(e) for e in style]]
        if not same:
            formats.append(style)
            formats.set("count", str(len(styles) + 1))
        cell.set("s", str(same[0] if same else len(styles)))

    def put(self, sheet, row, column, text, added=False, above=None):
        """Write text as the value it stands for, in a format that shows it.

        A string in an added row came from JSON, which has its own numbers and
        booleans, so there only a date, time or percent stands for anything else,
        and not below a cell that holds the same kind of thing as text.
        """
        cell = sheet.cell(row, column)
        shown_as = self.number_format(cell)
        value, kind = typed(text, self.epoch)
        neighbor = self.text(above if added else cell)
        if added and (
            kind in ("number", "boolean")
            or (neighbor is not None and typed(neighbor, self.epoch)[1] == kind)
        ):
            kind = "text"
        if shown_as == "@" or (kind == "time" and not is_date_format(shown_as)):
            kind = "text"
        sheet.write(row, column, value=text if kind == "text" else value)

        if kind == "date" and not is_date_format(shown_as):
            self.set_number_format(cell, 22 if value % 1 else 14)
        elif kind == "percent" and shown_as == "General":
            self.set_number_format(cell, 9 if round(value * 100, 9) % 1 == 0 else 10)
        elif kind == "text" and text and shown_as not in ("General", "@") and neighbor is None:
            print(
                f'{cell.get("r")} holds the text "{text}", though its format is for a number or '
                "date. Write a date as 2026-03-01 and a number without symbols.",
                file=sys.stderr,
            )

    def set(self, sheet, row, column, text=None, formula=None):
        headers = [
            table
            for table in self.tables(sheet)
            if table.get("headerRowCount") != "0"
            and covers(table.get("ref"), row, column)
            and range_boundaries(table.get("ref"))[1] == row
        ]
        if formula is not None:
            sheet.write(row, column, formula=formula)
        elif headers:
            sheet.write(row, column, value=text)
        else:
            self.put(sheet, row, column, text)
        for table in headers:
            left = range_boundaries(table.get("ref"))[0]
            self.rename_column(sheet, table, column - left, text)

    def rename_column(self, sheet, table, index, value):
        """A table stores its headers twice, and Excel repairs a file whose two disagree."""
        columns = table.findall("{*}tableColumns/{*}tableColumn")
        old = columns[index].get("name")
        if value == old:
            return
        if not value or value in [c.get("name") for c in columns]:
            sys.exit(f"A header of table {table.get('displayName')} must be text no other column has.")
        for part in self.parts.values():
            for formula in parse(self.archive.read(part)).iterfind(
                "{*}sheetData/{*}row/{*}c/{*}f"
            ):
                if f"[{old}]" in (formula.text or ""):
                    sys.exit(
                        f'Formulas such as {formula.getparent().get("r")} name the column "{old}" of '
                        f"table {table.get('displayName')}. Change them first. Nothing was saved."
                    )
        columns[index].set("name", value)

    def refuse_total(self, sheet, last):
        """Stop where the last row totals those above, since a new row would sit below the total."""
        found = ""
        tables = [(table, range_boundaries(table.get("ref"))) for table in self.tables(sheet)]
        for table, (_, _, _, bottom) in tables:
            if bottom == last and int(table.get("totalsRowCount", 0)):
                found = f"the totals of table {table.get('displayName')}"
        before = sheet.cells(last - 1)
        for column, cell in sheet.cells(last).items():
            formula = sheet.formula(cell)
            # A formula filled down the column, such as a running balance, is no total.
            if not formula or (column in before and sheet.continued(before[column]) == formula):
                continue
            own = [
                is_range and (top < bottom or left == right)
                for name, (left, top, right, bottom), is_range in references(formula)
                if name in (None, sheet.name) and left <= column <= right and bottom < last
            ]
            if any(own) or len(own) > 1 or any(
                f"{table.get('displayName')}[" in formula
                for table, (left, _, right, bottom) in tables
                if left <= column <= right and bottom < last
            ):
                found = found or f"a total ({cell.get('r')} is ={formula})"
        if found:
            sys.exit(
                f'Row {last} of "{sheet.name}" holds {found}, and --add-row only adds below the last '
                "row. Insert the row with openpyxl. Nothing was saved."
            )

    def add_row(self, sheet, values):
        """Add a row below the last, as Excel continues a list. Returns its number."""
        last = sheet.last_row()
        self.refuse_total(sheet, last)
        above = {} if sheet.is_header(last) else sheet.cells(last)
        before = sheet.cells(last - 1)
        in_table = range(0)
        for table in self.tables(sheet):
            left, top, right, bottom = range_boundaries(table.get("ref"))
            if bottom == last and left <= len(values):
                # Only a table the new row continues grows with it.
                in_table = range(left, right + 1)
                ref = f"{get_column_letter(left)}{top}:{get_column_letter(right)}{last + 1}"
                table.set("ref", ref)
                for table_filter in table.iterfind("{*}autoFilter"):
                    table_filter.set("ref", ref)

        for column, cell in above.items():
            if cell.get("s"):
                added = sheet.cell(last + 1, column)
                added.set("s", added.get("s") or cell.get("s"))
        for column in range(1, max([len(values), *above]) + 1):
            value = values[column - 1] if column <= len(values) else None
            cell = above.get(column)
            if isinstance(value, str) and re.match(r"=[^=\s]", value):
                sheet.write(last + 1, column, formula=value[1:])
            elif isinstance(value, str):
                text = value[1:] if value.startswith("'=") else value
                self.put(sheet, last + 1, column, text, added=True, above=cell)
            elif value is not None:
                sheet.write(last + 1, column, value=value)
            elif cell is not None and cell.find("{*}f") is not None:
                formula = sheet.continued(cell)
                filled_down = column in before and sheet.continued(before[column]) == sheet.formula(cell)
                if formula and (column in in_table or filled_down):
                    sheet.write(last + 1, column, formula=formula)
                else:
                    print(
                        f"{get_column_letter(column)}{last + 1} is empty, and the cell above it holds "
                        "a formula.",
                        file=sys.stderr,
                    )
        return last + 1

    def formulas_ending_at(self, sheet, last):
        """Formulas outside the row whose range over `sheet` stops at row `last`."""
        for name, part in self.parts.items():
            root = self.sheets[name].root if name in self.sheets else parse(self.archive.read(part))
            for formula in root.iterfind("{*}sheetData/{*}row/{*}c/{*}f"):
                address = formula.getparent().get("r")
                if name == sheet.name and coordinate_to_tuple(address)[0] >= last:
                    continue
                if any(
                    (target or name).casefold() == sheet.name.casefold() and top < bottom == last
                    for target, (_, top, _, bottom), _ in references(formula.text or "")
                ):
                    yield f"{name}!{address}"

    def save(self):
        """The edited package, with no formula result left that an edit made stale."""
        replaced = {
            part: xml(root)
            for part, root in self.changed.items()
            if xml(root) != xml(parse(self.archive.read(part)))
        }
        has_formulas = False
        dropped = set()
        for name, part in self.parts.items():
            root = self.sheets[name].root if name in self.sheets else parse(self.archive.read(part))
            has_formulas |= root.find("{*}sheetData/{*}row/{*}c/{*}f") is not None
            results = [
                value
                for cell in root.iterfind("{*}sheetData/{*}row/{*}c")
                if cell.find("{*}f") is not None
                for value in cell.iterfind("{*}v")
            ]
            for value in results:
                value.getparent().attrib.pop("t", None)
                value.getparent().remove(value)
            if results or name in self.sheets:
                replaced[part] = xml(root)

        # Excel repairs a workbook whose calculation chain names a cell with no
        # formula, and rebuilds the chain when there is none.
        chain = self.workbook_target("calcChain")
        if chain:
            dropped.add(chain)
            folder, _, name = self.workbook.rpartition("/")
            rels_part = f"{folder}/_rels/{name}.rels"
            for part, attribute in [(rels_part, "Type"), ("[Content_Types].xml", "PartName")]:
                root = parse(self.archive.read(part))
                for entry in root:
                    if entry.get(attribute, "").lower().endswith(("/calcchain", "/calcchain.xml")):
                        root.remove(entry)
                replaced[part] = xml(root)

        if has_formulas:
            root = parse(self.archive.read(self.workbook))
            ns = f"{{{etree.QName(root).namespace}}}"
            calculation = root.find(f"{ns}calcPr")
            if calculation is None:
                calculation = etree.Element(f"{ns}calcPr")
                before = ("definedNames", "externalReferences", "functionGroups", "sheets")
                next(e for n in before if (e := root.find(f"{ns}{n}")) is not None).addnext(
                    calculation
                )
            calculation.set("fullCalcOnLoad", "1")
            replaced[self.workbook] = xml(root)

        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
            for item in self.archive.infolist():
                if item.filename not in dropped:
                    data = replaced.get(item.filename)
                    target.writestr(item, self.archive.read(item) if data is None else data)
        return out.getvalue()


def split_assignment(text):
    """'Sheet1!A1=Hello' as (sheet or None, row, column, 'Hello')."""
    ref, equals, value = text.partition("=")
    # A sheet's name may hold an equals sign when it is quoted.
    quoted = re.fullmatch(r"'((?:[^']|'')+)'!([^=]+)=(.*)", text, re.DOTALL)
    if quoted:
        sheet, address, value = quoted[1].replace("''", "'"), quoted[2], quoted[3]
    else:
        sheet, _, address = ref.rpartition("!")
    match = CELL.fullmatch(address.strip())
    if not equals or not match:
        sys.exit(f"Expected one cell, as A1=VALUE or Sheet1!A1=VALUE, not: {text}")
    row, column = coordinate_to_tuple(f"{match[1].upper()}{match[2]}")
    return sheet or None, row, column, value


def typed(text, epoch):
    """The value text stands for and its kind, much as Excel reads typing.

    '007', '1_000' and '+15551234567' stay text.
    """
    plain = text.strip()
    if plain.upper() in ("TRUE", "FALSE"):
        return plain.upper() == "TRUE", "boolean"
    if DATE.fullmatch(plain):
        try:
            moment = datetime.fromisoformat(plain)
        except ValueError:
            return text, "text"
        if moment.year >= max(epoch.year, 1900):
            serial = to_excel(moment, epoch)
            return int(serial) if serial == int(serial) else serial, "date"
    if TIME.fullmatch(plain):
        hours, minutes, seconds = [*map(int, plain.split(":")), 0][:3]
        return (hours * 3600 + minutes * 60 + seconds) / 86400, "time"
    digits = plain.removesuffix("%").rstrip()
    if NUMBER.fullmatch(digits) and not PHONE.fullmatch(digits) and math.isfinite(float(digits)):
        if plain.endswith("%"):
            return float(Decimal(digits) / 100), "percent"
        return float(digits) if re.search(r"[.eE]", digits) else int(digits), "number"
    return text, "text"


def load(source, keep_vba):
    """A workbook in openpyxl, with the square chart frames it does not read put back."""
    import openpyxl

    book = openpyxl.load_workbook(source, keep_vba=keep_vba)
    if any(sheet._charts for sheet in book.worksheets):
        settings = features(source)["chart settings"]
        for sheet in book.worksheets:
            # openpyxl does not say which chart is which, so a mix stays a loss.
            if settings[sheet.title].count(SQUARE_FRAME) == len(sheet._charts):
                for chart in sheet._charts:
                    chart.roundedCorners = False
    return book


def delete_row(data, sheet_name, number, allow_loss, keep_vba):
    try:
        gone = lost_by_openpyxl(io.BytesIO(data), keep_vba, load)
    except Exception as error:
        sys.exit(f"openpyxl, which --delete-row uses, cannot save this workbook: {error}. Nothing was saved.")
    book = load(io.BytesIO(data), keep_vba)
    sheet = book[sheet_name]
    if number > sheet.max_row or number < 1:
        sys.exit(
            f'Nothing to delete: "{sheet_name}" has {sheet.max_row} rows, so no row {number}. '
            "Nothing was saved."
        )
    if gone and not allow_loss:
        sys.exit(
            "Deleting a row would also lose these from the workbook:\n  "
            + "\n  ".join(gone)
            + "\nNothing was saved. Run again with --allow-loss to accept that."
        )
    sheet.delete_rows(number)
    anchored = sheet.merged_cells.ranges or sheet.tables or sheet._charts
    if anchored or any(
        cell.data_type == "f" for ws in book.worksheets for row in ws.iter_rows() for cell in row
    ):
        print(
            f"Only cells moved up: formulas, merged cells, tables and charts that point at or "
            f'below row {number} of "{sheet_name}" keep their old addresses. Fix them.',
            file=sys.stderr,
        )
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def has_formulas(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return any(
            parse(archive.read(name)).find("{*}sheetData/{*}row/{*}c/{*}f") is not None
            for name in archive.namelist()
            if name.startswith("xl/worksheets/") and name.endswith(".xml")
        )


def main():
    parser = argparse.ArgumentParser(description="Edit an Excel spreadsheet")
    parser.add_argument("input", help="Input .xlsx or .xlsm file")
    parser.add_argument("--output", help="Where to save; the input stays as it is")
    parser.add_argument("--overwrite", action="store_true", help="Save over the input instead")
    parser.add_argument("--sheet", help="Target sheet name (default: the sheet the file opens on)")
    parser.add_argument("--set-cell", metavar="REF=VALUE", action="append", default=[],
                        help="Set a cell's value, e.g. A1=Hello, Sheet1!B2=42 or B3=2026-03-01; repeatable")
    parser.add_argument("--set-formula", metavar="REF=FORMULA", action="append", default=[],
                        help="Set a formula, e.g. C2=SUM(A2:B2); repeatable")
    parser.add_argument("--add-row", metavar="JSON", action="append", default=[],
                        help="Add a row below the last, e.g. '[\"2026-03-01\",30,\"=B9*2\"]'; "
                        "\"'=\" starts text that begins with =; repeatable")
    parser.add_argument("--delete-row", type=int, metavar="N",
                        help="Delete row N (1-indexed); formulas are not adjusted")
    parser.add_argument("--allow-loss", action="store_true",
                        help="Delete the row even where saving loses other content")
    args = parser.parse_args()

    source = Path(args.input)
    if not source.is_file():
        sys.exit(f"Not a file: {args.input}")
    if not (args.set_cell or args.set_formula or args.add_row or args.delete_row is not None):
        sys.exit("Nothing to do: give --set-cell, --set-formula, --add-row or --delete-row.")
    output = source if args.overwrite and not args.output else Path(args.output or "")
    if not args.overwrite and (
        not args.output or (output.exists() and output.samefile(source))
    ):
        sys.exit(
            f"This would replace {args.input}. Give --output <new file>, or --overwrite to replace it."
        )
    if output.suffix.lower() != source.suffix.lower():
        sys.exit(f"The output must end in {source.suffix}, as the input does.")

    try:
        book = Book(source.read_bytes())
    except (zipfile.BadZipFile, KeyError, ValueError, etree.XMLSyntaxError):
        sys.exit(f"{args.input} is not an .xlsx or .xlsm workbook this can read (or it has a password).")

    for text in args.set_cell:
        name, row, column, value = split_assignment(text)
        book.set(book.sheet(name or args.sheet), row, column, text=value)
    for text in args.set_formula:
        name, row, column, value = split_assignment(text)
        book.set(book.sheet(name or args.sheet), row, column, formula=value.removeprefix("="))
    ends = {}
    for text in args.add_row:
        try:
            values = json.loads(text)
        except json.JSONDecodeError:
            values = None
        if not isinstance(values, list) or any(isinstance(v, (list, dict)) for v in values):
            sys.exit(f'--add-row takes a JSON array of values, e.g. \'["Alice", 30]\', not: {text}')
        sheet = book.sheet(args.sheet)
        row = book.add_row(sheet, values)
        ends.setdefault(sheet.name, row - 1)
        print(f'Added row {row} to "{sheet.name}"')
    for name, last in ends.items():
        short = list(book.formulas_ending_at(book.sheet(name), last))
        if short:
            more = f" and {len(short) - 6} more" if len(short) > 6 else ""
            print(
                f'These formulas read "{name}" only to row {last}, above what was added: '
                f"{', '.join(short[:6])}{more}. Extend them if they should count it.",
                file=sys.stderr,
            )

    if args.set_cell or args.set_formula or args.add_row:
        data = book.save()
    else:
        data = source.read_bytes()
    if args.delete_row is not None:
        keep_vba = source.suffix.lower() == ".xlsm"
        name = book.sheet(args.sheet).name
        data = delete_row(data, name, args.delete_row, args.allow_loss, keep_vba)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    print(f"Saved: {output}")
    if has_formulas(data):
        print(f"Its formulas have no saved results, so a preview shows them as empty; {recalculation()}")


if __name__ == "__main__":
    main()
