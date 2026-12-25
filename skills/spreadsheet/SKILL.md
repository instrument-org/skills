---
name: spreadsheet
description: "For any job on a spreadsheet or data file, new or sent by the person: Excel (.xlsx), Numbers, CSV, TSV, Parquet. Load it first, before opening or building the file: new budgets and trackers, a figure changed with the rest kept, totals worked out again."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`. Only the Apple Numbers and .xls bridge needs Node 22.18 or newer and `npm install --omit=dev --allow-remote=all` in this folder (npm 12 refuses its SheetJS package without the flag). The `office` command is Instrument's own; LibreOffice's `soffice` converts and recalculates too."
---

# Spreadsheet

Use `openpyxl` and pandas directly for multi-step spreadsheet work. The bundled scripts are conveniences for single steps. `openpyxl`, pandas, `pyarrow`, `lxml` and Pillow are already installed for `python`.

## Choose an approach

| Need                                                     | Approach                                   |
| -------------------------------------------------------- | ------------------------------------------ |
| Change cells or add rows in a workbook the user sent     | Use `edit.py`, which keeps all the rest    |
| Make any other change to an existing workbook            | Use `openpyxl`                             |
| Create a styled multi-sheet workbook                     | Use `openpyxl`                             |
| Filter, join, reshape, group, or summarize tabular data  | Use pandas                                 |
| Read or write Parquet                                    | Use pandas `read_parquet` and `to_parquet` |
| Preview or perform a one-step query                      | Use `read.py` or `query.py`                |
| Convert a flat table between CSV, TSV, XLSX, and Parquet | Use `convert.py`                           |
| Read or write Apple Numbers, or read legacy `.xls`       | Use `numbers-bridge.ts`                    |
| Confirm a saved workbook opens without repair            | Use `validate.py`                          |

Do not round-trip a styled workbook through pandas or `convert.py`: doing so can discard formulas, formatting, multiple sheets, tables, charts, validation, and metadata.

## Create a polished workbook

Use workbook-native tables, formats, formulas, and frozen panes:

```python
from datetime import date
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.table import Table, TableStyleInfo

wb = Workbook()
ws = wb.active
ws.title = "Sales"
ws.append(["Date", "Region", "Revenue", "Target", "Variance"])
for values in [
    (date(2026, 1, 31), "East", 125000, 120000),
    (date(2026, 1, 31), "West", 117500, 115000),
]:
    ws.append(values)

for row in range(2, ws.max_row + 1):
    ws.cell(row, 5, f"=C{row}-D{row}")
    ws.cell(row, 1).number_format = "mmm d, yyyy"
    for column in range(3, 6):
        ws.cell(row, column).number_format = '$#,##0;[Red]-$#,##0'

header_fill = PatternFill("solid", fgColor="1F4E78")
for cell in ws[1]:
    # A Font without a name and size has neither, and each app draws it in a face of its own.
    cell.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal="center")

table = Table(displayName="SalesTable", ref=f"A1:E{ws.max_row}")
table.tableStyleInfo = TableStyleInfo(
    name="TableStyleMedium2", showRowStripes=True, showColumnStripes=False
)
ws.add_table(table)
ws.freeze_panes = "A2"
ws.column_dimensions["A"].width = 15
ws.column_dimensions["B"].width = 14
for column in ["C", "D", "E"]:
    ws.column_dimensions[column].width = 16

# Print on one page across, with the header on every page.
ws.page_setup.orientation = "landscape"
ws.sheet_properties.pageSetUpPr.fitToPage = True
ws.page_setup.fitToHeight = 1 if ws.max_row <= 40 else 0  # 0 is as many pages as it takes
ws.print_title_rows = "1:1"

summary = wb.create_sheet("Summary")
summary["A1"] = "Total revenue"
summary["B1"] = "=SUM(SalesTable[Revenue])"  # still right when the table grows
summary["B1"].number_format = "$#,##0"
summary.column_dimensions["A"].width = 18
summary.column_dimensions["B"].width = 16

