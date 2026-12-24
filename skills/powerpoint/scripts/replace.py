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

Nothing is saved, and the exit code is 1, when no text matches.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _paths import same_file
from _setup import missing
from _text import text_frames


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


def replace_text(paragraph, find: str, replacement: str):
    """Replace text in a paragraph, including matches spanning formatting runs."""
    count = 0
    search_from = 0

    while True:
        runs = list(paragraph.runs)
        text = "".join(run.text for run in runs)
        start = text.find(find, search_from)
        if start == -1:
            return count

        end = start + len(find)
        offset = 0
        start_index = None
        end_index = None
        start_offset = 0
        end_offset = 0

        for index, run in enumerate(runs):
            run_end = offset + len(run.text)
            if start_index is None and start < run_end:
                start_index = index
                start_offset = start - offset
            if end <= run_end:
                end_index = index
                end_offset = end - offset
                break
            offset = run_end

        if start_index is None or end_index is None:
            return count

        start_run = runs[start_index]
        end_run = runs[end_index]
        if start_run == end_run:
            start_run.text = (
                start_run.text[:start_offset]
                + replacement
                + start_run.text[end_offset:]
            )
        else:
            start_run.text = start_run.text[:start_offset] + replacement
            for run in runs[start_index + 1:end_index]:
                run.text = ""
            end_run.text = end_run.text[end_offset:]

        count += 1
        search_from = start + len(replacement)


def replace_find_replace(prs, find: str, replace: str):
    """Simple find-and-replace across the slides' text, tables and groups included."""
    return sum(
        replace_text(para, find, replace)
        for slide in prs.slides
        for frame in text_frames(slide.shapes)
        for para in frame.paragraphs
    )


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
        count = replace_find_replace(prs, args.find, args.replace_with)
        if not count:
            sys.exit(f"Found no {args.find!r} in the slides' text, tables or groups; nothing was saved. extract-text.py prints what is there.")
        done = f"Replaced {count} occurrence(s)"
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
