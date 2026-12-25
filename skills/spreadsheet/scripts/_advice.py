"""What a valid workbook still gets wrong for the person who changes an input or prints it.

Three checks: a number typed among formulas, a label that spells out an input's
value, and a sheet that prints badly. Each is written to stay quiet on an
ordinary workbook, so it reports less than it could.
"""

import math
import re
from collections import Counter
from itertools import dropwhile, groupby

from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.utils.cell import range_boundaries

SHEET = r"(?:'((?:[^']|'')+)'|([A-Za-z_][\w.]*))!"
REFERENCE = re.compile(rf"(?:{SHEET})?(?<![\w.$:])(\$?)([A-Z]{{1,3}})(\$?)(\d+)(?![\w(:!])")
ADDRESS = re.compile(r"(\$?)([A-Z]{1,3})(\$?)(\d+)")
SHEET_NAME = re.compile(SHEET)
QUOTED_TEXT = re.compile(r'"[^"]*"')
# A number standing alone in text: not part of a code (4471-R), a date (Dec-14),
# a range (16-18) or a longer number.
NUMBER_IN_TEXT = re.compile(r"(?<![\w.,/-])(\$?)(\d[\d,]*(?:\.\d+)?)(%?)(?![\w/-]|[.,]\d)")

# A run of cells down a column has to be this long, and at least half links to
# one other sheet, before a typed number in it stands out.
MIN_LINKED_RUN = 4

# Paper sizes by the number Excel stores, in points; Letter when it stores none.
PAPER = {1: (612, 792), 3: (792, 1224), 5: (612, 1008), 8: (842, 1191), 9: (595, 842)}
DEFAULT_COLUMN = 48.0  # points
# A column's width in points for each character of its stored width, as
# LibreOffice prints it; Excel's is 5.25.
POINTS_PER_CHARACTER = 5.55
# Fitting a sheet to one page across below this scale makes it too small to read,
# so a wider sheet is data kept in a workbook and not a page someone prints.
MIN_FIT_SCALE = 0.5
# A last page filled less than this holds a few rows that spilled over.
SPILLED = 0.2
EMU_PER_POINT = 12700
# Apps draw the same rows a few percent apart, so a sheet has to pass the end of
# the page by this much before it counts as spilling over.
PAGE_SLACK = 1.05
LINE_HEIGHT = 1.25
# Shrinking to one page fewer stays readable up to this many.
MAX_PAGES = 3


def filled_cells(sheet):
    """The cells that hold something, in row order, without walking the empty ones between."""
    return [cell for _, cell in sorted(sheet._cells.items()) if cell.value is not None]


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_formula(value):
    return isinstance(value, str) and value.startswith("=")


def relative_formula(cell):
    """The formula with each address as an offset from its cell: equal for a formula filled down or across."""

    def offset(match):
        pinned_column, column, pinned_row, row = match.groups()
        across = column_index_from_string(column) - (0 if pinned_column else cell.column)
        down = int(row) - (0 if pinned_row else cell.row)
        return f"{pinned_column}C{across}{pinned_row}R{down}"

    return ADDRESS.sub(offset, cell.value)


def cells_named(cell):
    """The single cells a formula names, ranges left out, as (sheet, column, row)."""
    return [
        (quoted.replace("''", "'") or plain or cell.parent.title, column_index_from_string(column), int(row))
        for quoted, plain, _, column, _, row in REFERENCE.findall(QUOTED_TEXT.sub('""', cell.value))
    ]


def linked_sheets(cell, names):
    """The other sheets a formula reads."""
    found = {(quoted.replace("''", "'") or plain) for quoted, plain in SHEET_NAME.findall(cell.value)}
    return {name for name in found if name in names and name != cell.parent.title}


def listed(cells):
    shown = [f"{cell.coordinate} ({cell.value:g})" if is_number(cell.value) else cell.coordinate for cell in cells]
    return ", ".join(shown[:5]) + (", ..." if len(shown) > 5 else "")


def named_cells(workbook):
    """Every cell a formula names by itself, as (sheet, column, row): its value is an input already."""
    return {
        (name, column, row)
        for sheet in workbook.worksheets
        for cell in filled_cells(sheet)
        if is_formula(cell.value)
        for name, column, row in cells_named(cell)
    }


def number_runs(sheet):
    """The unbroken runs of numbers and formulas down each column."""
    runs = []
    for cell in sorted(filled_cells(sheet), key=lambda cell: (cell.column, cell.row)):
        if not (is_number(cell.value) or is_formula(cell.value)):
            continue
        last = runs[-1][-1] if runs else None
        if last is not None and (cell.column, cell.row) == (last.column, last.row + 1):
            runs[-1].append(cell)
        else:
            runs.append([cell])
    return runs