wb.properties.title = "Monthly Sales"
output = Path("sales-report/sales.xlsx")
output.parent.mkdir(parents=True, exist_ok=True)
wb.save(output)

# Structural verification belongs in the same workflow.
check = load_workbook(output, data_only=False)
assert check.sheetnames == ["Sales", "Summary"]
assert check["Sales"]["E2"].value == "=C2-D2"
assert "SalesTable" in check["Sales"].tables
```

Rows that still need the person (a choice to make, a figure to find) go first, filled pale orange, with one word such as `CHECK` in a Status column. In a list that has to keep its order, fill them where they are. A remark in a notes column is easy to miss.

## Analyze with pandas

Use pandas for data operations, then write the result to a new sheet or file. Give a script the user's file on its command line, `python summarize.py "<path to sales.xlsx>"`:

```python
import sys
from pathlib import Path

import pandas as pd

frame = pd.read_excel(sys.argv[1], sheet_name="Sales")
summary = (
    frame.groupby("Region", as_index=False)
    .agg(revenue=("Revenue", "sum"), target=("Target", "sum"))
    .sort_values("revenue", ascending=False)
)
summary["attainment"] = summary["revenue"] / summary["target"]
output = Path("sales-summary/regions.xlsx")
output.parent.mkdir(parents=True, exist_ok=True)
summary.to_excel(output, index=False)
```

## Read and write Parquet

`pd.read_parquet` and `DataFrame.to_parquet` cover Parquet. Read only the columns you need, and write without the index unless it carries data:

```python
import sys
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

source = sys.argv[1]  # python events.py "<path to events.parquet>"

# Inspect the schema and row count before loading a large file.
parquet_file = pq.ParquetFile(source)
print(parquet_file.schema_arrow, parquet_file.metadata.num_rows)

frame = pd.read_parquet(source, columns=["ts", "region", "revenue"])
output = Path("events/by-region.parquet")
output.parent.mkdir(parents=True, exist_ok=True)
frame.to_parquet(output, index=False)
```

A Parquet file is one typed table with no sheets, formulas, formatting, or charts, so writing a workbook to Parquet keeps a single sheet's values and nothing else. Prefer it over CSV when types must survive.

## Edit a workbook the user sent

A budget made over for a new month, year or client is a new file beside the last one, even when they say "update". The last one stays as it was, under its own name.

`edit.py` rewrites only the cells you name. Write dates as `2026-03-01`. `--add-row '["2026-03-01", "East", 130000]'` gives the new row the formats and formulas of the one above:

```bash
python "<spreadsheet-skill-path>/scripts/edit.py" "<path to budget.xlsx>" --output budget/budget.xlsx --set-cell "Inputs!B4=0.08" --set-formula "Inputs!B6=B4*B5"
office recalc budget/budget.xlsx
```

`office recalc` works out every total again and stores it in the file (see Quality gate). Read the totals you report from the recalculated file. Do not unzip the workbook to patch its XML and its stored totals by hand: a total you added up yourself is often wrong, and it is what a preview shows.

Make other changes with `openpyxl`, which silently drops what it does not model: sparklines, slicers, text boxes, dropdowns whose list is on another sheet, some chart and conditional formatting settings, and more. List what this file would lose first:

```bash
python "<spreadsheet-skill-path>/scripts/validate.py" "<path to budget.xlsx>" --openpyxl-loss
```

Put back what `openpyxl` can write (a dropdown, a chart setting) in the same script, and tell the user about the rest before you save. Save to a new file, and load an `.xlsm` with `keep_vba=True` or its macros go.

### Formulas and cached values

A formula cell stores its formula and, when Excel or LibreOffice last saved the file, a cached result. Neither `openpyxl` nor pandas calculates formulas, so:

- `load_workbook()` gives formula strings and `load_workbook(data_only=True)` gives cached results with the formulas gone. Reading both takes two loads.
- Never save a workbook loaded with `data_only=True`. It has no formulas left, so the save replaces every formula with its cached value, or with nothing where there was none.
- `openpyxl` writes no cached values. Reading back a workbook it just wrote with `data_only=True` gives `None` for every formula cell, and pandas reads them as empty. Check new formulas by reading their text with the default load; `read.py` shows a formula's text where it has no cached value and says so. `office recalc` (see Quality gate) computes them and writes the results in.

### Reset inherited sheet views before freezing panes

`ws.freeze_panes` adds to the pane selections a loaded workbook already carries instead of replacing them. Freezing a file that was saved with frozen panes therefore leaves duplicate `<selection>` entries and entries naming panes the new split does not create, and Excel discards the whole sheet view as unreadable content. Clear the inherited state first (a workbook built from scratch has none):

```python
from openpyxl.worksheet.views import Selection

