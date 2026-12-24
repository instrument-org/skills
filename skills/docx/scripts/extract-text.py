#!/usr/bin/env python3
"""Extract text from a Word document (.docx), with the clause and list numbers Word shows."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing


def main():
    parser = argparse.ArgumentParser(description="Extract text from a .docx file")
    parser.add_argument("input", help="Input .docx file")
    parser.add_argument("--json", action="store_true", dest="as_json",
                        help="Output structured JSON with paragraphs and styles")
    parser.add_argument("--include-tables", action="store_true",
                        help="Include table cell text (default: included)")
    args = parser.parse_args()

    try:
        from docx import Document
    except ImportError:
        sys.exit(missing("python-docx"))

    from _numbering import paragraph_numbers

    doc = Document(args.input)
    numbers = paragraph_numbers(doc)

    if args.as_json:
        paragraphs = [
            {"style": p.style.name, "text": p.text}
            | ({"number": numbers[p._p]} if p._p in numbers else {})
            for p in doc.paragraphs
            if p.text.strip()
        ]
        tables = []
        for table in doc.tables:
            rows = [[cell.text for cell in row.cells] for row in table.rows]
            tables.append(rows)
        print(json.dumps({"paragraphs": paragraphs, "tables": tables}, indent=2))
    else:
        lines = [
            f"{numbers[p._p]} {p.text}" if p._p in numbers else p.text
            for p in doc.paragraphs
            if p.text.strip()
        ]
        for table in doc.tables:
            for row in table.rows:
                lines.append("\t".join(cell.text for cell in row.cells))
        print("\n".join(lines))


if __name__ == "__main__":
    main()
