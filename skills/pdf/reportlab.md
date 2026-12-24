# ReportLab

Recipes for a document generated with ReportLab Platypus, read from the pdf skill when its HTML route does not fit.

A script that reads a file the person sent takes its path from the command line: `python make_report.py "<path to chart.png>"`.

## A Platypus document

```python
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

output = Path("report/report.pdf")
output.parent.mkdir(parents=True, exist_ok=True)

styles = getSampleStyleSheet()
body = ParagraphStyle(
    "Body",
    parent=styles["BodyText"],
    fontName="Helvetica",
    fontSize=10.5,
    leading=15,
    textColor=colors.HexColor("#1f2937"),
    spaceAfter=8,
)

doc = SimpleDocTemplate(
    str(output),
    pagesize=letter,
    leftMargin=0.75 * inch,
    rightMargin=0.75 * inch,
    topMargin=0.7 * inch,
    bottomMargin=0.7 * inch,
    title="Quarterly report",
    author="Instrument",
)
frame_width = doc.width - 12
frame_height = doc.height - 12
story = [
    Paragraph("Quarterly report", styles["Title"]),
    Spacer(1, 0.18 * inch),
    Paragraph(escape("Revenue improved by 18% across the quarter."), body),
]
# Append any tables and images before this final build call.
doc.build(story)
```

For tables, insert this before `doc.build(story)`. Use `LongTable`, set column widths, wrap cell text in `Paragraph`, and repeat the header row:

```python
from reportlab.lib import colors
from reportlab.platypus import LongTable, Paragraph, TableStyle

rows = [
    [Paragraph("Region", body), Paragraph("Revenue", body)],
    [Paragraph("North", body), Paragraph("$124,000", body)],
]
table = LongTable(
    rows,
    colWidths=[frame_width * 0.65, frame_width * 0.35],
    repeatRows=1,
)
table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9ca3af")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]
    )
)
story.append(table)
```

## Fit a raster image in a Platypus document

ReportLab does not automatically constrain images to the document frame. Add the fitted image to `story` before `doc.build(story)`.

```python
import sys

from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image as PDFImage


def fitted_image(path: str, max_width: float, max_height: float) -> PDFImage:
    width, height = ImageReader(path).getSize()
    scale = min(max_width / width, max_height / height, 1)
    return PDFImage(path, width=width * scale, height=height * scale)


story.append(
    fitted_image(
        sys.argv[1],
        frame_width,
        frame_height * 0.55,
    )
)
```

## SVG as vector PDF in ReportLab

Read the SVG with `svglib`, which turns it into a ReportLab drawing:

```python
import sys
from pathlib import Path

from reportlab.graphics import renderPDF
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from svglib.svglib import svg2rlg

output = Path("chart/chart-page.pdf")
output.parent.mkdir(parents=True, exist_ok=True)

drawing = svg2rlg(sys.argv[1])
scale = min(504 / drawing.width, 315 / drawing.height)
drawing.scale(scale, scale)
drawing.width, drawing.height = drawing.width * scale, drawing.height * scale

page = canvas.Canvas(str(output), pagesize=letter)
# ReportLab measures from the bottom-left: this puts the drawing's top 72 points below the page's top.
renderPDF.draw(drawing, page, 54, letter[1] - 72 - drawing.height)
page.save()
```

In a Platypus story, append the scaled `drawing` as a flowable, as with an image.

`svglib` does not fully honor stylesheets, class selectors or filters; the browser does. Render and inspect the PDF after conversion. If critical colors, strokes, or text styling are lost, make a PDF-specific copy of the SVG, inline the required presentation attributes on it, and regenerate the PDF. Do not modify an already delivered SVG just to make its PDF rendering work.

## Layout traps

- `Paragraph` content uses XML-like markup. Escape dynamic text with `xml.sax.saxutils.escape` before adding intentional tags.
- Built-in fonts have limited glyph coverage. Register and use a suitable TTF font when the document needs characters they do not contain.
- Do not use Unicode subscript or superscript numerals with built-in fonts; they may render as black boxes. Use `<sub>` and `<super>` inside `Paragraph`.
- ReportLab canvas coordinates start at the bottom-left. darkline's boxes and `overlay-form.py`'s start at the top-left. Confirm coordinates before mixing them.
- Set table column widths explicitly. Use `Paragraph` cells for wrapping and `repeatRows=1` for multi-page tables.
- `KeepTogether` fails when its contents cannot fit on one page. Use it only for small groups; use heading styles with `keepWithNext` for section titles.
- A `SimpleDocTemplate` frame has six points of padding on each edge. Subtract 12 points from `doc.width` and `doc.height` when sizing full-frame content.
- Page dimensions are points: 72 points equal one inch. Use `letter`, `A4`, `landscape(...)`, or an explicit `(width, height)` tuple.