ws.sheet_view.selection = [Selection()]
ws.freeze_panes = "A2"
```

## Data and formula traps

- `openpyxl` writes a string that begins with `=` as a formula; one that begins with `+`, `-` or `@` stays text. When putting CSV data in a workbook, set `cell.data_type = "s"` after the value to keep one that begins with `=` as text, unless a formula is intended.
- When sending Python through a shell heredoc, quote its delimiter as `<<'PY'` so shell expansion cannot alter currency formats or formulas.
- Preserve real dates and numbers as typed values; do not pre-format them as display strings.
- Name a table with a word that is not also a cell address: `Q1`, `FY24` and `T1` read as cells, and Excel offers to repair the workbook. `SalesQ1` or `Budget` is fine.
- `openpyxl` writes a formula into the file exactly as given. Functions added after Excel 2007 are stored with an `_xlfn.` prefix that Excel's formula bar hides, so write `=_xlfn.TEXTJOIN(", ",TRUE,A2:A9)`, `_xlfn.IFS`, `_xlfn.MAXIFS`, `_xlfn.CONCAT`, or `_xlfn.XLOOKUP`; written bare, Excel shows `#NAME?`. Prefer `SUMIFS`, `INDEX`/`MATCH`, and `IFERROR`, which need no prefix.
- Quote a sheet name in a cross-sheet reference whenever it has a space or punctuation: `='Assumptions Inputs'!$B$5`.
- Every new formula cell starts with the General number format; nothing infers one from its inputs. Set `number_format` on it, or a date shows as `46023` and 30% as `0.3`.
- `SORT`, `FILTER`, `UNIQUE` and `SEQUENCE` do not spill when `openpyxl` writes them: Excel shows one value. Compute the result in pandas and write the values. If it must stay live, fill a fixed range big enough for any result, whose spare cells show `#N/A`: `ws["E2"] = ArrayFormula("E2:E50", "=_xlfn.UNIQUE(A2:A99)")`, with `_xlfn._xlws.` before `SORT` and `FILTER`.
- `insert_rows` and `delete_rows` move cells only. Formulas, merged cells, tables, validation, and charts keep their old addresses, so rewrite each one that points at or below the row.
- Text that is partly bold or italic in one cell loses that on load. `load_workbook(path, rich_text=True)` keeps it; such a cell's `.value` is then a `CellRichText`, not a `str`.

## Charts that render as intended

`openpyxl` leaves several chart settings unwritten, and Excel's defaults for them round the chart frame, smooth the lines, let the legend and titles overlap the plot, and can hide the axes. Set them on every new chart. A `DateAxis` replaces the category axis but the value axis still points at the old one's id, a dangling reference Excel may offer to repair, so point it at the date axis:

```python
from openpyxl.chart import LineChart, Reference
from openpyxl.chart.axis import DateAxis

chart = LineChart()
chart.title = "Revenue"
chart.add_data(Reference(ws, min_col=3, min_row=1, max_row=ws.max_row), titles_from_data=True)
chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=ws.max_row))
chart.x_axis = DateAxis()
chart.x_axis.number_format = "mmm yyyy"
chart.x_axis.majorTimeUnit = "months"
chart.y_axis.crossAx = chart.x_axis.axId

chart.y_axis.number_format = "$#,##0"

chart.roundedCorners = False
chart.series[0].smooth = False  # every series of a line chart
chart.legend = None  # with several series: chart.legend.overlay = False
chart.title.overlay = False  # and on each axis title you set
chart.x_axis.delete = False  # charts with axes only, not pie or doughnut
chart.y_axis.delete = False
ws.add_chart(chart, "G2")
```

