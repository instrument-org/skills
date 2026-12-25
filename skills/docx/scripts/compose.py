#!/usr/bin/env python3
"""Start a new Word document in the typeface, accent and density you choose; import it.

  import sys; sys.path.insert(0, sys.argv[1])  # this scripts folder, given on the command line
  from compose import add_field, add_numbered, add_table, new_document, set_style

Everything is set on Word styles, so the rest is plain python-docx: `add_heading`,
`add_paragraph(style="List Bullet")`. Call `set_style` again, or edit
`doc.styles[...]`, for whatever a document needs different.
"""

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing

try:
    from docx import Document
    from docx.enum.style import WD_STYLE_TYPE
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.opc.constants import RELATIONSHIP_TYPE
    from docx.oxml import OxmlElement, parse_xml
    from docx.oxml.ns import nsdecls, qn
    from docx.shared import Inches, Pt, RGBColor
except ImportError:  # pragma: no cover
    sys.exit(missing("python-docx"))

GRAY = "595959"

# Rules under the header, between rows and at the foot; no vertical lines.
TABLE_STYLE = """
<w:style {ns} w:type="table" w:customStyle="1" w:styleId="ReportTable">
  <w:name w:val="Report Table"/>
  <w:basedOn w:val="TableNormal"/>
  <w:qFormat/>
  <w:tblPr>
    <w:tblBorders>
      <w:bottom w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>
      <w:insideH w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>
    </w:tblBorders>
    <w:tblCellMar>
      <w:top w:w="70" w:type="dxa"/>
      <w:left w:w="115" w:type="dxa"/>
      <w:bottom w:w="70" w:type="dxa"/>
      <w:right w:w="115" w:type="dxa"/>
    </w:tblCellMar>
  </w:tblPr>
  <w:tblStylePr w:type="firstRow">
    <w:rPr><w:b/><w:color w:val="{accent}"/></w:rPr>
    <w:tcPr><w:tcBorders><w:bottom w:val="single" w:sz="8" w:space="0" w:color="{accent}"/></w:tcBorders></w:tcPr>
  </w:tblStylePr>
  <w:tblStylePr w:type="lastRow">
    <w:rPr><w:b/></w:rPr>
    <w:tcPr><w:tcBorders><w:top w:val="single" w:sz="8" w:space="0" w:color="{accent}"/></w:tcBorders></w:tcPr>
  </w:tblStylePr>
</w:style>"""


def _hex(color: str) -> str:
    digits = color.removeprefix("#").upper()
    if not re.fullmatch("[0-9A-F]{6}", digits):
        raise ValueError(f"{color!r} is not a color here: give six hex digits, such as 1F4E79")
    return digits


def set_style(doc, name: str, font: str | None = None, size: float | None = None, color: str | None = None,
              bold: bool | None = None, **paragraph):
    """Set what is given of a style: its font, point size, RRGGBB color, bold, and `paragraph_format` attributes by name."""
    style = doc.styles[name]
    if font is not None:
        style.font.name = font
        # The default styles name a theme font, which Word uses over the one set beside it.
        for theme in ("w:asciiTheme", "w:hAnsiTheme"):
            style.element.rPr.find(qn("w:rFonts")).attrib.pop(qn(theme), None)
    if size is not None:
        style.font.size = Pt(size)
    if color is not None:
        style.font.color.rgb = RGBColor.from_string(_hex(color))
    if bold is not None:
        style.font.bold = bold
    for key, value in paragraph.items():
        setattr(style.paragraph_format, key, value)
    return style


