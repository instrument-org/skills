#!/usr/bin/env python3
"""Start a new deck in the typefaces and colors you choose, and add slides to it; import it.

  import sys; sys.path.insert(0, sys.argv[1])  # this scripts folder, given on the command line
  from compose import add_bars, add_closing, add_figures, add_picture, add_points, add_slide, add_table, add_text, new_deck, save_deck

Fonts and colors are set in the theme and named by slot, so a slide keeps its
look when someone edits it. A deck, a slide and a shape are python-pptx's own:
use its methods for whatever these functions do not do.
"""

import argparse
import re
import sys
from copy import deepcopy
from pathlib import Path
from xml.sax.saxutils import quoteattr

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _color import READABLE, contrast, mix
from _setup import missing

try:
    from PIL import Image
    from pptx import Presentation
    from pptx.chart.axis import CategoryAxis, ValueAxis
    from pptx.chart.data import ChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_LABEL_POSITION, XL_TICK_MARK
    from pptx.enum.dml import MSO_THEME_COLOR
    from pptx.enum.shapes import MSO_SHAPE, PP_PLACEHOLDER
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.oxml import parse_xml
    from pptx.oxml.ns import nsdecls, qn
    from pptx.util import Inches, Pt
except ImportError:  # pragma: no cover
    sys.exit(missing("python-pptx"))

from create import fit_layouts, hex_color, muted_text, set_theme

LEFT, WIDTH = 0.67, 12.0  # inches; the frame every layout's title keeps
PLAIN_TABLE = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # PowerPoint's "No Style, No Grid"


def new_deck(*, heading: str, body: str, text: str, background: str, accents: list[str], title_size: int = 30):
    """An empty 13.333 x 7.5 in deck with its look in the theme.

    `heading` and `body` are typefaces, `text`, `background` and `accents`
    six-digit hex colors, the main accent first and at most five.
    """
    text, background, *accents = (hex_color(color) for color in (text, background, *accents))
    if not 1 <= len(accents) <= 5:
        raise ValueError("accents takes one to five colors")
    if (ratio := contrast(text, background)) < READABLE:
        raise ValueError(f"text {text} has a contrast of {ratio:.1f}:1 with the background; it needs {READABLE}:1")
    deck = Presentation()
    fit_layouts(deck, title_size)
    set_theme(deck, [heading, body], text, background, muted_text(text, background), mix(text, background, 0.08), accents)
    return deck


def add_slide(deck, layout: str, title: str, texts: dict[int, str] | None = None, notes: str = ""):
    """Add a slide by its layout's name; `texts` is by placeholder index, a paragraph a line."""
    layouts = {each.name: each for each in deck.slide_layouts}
    if layout not in layouts:
        raise ValueError(f'no layout "{layout}"; the deck has {", ".join(layouts)}')
    slide = deck.slides.add_slide(layouts[layout])
    slide.shapes.title.text = title
    for index, text in (texts or {}).items():
        slide.placeholders[index].text = text
    if notes:
        slide.notes_slide.notes_text_frame.text = notes
    if layout not in {"Title Slide", "Section Header"}:
        for holder in slide.slide_layout.placeholders:  # python-pptx leaves the slide number behind
            if holder.placeholder_format.type == PP_PLACEHOLDER.SLIDE_NUMBER:
                number = deepcopy(holder.element)
                number.nvSpPr.cNvPr.set("id", str(max(shape.shape_id for shape in slide.shapes) + 1))
                slide.shapes._spTree.append(number)
    return slide


def _look(paragraphs, size: float, color, bold: bool, align=None):
    for paragraph in paragraphs:
        paragraph.alignment = align
        for run in paragraph.runs:  # set on paragraph.font it is lost when someone edits the text
            run.font.size, run.font.bold, run.font.color.theme_color = Pt(size), bold, color


def add_text(slide, text: str, left: float, top: float, width: float, height: float, size: float = 20,
             color=MSO_THEME_COLOR.TEXT_1, bold: bool = False):
    """Add words the layout has no placeholder for, at a frame in inches."""
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.word_wrap, frame.margin_left, frame.margin_right, frame.text = True, 0, 0, text
    _look(frame.paragraphs, size, color, bold)
    return box


def _ems(text: str) -> float:
    """How wide a line of bold text runs, in multiples of its size, in a wide face such as Verdana."""
    return sum(0.4 if char in " .,:;'-|()" else 0.72 for char in text)