`DataLabelList(showVal=True)` labels each point with the series name, category, and legend key too: set its other `show` flags to `False`.

## Budgets and financial models

Follow these conventions unless the user or the existing workbook does otherwise; an existing file's conventions always win, and its input cells are the only ones to write.

- Put every assumption in its own labeled cell and reference it (`=B5*(1+$B$6)`, never `=B5*1.05`). Write formulas, not results computed in Python, on the inputs sheet too (`=B4*B5`, never `810`), so the model recalculates when an input changes.
- A label or note that repeats an input ("6 shows x $395") is wrong once the input changes. Name the parts without the numbers ("shows x fee per show"), or build it: `=Inputs!B5&" shows x "&TEXT(Inputs!B11,"$0")`.
- Work a long formula out in labeled steps, a cell each, so the reader can follow how the main figure comes about.
- Color text by what the cell is: blue (`0000FF`) for typed inputs, black for formulas, green (`008000`) for links to another sheet. A yellow fill marks key assumptions the reader may change.
- Currency as `$#,##0;($#,##0);"-"`, with the unit in the header (`Revenue ($mm)`), so negatives show in parentheses and zeros as a dash. Percentages as `0.0%`, stored as fractions (`0.15`, not `15`). Multiples as `0.0"x"`. Years as text or the `0` format, never `#,##0`.
- Keep each row's formula the same across every period, and guard any denominator that can be zero.
- Say where each typed number came from, in a note cell or a cell comment.
- When the answer rests on a guess, show beside it on the first sheet what it comes to at a lower and a higher guess, each a formula that works the model out at that value.

## Quality gate

Run `validate.py` on every workbook you deliver. `openpyxl` accepts markup that Excel rejects, so a workbook that reopens cleanly in Python can still open in Excel with a repair prompt; `--fix` repairs the sheet views in place. Fix what it warns about too: formulas with no saved result, numbers typed among formulas, labels that repeat an input, and sheets that print cut up. For an edited upload add `--original "<path to budget.xlsx>"`: it lists whatever the new file no longer has, and warns only about what your edit brought in.

Then reopen the workbook and verify sheet names, representative values and types, formulas, number formats, table ranges, and any hidden or macro-bearing content. Before delivering a workbook with formulas, run `office recalc <job>/model.xlsx`. It computes every formula in LibreOffice, writes the results into the file as cached values (nothing else in the file changes), and lists each error cell with its formula, exiting 1 when there is one. Fix every listed error and run it again; `--check` reports without writing. A cell it reports as a function LibreOffice does not compute is not an error: Excel computes it when the file opens. Its first use downloads LibreOffice, about 300 MB. If that fails, say plainly that the workbook was not recalculated; never claim formula results were recalculated unless Excel or LibreOffice actually recalculated them.

`office render <job>/model.xlsx` draws the sheets to a PDF and page images, as a print or PDF export would lay them out, and lists each sheet's used range. A legacy `.xls` converts with `office convert old.xls --to xlsx`, and `--to csv` writes one file per sheet with computed values.

## Script reference

Full options are in [`reference.md`](reference.md).

- `convert.py`: Convert between spreadsheet formats: CSV, TSV, XLSX, and Parquet.
- `create.py`: Create a new Excel spreadsheet from JSON data or a CSV file.
- `edit.py`: Edit cells, formulas, and rows in an existing Excel spreadsheet.
- `numbers-bridge.ts`: Convert Apple Numbers and legacy XLS files through SheetJS.
- `query.py`: Query, filter, and analyze spreadsheet data with pandas.
- `read.py`: Read and display spreadsheet data (XLSX, XLSM, CSV, TSV, Parquet).
- `validate.py`: Validate an Excel workbook's XML before delivering it.
