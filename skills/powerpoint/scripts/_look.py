"""Find what a reader would see wrong on a deck's slides and the file itself shows: missing titles, empty placeholders, faint or small text, content past the margins, half-empty slides, bars drawn by hand, and a chart that does not pick out what its title names.

Colors, sizes and frames are read through the slide, layout, master and theme. What cannot be told from the file (text over a picture or a gradient, a table style's own fills) is left out rather than guessed.
"""

import colorsys
import re
from math import ceil

from _color import READABLE, READABLE_LARGE, contrast

EMU = 914400
SMALLEST = 14  # points
MARGIN = 0.4  # inches a slide's content keeps from its edges; the recipe leaves 0.5
FOOTERS = {"dt", "ftr", "sldNum"}
OPENERS = {"title", "secHead"}
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


class Colors:
    def __init__(self, slide):
        from lxml import etree

        master = slide.slide_layout.slide_master
        theme = next(rel.target_part for rel in master.part.rels.values() if rel.reltype.endswith("/theme"))
        scheme = etree.fromstring(theme.blob).find(f".//{A}clrScheme")
        self.slots = {}
        for slot in scheme:
            color = slot[0]
            self.slots[slot.tag.removeprefix(A)] = (color.get("lastClr") or color.get("val")).upper()
        mapping = master.element.find("{*}clrMap")
        self.slots |= {name: self.slots[slot] for name, slot in mapping.attrib.items() if slot in self.slots}

    def solid(self, parent):
        """The color of the solidFill in an element, or None when there is none to read."""
        fill = parent.find(f"{A}solidFill") if parent is not None else None
        if fill is None or not len(fill):
            return None
        color = fill[0]
        value = color.get("val", "").upper() if color.tag == f"{A}srgbClr" else self.slots.get(color.get("val"))
        if not value or not re.fullmatch("[0-9A-F]{6}", value):
            return None
        for change in color:
            name, amount = change.tag.removeprefix(A), int(change.get("val", 0)) / 100000
            if name not in {"lumMod", "lumOff"}:
                return None
            hue, light, strength = colorsys.rgb_to_hls(*(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)))
            light = min(1, light * amount if name == "lumMod" else light + amount)
            value = "".join(f"{round(part * 255):02X}" for part in colorsys.hls_to_rgb(hue, light, strength))
        return value


def holder(shape):
    return shape.element.find(".//{*}nvPr/{*}ph")


def inherited(slide, shape):
    """The layout's and the master's placeholder behind a slide's, nearest first."""
    ph = holder(shape)
    if ph is None:
        return []
    kind, idx = ph.get("type", "obj"), ph.get("idx", "0")
    found = [s for s in slide.slide_layout.placeholders if holder(s).get("idx", "0") == idx]
    wanted = {"title", "ctrTitle"} if kind in {"title", "ctrTitle"} else {"body"}
    return found[:1] + [s for s in slide.slide_layout.slide_master.placeholders if holder(s).get("type") in wanted][:1]


def style_chain(slide, shape, paragraph):
    """Where a paragraph's text takes its size, weight and color from, nearest first, after its runs."""
    level = f"{A}lvl{int(paragraph.get('lvl', 0) if paragraph is not None else 0) + 1}pPr/{A}defRPr"
    chain = [paragraph.find(f"{A}defRPr")] if paragraph is not None else []
    behind = inherited(slide, shape)
    chain += [s.element.find(f".//{A}lstStyle/{level}") for s in (shape, *behind)]
    styles = slide.slide_layout.slide_master.element.find("{*}txStyles")
    ph = holder(shape)
    kind = "otherStyle" if ph is None else "titleStyle" if ph.get("type") in {"title", "ctrTitle"} else "bodyStyle"
    if styles is not None and ph is not None:
        chain.append(styles.find(f"{{*}}{kind}/{level}"))
    return [element for element in chain if element is not None]


def background(slide, colors):
    for part in (slide, slide.slide_layout, slide.slide_layout.slide_master):
        bg = part.element.find("{*}cSld/{*}bg")
        if bg is None:
            continue
        properties, reference = bg.find("{*}bgPr"), bg.find("{*}bgRef")
        if properties is not None:
            return colors.solid(properties)
        return colors.slots.get(reference[0].get("val")) if reference is not None and len(reference) else None
    return colors.slots.get("bg1")


def frame(shape):
    if None in (shape.left, shape.top, shape.width, shape.height):
        return None
    return tuple(value / EMU for value in (shape.left, shape.top, shape.width, shape.height))


