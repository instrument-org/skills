#!/usr/bin/env python3
"""Remove words from a PDF for good, from its text and from pictures of text: scanned pages, and images on pages that have text of their own.

Finds every match in the text layer and by OCR, redacts them all, then reads the result back both ways. Writes nothing, and exits 1, when a term matches nowhere or any match is left.
"""

import argparse
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing

PATTERNS = ("email", "phone", "card", "iban", "date", "url")
# How far a box around a word read by OCR reaches past it, as a share of its
# height, and at least, in points. OCR's boxes touch the letters' edges.
PAD = 0.12
LEAST_PAD = 1.0
# Areas in one command: Windows takes at most 32,767 characters.
AREAS_AT_ONCE = 400
# A box drawn over one word can change how OCR reads the words beside it, so
# what the check finds is redacted too, this many times at most.
ROUNDS = 4
SAME = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "‐": "-", "‑": "-", "–": "-", "—": "-"})


class DarklineError(Exception):
    pass


def darkline(*args):
    program = shutil.which("darkline")
    if not program:
        sys.exit(missing("darkline"))
    result = subprocess.run([program, *args, "--json", "-q"], capture_output=True, encoding="utf-8")
    records = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    if result.returncode:
        said = [*records, *(json.loads(line) for line in result.stderr.splitlines() if line.startswith("{"))]
        error = next((r["error"] for r in said if "error" in r), {})
        raise DarklineError(error.get("message") or result.stderr.strip() or f"darkline {args[0]} failed")
    return records


class Term:
    """One thing to redact: the flag it came with and its value."""

    def __init__(self, flag, value):
        self.flag, self.value = flag, value
        self.regex = None
        if flag == "--regex":
            try:
                self.regex = re.compile(value.translate(SAME), re.IGNORECASE)
            except re.error as error:
                sys.exit(f"--regex {value!r} cannot be searched for in pictures: {error}")

    def __str__(self):
        return f"pattern {self.value}" if self.flag == "--pattern" else f'"{self.value}"'

    def find_args(self):
        return {"--text": [self.value], "--regex": ["--regex", self.value], "--pattern": ["--pattern", self.value]}[self.flag]


def normal(text):
    return unicodedata.normalize("NFKC", text).translate(SAME)


class ReadPage:
    """A page as OCR read it: its words, and the ways their text may have been meant."""

    def __init__(self, record):
        self.number = record["page"]
        self.width, self.height = record["width"], record["height"]
        self.lines = []
        self.boxes = []
        words = []
        for line in record["lines"]:
            ids = []
            for word in line["words"]:
                if not word["text"].strip():
                    continue
                xs, ys = zip(*word["quad"])
                ids.append(len(words))
                words.append(normal(word["text"]))
                self.boxes.append((min(xs), min(ys), max(xs), max(ys)))
            self.lines.append([(i, words[i]) for i in ids])
        # As printed, and with a word broken over two lines made whole.
        self.readings = [self.reading(False), self.reading(True)]

    def reading(self, join_broken):
        """The page's characters, each with the word it is in (None for a space)."""
        chars = []
        for line in self.lines:
            for i, word in line:
                broken = join_broken and (i, word) == line[-1] and len(word) > 1 and word.endswith("-")
                chars += [(c, i) for c in (word[:-1] if broken else word)]
                if not broken:
                    chars.append((" ", None))
        return chars

    def search_text(self, value):
        """The words of each place a text stands, whatever spaces OCR put in or left out.

        A space the text does not have must be a word OCR split, so such a match
        has to begin and end where words do: "Ann" is not in "can not".
        """
        parts = normal(value).casefold().split()
        wanted = "".join(parts)
        found = set()
        for chars in self.readings:
            page, owners, spaced = [], [], set()
            for c, owner in chars:
                if owner is None:
                    spaced.add(len(page))
                    continue
                for folded in c.casefold():
                    page.append(folded)
                    owners.append(owner)
            joined = "".join(page)
            breaks, at = set(), 0
            for part in parts:
                at += len(part)
                breaks.add(at)
            start = joined.find(wanted)
            while start >= 0:
                end = start + len(wanted)
                split = any(start < s < end and s - start not in breaks for s in spaced)
                starts_word = start == 0 or start in spaced or not joined[start - 1].isalnum()
                ends_word = end == len(joined) or end in spaced or not joined[end].isalnum()
                if not split or (starts_word and ends_word):
                    found.add(tuple(sorted(set(owners[start:end]))))
                start = joined.find(wanted, start + 1)
        return found

    def search_regex(self, regex):
        found = set()
        for chars in self.readings:
            # OCR often puts a space beside a hyphen, a dot, a slash or an @.
            closed = [
                pair
                for i, pair in enumerate(chars)
                if pair[1] is not None
                or not (i and chars[i - 1][0] in "-./@" or i + 1 < len(chars) and chars[i + 1][0] in "-./@")
            ]
            for reading in (chars, closed):
                for match in regex.finditer("".join(c for c, _ in reading)):
                    ids = {owner for _, owner in reading[match.start() : match.end()]} - {None}
                    if ids:
                        found.add(tuple(sorted(ids)))
        return found

    def area(self, i):
        x0, y0, x1, y1 = self.boxes[i]
        pad = max(LEAST_PAD, PAD * min(x1 - x0, y1 - y0))
        x0, y0 = max(0, x0 - pad), max(0, y0 - pad)
        return f"{self.number}:{x0:.1f},{y0:.1f},{x1 + pad - x0:.1f},{y1 + pad - y0:.1f}"