def add_figures(slide, figures: list[tuple[str, str]], text: str, highlight: str | None = None):
    """Fill the slide with two to four cards in a row, each a figure and what it is, and under them what they mean.

    `text` is that meaning, one to three sentences, a paragraph a line;
    `highlight` is the figure the title is about.
    """
    if not 2 <= len(figures) <= 4:
        raise ValueError("add_figures takes two to four figures")
    if highlight is not None and highlight not in [figure for figure, _ in figures]:
        raise ValueError(f"no figure {highlight!r} to highlight")
    gap, margin = 0.3, 0.3
    width = (WIDTH - gap * (len(figures) - 1)) / len(figures)
    top, height = 1.8, 3.0
    size = min(54, int((width - 2 * margin) * 72 / max(_ems(figure) for figure, _ in figures)))
    small = 22 if len(figures) < 4 else 20
    for index, (figure, meaning) in enumerate(figures):
        card = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(LEFT + index * (width + gap)), Inches(top), Inches(width), Inches(height))
        card.name = f"Figure: {meaning}"
        card.shadow.inherit = False
        loud = figure == highlight
        card.fill.solid()
        card.fill.fore_color.theme_color = MSO_THEME_COLOR.TEXT_1 if loud else MSO_THEME_COLOR.BACKGROUND_2
        card.line.fill.background()
        frame = card.text_frame
        frame.word_wrap, frame.vertical_anchor = True, MSO_ANCHOR.TOP  # the figures line up however long their meanings run
        frame.margin_left = frame.margin_right = Inches(margin)
        frame.margin_top = Inches((height - 1.2 * (size + 2 * small) / 72) / 2)  # centers a figure and two lines under it
        frame.text = f"{figure}\n{meaning}"
        _look(frame.paragraphs[:1], size, MSO_THEME_COLOR.BACKGROUND_1 if loud else MSO_THEME_COLOR.ACCENT_1, True, PP_ALIGN.LEFT)
        _look(frame.paragraphs[1:], small, MSO_THEME_COLOR.BACKGROUND_1 if loud else MSO_THEME_COLOR.TEXT_1, False, PP_ALIGN.LEFT)
        frame.paragraphs[1].space_before = Pt(6)
    meaning = add_text(slide, text, LEFT, top + height + 0.3, WIDTH, 1.6, size=22)
    for paragraph in meaning.text_frame.paragraphs[1:]:
        paragraph.space_before = Pt(8)


_FIGURE = re.compile(r"\(?(-?)[^\d.(-]*(-?)([\d,]*\.?\d+)(?:\s*(K|M|B|bn)(?![A-Za-z]))?[^\d]*", re.IGNORECASE)
_TIMES = {"k": 1e3, "m": 1e6, "b": 1e9, "bn": 1e9}


def _number(text) -> float | None:
    """What a cell says as one number: "-$500", "(500)", "\u2212500" and "$1.2M" included."""
    text = re.sub("[\u2212\u2013]", "-", str(text).strip())
    found = _FIGURE.fullmatch(text)
    if not found:
        return None
    before, after, digits, times = found.groups()
    value = float(digits.replace(",", "")) * _TIMES.get((times or "").lower(), 1)
    return -value if text.startswith("(") or before or after else value


def check_total(rows, total) -> None:
    """Raise when the last row is not the sum of the ones between it and the header, in the columns `total` names."""
    for column in total:
        values = [_number(row[column]) for row in rows[1:]]
        if None in values:
            raise ValueError(f'"{rows[0][column]}" has a cell that is not a number, so it has no total')
        *parts, stated = values
        if abs(sum(parts) - stated) > 0.005 + 1e-9 * abs(stated):
            raise ValueError(f'the total of "{rows[0][column]}" says {rows[-1][column]}, and its rows add up to {sum(parts):,.10g}')


def _plain(table, widths):
    table._tbl.tblPr.find(qn("a:tableStyleId")).text = PLAIN_TABLE
    table.horz_banding = False
    for column, share in zip(table.columns, widths, strict=True):
        column.width = Inches(WIDTH * share / sum(widths))
    return table


def _rule_under(cell):
    cell._tc.get_or_add_tcPr().insert(0, parse_xml(
        f'<a:lnB {nsdecls("a")} w="9525"><a:solidFill><a:schemeClr val="accent6"/></a:solidFill></a:lnB>'
    ))


