"""Tests for spreadsheet skill Python scripts."""

import io
import json
import os
import subprocess
import sys
import zipfile
from datetime import datetime, time
from pathlib import Path
from xml.etree import ElementTree

import pytest
import openpyxl
import pandas
import xlsxwriter
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Font
from openpyxl.utils.datetime import MAC_EPOCH
from openpyxl.worksheet.views import Selection

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

from _workbook import lost  # noqa: E402
from edit import Book  # noqa: E402


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
    )


@pytest.fixture(scope="session")
def sample_xlsx(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("xlsx") / "sample.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data"
    ws.append(["Name", "Age", "Score"])
    ws.append(["Alice", 30, 95])
    ws.append(["Bob", 25, 82])
    ws.append(["Carol", 35, 91])
    wb.save(str(path))
    return path


@pytest.fixture(scope="session")
def sample_csv(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("csv") / "sample.csv"
    path.write_text("Name,Age,Score\nAlice,30,95\nBob,25,82\nCarol,35,91\n")
    return path


@pytest.fixture(scope="session")
def sample_parquet(tmp_path_factory) -> Path:
    """The same rows as the other fixtures, plus a dictionary-encoded column."""
    path = tmp_path_factory.mktemp("parquet") / "sample.parquet"
    frame = pandas.DataFrame(
        {
            "Name": ["Alice", "Bob", "Carol"],
            "Age": [30, 25, 35],
            "Score": [95, 82, 91],
            "Region": pandas.Categorical(["East", "West", "East"]),
        }
    )
    frame.to_parquet(path, index=False)
    return path


@pytest.fixture(scope="session")
def large_parquet(tmp_path_factory) -> Path:
    """More rows than a default preview shows, to exercise batched reads."""
    path = tmp_path_factory.mktemp("parquet-large") / "large.parquet"
    frame = pandas.DataFrame({"Row": range(500)})
    frame.to_parquet(path, index=False)
    return path


class TestRead:
    def test_reads_xlsx(self, sample_xlsx):
        result = run("read.py", str(sample_xlsx))
        assert result.returncode == 0
        assert "Alice" in result.stdout

    def test_reads_xlsx_json(self, sample_xlsx):
        result = run("read.py", str(sample_xlsx), "--json")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert "Data" in data
        assert data["Data"][0] == ["Name", "Age", "Score"]

    def test_shows_formulas_that_have_no_cached_value(self, tmp_path):
        path = tmp_path / "formulas.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Data"
        ws.append([2, 3, "=A1+B1"])
        wb.save(path)

        result = run("read.py", str(path), "--json")

        assert result.returncode == 0
        assert json.loads(result.stdout) == {"Data": [[2, 3, "=A1+B1"]]}
        assert "recalculates" in result.stderr

    def test_prefers_a_cached_formula_value(self, tmp_path):
        source = tmp_path / "formulas.xlsx"
        wb = openpyxl.Workbook()
        wb.active.append([2, 3, "=A1+B1"])
        wb.save(source)
        # Stand in for a workbook Excel saved, which stores each formula's result.
        cached = tmp_path / "cached.xlsx"
        with zipfile.ZipFile(source) as src, zipfile.ZipFile(cached, "w") as out:
            for item in src.infolist():
                data = src.read(item.filename)
                if item.filename == "xl/worksheets/sheet1.xml":
                    data = data.replace(b"<f>A1+B1</f><v></v>", b"<f>A1+B1</f><v>5</v>")
                out.writestr(item, data)

        result = run("read.py", str(cached), "--json")

        assert result.returncode == 0
        assert json.loads(result.stdout) == {"Sheet": [[2, 3, 5]]}
        assert result.stderr == ""

    def test_reads_csv(self, sample_csv):
        result = run("read.py", str(sample_csv))
        assert result.returncode == 0
        assert "Alice" in result.stdout

    def test_reads_parquet(self, sample_parquet):
        result = run("read.py", str(sample_parquet))
        assert result.returncode == 0
        assert "Alice" in result.stdout

    def test_reads_parquet_json(self, sample_parquet):
        result = run("read.py", str(sample_parquet), "--json")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["Sheet1"][0] == ["Name", "Age", "Score", "Region"]
        # Parquet carries types, so the values arrive as numbers, not strings.
        assert data["Sheet1"][1] == ["Alice", 30, 95, "East"]

    def test_previews_parquet_without_reading_every_row(self, large_parquet):
        result = run("read.py", str(large_parquet), "--limit", "5")

        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert lines[:2] == ["Row", "0"]
        # The footer row count reports the remainder that the preview skipped.
        assert lines[-1] == "... (496 more rows)"

    def test_parquet_json_emits_every_row(self, large_parquet):
        result = run("read.py", str(large_parquet), "--limit", "5", "--json")

        assert result.returncode == 0
        assert len(json.loads(result.stdout)["Sheet1"]) == 501

    def test_points_numbers_files_at_the_bridge(self, tmp_path):
        source = tmp_path / "deck.numbers"
        source.write_bytes(b"PK\x03\x04")

        result = run("read.py", str(source))

        assert result.returncode != 0
        assert "numbers-bridge.ts" in result.stderr


class TestCreate:
    def test_creates_from_json(self, tmp_path):
        out = tmp_path / "output.xlsx"
        data = json.dumps([{"Name": "Alice", "Score": 95}, {"Name": "Bob", "Score": 82}])
        result = run("create.py", "--output", str(out), "--json", data)
        assert result.returncode == 0
        assert out.exists()
        wb = openpyxl.load_workbook(str(out))
        ws = wb.active
        assert ws.cell(1, 1).value == "Name"
        assert ws.cell(2, 1).value == "Alice"

    def test_header_keeps_the_body_typeface(self, tmp_path):
        out = tmp_path / "fonts.xlsx"
        run("create.py", "--output", str(out), "--json", '[["Name"],["Alice"]]')
        sheet = openpyxl.load_workbook(out).active
        header, body = sheet["A1"].font, sheet["A2"].font
        assert header.bold
        assert header.name
        assert (header.name, header.size) == (body.name, body.size)

    def test_creates_from_a_csv_with_semicolons(self, tmp_path):
        source = tmp_path / "people.csv"
        source.write_text("Name;Zip\nAda;02139\n", encoding="utf-8")
        out = tmp_path / "people.xlsx"

        result = run("create.py", "--output", str(out), "--input", str(source))

        assert result.returncode == 0, result.stderr
        assert list(openpyxl.load_workbook(out).active.values) == [("Name", "Zip"), ("Ada", "02139")]

    def test_creates_from_csv(self, sample_csv, tmp_path):
        out = tmp_path / "from_csv.xlsx"
        result = run("create.py", "--output", str(out), "--input", str(sample_csv))
        assert result.returncode == 0
        assert out.exists()

    def test_stores_formula_like_values_as_text(self, tmp_path):
        out = tmp_path / "literal-value.xlsx"
        result = run("create.py", "--output", str(out), "--json", '[["Value"],["=1+1"]]')

        assert result.returncode == 0
        cell = openpyxl.load_workbook(out).active["A2"]
        assert cell.value == "=1+1"
        assert cell.data_type == "s"


class TestLibraryRecipe:
    def test_creates_a_styled_multi_sheet_workbook(self, tmp_path):
        from datetime import date

        from openpyxl import Workbook, load_workbook
        from openpyxl.styles import Font, PatternFill
        from openpyxl.worksheet.table import Table, TableStyleInfo

        output = tmp_path / "sales.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Sales"
        sheet.append(["Date", "Region", "Revenue", "Target", "Variance"])
        for values in [
            (date(2026, 1, 31), "East", 125000, 120000),
            (date(2026, 1, 31), "West", 117500, 115000),
        ]:
            sheet.append(values)
        for row in range(2, sheet.max_row + 1):
            sheet.cell(row, 5, f"=C{row}-D{row}")
            sheet.cell(row, 1).number_format = "mmm d, yyyy"
        header_fill = PatternFill("solid", fgColor="1F4E78")
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = header_fill
        table = Table(displayName="SalesTable", ref=f"A1:E{sheet.max_row}")
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showRowStripes=True,
            showColumnStripes=False,
        )
        sheet.add_table(table)
        sheet.freeze_panes = "A2"
        summary = workbook.create_sheet("Summary")
        summary["A1"] = "Total revenue"
        summary["B1"] = "=SUM(Sales!C2:C3)"
        workbook.save(output)

        check = load_workbook(output, data_only=False)
        assert check.sheetnames == ["Sales", "Summary"]
        assert check["Sales"]["E2"].value == "=C2-D2"
        assert check["Sales"]["A2"].number_format == "mmm d, yyyy"
        assert check["Sales"]["A1"].font.bold
        assert check["Sales"].freeze_panes == "A2"
        assert "SalesTable" in check["Sales"].tables
        assert check["Summary"]["B1"].value == "=SUM(Sales!C2:C3)"


class TestParquetRecipe:
    def test_inspects_and_projects_a_parquet_file(self, sample_parquet, tmp_path):
        import pyarrow.parquet as pq

        parquet_file = pq.ParquetFile(sample_parquet)
        assert parquet_file.metadata.num_rows == 3
        assert parquet_file.schema_arrow.names == ["Name", "Age", "Score", "Region"]

        frame = pandas.read_parquet(sample_parquet, columns=["Name", "Region"])
        output = tmp_path / "by-region.parquet"
        frame.to_parquet(output, index=False)

        written = pandas.read_parquet(output)
        assert list(written.columns) == ["Name", "Region"]
        # Parquet keeps column types, including dictionary-encoded categories.
        assert list(written["Region"].cat.categories) == ["East", "West"]


class TestQuery:
    def test_filters_rows(self, sample_xlsx):
        result = run("query.py", str(sample_xlsx), "--filter", "Age > 28")
        assert result.returncode == 0
        assert "Alice" in result.stdout
        assert "Carol" in result.stdout
        assert "Bob" not in result.stdout

    def test_describe(self, sample_xlsx):
        result = run("query.py", str(sample_xlsx), "--describe")
        assert result.returncode == 0
        assert "Age" in result.stdout

    def test_json_output(self, sample_xlsx):
        result = run("query.py", str(sample_xlsx), "--json")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert isinstance(data, list)
        assert len(data) == 3

    def test_filters_parquet_rows(self, sample_parquet):
        result = run("query.py", str(sample_parquet), "--filter", "Age > 28")
        assert result.returncode == 0
        assert "Alice" in result.stdout
        assert "Carol" in result.stdout
        assert "Bob" not in result.stdout

    def test_parquet_is_not_parsed_as_csv(self, sample_parquet):
        """A Parquet file decodes to its real records rather than garbage CSV rows."""
        result = run("query.py", str(sample_parquet), "--json")
        assert result.returncode == 0
        assert json.loads(result.stdout) == [
            {"Name": "Alice", "Age": 30, "Score": 95, "Region": "East"},
            {"Name": "Bob", "Age": 25, "Score": 82, "Region": "West"},
            {"Name": "Carol", "Age": 35, "Score": 91, "Region": "East"},
        ]

    def test_saves_result_as_parquet(self, sample_xlsx, tmp_path):
        out = tmp_path / "result.parquet"
        result = run("query.py", str(sample_xlsx), "--filter", "Age > 28", "--output", str(out))
        assert result.returncode == 0
        frame = pandas.read_parquet(out)
        assert list(frame["Name"]) == ["Alice", "Carol"]

    def test_rejects_an_unsupported_input_format(self, tmp_path):
        source = tmp_path / "data.dat"
        source.write_text("Name,Age\nAlice,30\n")

        result = run("query.py", str(source))

        assert result.returncode != 0
        assert "Unsupported format: .dat" in result.stderr

    @pytest.mark.parametrize("suffix", [".numbers", ".xls"])
    def test_points_bridge_formats_at_the_bridge(self, tmp_path, suffix):
        """pandas cannot open these, so the message names the bridge, not pandas."""
        source = tmp_path / f"legacy{suffix}"
        source.write_bytes(b"PK\x03\x04")

        result = run("query.py", str(source))

        assert result.returncode != 0
        assert "numbers-bridge.ts" in result.stderr
        assert "pandas" not in result.stderr


class TestConvert:
    def test_csv_to_xlsx(self, sample_csv, tmp_path):
        out = tmp_path / "converted.xlsx"
        result = run("convert.py", str(sample_csv), "--output", str(out))
        assert result.returncode == 0
        assert out.exists()

    @pytest.mark.parametrize("script", ["convert.py", "query.py"])
    def test_codes_keep_their_digits(self, tmp_path, script):
        source = tmp_path / "people.csv"
        source.write_text(
            "Name,Zip,Phone,Order,Price,Region\n"
            "Ada,02139,0044123456789,4111111111111111234,2.50,NA\n"
            "Bo,10001,+441234567,5,3,EU\n"
            "Cy,10002,1,6,N/A,EU\n",
            encoding="utf-8",
        )
        out = tmp_path / "people.xlsx"

        result = run(script, str(source), "--output", str(out))

        assert result.returncode == 0, result.stderr
        assert list(openpyxl.load_workbook(out).active.values)[1:] == [
            ("Ada", "02139", "0044123456789", "4111111111111111234", 2.5, "NA"),
            ("Bo", "10001", "+441234567", "5", 3, "EU"),
            ("Cy", "10002", "1", "6", None, "EU"),
        ]

    def test_semicolons_with_decimal_commas(self, tmp_path):
        source = tmp_path / "umsatz.csv"
        source.write_text("Name;Summe;Datum\nJürgen;1.234,50;02.01.2026\nBo;0,5;31.01.2026\n", encoding="cp1252")
        out = tmp_path / "umsatz.xlsx"

        result = run("convert.py", str(source), "--output", str(out))

        assert result.returncode == 0, result.stderr
        assert list(openpyxl.load_workbook(out).active.values) == [
            ("Name", "Summe", "Datum"),
            ("Jürgen", 1234.5, "02.01.2026"),
            ("Bo", 0.5, "31.01.2026"),
        ]

    def test_csv_to_tsv_keeps_every_field(self, tmp_path):
        source = tmp_path / "prices.csv"
        source.write_text("Price,Zip,Note\n1.50,02139,\n,7,NA\n", encoding="utf-8")
        out = tmp_path / "prices.tsv"

        result = run("convert.py", str(source), "--output", str(out))

        assert result.returncode == 0, result.stderr
        assert out.read_text(encoding="utf-8") == "Price\tZip\tNote\n1.50\t02139\t\n\t7\tNA\n"

    def test_xlsx_to_csv(self, sample_xlsx, tmp_path):
        out = tmp_path / "exported.csv"
        result = run("convert.py", str(sample_xlsx), "--output", str(out))
        assert result.returncode == 0
        content = out.read_text()
        assert "Alice" in content

    def test_stores_formula_like_values_as_text(self, tmp_path):
        source = tmp_path / "formula.csv"
        source.write_text("Value\n=1+1\n")
        out = tmp_path / "literal-value.xlsx"

        result = run("convert.py", str(source), "--output", str(out))

        assert result.returncode == 0
        cell = openpyxl.load_workbook(out).active["A2"]
        assert cell.value == "=1+1"
        assert cell.data_type == "s"

    @pytest.mark.parametrize("suffix", [".csv", ".tsv", ".xlsx"])
    def test_parquet_to_other_formats(self, sample_parquet, tmp_path, suffix):
        out = tmp_path / f"from-parquet{suffix}"

        result = run("convert.py", str(sample_parquet), "--output", str(out))

        assert result.returncode == 0
        if suffix == ".xlsx":
            assert openpyxl.load_workbook(out).active["A2"].value == "Alice"
        else:
            assert "Alice" in out.read_text()

    @pytest.mark.parametrize("source_fixture", ["sample_csv", "sample_xlsx", "sample_parquet"])
    def test_other_formats_to_parquet(self, request, tmp_path, source_fixture):
        source = request.getfixturevalue(source_fixture)
        out = tmp_path / "converted.parquet"

        result = run("convert.py", str(source), "--output", str(out))

        assert result.returncode == 0
        frame = pandas.read_parquet(out)
        assert list(frame["Name"]) == ["Alice", "Bob", "Carol"]
        assert list(frame["Age"]) == [30, 25, 35]

    @pytest.mark.parametrize(
        ("source_suffix", "output_suffix"), [(".dat", ".csv"), (".csv", ".dat")]
    )
    def test_rejects_unsupported_formats(self, tmp_path, source_suffix, output_suffix):
        source = tmp_path / f"data{source_suffix}"
        source.write_text("Name,Age\nAlice,30\n")

        result = run("convert.py", str(source), "--output", str(tmp_path / f"out{output_suffix}"))

        assert result.returncode != 0
        assert "Unsupported format: .dat" in result.stderr

    @pytest.mark.parametrize("suffix", [".numbers", ".xls"])
    def test_points_bridge_formats_at_the_bridge(self, sample_csv, tmp_path, suffix):
        """The bridge handles these in both directions, so neither side suggests pandas."""
        source = tmp_path / f"legacy{suffix}"
        source.write_bytes(b"PK\x03\x04")

        reading = run("convert.py", str(source), "--output", str(tmp_path / "out.csv"))
        writing = run("convert.py", str(sample_csv), "--output", str(tmp_path / f"out{suffix}"))

        for result in (reading, writing):
            assert result.returncode != 0
            assert "numbers-bridge.ts" in result.stderr


class TestEdit:
    def test_stores_formula_like_values_as_text(self, sample_xlsx, tmp_path):
        out = tmp_path / "literal-value.xlsx"
        result = run(
            "edit.py",
            str(sample_xlsx),
            "--set-cell",
            "D2==1+1",
            "--add-row",
            '["\'=2+2"]',
            "--output",
            str(out),
        )

        assert result.returncode == 0
        sheet = openpyxl.load_workbook(out).active
        assert sheet["D2"].value == "=1+1"
        assert sheet["D2"].data_type == "s"
        assert sheet["A5"].value == "=2+2"
        assert sheet["A5"].data_type == "s"


    def test_changes_only_the_cells_named(self, rich_workbook, tmp_path):
        out = tmp_path / "new" / "edited.xlsx"
        result = run(
            "edit.py", str(rich_workbook), "--output", str(out),
            "--set-cell", "Sales!B2=0.5", "--set-cell", "b3=00712",
            "--set-formula", "Lists!B1=SUM(Sales!B2:B4)",
        )

        assert result.returncode == 0, result.stderr
        assert lost(rich_workbook, out) == []
        assert run("validate.py", str(out), "--original", str(rich_workbook)).returncode == 0
        book = openpyxl.load_workbook(out)
        assert book["Sales"]["B2"].value == 0.5
        assert book["Sales"]["B3"].value == "00712"
        assert book["Lists"]["B1"].value == "=SUM(Sales!B2:B4)"
        assert book["Sales"]["A2"].value == "East"

    def test_clears_results_the_edit_makes_stale(self, rich_workbook, tmp_path):
        out = tmp_path / "edited.xlsx"
        before = openpyxl.load_workbook(rich_workbook, data_only=True)
        assert before["Sales"]["C2"].value == 20

        run("edit.py", str(rich_workbook), "--output", str(out), "--set-cell", "Sales!B2=9")

        assert openpyxl.load_workbook(out, data_only=True)["Sales"]["C2"].value is None
        assert openpyxl.load_workbook(out).calculation.fullCalcOnLoad

    @pytest.mark.parametrize(("formula", "warns"), [("=A1*2", True), (3, False)])
    def test_says_when_formulas_need_recalculating(self, tmp_path, monkeypatch, formula, warns):
        monkeypatch.setenv("INSTRUMENT_WORK", "/work")
        source = tmp_path / "budget.xlsx"
        workbook = openpyxl.Workbook()
        workbook.active.append([1, formula])
        workbook.save(source)

        out = tmp_path / "out.xlsx"
        result = run("edit.py", str(source), "--output", str(out), "--set-cell", "A1=5")

        assert result.returncode == 0
        assert result.stdout.startswith(f"Saved: {out}\n")
        assert ("`office recalc`" in result.stdout) is warns

    def test_keeps_formulas_that_shared_one_with_the_edited_cell(self, sample_xlsx, tmp_path):
        """Excel stores a filled-down formula once, on its first cell."""
        source = replace_in_sheet(
            sample_xlsx, tmp_path / "shared.xlsx", 'r="C2" t="n"><v>95</v>',
            'r="C2"><f t="shared" ref="C2:C4" si="0">B2*2</f><v>60</v>',
        )
        source = replace_in_sheet(
            source, tmp_path / "shared2.xlsx", 'r="C3" t="n"><v>82</v>',
            'r="C3"><f t="shared" si="0"/><v>50</v>',
        )
        out = tmp_path / "edited.xlsx"

        assert run("edit.py", str(source), "--output", str(out), "--set-cell", "C2=1").returncode == 0

        sheet = openpyxl.load_workbook(out).active
        assert (sheet["C2"].value, sheet["C3"].value) == (1, "=B3*2")

    def test_table_grows_with_an_added_row_and_follows_a_renamed_header(self, tmp_path):
        source, out = tmp_path / "table.xlsx", tmp_path / "edited.xlsx"
        with xlsxwriter.Workbook(source) as book:
            book.add_worksheet("Data").add_table(
                "A1:B3", {"name": "People", "columns": [{"header": "Name"}, {"header": "Age"}],
                          "data": [["Ann", 30], ["Bo", 40]]},
            )

        result = run("edit.py", str(source), "--output", str(out),
                     "--set-cell", "B1=Years", "--add-row", '["Cy", 50]')

        assert result.returncode == 0, result.stderr
        table = openpyxl.load_workbook(out)["Data"].tables["People"]
        assert table.ref == table.autoFilter.ref == "A1:B4"
        assert table.column_names == ["Name", "Years"]

    @pytest.mark.parametrize(
        ("text", "number_format", "value", "shown_as"),
        [
            ("2026-03-01", "mmm d, yyyy", datetime(2026, 3, 1), "mmm d, yyyy"),
            ("2026-03-01", "General", datetime(2026, 3, 1), "mm-dd-yy"),
            ("2026-03-01 09:30", "General", datetime(2026, 3, 1, 9, 30), "m/d/yy h:mm"),
            ("2026-03-01", "@", "2026-03-01", "@"),
            ("2026-02-30", "General", "2026-02-30", "General"),
            ("09:30", "h:mm", time(9, 30), "h:mm"),
            ("09:30", "General", "09:30", "General"),
            (".5", "$#,##0.00", 0.5, "$#,##0.00"),
            ("+5", "General", 5, "General"),
            (" 0.08", "0.0%", 0.08, "0.0%"),
            ("8%", "General", 0.08, "0%"),
            ("8.5%", "0.0%", 0.085, "0.0%"),
            ("TRUE", "General", True, "General"),
            ("00712", "General", "00712", "General"),
            ("+15551234567", "General", "+15551234567", "General"),
            ("1e999", "General", "1e999", "General"),
        ],
    )
    def test_reads_a_value_as_excel_reads_typing(self, text, number_format, value, shown_as):
        cell = edited_cell(number_format, text)
        assert (cell.value, cell.number_format) == (value, shown_as)
        assert cell.font.bold

    def test_counts_dates_from_1904_where_the_workbook_does(self):
        assert edited_cell("General", "2026-03-01", epoch=MAC_EPOCH).value == datetime(2026, 3, 1)

    def test_says_when_text_lands_in_a_date_cell(self, capsys):
        assert edited_cell("yyyy-mm-dd", "3/1/26").value == "3/1/26"
        assert 'A1 holds the text "3/1/26"' in capsys.readouterr().err

    def test_added_row_continues_the_table_above(self, tmp_path):
        source, out = tmp_path / "sales.xlsx", tmp_path / "edited.xlsx"
        with xlsxwriter.Workbook(source) as book:
            money, day = (book.add_format({"num_format": f}) for f in ("$#,##0", "yyyy-mm-dd"))
            sheet = book.add_worksheet("Sales")
            sheet.add_table("A1:D3", {"name": "SalesTable", "columns": [
                {"header": "Date", "format": day}, {"header": "Revenue", "format": money},
                {"header": "Target", "format": money},
                {"header": "Variance", "format": money, "formula": "=[@Revenue]-[@Target]"}],
                "data": [[46053, 125, 120], [46053, 117, 115]]})
            book.add_worksheet("Summary").write_formula("A1", "=SUM(Sales!B2:B3)")

        result = run("edit.py", str(source), "--output", str(out), "--sheet", "Sales",
                     "--add-row", '["2026-02-28", 130, 125]',
                     "--add-row", '["2026-03-31", 140, null, "=B5*2"]')

        assert result.returncode == 0, result.stderr
        assert 'only to row 3, above what was added: Summary!A1.' in result.stderr
        sheet = openpyxl.load_workbook(out)["Sales"]
        assert sheet.tables["SalesTable"].ref == "A1:D5"
        assert [c.value for c in sheet[4]] == [datetime(2026, 2, 28), 130, 125, sheet["D3"].value]
        assert [c.value for c in sheet[5]] == [datetime(2026, 3, 31), 140, None, "=B5*2"]
        assert [c.number_format for c in sheet[5]] == ["yyyy-mm-dd", "$#,##0", "$#,##0", "$#,##0"]
        assert run("validate.py", str(out), "--original", str(source)).returncode == 0

    def test_added_row_below_a_plain_list(self):
        rows = [["Day", "In", "Balance", "Note"], ["2026-01-01", 5, "=SUM(B$2:B2)", "=B2"],
                ["2026-01-02", 6, "=SUM(B$2:B3)", "=B2+1"]]
        sheet = with_added_row(rows, ["2026-01-03", 7])
        # Dates kept as text stay text; only the formula filled down the column goes on.
        assert [c.value for c in sheet[4]] == ["2026-01-03", 7, "=SUM(B$2:B4)", None]

        only_header = with_added_row([["Day", "In"]], ["2026-01-03", 7])
        assert only_header["A2"].value == datetime(2026, 1, 3)
        assert not only_header["B2"].font.bold

    @pytest.mark.parametrize("total", ["=SUM(B2:B3)", "=B2+B3"])
    def test_does_not_add_a_row_below_a_total(self, total):
        with pytest.raises(SystemExit, match="holds a total"):
            with_added_row([["Day", "In"], ["Mon", 5], ["Tue", 6], ["Total", total]], ["Wed", 7])

    def test_does_not_add_a_row_below_a_table_total(self, tmp_path):
        source, out = tmp_path / "table.xlsx", tmp_path / "out.xlsx"
        with xlsxwriter.Workbook(source) as book:
            book.add_worksheet().add_table("A1:A3", {"name": "Costs", "total_row": True, "data": [[1]],
                                                     "columns": [{"header": "Cost", "total_function": "sum"}]})
        result = run("edit.py", str(source), "--output", str(out), "--add-row", "[2]")
        assert result.returncode == 1
        assert "the totals of table Costs" in result.stderr
        assert not out.exists()

    def test_names_the_cell_whose_text_cannot_be_stored(self):
        with pytest.raises(SystemExit, match="text for A1 holds the control character"):
            edited_cell("General", "a\x0bb")

    def test_delete_row_keeps_the_square_frame_of_a_chart(self, tmp_path):
        source, out = tmp_path / "chart.xlsx", tmp_path / "out.xlsx"
        book = openpyxl.Workbook()
        for value in [1, 2, 3]:
            book.active.append([value])
        chart = LineChart()
        chart.title = "Sales"
        chart.roundedCorners = False
        chart.add_data(Reference(book.active, min_col=1, min_row=1, max_row=3))
        book.active.add_chart(chart, "C1")
        book.save(source)

        result = run("edit.py", str(source), "--output", str(out), "--delete-row", "3")

        assert result.returncode == 0, result.stderr
        assert lost(source, out) == []

    def test_leaves_the_input_alone(self, sample_xlsx, tmp_path):
        source = tmp_path / "book.xlsx"
        source.write_bytes(sample_xlsx.read_bytes())

        for extra in ([], ["--output", str(source)]):
            result = run("edit.py", str(source), "--set-cell", "A1=x", *extra)
            assert result.returncode == 1
            assert "--output" in result.stderr and "--overwrite" in result.stderr
            assert source.read_bytes() == sample_xlsx.read_bytes()

        assert run("edit.py", str(source), "--set-cell", "A1=x", "--overwrite").returncode == 0
        assert openpyxl.load_workbook(source).active["A1"].value == "x"

    @pytest.mark.parametrize(
        ("operation", "message"),
        [
            ([], "Nothing to do"),
            (["--delete-row", "40"], "no row 40"),
            (["--set-cell", "Costs!A1=5"], 'No sheet named "Costs". Sheets: Data'),
            (["--set-cell", "Total=5"], "Expected one cell"),
            (["--set-cell", "A1:B2=5"], "Expected one cell"),
        ],
    )
    def test_saves_nothing_when_nothing_matches(self, sample_xlsx, tmp_path, operation, message):
        out = tmp_path / "out.xlsx"
        result = run("edit.py", str(sample_xlsx), "--output", str(out), *operation)
        assert result.returncode == 1
        assert message in result.stderr
        assert not out.exists()

    def test_delete_row_stops_where_the_save_would_lose_something(self, rich_workbook, tmp_path):
        out = tmp_path / "out.xlsx"
        command = ["edit.py", str(rich_workbook), "--output", str(out), "--sheet", "Sales",
                   "--delete-row", "4"]

        stopped = run(*command)
        assert stopped.returncode == 1
        assert "sparklines" in stopped.stderr
        assert not out.exists()

        accepted = run(*command, "--allow-loss")
        assert accepted.returncode == 0
        assert "keep their old addresses" in accepted.stderr


def edited_cell(number_format, text, epoch=None):
    """A bold, empty cell in this number format after --set-cell."""
    workbook, before, after = openpyxl.Workbook(), io.BytesIO(), io.BytesIO()
    if epoch:
        workbook.epoch = epoch
    workbook.active["A1"].number_format = number_format
    workbook.active["A1"].font = Font(bold=True)
    workbook.save(before)
    book = Book(before.getvalue())
    book.set(book.sheet(), 1, 1, text=text)
    after.write(book.save())
    return openpyxl.load_workbook(after).active["A1"]


def with_added_row(rows, values):
    workbook, before = openpyxl.Workbook(), io.BytesIO()
    for row in rows:
        workbook.active.append(row)
    for cell in workbook.active[1]:
        cell.font = Font(bold=True)
    workbook.save(before)
    book = Book(before.getvalue())
    book.add_row(book.sheet(), values)
    return openpyxl.load_workbook(io.BytesIO(book.save())).active


def replace_in_sheet(source: Path, target: Path, old: str, new: str) -> Path:
    """Rewrite text in the first sheet, for markup openpyxl and XlsxWriter do not make."""
    with zipfile.ZipFile(source) as archive_in, zipfile.ZipFile(target, "w") as archive_out:
        for item in archive_in.infolist():
            data = archive_in.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                assert old in data.decode()
                data = data.decode().replace(old, new).encode()
            archive_out.writestr(item, data)
    return target


@pytest.fixture(scope="session")
def rich_workbook(tmp_path_factory) -> Path:
    """What Excel can hold and openpyxl cannot keep, as XlsxWriter writes it."""
    folder = tmp_path_factory.mktemp("rich")
    with xlsxwriter.Workbook(folder / "plain.xlsx") as book:
        sales, lists = book.add_worksheet("Sales"), book.add_worksheet("Lists")
        for row, (region, amount) in enumerate([("East", 10), ("West", 20), ("North", 30)], 1):
            sales.write_row(row, 0, [region, amount])
            sales.write_formula(row, 2, f"=B{row + 1}*2", None, amount * 2)
        sales.write_dynamic_array_formula("E2", "=_xlfn._xlws.SORT(B2:B4)", None, 10)
        sales.add_sparkline("D2", {"range": "Sales!B2:B4"})
        sales.conditional_format("B2:B4", {"type": "data_bar", "data_bar_2010": True})
        sales.insert_textbox("H1", "Prices exclude tax")
        chart = book.add_chart({"type": "column"})
        chart.add_series({"values": "=Sales!$B$2:$B$4",
                          "data_labels": {"value": True, "custom": [{"value": "Best"}]}})
        sales.insert_chart("H8", chart)
        lists.write_column(0, 0, ["East", "West", "North"])
    # Excel writes a dropdown whose list is on another sheet this way.
    dropdown = (
        '<ext xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main" '
        'uri="{CCE6A557-97BC-4b89-ADB6-D9C93CAAB3DF}"><x14:dataValidations count="1" '
        'xmlns:xm="http://schemas.microsoft.com/office/excel/2006/main">'
        '<x14:dataValidation type="list" allowBlank="1"><x14:formula1><xm:f>Lists!$A$1:$A$3</xm:f>'
        "</x14:formula1><xm:sqref>A2:A4</xm:sqref></x14:dataValidation></x14:dataValidations></ext>"
    )
    return replace_in_sheet(
        folder / "plain.xlsx", folder / "rich.xlsx", "</extLst></worksheet>",
        f"{dropdown}</extLst></worksheet>",
    )


class TestLoss:
    EXPECTED = [
        "dropdowns and input rules: 1 (\"Sales\": A2:A4 from Lists!$A$1:$A$3)",
        "sparklines: 1 (\"Sales\": D2)",
        "conditional formatting settings added in Excel 2010: 1 (\"Sales\": dataBar on B2:B4)",
        "spilling formulas (left as fixed ranges): 1 (\"Sales\": E2)",
        "text boxes and shapes: 1 (\"Sales\": \"Prices exclude tax\")",
        "custom chart data labels: 1 (\"Sales\")",
    ]

    def test_tells_before_the_save_what_the_save_then_loses(self, rich_workbook, tmp_path):
        before = run("validate.py", str(rich_workbook), "--openpyxl-loss", "--json")
        assert before.returncode == 0
        assert sorted(json.loads(before.stdout)["lost"]) == sorted(self.EXPECTED)

        saved = tmp_path / "saved.xlsx"
        openpyxl.load_workbook(rich_workbook).save(saved)
        after = run("validate.py", str(saved), "--original", str(rich_workbook))
        assert after.returncode == 1
        assert all(line in after.stdout for line in self.EXPECTED)

    def test_names_formulas_a_data_only_save_replaced(self, rich_workbook, tmp_path):
        saved = tmp_path / "values.xlsx"
        openpyxl.load_workbook(rich_workbook, data_only=True).save(saved)
        assert any(line.startswith("formulas: ") for line in lost(rich_workbook, saved))

    def test_a_renamed_sheet_has_lost_nothing(self, rich_workbook, tmp_path):
        source, renamed, flat = (tmp_path / f"{name}.xlsx" for name in ("source", "renamed", "flat"))
        book = openpyxl.load_workbook(rich_workbook)
        book.save(source)
        book["Sales"].title = "Sales 2026"
        book.save(renamed)
        assert lost(source, renamed) == []

        book = openpyxl.load_workbook(source, data_only=True)
        book["Sales"].title = "Sales 2026"
        book.save(flat)
        assert any(line.startswith("formulas: ") for line in lost(source, flat))

        book = openpyxl.load_workbook(source)
        del book["Lists"]
        book.save(flat)
        assert lost(source, flat) == ['sheets: 1 ("Lists")']

    def test_names_note_sizes_and_chart_alt_text(self, tmp_path):
        source, saved = tmp_path / "note.xlsx", io.BytesIO()
        with xlsxwriter.Workbook(source) as book:
            sheet = book.add_worksheet("Data")
            sheet.write_comment("A1", "short")
            sheet.write_comment("B2", "long", {"width": 500, "height": 300})
            chart = book.add_chart({"type": "column"})
            chart.add_series({"values": "=Data!$A$1:$A$3"})
            sheet.insert_chart("D4", chart, {"description": "Sales by region"})
        openpyxl.load_workbook(source).save(saved)
        assert lost(source, saved) == [
            'chart alt text: 1 ("Data": "Sales by region")',
            "larger note boxes (set the note's width and height): 1 (\"Data\": B2)",
        ]

    def test_says_when_openpyxl_cannot_save_a_workbook(self, sample_xlsx, tmp_path):
        # Excel's Strict Open XML format, which openpyxl opens as a workbook with no sheets.
        strict = tmp_path / "strict.xlsx"
        with zipfile.ZipFile(sample_xlsx) as source, zipfile.ZipFile(strict, "w") as target:
            for name in source.namelist():
                target.writestr(name, source.read(name).replace(
                    b"http://schemas.openxmlformats.org/spreadsheetml/2006/main",
                    b"http://purl.oclc.org/ooxml/spreadsheetml/main").replace(
                    b"http://schemas.openxmlformats.org/officeDocument/2006/relationships",
                    b"http://purl.oclc.org/ooxml/officeDocument/relationships"))
        result = run("validate.py", str(strict), "--openpyxl-loss")
        assert result.returncode == 1
        assert result.stderr.startswith("openpyxl cannot open and save")

    def test_pictures_survive_a_save(self, sample_xlsx, tmp_path):
        """openpyxl silently drops them where Pillow is not installed."""
        from PIL import Image

        Image.new("RGB", (8, 8), "red").save(tmp_path / "logo.png")
        source = tmp_path / "picture.xlsx"
        with xlsxwriter.Workbook(source) as book:
            book.add_worksheet().insert_image("A1", str(tmp_path / "logo.png"))
        result = run("validate.py", str(source), "--openpyxl-loss", "--json")
        assert json.loads(result.stdout) == {"lost": []}


class TestOutsideInstrument:
    def python_without_packages(self, script, *args, **environment):
        code = f"import runpy, sys; sys.argv = {[str(SCRIPTS / script), *args]!r}; " \
            f"sys.path.insert(0, {str(SCRIPTS)!r}); runpy.run_path(sys.argv[0], run_name='__main__')"
        env = {k: v for k, v in os.environ.items() if k != "INSTRUMENT_WORK"} | environment
        return subprocess.run([sys.executable, "-S", "-c", code], capture_output=True, text=True, env=env)

    @pytest.mark.parametrize("script", ["read.py", "query.py", "convert.py", "create.py", "edit.py", "validate.py"])
    def test_names_the_command_that_has_the_packages(self, script, sample_xlsx, tmp_path):
        args = {
            "create.py": ["--output", str(tmp_path / "a.xlsx"), "--json", "[]"],
            "convert.py": [str(sample_xlsx), "--output", str(tmp_path / "a.csv")],
        }.get(script, [str(sample_xlsx)])
        outside = self.python_without_packages(script, *args)
        assert f'uv run --project "{SCRIPTS.parent}" python "{SCRIPTS / script}"' in outside.stderr
        inside = self.python_without_packages(script, *args, INSTRUMENT_WORK=str(tmp_path))
        assert "is unavailable. Reload this skill to retry dependency setup." in inside.stderr


@pytest.mark.parametrize("script", ["read.py", "query.py", "convert.py"])
def test_the_bridge_command_names_the_script_in_full(script, tmp_path):
    source = tmp_path / "old.numbers"
    source.write_bytes(b"PK")
    result = run(script, str(source), *(["--output", "x.csv"] if script == "convert.py" else []))
    assert f'node "{(SCRIPTS / "numbers-bridge.ts").as_posix()}"' in result.stderr


def test_creates_the_folder_it_saves_into(sample_csv, tmp_path):
    commands = [
        ("create.py", "--input", str(sample_csv)),
        ("convert.py", str(sample_csv)),
        ("query.py", str(sample_csv)),
        ("edit.py", str(tmp_path / "create.py" / "job" / "out.xlsx"), "--set-cell", "A1=x"),
    ]
    for command in commands:
        out = tmp_path / command[0] / "job" / "out.xlsx"
        assert run(*command, "--output", str(out)).returncode == 0
        assert out.is_file()


# A workbook as Excel saves it: a frozen corner plus one selection per pane.
EXCEL_AUTHORED_VIEWS = (
    '<sheetViews><sheetView tabSelected="1" workbookViewId="0">'
    '<pane xSplit="1" ySplit="1" topLeftCell="B2" activePane="bottomRight" state="frozen"/>'
    '<selection pane="topRight" activeCell="B1" sqref="B1"/>'
    '<selection pane="bottomLeft" activeCell="A2" sqref="A2"/>'
    '<selection pane="bottomRight" activeCell="B2" sqref="B2"/>'
    "</sheetView></sheetViews>"
)


def rewrite_sheet_views(source: Path, target: Path, views: str) -> Path:
    """Replace sheet1's sheetViews so the fixture is not openpyxl's own output."""
    with zipfile.ZipFile(source) as archive_in, zipfile.ZipFile(
        target, "w", zipfile.ZIP_DEFLATED
    ) as archive_out:
        for item in archive_in.infolist():
            data = archive_in.read(item.filename)
            if item.filename == "xl/worksheets/sheet1.xml":
                text = data.decode()
                start = text.find("<sheetViews")
                end = text.find("</sheetViews>") + len("</sheetViews>")
                text = text[:start] + views + text[end:]
                data = text.encode()
            archive_out.writestr(item, data)
    return target


def selection_panes(path: Path) -> list[str]:
    namespace = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(path) as archive:
        root = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    view = root.find(f"{namespace}sheetViews/{namespace}sheetView")
    return [s.get("pane") or "topLeft" for s in view.findall(f"{namespace}selection")]


@pytest.fixture
def frozen_source(sample_xlsx, tmp_path) -> Path:
    return rewrite_sheet_views(sample_xlsx, tmp_path / "frozen.xlsx", EXCEL_AUTHORED_VIEWS)


class TestValidate:
    def test_accepts_a_workbook_built_from_scratch(self, sample_xlsx):
        result = run("validate.py", str(sample_xlsx))
        assert result.returncode == 0
        assert "valid" in result.stdout

    def test_accepts_an_excel_authored_workbook(self, frozen_source):
        result = run("validate.py", str(frozen_source))
        assert result.returncode == 0

    @pytest.mark.parametrize(
        ("freeze", "expected"),
        [
            ("A2", 'selections for pane "bottomLeft"'),
            ("B2", "the schema allows at most 4"),
        ],
    )
    def test_rejects_selections_left_behind_by_freeze_panes(
        self, frozen_source, tmp_path, freeze, expected
    ):
        out = tmp_path / f"refrozen-{freeze}.xlsx"
        workbook = openpyxl.load_workbook(frozen_source)
        workbook.active.freeze_panes = freeze
        workbook.save(out)

        result = run("validate.py", str(out))

        assert result.returncode == 1
        assert expected in result.stdout

    def test_fix_repairs_the_sheet_view_and_keeps_the_freeze(self, frozen_source, tmp_path):
        out = tmp_path / "refrozen.xlsx"
        workbook = openpyxl.load_workbook(frozen_source)
        workbook.active.freeze_panes = "B2"
        workbook.save(out)

        assert run("validate.py", str(out), "--fix").returncode == 0
        assert run("validate.py", str(out)).returncode == 0
        assert selection_panes(out) == ["topRight", "bottomLeft", "bottomRight"]

        sheet = openpyxl.load_workbook(out).active
        assert sheet.freeze_panes == "B2"
        assert sheet["A2"].value == "Alice"

    @pytest.mark.parametrize(
        ("environment", "says"),
        [
            ({"INSTRUMENT_WORK": "/work"}, "run `office recalc` on the workbook"),
            ({}, "soffice --headless --convert-to xlsx --outdir"),
        ],
    )
    def test_counts_formulas_with_no_saved_result(self, tmp_path, environment, says):
        out = tmp_path / "budget.xlsx"
        workbook = openpyxl.Workbook()
        workbook.active.append([2, 3, "=A1+B1", "=A1*B1"])
        workbook.save(out)

        env = {k: v for k, v in os.environ.items() if k != "INSTRUMENT_WORK"} | environment
        script = [sys.executable, str(SCRIPTS / "validate.py")]
        result = subprocess.run([*script, str(out)], capture_output=True, text=True, env=env)

        assert result.returncode == 0
        where = "xl/worksheets/sheet1.xml C1, xl/worksheets/sheet1.xml D1"
        assert f"Warning: 2 formulas ({where}) with no saved result, which a preview shows as empty; " in result.stdout
        assert says in result.stdout

        saved = tmp_path / "saved.xlsx"
        with zipfile.ZipFile(out) as source, zipfile.ZipFile(saved, "w") as target:
            for name in source.namelist():
                data = source.read(name)
                if name == "xl/worksheets/sheet1.xml":
                    # A result of 5, and one that is a formula's empty text.
                    data = data.replace(b"<f>A1+B1</f><v></v>", b"<f>A1+B1</f><v>5</v>")
                    data = data.replace(b'<c r="D1">', b'<c r="D1" t="str">')
                target.writestr(name, data)
        assert "no saved result" not in run("validate.py", str(saved)).stdout

    def test_counts_filled_cells_in_a_font_with_no_name(self, tmp_path):
        out = tmp_path / "unnamed.xlsx"
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        for address in ["A1", "B1", "C1"]:
            sheet[address].font = Font(bold=True)
        sheet["A1"], sheet["B1"], sheet["A2"] = "Month", "Sales", "January"
        sheet["B2"] = 5
        sheet["B2"].font = Font(name="Calibri", size=11, bold=True)
        workbook.save(out)

        result = run("validate.py", str(out))

        assert result.returncode == 0
        assert "2 cells (A1, B1) in a font with no name" in result.stdout

    @pytest.fixture
    def budget(self):
        """An inputs sheet and a budget that reads it."""
        workbook = openpyxl.Workbook()
        inputs = workbook.active
        inputs.title = "Inputs"
        for row in [["Shows", 6], ["Fee", 395], ["Hall", 220], ["Allowance", 0.08], ["Grant", 1500]]:
            inputs.append(row)
        sheet = workbook.create_sheet("Budget")
        sheet.append(["Cost", "This year", "Last year", "How"])
        sheet.append(["Rights", "=Inputs!$B$2*Inputs!$B$1", 1890, "Fee per show x shows"])
        sheet.append(["Hall", "=Inputs!$B$3*Inputs!$B$1", 1720, "Quoted Dec 8 for 6 days"])
        sheet.append(["Grant", "=Inputs!$B$5", 1000, "Board minutes 2026"])
        sheet.append(["Allowance", "=B2*Inputs!$B$4", 0, "On rights"])
        return workbook

    def warnings(self, workbook, tmp_path, *args):
        """What validate.py warns about, but for the missing results: openpyxl saves none for any formula here."""
        out = tmp_path / "book.xlsx"
        workbook.save(out)
        result = run("validate.py", str(out), "--json", *args)
        assert result.returncode == 0, result.stderr
        return [message for message in json.loads(result.stdout)["warnings"] if "no saved result" not in message]

    def test_says_nothing_about_linked_figures_and_plain_notes(self, budget, tmp_path):
        assert self.warnings(budget, tmp_path) == []

    def test_warns_about_a_number_typed_in_a_linked_column(self, budget, tmp_path):
        budget["Budget"]["B4"] = 1500

        [message] = self.warnings(budget, tmp_path)

        assert message.startswith('Sheet "Budget": B4 (1500) typed in a column that reads its numbers from "Inputs"')

    def test_leaves_a_typed_number_that_formulas_name(self, budget, tmp_path):
        """The tickets sold down the side of a what-if table are inputs of its own."""
        sheet = budget.create_sheet("What if")
        for row in [["Tickets", "Left over"], ["=Inputs!B1*100", "=A2*9"], ["=Inputs!B1*110", "=A3*9"], [700, "=A4*9"], ["=Inputs!B1*130", "=A5*9"]]:
            sheet.append(row)

        assert self.warnings(budget, tmp_path) == []

    def test_warns_about_a_number_typed_over_a_filled_formula(self, tmp_path):
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(["Price", "Count", "Total"])
        for row in range(2, 7):
            sheet.append([5, row, f"=A{row}*B{row}"])
        sheet["C4"] = 21

        [message] = self.warnings(workbook, tmp_path)

        assert "C4 (21) typed where the cells above and below share one formula" in message

    @pytest.mark.parametrize("label", ["6 shows x $395", "$395 a show", "395 x shows", "Rights, 6 at 395"])
    def test_warns_about_a_label_that_repeats_an_input(self, budget, tmp_path, label):
        budget["Budget"]["D2"] = label

        [message] = self.warnings(budget, tmp_path)

        assert f'D2 typed as text with the value of an input, e.g. "{label}"' in message

    def test_reads_a_percentage_in_a_label(self, budget, tmp_path):
        budget["Budget"]["A5"] = "Allowance (8%)"

        [message] = self.warnings(budget, tmp_path)

        assert "A5 typed as text" in message

    @pytest.mark.parametrize("label", ["Quote 395-R, Dec 6", "For the 6 shows", "In 2026", "Up from $1,890"])
    def test_leaves_other_numbers_in_a_label(self, budget, tmp_path, label):
        budget["Budget"]["D2"] = label

        assert self.warnings(budget, tmp_path) == []

    def test_warns_about_a_sheet_wider_than_its_page(self, budget, tmp_path):
        sheet = budget["Budget"]
        sheet.column_dimensions["D"].width = 80

        [message] = self.warnings(budget, tmp_path)
        assert 'Sheet "Budget": printing cuts each row at column D' in message

        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.fitToHeight = 0
        assert self.warnings(budget, tmp_path) == []

    @pytest.mark.parametrize(("rows", "spills"), [(31, False), (36, True), (55, False)])
    def test_warns_when_a_few_rows_spill_onto_another_page(self, tmp_path, rows, spills):
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        for row in range(rows):
            sheet.append([f"Item {row}", "x"])
        sheet.page_setup.orientation = "landscape"
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.fitToHeight = 0

        messages = self.warnings(workbook, tmp_path)

        assert len(messages) == spills
        if spills:
            assert "spill onto page 2 when printed; set fitToPage = True and fitToHeight = 1" in messages[0]
            sheet.page_setup.fitToHeight = 1
            assert self.warnings(workbook, tmp_path) == []

    @pytest.mark.parametrize("excel_anchor", [False, True], ids=["openpyxl's anchor", "Excel's anchor"])
    @pytest.mark.parametrize(("anchor_row", "cut"), [(15, False), (30, True), (45, False)])
    def test_warns_when_a_page_ends_inside_a_chart(self, tmp_path, anchor_row, cut, excel_anchor):
        from openpyxl.chart import BarChart, Reference
        from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, TwoCellAnchor

        workbook = openpyxl.Workbook()
        sheet = workbook.active
        for row in range(12):
            sheet.append([f"Month {row}", row * 100])
        chart = BarChart()
        chart.add_data(Reference(sheet, min_col=2, min_row=1, max_row=12))
        chart.anchor = f"A{anchor_row}"
        if excel_anchor:
            chart.anchor = TwoCellAnchor(_from=AnchorMarker(col=0, row=anchor_row - 1), to=AnchorMarker(col=8, row=anchor_row + 14))
        sheet.add_chart(chart)
        sheet.page_setup.orientation = "landscape"
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.fitToHeight = 0

        messages = [message for message in self.warnings(workbook, tmp_path) if "chart" in message]

        assert len(messages) == cut
        if cut:
            assert "the end of page 1 cuts a chart in two when printed" in messages[0]

    def test_an_edited_upload_is_warned_only_about_the_edit(self, budget, tmp_path):
        budget["Budget"]["D2"] = "6 shows x $395"
        upload = tmp_path / "upload.xlsx"
        budget.save(upload)
        budget["Budget"]["B4"] = 1500

        [message] = self.warnings(budget, tmp_path, "--original", str(upload))

        assert "B4 (1500)" in message

    def test_accepts_the_attributes_current_excel_adds(self, sample_xlsx, tmp_path):
        """Excel marks these as ones an older reader may ignore."""
        out = replace_in_sheet(
            sample_xlsx,
            tmp_path / "excel.xlsx",
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
            'mc:Ignorable="x14ac" '
            'xmlns:x14ac="http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac" '
            'x14ac:dyDescent="0.25">',
        )

        assert run("validate.py", str(out)).returncode == 0

    def test_resetting_the_view_avoids_the_problem(self, frozen_source, tmp_path):
        out = tmp_path / "reset.xlsx"
        workbook = openpyxl.load_workbook(frozen_source)
        sheet = workbook.active
        sheet.sheet_view.selection = [Selection()]
        sheet.freeze_panes = "B2"
        workbook.save(out)

        assert run("validate.py", str(out)).returncode == 0

    def test_rejects_a_color_scale_without_colors(self, tmp_path):
        out = tmp_path / "colorscale.xlsx"
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        for row in [["n"], [1], [2]]:
            sheet.append(row)
        sheet.conditional_formatting.add("A2:A3", ColorScaleRule(start_type="min", end_type="max"))
        workbook.save(out)

        result = run("validate.py", str(out))

        assert result.returncode == 1
        assert "colorScale" in result.stdout
