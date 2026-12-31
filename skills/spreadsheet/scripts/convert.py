#!/usr/bin/env python3
"""Convert between spreadsheet formats: CSV, TSV, XLSX, and Parquet."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _delimited import read_frame
from _setup import missing, numbers_bridge

INPUT_FORMATS = ".csv, .tsv, .xlsx, .xlsm, or .parquet"
OUTPUT_FORMATS = ".csv, .tsv, .xlsx, or .parquet"


def unsupported(ext: str, formats: str) -> str:
    if ext in (".numbers", ".xls"):
        return numbers_bridge()
    return (
        f"Unsupported format: {ext or '(no extension)'}. Expected {formats}. "
        "Handle any other format with pandas directly."
    )


def store_formula_like_values_as_text(output: str, dataframe):
    from openpyxl import load_workbook

    workbook = load_workbook(output)
    sheet = workbook.active
    for row_index, row in enumerate(dataframe.itertuples(index=False, name=None), start=2):
        for column_index, value in enumerate(row, start=1):
            if isinstance(value, str) and value.startswith("="):
                cell = sheet.cell(row=row_index, column=column_index)
                cell.value = value
                cell.data_type = "s"
    workbook.save(output)


def main():
    parser = argparse.ArgumentParser(description="Convert spreadsheet formats")
    parser.add_argument("input", help="Input file (.csv, .tsv, .xlsx, .xlsm, .parquet)")
    parser.add_argument("--output", required=True, help="Output file (.csv, .tsv, .xlsx, .parquet)")
    parser.add_argument("--sheet", help="Source sheet name (for multi-sheet XLSX input)")
    args = parser.parse_args()

    src = Path(args.input).suffix.lower()
    dst = Path(args.output).suffix.lower()

    try:
        import pandas as pd
    except ImportError:
        sys.exit(missing("pandas"))

    if src in (".xlsx", ".xlsm"):
        df = pd.read_excel(args.input, sheet_name=args.sheet or 0)
    elif src == ".parquet":
        try:
            df = pd.read_parquet(args.input)
        except ImportError:
            sys.exit(missing("pyarrow"))
    elif src in (".csv", ".tsv"):
        df = read_frame(args.input, as_text=dst in (".csv", ".tsv"))
    else:
        # Refusing an unrecognized extension keeps a binary format from parsing
        # into garbage rows.
        sys.exit(unsupported(src, INPUT_FORMATS))

    if dst not in (".xlsx", ".parquet", ".tsv", ".csv"):
        sys.exit(unsupported(dst, OUTPUT_FORMATS))
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    if dst == ".xlsx":
        df.to_excel(args.output, index=False)
        store_formula_like_values_as_text(args.output, df)
    elif dst == ".parquet":
        try:
            df.to_parquet(args.output, index=False)
        except ImportError:
            sys.exit(missing("pyarrow"))
    elif dst == ".tsv":
        df.to_csv(args.output, sep="\t", index=False)
    else:
        df.to_csv(args.output, index=False)

    print(f"Converted {len(df)} rows: {args.input} -> {args.output}")


if __name__ == "__main__":
    main()
