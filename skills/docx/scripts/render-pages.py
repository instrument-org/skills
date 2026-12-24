#!/usr/bin/env python3
"""Render the PDF printed from a preview.py page to one PNG per page.

Refuses a print taken before the document was laid out, and fails when a page's
body text runs past its bottom margin.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing

OVERFLOW = "FAIL overflow:"


def darkline(*args):
    program = shutil.which("darkline")
    if not program:
        sys.exit(missing("darkline"))
    result = subprocess.run([program, *args, "--json", "-q"], capture_output=True, encoding="utf-8")
    if result.returncode:
        sys.exit((result.stderr or result.stdout).strip() or f"darkline {args[0]} failed")
    return [json.loads(line) for line in result.stdout.splitlines() if line.strip()]


def main():
    parser = argparse.ArgumentParser(description="Render the PDF printed from a preview.py page to one PNG per page")
    parser.add_argument("input", help="PDF printed from the preview page with agent-browser pdf")
    parser.add_argument("--output", default=".", help="Output directory (default: .)")
    parser.add_argument("--dpi", type=int, default=110, help="Resolution (default: 110)")
    args = parser.parse_args()

    texts = [page["text"] for page in darkline("text", args.input)]
    if texts and "printed before its pages were laid out" in texts[0]:
        sys.exit(texts[0].strip())
    os.makedirs(args.output, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        [rendered] = darkline("render", args.input, "--dpi", str(args.dpi), "-o", os.path.join(tmp, "{page}.png"))
        for output in rendered["outputs"]:
            path = os.path.join(args.output, f"page-{output['page']:03d}.png")
            shutil.move(output["path"], path)
            print(path)
    fails = [line.strip() for text in texts for line in text.splitlines() if line.strip().startswith(OVERFLOW)]
    for line in fails:
        print(f"{line} -> tighten spacing or content to keep it on this page, or let it break")
    if fails:
        sys.exit(1)


if __name__ == "__main__":
    main()
