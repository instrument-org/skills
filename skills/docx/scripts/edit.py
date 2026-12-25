#!/usr/bin/env python3
"""Edit an existing Word document: add content, modify paragraphs, or do find-and-replace.

Examples:
  # Append a paragraph
  python scripts/edit.py doc.docx --append "New paragraph text" [--style "Normal"] --output edited.docx

  # Find and replace text
  python scripts/edit.py doc.docx --find "old text" --replace "new text" --output edited.docx

  # Add a heading
  python scripts/edit.py doc.docx --append "Section Title" --heading 2 --output edited.docx

  # Add a table from JSON
  python scripts/edit.py doc.docx --add-table '[["Name","Age"],["Alice",30]]' --output edited.docx
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _output import output_path
from _setup import missing

try:
    from docx import Document
    from docx.oxml import OxmlElement
except ImportError:
    sys.exit(missing("python-docx"))

from _text import elsewhere, is_copy, iter_paragraphs, left_message, visible_runs  # noqa: E402


def replace_text(paragraph, find: str, replacement: str):
    """Replace text in a paragraph, including matches spanning formatting runs, and leave the pictures beside it."""
    count = search_from = 0
    while True:
        # The elements Run.text reads. Setting Run.text would drop everything else in the run.
        pieces = [
            piece
            for run in visible_runs(paragraph._p)
            for piece in run.xpath("w:br | w:cr | w:noBreakHyphen | w:ptab | w:t | w:tab")
        ]
        start = "".join(map(str, pieces)).find(find, search_from)
        if start == -1:
            return count
        end = start + len(find)
        offset = 0
        added = replacement
        for piece in pieces:
            text = str(piece)
            first, last = max(start - offset, 0), min(end - offset, len(text))
            offset += len(text)
            if first < last:
                changed = OxmlElement("w:r")
                changed.text = text[:first] + added + text[last:]
                for part in list(changed):
                    piece.addprevious(part)
                piece.getparent().remove(piece)
                added = ""
        count += 1
        search_from = start + len(replacement)


def main():
    parser = argparse.ArgumentParser(description="Edit a Word document")
    parser.add_argument("input", help="Input .docx file")
    parser.add_argument("--output", help="Output .docx path")
    parser.add_argument("--overwrite", action="store_true", help="Save over the input")
    parser.add_argument("--append", help="Text to append as a new paragraph")
    parser.add_argument("--style", default="Normal", help="Paragraph style for --append")
    parser.add_argument("--heading", choices=range(1, 7), type=int, metavar="LEVEL",
                        help="Append as heading at this level (1-6)")
    parser.add_argument("--find", help="Text to find")
    parser.add_argument("--replace", help="Replacement text for --find")
    parser.add_argument("--add-table", metavar="JSON",
                        help="Append a table from a JSON array of row arrays")
    args = parser.parse_args()
    if (args.find is None) != (args.replace is None):
        parser.error("--find and --replace must be supplied together")
    if args.find == "":
        parser.error("--find must not be empty")
    if args.find is None and not args.append and not args.add_table:
        parser.error("nothing to do: give --find and --replace, --append or --add-table")

    doc = Document(args.input)

    if args.find is not None:
        left = elsewhere(doc, args.find)
        if left:
            print(left_message(args.find, left), file=sys.stderr)
        # A text box is kept twice, and counts once.
        changed = [(para, replace_text(para, args.find, args.replace)) for para in iter_paragraphs(doc)]
        count = sum(hits for para, hits in changed if not is_copy(para._p))
        if count == 0:
            sys.exit(f"Nothing was saved: no match for {args.find!r}.")

    if args.append:
        if args.heading:
            doc.add_heading(args.append, level=args.heading)
        else:
            doc.add_paragraph(args.append, style=args.style)

    if args.add_table:
        rows = json.loads(args.add_table)
        if rows:
            table = doc.add_table(rows=len(rows), cols=len(rows[0]))
            table.style = "Table Grid"
            for r_idx, row in enumerate(rows):
                for c_idx, value in enumerate(row):
                    table.cell(r_idx, c_idx).text = str(value)

    output = output_path(args.output, args.input, args.overwrite)
    doc.save(output)
    if args.find is not None:
        print(f"Replaced: {count}")
    print(f"Saved: {output}")


if __name__ == "__main__":
    main()