def add_points(slide, points: list[tuple[str, str]]):
    """Fill the slide with two to six points to talk through, each up to four words in bold and the detail beside them."""
    if not 2 <= len(points) <= 6:
        raise ValueError("add_points takes two to six points; split the rest onto another slide")
    height = min(1.5, 4.8 / len(points))
    size = {2: 32, 3: 32, 4: 28}.get(len(points), 24)
    lead = max(3.0, max(_ems(words) for words, _ in points) * size / 72 + 0.4)
    if lead > WIDTH / 2:
        longest = max((words for words, _ in points), key=_ems)
        raise ValueError(f"{longest!r} is too long to lead a point; keep two to four words and move the rest to the detail")
    shape = slide.shapes.add_table(len(points), 2, Inches(LEFT), Inches(1.75), Inches(WIDTH), Inches(height * len(points)))
    table = _plain(shape.table, [lead, WIDTH - lead])
    table.first_row = False
    for index, (row, point) in enumerate(zip(table.rows, points)):
        row.height = Inches(height)
        for cell, text, color, bold in zip(row.cells, point, (MSO_THEME_COLOR.ACCENT_1, MSO_THEME_COLOR.TEXT_1), (True, False), strict=True):
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left, cell.margin_right = 0, Inches(0.3)
            cell.text = text
            _look(cell.text_frame.paragraphs, size if bold else size - 4, color, bold, PP_ALIGN.LEFT)
            if index < len(points) - 1:
                _rule_under(cell)
    return table


def add_table(slide, rows, widths, figures=(), total=None, highlight: str | None = None, top: float = 1.75, size: float = 20):
    """Add a table the width of the title, under it; the first row is the header.

    `widths` are the columns' shares of that width, and `figures` the indexes of
    the columns of numbers, which align right. With `total` the last row is a
    total: it lists the indexes of the columns that add up, and a sum that is
    wrong stops the script. `highlight` is the first cell of the row the title is about.
    """
    if total is not None:
        check_total(rows, total)
    if highlight is not None and highlight not in [row[0] for row in rows]:
        raise ValueError(f"no row {highlight!r} to highlight")
    height = min(0.72, 4.9 / len(rows))
    shape = slide.shapes.add_table(len(rows), len(widths), Inches(LEFT), Inches(top), Inches(WIDTH), Inches(height * len(rows)))
    table = _plain(shape.table, widths)
    for index, (row, values) in enumerate(zip(table.rows, rows)):
        row.height = Inches(height)
        header, last = index == 0, total is not None and index == len(rows) - 1
        loud = highlight is not None and values[0] == highlight
        for column, (cell, value) in enumerate(zip(row.cells, values, strict=True)):
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = cell.margin_right = Inches(0.15)
            cell.text = str(value)
            color = MSO_THEME_COLOR.BACKGROUND_1 if header else MSO_THEME_COLOR.ACCENT_1 if loud else MSO_THEME_COLOR.TEXT_1
            _look(cell.text_frame.paragraphs, size, color, header or last or loud, PP_ALIGN.RIGHT if column in figures else PP_ALIGN.LEFT)
            if header or last:
                cell.fill.solid()
                cell.fill.fore_color.theme_color = MSO_THEME_COLOR.TEXT_1 if header else MSO_THEME_COLOR.BACKGROUND_2
            elif index < len(rows) - 1:
                _rule_under(cell)
    return table


def _label_line(series, categories, values, highlight, number_format):
    """Label a line's ends and its highlight, each on the side the line does not run through."""
    marked = {0, len(values) - 1} | ({categories.index(highlight)} if highlight else set())
    for index in marked:
        beside = [*values[max(index - 1, 0):index], *values[index + 1:index + 2]]
        label = series.points[index].data_label
        label.position = XL_LABEL_POSITION.BELOW if values[index] < min(beside, default=0) else XL_LABEL_POSITION.ABOVE
        label.font.bold = highlight is not None and categories[index] == highlight
        # python-pptx writes a point's label without what it shows.
        element = label._get_or_add_dLbl()
        for tag, shown in (("c:showLegendKey", 0), ("c:showVal", 1), ("c:showCatName", 0), ("c:showSerName", 0)):
            element.find(qn(tag)).set("val", str(shown))
        element.insert(1, parse_xml(f'<c:numFmt {nsdecls("c")} formatCode={quoteattr(number_format)} sourceLinked="0"/>'))


