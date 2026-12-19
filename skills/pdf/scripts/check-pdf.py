#!/usr/bin/env python3
"""Check a finished PDF for defects that are easy to miss in a render: lines printed over each other, text off the page, type too small to read, the wrong page count, a stranded last page, and a one-page document that stops partway down.

Prints a summary line, then one `FAIL rule: where: measurement -> fix` line per problem, or `pass`. Exits 1 when anything failed.
"""

import argparse
import json
import shutil
import subprocess
import sys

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
# A one-page document whose content ends above this share of the page height
# stops partway down; a last page whose content ends above STRANDED holds a
# few stranded lines.
ONE_PAGE_FILL = 0.70
STRANDED = 0.20


def darkline(*args):
    program = shutil.which("darkline")
    if not program:
        sys.exit("darkline is not installed yet. Run `darkline --version` in the shell once to install it, then run this again.")
    result = subprocess.run([program, *args, "--json", "-q"], capture_output=True, text=True)
    if result.returncode:
        sys.exit((result.stderr or result.stdout).strip() or f"darkline {args[0]} failed")
    return [json.loads(line) for line in result.stdout.splitlines() if line.strip()]


def page_lines(text_page, chars_page):
    """The page's horizontal lines of text, each with its box, baseline and largest type size."""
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
        sizes = [
            c["size"]
            for c in chars
            if x0 - 0.5 <= (c["bbox"][0] + c["bbox"][2]) / 2 <= x1 + 0.5
            and y0 - 0.5 <= (c["bbox"][1] + c["bbox"][3]) / 2 <= y1 + 0.5
        ]
        size = max(sizes, default=y1 - y0)
        lines.append(
            {
                "x0": x0,
                "x1": x1,
                "y0": y0,
                "y1": y1,
                # darkline's glyph boxes run from 0.88 of the size above the baseline to 0.22 below it.
                "baseline": y1 - 0.22 * size,
                "size": size,
                "text": line["text"].strip(),
            }
        )
    return lines


def overlaps(lines):
    pairs = []
    for i, a in enumerate(lines):
        for b in lines[i + 1 :]:
            if min(a["x1"], b["x1"]) - max(a["x0"], b["x0"]) < MIN_SHARED_RUN:
                continue
            upper, lower = (a, b) if a["baseline"] <= b["baseline"] else (b, a)
            gap = lower["baseline"] - upper["baseline"]
            if gap < ASCENT * lower["size"] + DESCENT * upper["size"]:
                pairs.append((upper, lower))
    return pairs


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

    if len(pages) > 1 and 0 < last_bottom < STRANDED:
        fails.append(
            f"FAIL stranded: page {len(pages)}: content ends {last_bottom:.0%} of the way down -> pull it back onto the page before "
            "or give the last page enough to stand on its own"
        )

    if expected_pages == 1 and len(pages) == 1 and 0 < last_bottom < ONE_PAGE_FILL:
        fails.append(
            f"FAIL empty-band: page 1: content ends {last_bottom:.0%} of the way down -> a one-page document fills its page: "
            "larger type, more space between sections, or a layout that uses the width"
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