def search_pattern(pages, kind):
    """The words of each match of a kind of text, by page, as darkline finds and checks them.

    Its patterns search PDFs only, so what OCR read is set out in one, each word
    at a place of its own.
    """
    try:
        from reportlab.pdfbase.pdfmetrics import stringWidth
        from reportlab.pdfgen import canvas
    except ImportError:
        sys.exit(missing("reportlab"))
    size, gap, leading = 10, 2.78, 14
    places = []
    buffer = io.BytesIO()
    sheet = canvas.Canvas(buffer)
    for page in pages:
        height = leading * (len(page.lines) + 2)
        sheet.setPageSize((20000, height))
        sheet.setFont("Helvetica", size)
        spots = {}
        for row, line in enumerate(page.lines, 1):
            x = 10
            for i, word in line:
                if word[0] in "@" or (x > 10 and previous[-1] in "@"):
                    x -= gap
                sheet.drawString(x, height - leading * row, word)
                end = x + stringWidth(word, "Helvetica", size)
                spots[i] = (x, end, leading * row)
                x, previous = end + gap, word
        places.append(spots)
        sheet.showPage()
    sheet.save()
    found = [set() for _ in pages]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "read.pdf"
        path.write_bytes(buffer.getvalue())
        for match in find(path, ["--pattern", kind]):
            index = match["page"] - 1
            ids = {
                i
                for i, (left, right, base) in places[index].items()
                for x0, y0, x1, y1 in match["rects"]
                if y0 < base - 2 < y1 and min(right, x1) - max(left, x0) > 0.5
            }
            if ids:
                found[index].add(tuple(sorted(ids)))
    return found


def find(path, args):
    [record] = darkline("find", str(path), *args, "--detail", "ids", "--max", "1000000")
    return record["matches"]


def read_pictures(path, numbers):
    if not numbers:
        return []
    return [ReadPage(r) for r in darkline("ocr", str(path), "--force", "-p", ",".join(map(str, numbers)))]


def within(box, rects):
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in rects)


def search(path, terms, picture_pages, repeated):
    """How often each term matches on each page, and the areas that cover the matches in pictures."""
    pages = read_pictures(path, picture_pages)
    pictures = {}
    if pages:
        for placed in darkline("images", str(path))[0]["placements"]:
            pictures.setdefault(placed["page"], []).append(placed["bbox"])
    counts = {term: Counter() for term in terms}
    areas = {}
    for term in terms:
        texts = {}
        for match in find(path, term.find_args()):
            counts[term][match["page"]] += 1
            texts.setdefault(match["page"], []).extend(match["rects"])
            if match["page"] in repeated:
                areas.update((area_spec(match["page"], rect), True) for rect in match["rects"])
        if term.flag == "--pattern":
            found = search_pattern(pages, term.value) if pages else []
        elif term.regex:
            found = [page.search_regex(term.regex) for page in pages]
        else:
            found = [page.search_text(term.value) for page in pages]
        for page, matches in zip(pages, found):
            for ids in matches:
                # OCR reads the text layer's own words too. Over a picture they
                # are a scan's hidden text, which may not lie just where the ink does.
                in_text = all(within(page.boxes[i], texts.get(page.number, [])) for i in ids)
                if not in_text:
                    counts[term][page.number] += 1
                for i in ids:
                    if not in_text or within(page.boxes[i], pictures.get(page.number, [])):
                        areas[page.area(i)] = True
    return counts, list(areas), pages