def match_deck(slide, chart) -> None:
    """Take the white card off a chart and give its words and lines the deck's colors, which a dark deck swaps."""
    chart.font.color.theme_color = MSO_THEME_COLOR.TEXT_2
    if chart.has_legend:
        chart.legend.font.color.theme_color = MSO_THEME_COLOR.TEXT_2
    for tag in ("c:catAx", "c:dateAx", "c:valAx"):
        for element in chart._chartSpace.chart.plotArea.findall(qn(tag)):
            axis = ValueAxis(element) if tag == "c:valAx" else CategoryAxis(element)
            axis.format.line.color.theme_color = MSO_THEME_COLOR.TEXT_2
            if axis.has_major_gridlines:
                axis.major_gridlines.format.line.color.theme_color = MSO_THEME_COLOR.BACKGROUND_2
    space = chart._chartSpace
    clear = f'<c:spPr {nsdecls("c", "a")}><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>'
    space.chart.plotArea.append(parse_xml(clear))
    space.chart.addnext(parse_xml(clear))
    mapping = slide.slide_layout.slide_master.element.find(qn("p:clrMap")).attrib
    space.chart.addprevious(space.makeelement(qn("c:clrMapOvr"), dict(mapping)))


def add_bars(slide, title: str, categories: list[str], values, highlight: str | None = None,
             number_format: str = "#,##0", kind=XL_CHART_TYPE.COLUMN_CLUSTERED):
    """Add a native chart of one series to a "Chart and Takeaway" slide; `highlight` is the category the title is about."""
    data = ChartData(number_format=number_format)
    data.categories = categories
    data.add_series(title, values)
    chart = slide.placeholders[13].insert_chart(kind, data).chart
    chart.font.size = Pt(16)
    chart.has_title = True
    chart.chart_title.text_frame.text = title
    chart.has_legend = False
    plot = chart.plots[0]
    plot.vary_by_categories = False
    line = kind in {XL_CHART_TYPE.LINE, XL_CHART_TYPE.LINE_MARKERS}
    if not line:
        plot.has_data_labels = True
        plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    if min((value for value in values if value is not None), default=0) >= 0:
        chart.value_axis.minimum_scale = 0
    else:
        chart.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW  # clear of the bars under zero
    chart.value_axis.visible = False  # the labels carry the values
    chart.value_axis.has_major_gridlines = False
    chart.category_axis.major_tick_mark = XL_TICK_MARK.NONE
    chart.category_axis.reverse_order = kind == XL_CHART_TYPE.BAR_CLUSTERED  # horizontal bars start at the bottom
    if line:
        plot.series[0].smooth = False
        plot.series[0].format.line.width = Pt(3.5)
        _label_line(plot.series[0], categories, values, highlight, number_format)
    else:
        plot.gap_width = 60
        bars = plot.series[0]
        bars.invert_if_negative = False  # left out, some apps draw a loss upward or in white
        parts = [(bars, MSO_THEME_COLOR.ACCENT_6 if highlight else MSO_THEME_COLOR.ACCENT_1)]
        if highlight:
            parts.append((bars.points[categories.index(highlight)], MSO_THEME_COLOR.ACCENT_1))
        for part, slot in parts:
            part.format.fill.solid()
            part.format.fill.fore_color.theme_color = slot
    match_deck(slide, chart)
    return chart


def add_picture(slide, path, alt: str, left: float, top: float, width: float, height: float):
    """Add a picture as large as fits a frame in inches, undistorted, with its alt text."""
    with Image.open(path) as image:
        scale = min(width / image.width, height / image.height)
        size = image.width * scale, image.height * scale
    picture = slide.shapes.add_picture(
        str(path), Inches(left + (width - size[0]) / 2), Inches(top + (height - size[1]) / 2), Inches(size[0]), Inches(size[1])
    )
    picture._element.nvPicPr.cNvPr.set("descr", alt)
    return picture


def add_closing(deck, decision: str, next_step: str, facts: list[tuple[str, str]], notes: str = ""):
    """Add the last slide: the decision, what follows it, and two or three facts, each a figure or a few words with a sentence on why it counts.

    `next_step` is who does what by when once they decide; pass "" when you do not know.
    """
    slide = add_slide(deck, "Closing", decision, {13: next_step, 14: "\n".join(part for fact in facts for part in fact)}, notes)
    for meaning in slide.placeholders[14].text_frame.paragraphs[1::2]:
        meaning.level = 1
    return slide


def save_deck(deck, path) -> None:
    """Save the deck, first taking off each placeholder left empty, which would show "Click to add text"."""
    for slide in deck.slides:
        for holder in list(slide.placeholders):
            if holder.has_text_frame and not holder.text_frame.text:
                holder.element.getparent().remove(holder.element)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    deck.save(path)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
