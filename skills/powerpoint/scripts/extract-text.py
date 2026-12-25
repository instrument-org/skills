#!/usr/bin/env python3
"""Extract text from a PowerPoint presentation (.pptx): slides, speaker notes, charts and the data behind them, SmartArt, and the layout and master text slides show."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing
from _text import background_places, numbered, slide_places

# Each kind of text but the slide's own: its key in the JSON, and its heading in the plain text.
HEADINGS = {"SmartArt": ("smartArt", "SmartArt"), "charts": ("charts", "Chart"), "chart data": ("chartData", "Chart data"), "notes": ("notes", "Notes")}


def main():
    parser = argparse.ArgumentParser(description="Extract text from a .pptx file")
    parser.add_argument("input", help="Input .pptx file")
    parser.add_argument("--json", action="store_true", dest="as_json",
                        help="Output structured JSON with per-slide text")
    args = parser.parse_args()

    try:
        from pptx import Presentation
    except ImportError:
        sys.exit(missing("python-pptx"))

    prs = Presentation(args.input)
    slides = []
    for number, slide in enumerate(prs.slides, start=1):
        places, unread = slide_places(slide, number)
        for file in unread:
            print(f"Not read: {file}.", file=sys.stderr)
        texts = {kind: [line for place in places if place.kind == kind for line in place.lines()] for kind in ("slides", *HEADINGS)}
        # A chart keeps the category names once for each series.
        texts["charts"] = list(dict.fromkeys(texts["charts"]))
        # The workbook repeats the names the chart shows; what is left is only seen on Edit Data.
        texts["chart data"] = [line for line in texts["chart data"] if line not in texts["charts"]]
        slides.append({"slide": number, "texts": texts["slides"], **{key: texts[kind] for kind, (key, _) in HEADINGS.items()}})
    backgrounds = [{"kind": place.kind.removesuffix("s"), "slides": place.slides, "texts": place.lines()} for place in background_places(prs)]

    if args.as_json:
        print(json.dumps({"slideCount": len(prs.slides), "slides": slides, "backgrounds": backgrounds}, indent=2))
        return
    for slide in slides:
        print(f"\n--- Slide {slide['slide']} ---")
        print("".join(f"{line}\n" for line in slide["texts"]), end="")
        for key, heading in HEADINGS.values():
            if slide[key]:
                print(f"[{heading}]", *slide[key], sep="\n")
    for background in backgrounds:
        print(f"\n--- From the {background['kind']}, on {numbered(background['slides'])} ---")
        print(*background["texts"], sep="\n")


if __name__ == "__main__":
    main()
