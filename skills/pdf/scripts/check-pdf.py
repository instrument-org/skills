#!/usr/bin/env python3
"""Check a finished PDF for defects that are easy to miss in a render: lines printed over each other, text off the page, type too small to read, the wrong page count, a stranded last page, and a one-page document that stops partway down.

Prints a summary line, then one `FAIL rule: where: measurement -> fix` line per problem, or `pass`. Exits 1 when anything failed.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing

# A line's glyphs rise about this share of its font size above the baseline,
# and fall about this share below it.
ASCENT = 0.70
DESCENT = 0.18
# Lines that share less horizontal run than this, in points, are side by side
# (a label column and its content), not stacked.
MIN_SHARED_RUN = 6
SMALLEST_TYPE = 6.0
# Running headers and footers sit in this band at the top and bottom of a
# page and do not count toward where the content starts or ends.
RUNNING_BAND = 54
# Pictures count as content too. They are looked for in a small render, in the
# middle share of the page's width, so a page border or a tinted sheet, which
# is the same all the way across, does not count. Nor does a sidebar or a rule
# that carries on down beside the end of the text, or a mark narrower than
# PICTURE_WIDTH pixels.
PICTURE_DPI = 36
PICTURE_WIDTH = 3
PICTURE_SPAN = (0.2, 0.8)
PICTURE_CONTRAST = 16
# A one-page document whose content ends above this share of the page height
# stops partway down; a last page whose content ends above STRANDED holds a
# few stranded lines.
ONE_PAGE_FILL = 0.70
STRANDED = 0.20


def darkline(*args):
    program = shutil.which("darkline")
    if not program:
        sys.exit(missing("darkline"))
    result = subprocess.run([program, *args, "--json", "-q"], capture_output=True, text=True)
    if result.returncode:
        sys.exit((result.stderr or result.stdout).strip() or f"darkline {args[0]} failed")
    return [json.loads(line) for line in result.stdout.splitlines() if line.strip()]


def inside(char, box):
    x0, y0, x1, y1 = box
    left, top, right, bottom = char["bbox"]
    return x0 - 0.5 <= (left + right) / 2 <= x1 + 0.5 and y0 - 0.5 <= (top + bottom) / 2 <= y1 + 0.5


def baseline(bottom, size):
    # darkline's glyph boxes run from 0.88 of the size above the baseline to 0.22 below it.
    return bottom - 0.22 * size


def line_pieces(words, chars):
    """The stretches of a line set in one size on one baseline with no wide gap.

    darkline reads a table row as one line, so a small note and the larger
    figure in the next column come joined, on baselines of their own.
    """
    pieces = []
    for word in words:
        (x0, y0), (x1, y1) = word["quad"][0], word["quad"][2]
        size = max((c["size"] for c in chars if inside(c, (x0, y0, x1, y1))), default=y1 - y0)
        base = baseline(y1, size)
        last = pieces[-1] if pieces else None
        if (
            last
            and abs(size - last["size"]) < 0.5
            and abs(base - last["baseline"]) < 1
            and abs(x0 - last["x1"]) < size
        ):
            last["x1"] = max(last["x1"], x1)
            last["text"] += f" {word['text']}"
        else:
            pieces.append({"x0": x0, "x1": x1, "baseline": base, "size": size, "text": word["text"]})
    return pieces


def page_lines(text_page, chars_page):
    """The page's horizontal lines of text, each with its box, largest type size and pieces."""
    chars = [c for c in chars_page["chars"] if c["c"].strip()]
    lines = []
    for line in text_page.get("lines", []):
        words = [w for w in line.get("words", []) if w["text"].strip()]
        if not words:
            continue
        (ax, ay), (bx, by) = words[0]["quad"][0], words[0]["quad"][1]
        # Rotated text (a chart's axis title) has no baseline to compare.
        if abs(by - ay) > 0.01 * max(abs(bx - ax), 1):
            continue
        x0, y0, x1, y1 = line["bbox"]
        within = [c for c in chars if inside(c, line["bbox"])]
        lines.append(
            {
                "x0": x0,
                "x1": x1,
                "y0": y0,
                "y1": y1,
                "size": max((c["size"] for c in within), default=y1 - y0),
                "pieces": line_pieces(words, within),
                "text": line["text"].strip(),
            }
        )
    return lines


def printed_over(a, b):
    """The upper and lower of two pieces when the lower one's letters reach into the upper's, else None."""
    if min(a["x1"], b["x1"]) - max(a["x0"], b["x0"]) < MIN_SHARED_RUN:
        return None
    upper, lower = (a, b) if a["baseline"] <= b["baseline"] else (b, a)
    gap = lower["baseline"] - upper["baseline"]
    return (upper, lower) if gap < ASCENT * lower["size"] + DESCENT * upper["size"] else None


def overlaps(lines):
    """For each pair of lines that print over each other, the first two pieces that do."""
    pairs = []
    for i, a in enumerate(lines):
        for b in lines[i + 1 :]:
            if b["y0"] > a["y1"] or a["y0"] > b["y1"]:
                continue
            found = (printed_over(p, q) for p in a["pieces"] for q in b["pieces"])
            pair = next(filter(None, found), None)
            if pair:
                pairs.append(pair)
    return pairs