def new_document(*, heading: str, text: str, accent: str, size: float, line: float, margin: float,
                 page: tuple[float, float] = (8.5, 11)):
    """A new Document with every style a report uses set.

    `heading` and `text` are typefaces, `accent` an RRGGBB color for the title,
    headings and table header, `size` the text's points, which the other sizes
    follow, `line` its line spacing, `margin` all four margins and `page` the
    page's width and height in inches.
    """
    accent = _hex(accent)
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = (Inches(side) for side in page)
    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(margin)

    headings = [f"Heading {level}" for level in range(1, 10)]
    for name in ("Title", "Subtitle", "Caption", *headings):
        doc.styles[name].element.get_or_add_rPr().clear()
    set_style(doc, "Normal", font=text, size=size, space_after=Pt(size * 0.6), line_spacing=line)
    title = set_style(doc, "Title", font=heading, size=size * 2.4, color=accent, space_after=Pt(4))
    for rule in title.element.xpath("w:pPr/w:pBdr"):
        rule.getparent().remove(rule)
    set_style(doc, "Subtitle", font=text, size=size * 1.1, color=GRAY, space_after=Pt(size * 2))
    for name, scale in zip(headings, (1.5, 1.2, 1.05, 1, 1, 1, 1, 1, 1)):
        set_style(doc, name, font=heading, size=size * scale, color=accent, bold=True,
                  space_before=Pt(size * scale * 1.2), space_after=Pt(size * 0.4))
    for name in ("List Bullet", "List Number"):
        set_style(doc, name, font=text, size=size, space_after=Pt(size * 0.6))
    quote = set_style(doc, "Intense Quote", color=accent)
    (rule,) = quote.element.xpath("w:pPr/w:pBdr/w:bottom")
    rule.attrib.pop(qn("w:themeColor"))
    rule.set(qn("w:color"), accent)
    set_style(doc, "Caption", font=text, size=size * 0.85, color=GRAY)
    for name in ("Header", "Footer"):
        set_style(doc, name, font=text, size=size * 0.8, color=GRAY)
    for name, side in (("Table Text", WD_ALIGN_PARAGRAPH.LEFT), ("Table Figure", WD_ALIGN_PARAGRAPH.RIGHT)):
        doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH).base_style = doc.styles["Normal"]
        set_style(doc, name, font=text, size=size * 0.95, alignment=side, space_after=Pt(0), line_spacing=1)
    doc.styles.element.append(parse_xml(TABLE_STYLE.format(ns=nsdecls("w"), accent=accent)))

    # python-docx's template says python-docx made the file, in 2013, and that it
    # has one page, which Instrument's viewer shows for NUMPAGES.
    rels = doc.part.package.rels
    for rel_id in [key for key, rel in rels.items() if rel.reltype == RELATIONSHIP_TYPE.EXTENDED_PROPERTIES]:
        del rels[rel_id]
    properties = doc.core_properties
    properties.author = properties.comments = ""
    properties.created = properties.modified = datetime.now(timezone.utc)
    return doc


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


def add_table(doc, rows, widths, figures=(), total=None):
    """Add a table whose first row is a header repeated on every page, to a document `new_document` made.

    `widths` is one number of inches per column, `figures` the indexes of the
    columns of numbers, which align right. With `total` the last row is a total:
    it lists the indexes of the columns that add up, and a sum that is wrong
    stops the script.
    """
    if total is not None:
        check_total(rows, total)
    if "Report Table" not in doc.styles:
        raise ValueError(
            "add_table uses the styles new_document makes, and this document has none: "
            "use doc.add_table with a table style the document has"
        )
    section = doc.sections[-1]
    room = (section.page_width - section.left_margin - section.right_margin) / Inches(1)
    if sum(widths) > room + 0.01:
        raise ValueError(f"the columns total {sum(widths):.2f} in and the text is {room:.2f} in wide")
    table = doc.add_table(rows=len(rows), cols=len(widths), style="Report Table")
    table.autofit = False
    for column, width in zip(table.columns, widths):
        column.width = Inches(width)
    for row, values in zip(table.rows, rows):
        for index, (cell, value) in enumerate(zip(row.cells, values, strict=True)):
            cell.width = Inches(widths[index])
            cell.text = str(value)
            cell.paragraphs[0].style = "Table Figure" if index in figures else "Table Text"
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    if total is not None:
        look = table._tbl.tblPr.find(qn("w:tblLook"))
        look.set(qn("w:lastRow"), "1")
        look.set(qn("w:val"), "04E0")  # the same flags as one number, which older readers take
    return table


def add_numbered(doc, text: str = "", start: int = 1):
    """Add a numbered list item: the next number after an item right above it, else `start`."""
    above = doc.element.body.xpath("./*[not(self::w:sectPr)][last()]/self::w:p")
    paragraph = doc.add_paragraph(text, style="List Number")
    if above and above[0].style == paragraph._p.style:
        if above[0].pPr.numPr is None:
            return paragraph
        num_id = above[0].pPr.numPr.numId.val
    else:
        # Every paragraph of the style shares one count unless it names a w:num of its own.
        numbering = doc.part.numbering_part.element
        shared = numbering.num_having_numId(paragraph.style.element.pPr.numPr.numId.val)
        num = numbering.add_num(shared.abstractNumId.val)
        num.add_lvlOverride(ilvl=0).add_startOverride(start)
        num_id = num.numId
    number = paragraph._p.get_or_add_pPr().get_or_add_numPr()
    number.get_or_add_ilvl().val, number.get_or_add_numId().val = 0, num_id
    return paragraph


def add_field(paragraph, code: str) -> None:
    """Add a value Word computes, such as PAGE or NUMPAGES."""
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), code)
    field.append(paragraph.add_run("1")._r)
    paragraph._p.append(field)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