def behind_text(slide, shape, below, colors):
    """The color under a shape's text, or None when a picture, a gradient or an unread fill is there."""
    box = frame(shape)
    for candidate in (shape, *reversed(below)):
        other = frame(candidate)
        if other is None or box is None:
            return None
        middle = box[0] + box[2] / 2, box[1] + box[3] / 2
        if candidate is not shape and not (other[0] <= middle[0] <= other[0] + other[2] and other[1] <= middle[1] <= other[1] + other[3]):
            continue
        properties = candidate.element.find("{*}spPr")
        if properties is None:
            return None
        fill = colors.solid(properties)
        if fill:
            return fill
        if any(properties.find(f"{A}{kind}") is not None for kind in ("solidFill", "gradFill", "blipFill", "pattFill")):
            return None
        reference = candidate.element.find(f"{{*}}style/{A}fillRef")
        if properties.find(f"{A}noFill") is None and reference is not None and reference.get("idx") != "0":
            return colors.slots.get(reference[0].get("val")) if len(reference) else None
    return background(slide, colors)


def text_runs(slide, shape, paragraph, colors):
    """(text, points, bold, color) of each run of a paragraph."""
    chain = style_chain(slide, shape, paragraph.find(f"{A}pPr"))
    reference = shape.element.find(f"{{*}}style/{A}fontRef")
    own = colors.slots.get(reference[0].get("val")) if reference is not None and len(reference) else None
    for run in paragraph.iterfind(f"{A}r"):
        text = run.findtext(f"{A}t") or ""
        if not text.strip():
            continue
        looks = [element for element in (run.find(f"{A}rPr"), *chain) if element is not None]
        size = next((int(e.get("sz")) / 100 for e in looks if e.get("sz")), 18)
        bold = next((e.get("b") in {"1", "true"} for e in looks if e.get("b")), False)
        filled = next((e for e in looks if e.find(f"{A}solidFill") is not None), None)
        yield text, size, bold, colors.solid(filled) if filled is not None else own or colors.slots.get("tx1")


def text_height(paragraphs: list, width: float) -> float:
    """A low estimate, in inches, of the height that paragraphs of runs take in a frame this wide."""
    height = 0
    for runs in filter(None, paragraphs):
        length = sum(len(text) * points for text, points, _, _ in runs) * 0.46 / 72
        height += ceil(length / max(width, 0.1)) * max(points for _, points, _, _ in runs) * 1.15 / 72
    return height


def body_setting(slide, shape, name: str, default):
    parts = [s.element.find(f".//{A}bodyPr") for s in (shape, *inherited(slide, shape))]
    return next((part.get(name) for part in parts if part is not None and part.get(name)), default)


def quote(text: str) -> str:
    text = " ".join(text.split())
    return f'"{text[:37]}..."' if len(text) > 40 else f'"{text}"'


def drawn_bars(shapes) -> bool:
    """Whether three or more wordless rectangles start at one line and differ in length."""
    lengths = {}
    for shape in shapes:
        box = frame(shape)
        if box is None or not shape.has_text_frame or shape.text_frame.text.strip() or shape.element.find(f".//{A}prstGeom[@prst='rect']") is None:
            continue
        left, top, wide, tall = (round(value, 1) for value in box)
        lengths.setdefault(("across", left, tall), set()).add(wide)
        lengths.setdefault(("up", round(box[1] + box[3], 1), wide), set()).add(tall)
    return any(len(found) >= 3 for found in lengths.values())


def unmarked_bars(title: str, chart) -> list[str]:
    """The categories a title names when a one-series bar chart gives no bar a color of its own."""
    series = [s for plot in chart.plots if plot._element.tag.endswith("}barChart") for s in plot.series]
    if len(series) != 1 or series[0]._element.find("{*}dPt") is not None:
        return []
    categories = [str(category) for category in chart.plots[0].categories]
    named = [c for c in categories if c and re.search(rf"\b{re.escape(c)}\b", title, re.IGNORECASE)]
    return named if len(named) < len(categories) else []