def typed_among_formulas(workbook, sheet, named):
    """Typed numbers where the cells around them are formulas."""
    overwritten, unlinked = [], {}
    names = set(workbook.sheetnames)
    for run in number_runs(sheet):
        for before, typed, after in zip(run, run[1:], run[2:]):
            if (
                is_number(typed.value)
                and is_formula(before.value)
                and is_formula(after.value)
                and relative_formula(before) == relative_formula(after)
            ):
                overwritten.append(typed)
        links = Counter(name for c in run if is_formula(c.value) for name in linked_sheets(c, names))
        if len(run) < MIN_LINKED_RUN or not links:
            continue
        name, count = links.most_common(1)[0]
        if 2 * count < len(run):
            continue
        # Numbers above the first formula are a header or a table's axis.
        below = dropwhile(lambda cell: is_number(cell.value), run)
        typed = [
            cell
            for cell in below
            if is_number(cell.value)
            and cell.value
            and cell not in overwritten
            and (sheet.title, cell.column, cell.row) not in named
        ]
        if typed:
            unlinked.setdefault(name, []).extend(typed)
    where = f'Sheet "{sheet.title}"'
    messages = []
    if overwritten:
        messages.append(
            f"{where}: {listed(overwritten)} typed where the cells above and below share one formula; "
            "fill the formula through"
        )
    for name, cells in unlinked.items():
        messages.append(
            f'{where}: {listed(cells)} typed in a column that reads its numbers from "{name}"; '
            f'put each on "{name}" and link to it'
        )
    return messages


def inputs_read(workbook, cell):
    """The typed numbers a formula names one by one, from other rows and sheets."""
    values = set()
    for name, column, row in cells_named(cell):
        if name not in workbook.sheetnames or (name == cell.parent.title and row == cell.row):
            continue
        source = getattr(workbook[name], "_cells", {}).get((row, column))
        if source is not None and is_number(source.value) and source.value:
            values.add(source.value)
    return values


def values_spelled_out(text, inputs):
    """The inputs whose value the text repeats, when that is unlikely to be chance."""
    found, certain = set(), False
    for dollar, digits, percent in NUMBER_IN_TEXT.findall(text):
        number = float(digits.replace(",", ""))
        for value in inputs:
            if math.isclose(number, value * 100 if percent else value, abs_tol=1e-9):
                found.add(value)
                is_year = not dollar and re.fullmatch(r"(19|20)\d\d", digits)
                certain |= bool(dollar or percent or (number >= 100 and not is_year))
    return found if certain or len(found) > 1 else set()


def labels_with_inputs(workbook, sheet):
    """Text beside a formula that repeats the value of an input the formula reads."""
    stale = []
    for _, group in groupby(filled_cells(sheet), key=lambda cell: cell.row):
        row = list(group)
        formulas = [cell for cell in row if is_formula(cell.value)]
        texts = [cell for cell in row if isinstance(cell.value, str) and not is_formula(cell.value)]
        if not formulas or not any(NUMBER_IN_TEXT.search(cell.value) for cell in texts):
            continue
        inputs = set().union(*(inputs_read(workbook, cell) for cell in formulas))
        stale += [cell for cell in texts if values_spelled_out(cell.value, inputs)]
    if not stale:
        return []
    example = stale[0].value if len(stale[0].value) <= 50 else stale[0].value[:47] + "..."
    return [
        f'Sheet "{sheet.title}": {listed(stale)} typed as text with the value of an input, e.g. "{example}", '
        'which goes stale when the input changes; say it without the number, or build it: =TEXT(Inputs!B9,"0%")&" of costs"'
    ]


def column_widths(sheet, first, last):
    default = sheet.sheet_format.defaultColWidth
    widths = dict.fromkeys(range(first, last + 1), default * POINTS_PER_CHARACTER if default else DEFAULT_COLUMN)
    for letter, dimension in sheet.column_dimensions.items():
        start = dimension.min or column_index_from_string(letter)
        for column in range(max(start, first), min(dimension.max or start, last) + 1):
            if dimension.hidden:
                widths[column] = 0
            elif dimension.width and dimension.customWidth:
                widths[column] = dimension.width * POINTS_PER_CHARACTER
    return widths


def row_height(sheet, row, widths, merged):
    """The row's height: the one stored, or about the one an app gives it when it opens the file."""
    dimension = sheet.row_dimensions[row] if row in sheet.row_dimensions else None
    if dimension is not None and dimension.hidden:
        return 0
    if dimension is not None and dimension.height:
        return dimension.height
    tallest = sheet.sheet_format.defaultRowHeight or 15
    for column, width in widths.items():
        cell = sheet._cells.get((row, column))
        # Text in merged cells never sets a row's height.
        if cell is None or cell.value is None or (row, column) in merged:
            continue
        size = cell.font.sz or 11
        lines = 1
        if cell.alignment.wrap_text and isinstance(cell.value, str) and not is_formula(cell.value) and width:
            room = width * 11 / size / POINTS_PER_CHARACTER
            lines = sum(max(1, math.ceil(len(part) / room)) for part in cell.value.split("\n"))
        tallest = max(tallest, lines * size * LINE_HEIGHT)
    return tallest


