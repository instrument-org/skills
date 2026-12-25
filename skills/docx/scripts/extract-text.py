#!/usr/bin/env python3
"""Extract text from a Word document (.docx), with the clause and list numbers Word shows.

The body comes in order, tables in place, one row a line. Text boxes, headers,
footers, footnotes and endnotes follow under a label each. Text someone added
with tracked changes is included and text they removed is left out; stderr says
how many of each there are.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _read import W, blocks, lines_of, outside_the_body, paragraph_text, table_rows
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
    body = doc.element.body
    apart = outside_the_body(doc, numbers)

    if args.as_json:
        from docx.text.paragraph import Paragraph

        paragraphs = [
            {"style": Paragraph(p, doc).style.name, "text": text}
            | ({"number": numbers[p]} if p in numbers else {})
            for p in blocks(body)
            if p.tag == f"{W}p" and (text := paragraph_text(p)).strip()
        ]
        tables = [table_rows(t, numbers) for t in blocks(body) if t.tag == f"{W}tbl"]
        found = {name: value for name, value in apart.items() if value}
        print(json.dumps({"paragraphs": paragraphs, "tables": tables, **found}, indent=2))
    else:
        lines = lines_of(body, numbers)
        for label, name in (("Text box", "text_boxes"), ("Header", "headers"), ("Footer", "footers")):
            lines += [f"[{label}] {text}" for text in apart[name]]
        lines += [f"[^{number}]: {text}" for number, text in apart["footnotes"].items()]
        lines += [f"[^e{number}]: {text}" for number, text in apart["endnotes"].items()]
        print("\n".join(lines))

    added = sum(1 for _ in body.iter(f"{W}ins", f"{W}moveTo"))
    removed = sum(1 for _ in body.iter(f"{W}del", f"{W}moveFrom"))
    if added or removed:
        print(f"Tracked changes: {added} added (included above), {removed} removed (left out)", file=sys.stderr)


if __name__ == "__main__":
    main()
