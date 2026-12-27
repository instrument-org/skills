---
name: spreadsheet
description: "For any job on a spreadsheet or data file, new or sent by the person: Excel (.xlsx), Numbers, CSV, TSV, Parquet. Load it first, before opening or building the file: new budgets and trackers, a figure changed with the rest kept, totals worked out again."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`. Only the Apple Numbers and .xls bridge needs Node 22.18 or newer and `npm install --omit=dev --allow-remote=all` in this folder (npm 12 refuses its SheetJS package without the flag). The `office` command is Instrument's own; LibreOffice's `soffice` converts and recalculates too."
---

# Spreadsheet

The names, paths, order, columns and style the person asked for win over anything here, and an existing workbook's own conventions win over the ones below. For `python`, `openpyxl`, pandas, `pyarrow` and `lxml` are installed. `<job>` is a folder you name for this job.

| Job                                                                          | Use                                                                                                                                                                                                                                   |
| ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Change figures or formulas, or add a row at the end, in a workbook they sent | `edit.py`, then `office recalc` (below); everything else stays as it was                                                                                                                                                              |
| Any other change to it                                                       | `openpyxl`, after `validate.py "<path to budget.xlsx>" --openpyxl-loss` says what a save would drop                                                                                                                                   |
| This month's version of last month's workbook                                | A new file beside the old one, which stays as it was under its own name                                                                                                                                                               |
| New workbook                                                                 | `openpyxl`, then `office recalc` (what good looks like, below)                                                                                                                                                                        |
| Filter, join, group, or read CSV and Parquet                                 | pandas                                                                                                                                                                                                                                |
| Look at an .xlsx: values, formulas, colors, comments, hidden rows and sheets | `read_file` on the file. For a CSV, Parquet or values before rounding, or if it answers "Cannot read binary file", `python "<spreadsheet-skill-path>/scripts/read.py" "<path to file>"`. Totals over a sheet it shows in part: pandas |
| Apple Numbers, in or out                                                     | `node "<spreadsheet-skill-path>/scripts/numbers-bridge.ts" in.numbers --output <job>/out.xlsx`                                                                                                                                        |
| Old `.xls` to `.xlsx`, or a CSV per sheet                                    | `office convert old.xls --to xlsx`, `office convert book.xlsx --to csv`                                                                                                                                                               |

Every script takes `--help`.

## Change a workbook they sent

```bash
python "<spreadsheet-skill-path>/scripts/edit.py" "<path to budget.xlsx>" --output <job>/budget.xlsx --set-cell "Inputs!B4=0.08" --set-formula "Inputs!B6=B4*B5"
office recalc <job>/budget.xlsx
python "<spreadsheet-skill-path>/scripts/validate.py" <job>/budget.xlsx --original "<path to budget.xlsx>"
```

`--add-row '["2026-03-01", "East", 130000]'` adds below the last row, with the formats and formulas of the row above. Change the input, not the total it feeds, and take the totals you report from the recalculated file.

## What goes wrong without an error

- **Totals worked out in your head and written into the file's XML come out wrong.** Do not unzip the workbook to patch it: `edit.py` changes the cell and leaves every other byte, and `office recalc` works the totals out and writes them in.
- **Totals are missing until `office recalc` runs.** Neither `openpyxl` nor `edit.py` works a formula out, so a preview, a phone or pandas shows those cells empty, and `validate.py` warns about it. Recalculating writes the results in and changes nothing else.
- **An `openpyxl` save drops what it does not model:** sparklines, slicers, text boxes, some dropdowns and chart settings, and an `.xlsm`'s macros without `keep_vba=True`. Put back what you can in the same script, and tell the person about the rest before you save.
- Saving a workbook opened with `data_only=True` replaces every formula with its last value, for good. Pandas and `convert.py` keep values only, so never pass their workbook through either.
- Formulas with no saved result read as empty in pandas and with `data_only=True`. Recalculate a copy, and read that.
- `insert_rows` and `delete_rows` move cells only. Formulas, tables, merged cells, dropdowns and charts keep their old addresses: a row put in above a total leaves the total short and other formulas pointing one row off. Rewrite each one, then compare the totals.
- Functions newer than 2007 need a prefix (`=_xlfn.XLOOKUP(...)`, also `TEXTJOIN`, `IFS`, `MAXIFS`, `CONCAT`) or Excel shows `#NAME?`. `FILTER`, `SORT` and `UNIQUE` written by `openpyxl` show one value: work the list out in pandas and write it.
- Text from a file that starts with `=` becomes a formula. Set `cell.data_type = "s"` after the value.
- A new cell has no number format, whatever its formula reads: set one, or a date shows as `46023` and 30% as `0.3`.
- A year formatted like the figures around it shows as `2,026`: give it `0`.
- A shell heredoc without quotes around its first word (`<<'PY'`) empties `$#` in a currency format.
- A table named like a cell (`Q1`, `FY24`) makes Excel offer to repair the file. Use `SalesQ1`.
- `Font(bold=True)` has no typeface, and each app picks its own: `Font(name="Calibri", size=11, bold=True)`.
- A chart from `openpyxl` can lose its axes, put its title over the plot, and label each point with series, category and value. Set this on each one:

