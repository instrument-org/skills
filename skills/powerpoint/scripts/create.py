#!/usr/bin/env python3
"""Start a deck with its fonts and colors in the theme, empty or with text slides from JSON.

The slides are 13.333 x 7.5 in, and the built-in layouts are fitted to them. Slides then inherit the look: titles take the heading font, other text the body font, and colors are named by theme slot (TEXT_1 text, BACKGROUND_1 background, TEXT_2 muted, BACKGROUND_2 surface, ACCENT_1 to ACCENT_5, and ACCENT_6 a gray for the bars a chart is not about). Without --input or --content the deck has no slides, and the frames of its layouts are printed.

JSON format: an array of slide objects:
  [
    {
      "layout": "title",       // "title", "content", or "blank" (default: "content")
      "title": "Slide Title",
      "content": "Text lines, and bullets on lines starting with - or •",
      "notes": "Speaker notes (optional)"
    }
  ]

Examples:
  python scripts/create.py --output start.pptx --fonts "<heading font>" "<body font>" --text <hex> --background <hex> --accents <hex> <hex>
  python scripts/create.py --input slides.json --output deck.pptx
  python scripts/create.py --content '[{"title":"Hello","content":"World"}]' --output hello.pptx
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _color import READABLE, READABLE_LARGE, contrast, luminance, mix
from _setup import missing

SLIDE_WIDTH = 12192000  # 13.333 in
EMU_PER_INCH = 914400
SMALLEST_BODY = 1400  # 14 pt, in hundredths of a point
FOOTERS = {"dt", "ftr", "sldNum"}


def six_accents(accents: list[str], text: str, background: str) -> list[str]:
    """The accents given, then lighter mixes of them, so no chart series falls back to a stock color. The sixth is the gray of the bars a chart is not about."""
    rounds = -(-5 // len(accents))
    return [
        mix(accents[i % len(accents)], background, 1 - 0.7 * (i // len(accents)) / max(rounds - 1, 1))
        for i in range(5)
    ] + [mix(text, background, 0.35)]


def muted_text(text: str, background: str) -> str:
    """The faintest mix of the text color, from two thirds up, that small text can still be read in."""
    return next(
        (color for share in range(66, 100, 2) if contrast(color := mix(text, background, share / 100), background) >= 5.5),
        text,
    )


def fit_layouts(prs, title_size: int):
    """Widen the built-in 4:3 frames to the slide, left-align titles at one spot, and scale type to match."""
    from pptx.util import Inches, Pt

    ratio = SLIDE_WIDTH / prs.slide_width
    prs.slide_width = SLIDE_WIDTH
    master = prs.slide_master
    layouts = list(prs.slide_layouts)
    for xfrm in (x for part in (master, *layouts) for x in part.element.iter("{*}xfrm")):
        for tag, attribute in (("{*}off", "x"), ("{*}ext", "cx")):
            element = xfrm.find(tag)
            element.set(attribute, str(round(int(element.get(attribute)) * ratio)))

    title_style = master.element.find(".//{*}titleStyle")
    body_style = master.element.find(".//{*}bodyStyle")
    scale = Pt(title_size) / Pt(44)
    texts = [body_style]
    for layout in layouts:
        for shape in layout.placeholders:
            kind = shape.element.find(".//{*}ph").get("type")
            if kind == "subTitle":
                for level in shape.element.iter("{*}lvl1pPr"):
                    level.set("algn", "l")
            if kind not in {"title", "ctrTitle", *FOOTERS}:
                texts.append(shape.element)
    for run in (r for text in texts for r in text.iter("{*}defRPr")):
        size = int(run.get("sz", 0))
        if size > SMALLEST_BODY:
            run.set("sz", str(max(SMALLEST_BODY, round(size * scale / 100) * 100)))
    for layout in layouts[3:5]:  # Two Content and Comparison set smaller type of their own; the master's fills their columns
        for run in layout.element.iterfind(".//{*}lstStyle//{*}defRPr"):
            run.attrib.pop("sz", None)
    for spacing in body_style.iter("{*}spcBef"):
        spacing[0].tag = spacing[0].tag.replace("spcPct", "spcPts")
        spacing[0].set("val", "1000")
    title_style[0].set("algn", "l")
    title_run = title_style[0].find("{*}defRPr")
    title_run.set("sz", str(title_size * 100))
    title_run.set("b", "1")
    title = next(shape for shape in master.placeholders if shape.element.find(".//{*}ph").get("type") == "title")
    title.top, title.height = Inches(0.5), Inches(1.15)
    title.element.find(".//{*}bodyPr").set("anchor", "t")
    for shape in master.placeholders:
        body = shape.element.find(".//{*}bodyPr")
        body.set("lIns", "0")
        body.set("rIns", "0")
        # The stock footers hold idx 2 to 4, and the preview's renderer gives their style to layout content with the same idx.
        holder = shape.element.find(".//{*}ph")
        if holder.get("type") in FOOTERS:
            holder.set("idx", str(int(holder.get("idx")) + 100))
    for layout in (layouts[0], layouts[2]):  # Title Slide, Section Header
        shape = next(s for s in layout.placeholders if s.placeholder_format.idx == 0)
        shape.element.find(".//{*}bodyPr").set("anchor", "b")
        text = next(s for s in layout.placeholders if s.placeholder_format.idx == 1)
        for part, top, height in ((shape, 1.7, 2.6), (text, 4.55, 1.6)):
            part.left, part.top, part.width, part.height = title.left, Inches(top), title.width, Inches(height)
        text.element.find(".//{*}bodyPr").set("anchor", "t")
        for run in text.element.iterfind(".//{*}lstStyle//{*}defRPr"):
            run.set("sz", "2200")
        paragraph = shape.element.find(".//{*}lvl1pPr")
        if paragraph is None:
            from lxml import etree

            style = shape.element.find(".//{*}lstStyle")
            namespace = style.nsmap["a"]
            paragraph = etree.SubElement(style, f"{{{namespace}}}lvl1pPr")
            etree.SubElement(paragraph, f"{{{namespace}}}defRPr")
        run = paragraph.find("{*}defRPr")
        run.attrib.pop("cap", None)
        run.attrib.pop("b", None)
        run.set("sz", str(round(title_size * 1.5) * 100))
    add_chart_layout(layouts[9])
    add_closing_layout(layouts[10], title_size)


def placeholder(idx: int, name: str, frame: tuple, levels: tuple = (), kind: str = "body", anchor: str = "t"):
    """A layout placeholder at (left, top, width, height) in inches; each level is (points, theme color, bold, points of space before)."""
    from pptx.oxml import parse_xml
    from pptx.oxml.ns import nsdecls

    left, top, width, height = (round(value * EMU_PER_INCH) for value in frame)
    styles = "".join(
        f'<a:lvl{level}pPr marL="0" indent="0" algn="l"><a:spcBef><a:spcPts val="{before * 100}"/></a:spcBef><a:buNone/>'
        f'<a:defRPr sz="{size * 100}" b="{int(bold)}"><a:solidFill><a:schemeClr val="{color}"/></a:solidFill></a:defRPr></a:lvl{level}pPr>'
        for level, (size, color, bold, before) in enumerate(levels, start=1)
    )
    holder = '<p:ph type="title"/>' if kind == "title" else f'<p:ph type="{kind}" sz="quarter" idx="{idx}"/>'
    return parse_xml(
        f'<p:sp {nsdecls("p", "a")}><p:nvSpPr><p:cNvPr id="{idx + 2}" name="{name}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr>'
        f'<p:nvPr>{holder}</p:nvPr></p:nvSpPr><p:spPr><a:xfrm><a:off x="{left}" y="{top}"/><a:ext cx="{width}" cy="{height}"/></a:xfrm></p:spPr>'
        f'<p:txBody><a:bodyPr lIns="0" rIns="0" anchor="{anchor}"><a:normAutofit/></a:bodyPr><a:lstStyle>{styles}</a:lstStyle>'
        f"<a:p><a:r><a:rPr/><a:t>{name}</a:t></a:r></a:p></p:txBody></p:sp>"
    )


def rebuild(layout, name: str, kept: set, shapes: list):
    """Turn a stock layout into another: `kept` are the placeholder types that stay."""
    layout.name = name
    layout.element.attrib.pop("type", None)
    layout.element.set("userDrawn", "1")
    tree = layout.shapes._spTree
    for shape in list(layout.placeholders):
        if shape.element.find(".//{*}ph").get("type") not in kept:
            tree.remove(shape.element)
    for shape in shapes:
        tree.append(shape)


def add_chart_layout(layout):
    rebuild(layout, "Chart and Takeaway", {"title", *FOOTERS}, [
        placeholder(13, "Chart", (0.67, 1.75, 7.4, 4.6), kind="chart"),
        placeholder(14, "Key figure", (8.6, 1.85, 4.07, 1.15), ((54, "accent1", True, 0),), anchor="b"),
        placeholder(15, "Takeaway", (8.6, 3.05, 4.07, 3.3), ((22, "tx1", False, 12),)),
        placeholder(16, "Source or note", (0.67, 6.45, 12.0, 0.5), ((14, "tx2", False, 0),), anchor="b"),
    ])


def add_closing_layout(layout, title_size: int):
    """The decision on a panel in the text color, and a column of facts beside it."""
    from pptx.oxml import parse_xml
    from pptx.oxml.ns import nsdecls

    panel = parse_xml(
        f'<p:sp {nsdecls("p", "a")}><p:nvSpPr><p:cNvPr id="20" name="Panel"/><p:cNvSpPr/><p:nvPr userDrawn="1"/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{round(5.75 * EMU_PER_INCH)}" cy="{round(7.5 * EMU_PER_INCH)}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill><a:schemeClr val="tx1"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr>'
        "<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr/></a:p></p:txBody></p:sp>"
    )
    rebuild(layout, "Closing", set(), [
        panel,
        placeholder(0, "Decision", (0.67, 0.75, 4.5, 3.9), ((round(title_size * 1.2), "bg1", True, 0),), kind="title"),
        placeholder(13, "Next step", (0.67, 4.85, 4.5, 1.9), ((20, "bg1", False, 6),), anchor="b"),
        placeholder(14, "Facts", (6.5, 0.75, 6.17, 6.0), ((30, "accent1", True, 26), (22, "tx1", False, 4)), anchor="ctr"),
    ])


def set_theme(prs, fonts: list[str], text: str, background: str, muted: str, surface: str, accents: list[str]):
    from lxml import etree

    master = prs.slide_master
    part = next(rel.target_part for rel in master.part.rels.values() if rel.reltype.endswith("/theme"))
    theme = etree.fromstring(part.blob)
    a = theme.nsmap["a"]

    # The dark pair stays dark in a dark deck, and the master maps it to the background, as PowerPoint's own dark styles do.
    dark = luminance(background) < luminance(text)
    pairs = [(background, surface), (text, muted)] if dark else [(text, muted), (background, surface)]
    slots = dict(zip(("dk1", "dk2", "lt1", "lt2"), (*pairs[0], *pairs[1])))
    slots |= {f"accent{i}": color for i, color in enumerate(six_accents(accents, text, background), start=1)}
    slots |= {"hlink": accents[0], "folHlink": muted}
    if dark:
        mapping = master.element.find("{*}clrMap")
        for name, slot in {"bg1": "dk1", "tx1": "lt1", "bg2": "dk2", "tx2": "lt2"}.items():
            mapping.set(name, slot)

    scheme = theme.find(".//{*}clrScheme")
    for slot, color in slots.items():
        element = scheme.find(f"{{{a}}}{slot}")
        for child in list(element):
            element.remove(child)
        etree.SubElement(element, f"{{{a}}}srgbClr").set("val", color)
    for name, font in zip(("majorFont", "minorFont"), fonts):
        theme.find(f".//{{*}}{name}/{{*}}latin").set("typeface", font)
    for element in (theme, scheme, theme.find(".//{*}fontScheme")):
        element.set("name", "Deck")

    # The stock 2007 effects put a gradient and a shadow on every shape.
    fills = theme.find(".//{*}fillStyleLst")
    for gradient in fills.findall("{*}gradFill"):
        solid = etree.Element(f"{{{a}}}solidFill")
        etree.SubElement(solid, f"{{{a}}}schemeClr").set("val", "phClr")
        fills.replace(gradient, solid)
    for style in theme.iter("{*}effectStyle"):
        for child in list(style):
            style.remove(child)
        etree.SubElement(style, f"{{{a}}}effectLst")

    # Subtitles and captions are a tint of the text color in the stock layouts; the muted color is their slot here.
    for tint in [t for layout in prs.slide_layouts for t in layout.element.iter("{*}tint")]:
        color = tint.getparent()
        color.set("val", "tx2")
        color.remove(tint)

    if not dark:
        reverse_openers(prs)
    else:  # a closing panel in the light text color would glare
        for shape, slot in zip(prs.slide_layouts[10].shapes, ("bg2", "tx1", "tx1")):
            for color in shape.element.iter("{*}schemeClr"):
                color.set("val", slot)
    if contrast(accents[0], background) < READABLE_LARGE:  # large figures in the accent would be hard to read
        for layout in prs.slide_layouts:
            for color in layout.element.iterfind(".//{*}lstStyle//{*}schemeClr[@val='accent1']"):
                color.set("val", "tx1")

    part.blob = etree.tostring(theme, xml_declaration=True, encoding="UTF-8", standalone=True)


def reverse_openers(prs):
    """Give the title and section layouts of a light deck a background in the text color, with light text."""
    from pptx.oxml import parse_xml
    from pptx.oxml.ns import nsdecls, qn

    for layout in (prs.slide_layouts[0], prs.slide_layouts[2]):
        layout.background.fill.solid()
        layout.background.fill._xPr.find(qn("a:solidFill")).append(parse_xml(f'<a:schemeClr {nsdecls("a")} val="tx1"/>'))
        for shape in layout.placeholders:
            slot = "bg1" if shape.placeholder_format.idx == 0 else "bg2"
            for run in shape.element.find(".//{*}lstStyle").iter(qn("a:defRPr")):
                for fill in run.findall(qn("a:solidFill")):
                    run.remove(fill)
                line = run.find(qn("a:ln"))
                run.insert(0 if line is None else 1, parse_xml(f'<a:solidFill {nsdecls("a")}><a:schemeClr val="{slot}"/></a:solidFill>'))


def add_slide(prs, slide_def: dict):
    layout_name = slide_def.get("layout", "content")
    title_text = slide_def.get("title", "")
    content_text = slide_def.get("content", "")
    notes_text = slide_def.get("notes", "")

    layout_map = {"title": 0, "content": 1, "blank": 6}
    if layout_name not in layout_map:
        sys.exit(
            f"Unsupported layout: {layout_name}. "
            f"Use one of: {', '.join(layout_map)}"
        )
    slide = prs.slides.add_slide(prs.slide_layouts[layout_map[layout_name]])

    if title_text and slide.shapes.title:
        slide.shapes.title.text = title_text

    body = next((ph for ph in slide.placeholders if ph.placeholder_format.idx == 1), None)
    lines = [line.strip() for line in content_text.splitlines() if line.strip()]
    if body and lines:
        frame = body.text_frame
        for index, line in enumerate(lines):
            para = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            if line.startswith(("- ", "• ")):
                para.text = line[2:].strip()
            else:
                para.text = line
                properties = para._p.get_or_add_pPr()
                properties.set("marL", "0")
                properties.set("indent", "0")
                properties.insert(0, properties.makeelement("{http://schemas.openxmlformats.org/drawingml/2006/main}buNone"))
    elif body:
        body.element.getparent().remove(body.element)

    if notes_text:
        slide.notes_slide.notes_text_frame.text = notes_text

    return slide


def describe_layouts(prs) -> str:
    lines = ["Layouts, with each placeholder's index, name and left, top, width, height in inches:"]
    for layout in prs.slide_layouts:
        frames = []
        for shape in layout.placeholders:
            if shape.element.find(".//{*}ph").get("type") in FOOTERS:
                continue
            box = ", ".join(f"{value / EMU_PER_INCH:.2f}" for value in (shape.left, shape.top, shape.width, shape.height))
            frames.append(f"{shape.placeholder_format.idx} {re.sub(r' *[0-9]+$', '', shape.name)} ({box})")
        lines.append(f"  {layout.name}: {'; '.join(frames) or 'no placeholders'}")
    return "\n".join(lines)


def hex_color(value: str) -> str:
    color = value.lstrip("#").upper()
    if not re.fullmatch(r"[0-9A-F]{6}", color):
        raise argparse.ArgumentTypeError(f"{value} is not a six-digit hex color")
    return color


def main():
    parser = argparse.ArgumentParser(description="Start a deck with its fonts and colors set in the theme, empty or with text slides from JSON")
    parser.add_argument("--output", required=True, help="Output .pptx path")
    parser.add_argument("--input", help="JSON file with slide definitions")
    parser.add_argument("--content", help="JSON string with slide definitions")
    parser.add_argument("--title", help="Presentation title (metadata)")
    parser.add_argument("--fonts", nargs=2, metavar=("HEADING", "BODY"), help="Heading and body fonts")
    parser.add_argument("--text", type=hex_color, metavar="HEX", help="Text color")
    parser.add_argument("--background", type=hex_color, metavar="HEX", help="Slide background; darker than the text for a dark deck")
    parser.add_argument("--accents", type=hex_color, nargs="+", metavar="HEX", help="One to five accent colors, the main one first; charts use them in order, and ACCENT_6 is a gray for the bars a chart is not about")
    parser.add_argument("--muted", type=hex_color, metavar="HEX", help="Secondary text color (default: the text color, mixed into the background as far as small text stays readable)")
    parser.add_argument("--surface", type=hex_color, metavar="HEX", help="Card and panel fill (default: mixed from text and background)")
    parser.add_argument("--title-size", type=int, default=30, metavar="PT", help="Slide title size; body sizes follow it (default: 30)")
    args = parser.parse_args()

    look = {"--fonts": args.fonts, "--text": args.text, "--background": args.background, "--accents": args.accents}
    unset = [name for name, value in look.items() if not value]
    if unset and (len(unset) < len(look) or not (args.input or args.content)):
        parser.error(
            f"the look also needs {', '.join(unset)}" if len(unset) < len(look)
            else f"an empty deck needs its look: {', '.join(unset)}; a text-only deck needs --input or --content"
        )
    if args.accents and len(args.accents) > 5:
        parser.error("--accents takes at most five colors; the sixth slot is a gray for charts")
    if not unset:
        for name, color in (("--text", args.text), ("--muted", args.muted)):
            if color and (ratio := contrast(color, args.background)) < READABLE:
                parser.error(f"{name} {color} has a contrast of {ratio:.1f}:1 with the background; text needs {READABLE}:1")

    try:
        from pptx import Presentation
    except ImportError:
        sys.exit(missing("python-pptx"))

    slides_def = []
    if args.input:
        with open(args.input, encoding="utf-8-sig") as f:
            slides_def = json.load(f)
    elif args.content:
        slides_def = json.loads(args.content)

    prs = Presentation()
    fit_layouts(prs, args.title_size)
    if not unset:
        set_theme(
            prs, args.fonts, args.text, args.background,
            args.muted or muted_text(args.text, args.background),
            args.surface or mix(args.text, args.background, 0.08),
            args.accents,
        )

    for slide_def in slides_def:
        add_slide(prs, slide_def)

    if args.title:
        prs.core_properties.title = args.title

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    prs.save(args.output)
    print(f"Created: {args.output} ({len(slides_def)} slides)")
    if not slides_def:
        print(describe_layouts(prs))
        if luminance(args.background) >= luminance(args.text):
            print("Title Slide and Section Header have a dark background: anything added there beside their placeholders takes BACKGROUND_1.")
        faint = [f"ACCENT_{i}" for i, color in enumerate(six_accents(args.accents, args.text, args.background), start=1) if contrast(color, args.background) < READABLE]
        print(f"Too close to the background for small text, and for BACKGROUND_1 text on them: {', '.join(faint)}. Use them for bars and shapes.")


if __name__ == "__main__":
    main()