def repeated_pictures(path):
    """Where each picture that a page shows more than once is shown, by page: a list of places per picture."""
    places = {}
    for placed in darkline("images", str(path))[0]["placements"]:
        spots = places.setdefault(placed["page"], {}).setdefault(placed["image"], [])
        if placed["bbox"] not in spots:
            spots.append(placed["bbox"])
    repeated = {page: [spots for spots in pictures.values() if len(spots) > 1] for page, pictures in places.items()}
    return {page: pictures for page, pictures in repeated.items() if pictures}


def overlap(a, b):
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return (x0, y0, x1, y1) if x0 < x1 and y0 < y1 else None


def one_copy_at_a_time(page, specs, pictures):
    """All the areas whole, which also takes the page's matching text, then batches that each touch one copy of a repeated picture."""
    boxes = []
    for spec in specs:
        x, y, w, h = map(float, spec.split(":")[1].split(","))
        boxes.append((x, y, x + w, y + h))
    batches = []
    for spots in pictures:
        for i, spot in enumerate(spots):
            parts = [part for box in boxes if (part := overlap(box, spot))]
            if any(overlap(part, other) for part in parts for other in spots[:i]):
                raise DarklineError(f"page {page} shows one picture twice, each partly over the other, and an area covers both")
            batches.append([area_spec(page, part) for part in parts])
    return [specs, *(batch for batch in batches if batch)]


def area_spec(page, box):
    x0, y0, x1, y1 = box
    return f"{page}:{x0:.2f},{y0:.2f},{x1 - x0:.2f},{y1 - y0:.2f}"


def redact(source, target, terms, counts, areas, with_images, repeated):
    """Redact the terms in the text layer and in what the file hides, and the areas.

    A page with images goes in a command of its own: darkline blacks out, in
    every image a command redacts, the areas of all the command's pages. A
    picture a page shows more than once takes a command for each copy: darkline
    changes its pixels under one copy only, and draws a box over the others.
    """
    named = [part for term in terms for part in (term.flag, term.value)]
    boxes = {}
    for spec in areas:
        boxes.setdefault(page_of(spec), []).append(spec)
    pages = sorted({n for count in counts.values() for n in count} | set(boxes))
    plain = [n for n in pages if n not in with_images]
    step = 0
    for group in [plain, *([n] for n in pages if n in with_images)]:
        specs = [spec for n in group for spec in boxes.get(n, [])]
        batches = [specs] if group else []
        if specs and len(group) == 1 and group[0] in repeated:
            batches = one_copy_at_a_time(group[0], specs, repeated[group[0]])
        for batch in [batch[i : i + AREAS_AT_ONCE] for batch in batches for i in range(0, max(len(batch), 1), AREAS_AT_ONCE)]:
            step += 1
            output = target.with_name(f"{target.stem}-{step}.pdf")
            flags = [part for spec in batch for part in ("--area", spec)]
            [record] = darkline(
                "redact", str(source), "-p", ",".join(map(str, group)), *named, *flags, "--remove-hidden", "-o", str(output)
            )
            if not record["details"]["verification"]["verified"]:
                raise DarklineError("darkline found text left under a box")
            source = output
    source.replace(target)


def page_of(spec):
    return int(spec.split(":")[0])


def listed(numbers):
    """Page numbers as ranges: 1-4, 7."""
    runs = []
    for n in sorted(numbers):
        if runs and runs[-1][1] == n - 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in runs)


def on_pages(numbers):
    return f"page{'s' if len(numbers) > 1 else ''} {listed(numbers)}"