def picture_bottom(path, number, text_bottom):
    """How far down the page a picture reaches below the text, as a share of its height, running footer aside; `text_bottom` when there is none."""
    try:
        from PIL import Image
    except ImportError:
        sys.exit(missing("Pillow"))
    with tempfile.TemporaryDirectory() as folder:
        render = Path(folder) / "page.png"
        darkline("render", path, "-p", str(number), "--dpi", str(PICTURE_DPI), "-o", str(render))
        with Image.open(render) as image:
            page = image.convert("L")
    left, right = (round(share * page.width) for share in PICTURE_SPAN)
    top = round(text_bottom * page.height) + 2
    end = page.height - round(RUNNING_BAND * PICTURE_DPI / 72)
    if top >= end:
        return text_bottom
    rows = [page.crop((left, y, right, y + 1)).tobytes() for y in range(top, end)]
    paper = Counter(b"".join(rows)).most_common(1)[0][0]
    # Columns still showing the sidebar or rule they held where the text ended.
    bands = {x for x, value in enumerate(rows[0]) if abs(value - paper) > PICTURE_CONTRAST}
    bottom = text_bottom
    for y, row in enumerate(rows, top + 1):
        beside = [value for x, value in enumerate(row) if x not in bands]
        drawn = sum(abs(value - paper) > PICTURE_CONTRAST for value in beside)
        if drawn >= PICTURE_WIDTH and max(beside) - min(beside) > PICTURE_CONTRAST:
            bottom = y / page.height
        # After the row is judged, so the blurred last row of a band is not taken for a picture.
        bands = {x for x in bands if abs(row[x] - rows[0][x]) <= PICTURE_CONTRAST}
    return bottom


def quote(text):
    return repr(text[:32])


def check(path, expected_pages=None):
    [info] = darkline("info", path)
    pages = info["pages"]
    texts = darkline("text", path, "--detail", "words")
    chars = darkline("chars", path)
    fails = []
    producer = info.get("producer") or "unknown"
    summary = (
        f"{path}: {len(pages)} page{'s' if len(pages) != 1 else ''}, "
        f"{pages[0]['width'] / 72:.2f} x {pages[0]['height'] / 72:.2f} in, made by {producer}"
    )

    if expected_pages is not None and len(pages) != expected_pages:
        fails.append(
            f"FAIL page-count: document: {len(pages)} pages, asked for {expected_pages} "
            "-> cut or tighten copy and spacing first, type size last"
        )

    smallest = None
    last_bottom = 0.0
    for number, (page, text_page, chars_page) in enumerate(zip(pages, texts, chars), 1):
        width, height = page["width"], page["height"]
        lines = page_lines(text_page, chars_page)
        where = f"page {number}"
        if page["kind"] == "empty":
            fails.append(f"FAIL blank-page: {where}: nothing on it -> remove the break or the empty trailing content that made it")
            continue

        pairs = overlaps(lines)
        if pairs:
            upper, lower = pairs[0]
            fails.append(
                f"FAIL overlap: {where}: {len(pairs)} pair{'s' if len(pairs) > 1 else ''} of lines print over each other, "
                f"e.g. {quote(upper['text'])} / {quote(lower['text'])} -> let the layout flow: no fixed heights or hand-set "
                "y positions; in ReportLab use Platypus flowables, not canvas drawString arithmetic"
            )

        off = [l for l in lines if l["x0"] < -1 or l["y0"] < -1 or l["x1"] > width + 1 or l["y1"] > height + 1]
        if off:
            fails.append(f"FAIL off-page: {where}: {len(off)} line{'s' if len(off) > 1 else ''} run off the page, e.g. {quote(off[0]['text'])} -> narrow or wrap it inside the margins")

        for line in lines:
            if smallest is None or line["size"] < smallest[0]:
                smallest = (line["size"], number, line["text"])

        body = [l for l in lines if RUNNING_BAND < l["y0"] and l["y1"] < height - RUNNING_BAND]
        last_bottom = max((l["y1"] for l in body), default=0.0) / height

    if smallest and smallest[0] < SMALLEST_TYPE:
        fails.append(f"FAIL tiny-type: page {smallest[1]}: {smallest[0]:.1f}pt, e.g. {quote(smallest[2])} -> nothing a reader needs below {SMALLEST_TYPE:.0f}pt")

    stranded = len(pages) > 1 and 0 < last_bottom < STRANDED
    stops_early = expected_pages == len(pages) == 1 and 0 < last_bottom < ONE_PAGE_FILL
    if stranded or stops_early:
        last_bottom = picture_bottom(path, len(pages), last_bottom)

    if stranded and last_bottom < STRANDED:
        fails.append(
            f"FAIL stranded: page {len(pages)}: content ends {last_bottom:.0%} of the way down -> pull it back onto the page before "
            "or give the last page enough to stand on its own"
        )

    if stops_early and last_bottom < ONE_PAGE_FILL:
        fails.append(
            f"FAIL empty-band: page 1: content ends {last_bottom:.0%} of the way down -> a one-page document fills its page: "
            "larger type, more space between sections, or a layout that uses the width (a letter may end where its words do: check it again without --pages)"
        )

    return summary, fails


def main():
    parser = argparse.ArgumentParser(
        description="Check a finished PDF for overlapping lines, text off the page, tiny type, the wrong page count, a stranded last page, and a one-pager that stops partway down"
    )
    parser.add_argument("input", help="PDF file to check")
    parser.add_argument("--pages", type=int, help="Page count the request asked for, e.g. 1 for a one-pager; also checks that a one-page document fills its page")
    args = parser.parse_args()

    summary, fails = check(args.input, args.pages)
    print(summary)
    for line in fails:
        print(line)
    if not fails:
        print("pass")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