def slide_findings(slide, width: float, height: float) -> list[str]:
    colors = Colors(slide)
    scale = min(width, height) / 7.5  # a smaller slide is shown larger, so its type and margins are smaller
    smallest, margin = round(SMALLEST * scale, 1), MARGIN * scale
    shapes, found, lowest = list(slide.shapes), [], 0
    backdrop = [s for part in (slide.slide_layout.slide_master, slide.slide_layout) for s in part.shapes if holder(s) is None]
    title = slide.shapes.title
    if title is None:
        found.append("has no title placeholder; use a layout that has one, and move the title out of its text box")
    elif not title.text_frame.text.strip():
        found.append("its title is empty")

    for position, shape in enumerate(shapes):
        ph, box = holder(shape), frame(shape)
        if box is None or (ph is not None and ph.get("type") in FOOTERS):
            continue
        left, top, wide, tall = box
        graphic = shape.has_chart or shape.has_table
        if graphic or not shape.has_text_frame:
            lowest = max(lowest, top + tall)
        clear = margin / 2 if shape.has_chart else margin  # a chart has space of its own inside its frame
        if graphic and (left < clear or top < clear or left + wide > width - clear or top + tall > height - clear):
            found.append(f"{shape.name} comes closer than {clear:.1f} in to the slide's edge")
        if shape.has_chart and title is not None and (names := unmarked_bars(title.text_frame.text, shape.chart)):
            found.append(f"the title names {' and '.join(names)}, and no bar stands out; give the one it is about ACCENT_1 and the others ACCENT_6")
        if shape.has_table:
            for cell in shape._element.iter(f"{A}tc"):
                fill = colors.solid(cell.find(f"{A}tcPr"))
                for paragraph in cell.iter(f"{A}p"):
                    for text, size, bold, color in text_runs(slide, shape, paragraph, colors):
                        stated = paragraph.find(f".//{A}solidFill") is not None
                        found += faults(text, size, bold, color if stated else None, fill, smallest)
        if not shape.has_text_frame:
            continue

        paragraphs = [list(text_runs(slide, shape, p, colors)) for p in shape.text_frame._txBody.iterfind(f"{A}p")]
        if not any(paragraphs):
            if ph is not None and (title is None or shape.shape_id != title.shape_id):
                found.append(f"{shape.name} is empty; delete it, or PowerPoint shows its prompt")
            elif ph is None and shape.element.find(f"{{*}}spPr/{A}noFill") is None:
                lowest = max(lowest, top + tall)
            continue
        inset = [int(body_setting(slide, shape, side, default)) / EMU for side, default in (("lIns", 91440), ("rIns", 91440), ("tIns", 45720))]
        needed = text_height(paragraphs, wide - inset[0] - inset[1]) + 2 * inset[2]
        bottom = top + (needed if body_setting(slide, shape, "anchor", "t") == "t" else max(tall, needed))
        largest = max(size for runs in paragraphs for _, size, _, _ in runs)
        start = quote(shape.text_frame.text)
        plain = ph is not None or shape.element.find("{*}nvSpPr/{*}cNvSpPr[@txBox='1']") is not None
        lowest = max(lowest, bottom if plain and largest > smallest else 0 if plain else top + tall)
        if needed > tall * 1.2 and shape.text_frame.word_wrap is not False:
            found.append(f"{start} needs about {needed:.1f} in of height and its frame has {tall:.1f}")
        if bottom > height - margin:
            found.append(f"{start} runs to the bottom edge; keep {0.5 * scale:.1f} in clear")
        elif plain and (left + inset[0] < margin or left + wide - inset[1] > width - margin):
            found.append(f"{start} comes closer than {margin:.1f} in to the slide's side")
        behind = behind_text(slide, shape, [*backdrop, *shapes[:position]], colors)
        for runs in paragraphs:
            for text, size, bold, color in runs:
                found += faults(text, size, bold, color, behind, smallest)

    if drawn_bars(shapes):
        found.append("bars are drawn as shapes; make them a native chart, which can be edited")
    layout_type = slide.slide_layout.element.get("type")
    if layout_type not in OPENERS and lowest < height * 0.6:
        found.append(f"content ends at {lowest:.1f} in of {height:.1f}; make it larger, add the evidence as a chart or picture, or join it to another slide")
    return list(dict.fromkeys(found))


def faults(text, size, bold, color, behind, smallest) -> list[str]:
    found = []
    if size < smallest:
        found.append(f"{quote(text)} is {size:g} pt; text takes {smallest:g} or more")
    if color and behind:
        needed = READABLE_LARGE if size >= 18 or (bold and size >= 14) else READABLE
        if (ratio := contrast(color, behind)) < needed:
            found.append(f"{quote(text)} has a contrast of {int(ratio * 10) / 10}:1 with what is behind it; it needs {needed:g}:1")
    return found


def paragraph_fonts(slide) -> bool:
    """Whether text takes its size or color from paragraph.font, which PowerPoint does not keep to when the text is edited."""
    for paragraph in slide.element.iter(f"{A}p"):
        default = paragraph.find(f"{A}pPr/{A}defRPr")
        if default is not None and len([*default.attrib, *default]) and any(
            run.find(f"{A}rPr") is None or not len([*run.find(f"{A}rPr").attrib, *run.find(f"{A}rPr")]) for run in paragraph.iterfind(f"{A}r")
        ):
            return True
    return False


def look(path) -> list[str]:
    from pptx import Presentation

    prs = Presentation(str(path))
    width, height = prs.slide_width / EMU, prs.slide_height / EMU
    slides = list(prs.slides)
    found = {}
    for number, slide in enumerate(slides, start=1):
        messages = slide_findings(slide, width, height)
        if paragraph_fonts(slide):
            messages.append("size or color is set on paragraph.font; set it on every run's font, as add_text does")
        for message in messages:
            found.setdefault(message, []).append(str(number))
    return [f"slide {', '.join(numbers)}: {message}" for message, numbers in found.items()]