def spanned(start, offset, length, size_of):
    """The last row or column a drawing reaches from `start`, `size_of` giving each one's points."""
    left, at = offset + length, start
    while left > (size := size_of(at)) and at < start + 1000:
        left -= size
        at += 1
    return at


def chart_frames(sheet):
    """Each chart's first and last row and last column, as the sheet places it."""
    frames = []
    for chart in sheet._charts:
        start, end, size = (getattr(chart.anchor, name, None) for name in ("_from", "to", "ext"))
        if start is None:
            continue
        top, left = start.row + 1, start.col + 1
        if end is not None:
            frames.append((top, end.row + 1, end.col + 1))
            continue
        widths = column_widths(sheet, left, left + 60)
        frames.append((
            top,
            spanned(top, start.rowOff / EMU_PER_POINT, size.height / EMU_PER_POINT, lambda row: row_height(sheet, row, {}, set())),
            spanned(left, start.colOff / EMU_PER_POINT, size.width / EMU_PER_POINT, lambda column: widths.get(column, DEFAULT_COLUMN)),
        ))
    return frames


def print_layout(sheet):
    """Columns that print on separate pages from their rows, a chart cut by the end of a page, and a last page that holds a few rows."""
    if sheet.sheet_state != "visible" or not sheet._cells:
        return []
    setup, margins = sheet.page_setup, sheet.page_margins
    fit = bool(sheet.sheet_properties.pageSetUpPr and sheet.sheet_properties.pageSetUpPr.fitToPage)
    if fit and setup.fitToHeight != 0:
        return []
    paper = PAPER.get(int(setup.paperSize or 1))
    if paper is None:
        return []
    across, down = paper[::-1] if setup.orientation == "landscape" else paper
    across -= 72 * (margins.left + margins.right)
    down -= 72 * (margins.top + margins.bottom)
    filled = [(cell.row, cell.column) for cell in filled_cells(sheet)]
    if not filled:
        return []
    first, top = 1, 1
    bottom, last = (max(axis) for axis in zip(*filled))
    cells_last, charts = last, [] if sheet.print_area else chart_frames(sheet)
    for _, chart_bottom, chart_last in charts:
        bottom, last = max(bottom, chart_bottom), max(last, chart_last)
    if sheet.print_area:
        try:
            first, top, last, bottom = map(int, range_boundaries(sheet.print_area.rsplit("!", 1)[-1]))
        except (TypeError, ValueError):  # several areas, or whole columns
            return []

    widths = column_widths(sheet, first, last)
    width = sum(widths.values())
    where = f'Sheet "{sheet.title}"'
    scale = min(1.0, across / width) if fit and width else (setup.scale or 100) / 100
    if not fit and width * scale > across * 1.02 and not sheet.col_breaks.brk:
        cells = sum(width for column, width in widths.items() if column <= cells_last)
        if (max(paper) - 72 * (margins.left + margins.right)) / cells < MIN_FIT_SCALE:
            return []
        cut, room = first, across / scale
        while room >= widths[cut]:
            room -= widths[cut]
            cut += 1
        return [
            f"{where}: printing cuts each row at column {get_column_letter(cut)} and puts the rest on another page; "
            "set fitToPage = True and fitToHeight = 0, and landscape for a wide sheet"
        ]

    if sheet.row_breaks.brk:
        return []
    merged = {(area.min_row, area.min_col) for area in sheet.merged_cells.ranges}
    titles = 0.0
    if sheet.print_title_rows:
        title_top, title_bottom = (int(row.strip("$")) for row in sheet.print_title_rows.split(":"))
        titles = sum(row_height(sheet, row, widths, merged) for row in range(title_top, title_bottom + 1))
    room, pages, used, rows = down * PAGE_SLACK / scale, 1, 0.0, 0
    for row in range(top, bottom + 1):
        height = row_height(sheet, row, widths, merged)
        if used + height > room and rows:
            if any(chart_top < row <= chart_bottom for chart_top, chart_bottom, _ in charts):
                return [
                    f"{where}: the end of page {pages} cuts a chart in two when printed; "
                    "set fitToPage = True and fitToHeight = 1, or put the chart beside its figures"
                ]
            pages, used, rows = pages + 1, titles, 0
            if pages > MAX_PAGES:
                return []
        used += height
        rows += bool(height)
    if pages > 1 and used - titles < SPILLED * room:
        return [
            f"{where}: about {rows} row{'s spill' if rows > 1 else ' spills'} onto page {pages} when printed; "
            f"set fitToPage = True and fitToHeight = {pages - 1}"
        ]
    return []


def advice(workbook):
    """One line per thing to fix, by sheet."""
    messages = []
    named = named_cells(workbook)
    for sheet in workbook.worksheets:
        messages += typed_among_formulas(workbook, sheet, named)
        messages += labels_with_inputs(workbook, sheet)
        messages += print_layout(sheet)
    return messages