def run(args, terms):
    [info] = darkline("info", str(args.input))
    pictured = [p["page"] for p in info["pages"] if p["kind"] != "empty" and (p["images"] or not p["has_text"])]
    read = [] if args.no_ocr or not terms else pictured
    with_images = {p["page"] for p in info["pages"] if p["images"]}
    repeated = repeated_pictures(args.input) if with_images else {}
    try:
        found, areas, pages = search(args.input, terms, read, repeated)
    except DarklineError as error:
        if "OCR" not in str(error):
            raise
        sys.exit(
            f"Nothing written: there are pictures on {on_pages(pictured)} and nothing here to read them with ({error}). "
            "Render those pages and look; then run this again with --no-ocr, and --area for each thing to cover in them."
        )

    counts = {term: Counter(found[term]) for term in terms}
    unmatched = [term for term in terms if not counts[term]]
    if unmatched:
        for term in terms:
            print(f"{term}: {sum(counts[term].values())} found", file=sys.stderr)
        where = " in the text"
        if read:
            where += f" or in the pictures on {on_pages(read)}, where OCR may have misread it: render them and look, and cover it with --area"
        elif pictured:
            where += f"; the pictures on {on_pages(pictured)} were not read"
        sys.exit(f"Nothing written: no match for {', '.join(map(str, unmatched))}{where}.")

    with tempfile.TemporaryDirectory() as folder:
        source, areas = args.input, [*args.area, *areas]
        for attempt in range(ROUNDS):
            result = Path(folder) / f"redacted-{attempt}.pdf"
            redact(source, result, terms, found, areas, with_images, repeated)
            found, areas, _ = search(result, terms, read, repeated)
            if not any(found.values()):
                break
            source = result
            for term in terms:
                counts[term].update(found[term])
        else:
            names = ", ".join(f"{term} on {on_pages(found[term])}" for term in terms if found[term])
            sys.exit(f"Nothing written: still readable after redacting: {names}. Cover it with --area.")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(result, args.output)

    print(f"Wrote {args.output}")
    for term in terms:
        by_page = ", ".join(f"page {n}: {count}" for n, count in sorted(counts[term].items()))
        print(f"{term}: {sum(counts[term].values())} removed ({by_page})")
    if args.area:
        print(f"areas: {len(args.area)} covered ({on_pages({page_of(spec) for spec in args.area})})")
    if terms:
        print(f"Read back: none left in the text{' or in the pictures' if read else ''}.")
    if read:
        print(f"Read by OCR, which can miss or misread a word, so render and look at them: {on_pages(read)}.")
        wordless = [page.number for page in pages if not page.boxes]
        if wordless:
            print(f"No words could be read on {on_pages(wordless)}. If one holds writing, cover it with --area.")
    elif terms and pictured:
        print(f"Pictures not read: {on_pages(pictured)}. Render and look at them.")


def area(value):
    if not re.fullmatch(r"\d+:\d+(\.\d+)?(,\d+(\.\d+)?){3}", value):
        raise argparse.ArgumentTypeError(f"{value!r} is not PAGE:x,y,w,h")
    return value


def filled(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("nothing to look for")
    return value


def main():
    parser = argparse.ArgumentParser(
        description="Remove words from a PDF for good, in its text and in pictures of text (scanned pages, images), and read the result back to prove it. "
        "Writes nothing and exits 1 when a term matches nowhere."
    )
    parser.add_argument("input", type=Path, help="PDF file to redact")
    parser.add_argument("--text", action="append", default=[], type=filled, help="Text to remove wherever it stands, in any case and spacing; repeat for more")
    parser.add_argument("--regex", action="append", default=[], type=filled, help=r"Regular expression to remove every match of, in any case, e.g. '\d{3}-\d{2}-\d{4}'; repeat")
    parser.add_argument("--pattern", action="append", default=[], choices=PATTERNS, help="Kind of text to remove, each match checked; repeat")
    parser.add_argument("--area", action="append", default=[], type=area, metavar="PAGE:x,y,w,h", help="Area to remove everything under, in points from the page's top-left; repeat")
    parser.add_argument("--no-ocr", action="store_true", help="Leave pictures unread, where there is no OCR engine; names the pages that hold them")
    parser.add_argument("--output", required=True, type=Path, help="PDF file to write")
    args = parser.parse_args()

    terms = [Term(f"--{flag}", value) for flag in ("text", "regex", "pattern") for value in dict.fromkeys(getattr(args, flag))]
    if not terms and not args.area:
        parser.error("name something to remove: --text, --regex, --pattern or --area")
    if not args.input.is_file():
        sys.exit(f"File not found: {args.input}")
    if args.output.exists() and args.output.samefile(args.input):
        sys.exit("--output is the input file. Name another, so the original is kept.")
    try:
        run(args, terms)
    except DarklineError as error:
        sys.exit(f"Nothing written: {error}")


if __name__ == "__main__":
    main()
