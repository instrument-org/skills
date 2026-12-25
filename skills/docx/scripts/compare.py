#!/usr/bin/env python3
"""List what changed in the wording between two versions of a Word document (.docx), changes nobody tracked included.

It compares every text a reader sees: paragraphs with their clause numbers,
table rows, text boxes, headers, footers, footnotes and endnotes. In a passage
that changed, [-words taken out-] and {+words put in+} are marked. It tells a
passage that only moved from one that is new, and leaves out the look: fonts,
spacing, and straight or curly quotes. Tracked insertions count as in the text
and tracked deletions as out of it.
"""

import argparse
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _read import W, blocks, outside_the_body, paragraph_text, table_rows
from _setup import missing

QUOTES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u00a0": " ", "\u2011": "-", "\u00ad": None})
NOTE_MARK = re.compile(r"\[\^e?\d+\]")
SAME_PASSAGE = 0.5  # how alike two passages are for one to be the other reworded
SAME_WHEN_MOVED = 0.8  # and when nothing around them says they belong together


class Passage(NamedTuple):
    place: str  # its clause number, or what it is
    text: str

    @property
    def key(self):
        """What has to differ for the wording to differ."""
        return NOTE_MARK.sub("", " ".join(self.text.translate(QUOTES).split()))


def body_passages(doc, numbers):
    passages, tables = [], 0
    for block in blocks(doc.element.body):
        if block.tag == f"{W}tbl":
            tables += 1
            passages += [Passage(f"Table {tables}", " | ".join(row)) for row in table_rows(block, numbers) if any(row)]
        elif (text := paragraph_text(block)).strip():
            passages.append(Passage(numbers.get(block, ""), text))
    return passages


def read(path):
    """The document's passages by part, parts compared each with its own."""
    from docx import Document

    from _numbering import paragraph_numbers

    doc = Document(path)
    numbers = paragraph_numbers(doc)
    apart = outside_the_body(doc, numbers)
    parts = {"body": body_passages(doc, numbers)}
    for name, label in (("text_boxes", "Text box"), ("headers", "Header"), ("footers", "Footer")):
        parts[name] = [Passage(label, text) for text in apart[name]]
    for name, label in (("footnotes", "Footnote"), ("endnotes", "Endnote")):
        # Word stores a note under any number and shows them counted from 1.
        parts[name] = [Passage(f"{label} {index}", text) for index, text in enumerate(apart[name].values(), start=1)]
    tracked = sum(1 for _ in doc.element.body.iter(f"{W}ins", f"{W}del", f"{W}moveTo", f"{W}moveFrom"))
    return parts, tracked


def alike(one, other):
    matcher = SequenceMatcher(None, one.key.split(), other.key.split(), autojunk=False)
    return matcher.ratio() if matcher.quick_ratio() >= SAME_PASSAGE else 0.0


def marked(before, after):
    """The newer wording with what it replaced beside it."""
    old, new = before.key.split(), after.key.split()
    out = []
    for kind, a, b, c, d in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if kind == "equal":
            out += old[a:b]
            continue
        if a < b:
            out.append(f"[-{' '.join(old[a:b])}-]")
        if c < d:
            out.append(f"{{+{' '.join(new[c:d])}+}}")
    return " ".join(out)


def pair_up(removed, added, least):
    """Match each passage taken out with the most similar one put in, closest pairs first."""
    scores = sorted(((alike(old, new), i, j) for i, old in enumerate(removed) for j, new in enumerate(added)), key=lambda each: -each[0])
    pairs, used_old, used_new = [], set(), set()
    for score, i, j in scores:
        if score < least:
            break
        if i not in used_old and j not in used_new:
            pairs.append((removed[i], added[j]))
            used_old.add(i)
            used_new.add(j)
    return pairs, [p for i, p in enumerate(removed) if i not in used_old], [p for j, p in enumerate(added) if j not in used_new]


def noted(passage):
    """The passage with each note's mark in its place, whatever number the note is stored under."""
    return " ".join(NOTE_MARK.sub("[^]", passage.text.translate(QUOTES)).split())


def compare(before, after):
    """(changed, moved, removed, added, marks, look): pairs, pairs, passages, passages, pairs whose note marks differ, and how many differ only in quotes or spacing."""
    changed, removed, added, marks, look = [], [], [], [], 0
    matcher = SequenceMatcher(None, [p.key for p in before], [p.key for p in after], autojunk=False)
    for kind, a, b, c, d in matcher.get_opcodes():
        if kind == "equal":
            for old, new in zip(before[a:b], after[c:d]):
                if noted(old) != noted(new):
                    marks.append((old, new))
                else:
                    look += NOTE_MARK.sub("", old.text) != NOTE_MARK.sub("", new.text)
            continue
        pairs, gone, new = pair_up(before[a:b], after[c:d], SAME_PASSAGE)
        changed += pairs
        removed += gone
        added += new
    moved, removed, added = pair_up(removed, added, SAME_WHEN_MOVED)
    return changed, moved, removed, added, marks, look


def placed(old, new):
    if old.place == new.place:
        return f"{new.place}: " if new.place else ""
    return f"{old.place or 'unnumbered'} -> {new.place or 'unnumbered'}: "


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("before", help="The earlier .docx, such as the one you sent")
    parser.add_argument("after", help="The later .docx, such as the one that came back")
    args = parser.parse_args()

    try:
        import docx  # noqa: F401
    except ImportError:
        sys.exit(missing("python-docx"))

    (before, _), (after, tracked) = read(args.before), read(args.after)
    changed, moved, removed, added, marks, look = [], [], [], [], [], 0
    for name in before:
        found = compare(before[name], after[name])
        for total, some in zip((changed, moved, removed, added, marks), found):
            total += some
        look += found[5]

    if not (changed or moved or removed or added):
        print("No wording differs.")
    for heading, lines in (
        ("Changed", [f"{placed(old, new)}{marked(old, new)}" for old, new in changed]),
        ("Moved", [f"{placed(old, new)}{marked(old, new)}" for old, new in moved]),
        ("Taken out", [f"{p.place + ': ' if p.place else ''}{p.key}" for p in removed]),
        ("Put in", [f"{p.place + ': ' if p.place else ''}{p.key}" for p in added]),
        ("Footnote or endnote mark moved, put in or taken out", [f"{placed(old, new)}{noted(new)}" for old, new in marks]),
    ):
        if lines:
            print(f"{heading} ({len(lines)})")
            print("\n".join(f"  {line}" for line in lines))
    if look:
        print(f"{look} more differ only in quotes, spacing or hyphens.")
    if tracked:
        print(f"{args.after} has {tracked} tracked changes; everything above differs whether or not it was tracked.")


if __name__ == "__main__":
    main()