```python
chart.x_axis.delete = chart.y_axis.delete = False  # not on a pie, which has none
chart.title.overlay = False
chart.roundedCorners = False
chart.legend = None  # with several series: chart.legend.overlay = False
chart.dataLabels = DataLabelList(showVal=True, showSerName=False, showCatName=False, showLegendKey=False, showPercent=False)  # openpyxl.chart.label
# on a line chart: series.smooth = False for each series
# with chart.x_axis = DateAxis(): chart.y_axis.crossAx = chart.x_axis.axId, or it points at an axis that is gone
```

## What good looks like

- **It still works when a number changes.** Each assumption sits once in its own labeled cell and everything else is a formula that reads it: `=B5*(1+$B$6)`, never `=B5*1.05` or a total worked out in Python. A label does not repeat an input ("6 shows x $395") unless a formula builds it.
- **The answer is the first thing they see:** the total or finding at the top or on the first sheet, the workings under it in labeled steps, one formula filled the same way across a row. When it rests on a guess, what it comes to at a lower and a higher guess stands beside it, as formulas.
- **It reads at a glance:** bold header row on a fill, frozen, real dates and numbers in one format per column (`$#,##0`, `0.0%`), columns wide enough that nothing shows `####`, numbers aligned right, and a note beside a number set off from it (`Alignment(indent=1)`).
- **A change shows at once:** the inputs, the result and the chart they move sit in one view. Above a wide table, put the inputs at the left and the result and chart beside them, so the sheet is no wider than its table: a chart out to the right makes everything print small, and one under the table is off screen.
- **Inputs look like inputs:** blue text (`0000FF`) for typed numbers in a budget or model, black for formulas, a pale fill on the ones they will want to change, and a note of where each figure came from.
- **What needs them stands out:** rows with a choice to make or a figure to find go first, filled pale orange, with `CHECK` in a Status column. A remark in a notes column gets missed.
- **It prints:** one page wide with the header on each page (`ws.sheet_properties.pageSetUpPr.fitToPage = True`, `ws.page_setup.fitToHeight = 0`, `ws.print_title_rows = "1:1"`), landscape when wide. Where the end of a page would cut a chart in two, a sheet of two or three pages takes `fitToHeight = 1`, and a longer one keeps `0` with the chart on its first page.

## Check before you hand it over

```bash
office recalc <job>/budget.xlsx
python "<spreadsheet-skill-path>/scripts/validate.py" <job>/budget.xlsx
```

`office recalc` lists each cell that comes out as an error, with its formula, and exits 1: fix them and run it again. A function it says LibreOffice does not compute is not an error; Excel works it out on opening. If it cannot be downloaded, say that the totals were not worked out.

`valid` means Excel opens the file without repair. `Schema` and `Sheet view` lines have to be fixed (`--fix` does the second). `Warning` lines are what a person would trip on: a number typed among formulas, a label that repeats an input, a sheet that prints cut up. With `--original`, `Lost since` lists what your version no longer has.

Then run `office render <job>/budget.xlsx` and read the page images.

## Script reference

Full options are in [`reference.md`](reference.md).

- `convert.py`: Convert between spreadsheet formats: CSV, TSV, XLSX, and Parquet.
- `create.py`: Create a new Excel spreadsheet from JSON data or a CSV file.
- `edit.py`: Edit cells, formulas, and rows in an existing Excel spreadsheet.
- `numbers-bridge.ts`: Convert Apple Numbers and legacy XLS files through SheetJS.
- `query.py`: Query, filter, and analyze spreadsheet data with pandas.
- `read.py`: Read and display spreadsheet data (XLSX, XLSM, CSV, TSV, Parquet).
- `validate.py`: Validate an Excel workbook's XML before delivering it.
