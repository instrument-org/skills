#!/usr/bin/env python3
"""Replace text in a .pptx presentation using an inventory JSON.

Workflow:
  1. Run inventory.py to get the shape map
  2. Edit the JSON to set new text for each shape
  3. Run replace.py to apply changes

The replacements JSON has the same structure as inventory.py output.
Only shapes listed under 'paragraphs' are modified; other shapes are untouched.

Usage:
  python scripts/replace.py input.pptx replacements.json output.pptx

Or for simple find-and-replace across all text:
  python scripts/replace.py input.pptx output.pptx --find "Draft" --replace "Final"

That covers the slides, their notes, charts and the workbooks behind them,
SmartArt, and the layout and master text slides show. Matches anywhere else in
the file are counted on stderr and left. Nothing is saved, and the exit code is
1, when no text it can change matches.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _paths import same_file
from _setup import missing
from _text import BACKGROUNDS, Workbook, background_places, is_copy, numbered, paragraphs, parse, slide_places


def replace_via_inventory(prs, replacements: dict) -> set[str]:
    """Apply inventory-style replacements and return the slide/shape keys that were in the deck."""
    applied = set()
    for slide_idx, slide in enumerate(prs.slides):
        slide_key = f"slide-{slide_idx}"
        if slide_key not in replacements:
            continue
        shape_replacements = replacements[slide_key]
        for shape_idx, shape in enumerate(slide.shapes):
            if not shape.has_text_frame:
                continue
            data = shape_replacements.get(f"shape-{shape_idx}")
            if data is None:
                continue
            new_paras = data.get("paragraphs", [])
            tf = shape.text_frame
            tf.clear()
            for i, para_data in enumerate(new_paras):
                if i == 0:
                    para = tf.paragraphs[i]
                else:
                    para = tf.add_paragraph()
                if para.runs:
                    para.runs[0].text = para_data.get("text", "")
                    for run in para.runs[1:]:
                        run.text = ""
                else:
                    run = para.add_run()
                    run.text = para_data.get("text", "")
                para.level = para_data.get("level", 0)
            applied.add(f"{slide_key}/shape-{shape_idx}")
    return applied


def replace_text(passage, find: str, replacement: str):
    """Replace text in a passage, a list of XML text elements, including matches spanning several."""
    count = 0
    search_from = 0

    while True:
        texts = [element.text or "" for element in passage]
        start = "".join(texts).find(find, search_from)
        if start == -1:
            return count

        end = start + len(find)
        offset = 0
        for element, text in zip(passage, texts):
            first, last = max(start - offset, 0), min(end - offset, len(text))
            if first < last:
                # The replacement takes the formatting of the first run it touches.
                element.text = text[:first] + (replacement if start >= offset else "") + text[last:]
            offset += len(text)

        count += 1
        search_from = start + len(replacement)


def replace_find_replace(prs, find: str, replacement: str):
    """Replace text wherever the deck shows it.

    Returns how many times by kind of place, a phrase for each match left as it was, and each file not searched.
    """
    counts, unread, places = Counter(), [], {}
    for number, slide in enumerate(prs.slides, start=1):
        found, unreadable = slide_places(slide, number)
        unread += unreadable
        for place in found:
            places.setdefault(place.part, place)
    places.update((place.part, place) for place in background_places(prs))
    left = [f"{count} in {where}" for where, count in unchanged(prs, find, places).items()]

    for place in places.values():
        changed = 0
        for passage in place.passages:
            found = replace_text(passage, find, replacement)
            changed += found
            if place.kind != "SmartArt drawing" and not is_copy(passage[0]):
                counts[f"{place.kind} on {numbered(place.slides)}" if place.kind in BACKGROUNDS else place.kind] += found
        if isinstance(place, Workbook):
            for heading in place.headings:
                heading.set("name", heading.get("name").replace(find, replacement))
        if changed:
            place.save()
    return +counts, left, unread


def unchanged(prs, find: str, places) -> Counter:
    """How often the text stands where this script does not change it, by where that is."""
    left = Counter()
    for part in prs.part.package.iter_parts():
        place, name = places.get(part), str(part.partname)
        if isinstance(place, Workbook):
            left["names of sheets behind charts"] += sum(sheet.count(find) for sheet in place.sheets)
            continue
        for rel in part.rels.values():
            if rel.is_external and rel.reltype.endswith("/hyperlink"):
                left["link addresses"] += rel.target_ref.count(find)
        if place:
            root, passages = place.root, place.passages
        elif name.endswith(".xml"):
            root, passages = part._element if hasattr(part, "_element") else parse(part.blob), []
        else:
            continue
        if place and place.kind == "slides":
            left["alt text"] += sum(e.get("descr", "").count(find) for e in root.iter("{*}cNvPr") if not is_copy(e))
        # Text no slide shows, such as a layout's prompts, and text PowerPoint works out, such as a chart's numbers.
        known = {text for passage in passages for text in passage}
        runs = [passage for passage in paragraphs(root) if passage[0] not in known]
        known.update(text for passage in runs for text in passage)
        alone = [[e] for e in root.iter("{*}*") if len(e) == 0 and e not in known]
        if name == "/docProps/app.xml":  # The rest PowerPoint writes anew each time it saves.
            alone = [[e] for e in root.iter("{*}Company", "{*}Manager")]
        count = sum("".join(t.text or "" for t in passage).count(find) for passage in runs + alone)
        if count and not (place and place.kind == "SmartArt drawing"):
            left[where(part, name, place)] += count
    return +left


def where(part, name: str, place) -> str:
    if name.startswith("/ppt/slideLayouts/"):
        return f'the layout "{part.slide_layout.name}", in text no slide shows'
    if name.startswith(("/ppt/slideMasters/", "/ppt/notesMasters/", "/ppt/handoutMasters/")):
        return "a master, in text no slide shows"
    if name.startswith("/ppt/comments/"):
        return "comments"
    if name.startswith("/docProps/"):
        return "the file's properties"
    if place:
        return {"charts": "chart numbers and cell references"}.get(place.kind, f"fields on {numbered(place.slides)}")
    return name


def main():
    parser = argparse.ArgumentParser(description="Replace text in a .pptx file")
    parser.add_argument("input", help="Input .pptx file")
    parser.add_argument("replacements_or_output", nargs="?",
                        help="Replacements JSON file (inventory mode) or output path (find/replace mode)")
    parser.add_argument("output", nargs="?", help="Output .pptx file (inventory mode)")
    parser.add_argument("--find", help="Text to find (simple mode)")
    parser.add_argument("--replace", dest="replace_with", help="Replacement text (simple mode)")
    parser.add_argument("--overwrite", action="store_true", help="Save over the input when no output path is given")
    args = parser.parse_args()
    if (args.find is None) != (args.replace_with is None):
        parser.error("--find and --replace must be supplied together")
    if args.find == "":
        parser.error("--find must not be empty")
    if args.find is not None and args.output:
        parser.error("--find takes an input and an output, not a replacements file")
    if args.find is None and args.replacements_or_output is None:
        parser.error("give a replacements JSON file, or --find and --replace")

    output_path = args.replacements_or_output if args.find is not None else args.output
    if output_path is None and args.overwrite:
        output_path = args.input
    if output_path is None or (same_file(args.input, output_path) and not args.overwrite):
        sys.exit(f"Give an output path other than the input, or pass --overwrite to save over {args.input}.")

    try:
        from pptx import Presentation
    except ImportError:
        sys.exit(missing("python-pptx"))

    prs = Presentation(args.input)

    if args.find is not None:
        counts, left, unread = replace_find_replace(prs, args.find, args.replace_with)
        if left:
            print(f"Left {args.find!r} as it was: {'; '.join(left)}.", file=sys.stderr)
        for file in unread:
            print(f"Not searched: {file}.", file=sys.stderr)
        if not counts:
            sys.exit(f"Found no {args.find!r} to replace in the slides, notes, charts or SmartArt; nothing was saved. extract-text.py prints what is there.")
        done = f"Replaced {sum(counts.values())} occurrence(s): " + ", ".join(f"{count} in {place}" for place, count in counts.items())
    else:
        with open(args.replacements_or_output, encoding="utf-8-sig") as f:
            replacements = json.load(f)
        listed = [f"{slide}/{shape}" for slide, shapes in replacements.items() for shape in shapes]
        applied = replace_via_inventory(prs, replacements)
        absent = [key for key in listed if key not in applied]
        if not applied:
            sys.exit(f"Found none of the listed text shapes ({', '.join(listed) or 'the file lists none'}); nothing was saved. inventory.py prints this deck's keys.")
        done = f"Applied replacements to {len(applied)} shape(s)"
        if absent:
            done += f", not found: {', '.join(absent)}"

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    prs.save(output_path)
    print(f"{done} -> {output_path}")


if __name__ == "__main__":
    main()
