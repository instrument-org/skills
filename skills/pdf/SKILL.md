---
name: pdf
description: "Read, create, and edit PDF files (.pdf): design new documents in HTML printed by the browser; read, OCR, export to Markdown with tables, fill forms, redact, merge, split, stamp and edit text with the darkline command."
---

# PDF

Two tools do the work. A PDF someone will read is a designed page, and the best layout engine here is the browser: write a new document as HTML and CSS, print it with `agent-browser pdf`, check it, and look at what printed. Everything done to a PDF that already exists (reading it, pulling out its tables, reading a scan, filling a form, redacting, merging, splitting, stamping, changing its text, rendering its pages) is a `darkline` command. The Python libraries below are for generating a document from data and for drawing.

## Runtime

`darkline` is a shell command, downloaded the first time it runs (about 20 MB, once per computer). `darkline <command> --help` gives a command's flags and `darkline commands` lists every command. If it cannot be downloaded, it says so; then use the Python libraries.

- A command that writes a PDF takes `-o <file>` and never overwrites its input unless given `--in-place`. A folder named in `-o` must exist first: `mkdir -p` it.
- Pages are 1-based: `-p 1-5,9`, `3-`, `last`, `odd`. A range past the last page is an error, not a shorter range, so read `page_count` from `darkline info <file> --json` before naming pages near the end.
- `--json` gives machine output; read it rather than parsing the human lines.
- Quote every path; attachments often have spaces in their names.

The app installs locked versions of `reportlab`, `svglib`, and Pillow when this skill is loaded. Run Python with `python`; do not reinstall these packages. `agent-browser`, the task's browser, is a shell command; where it is not available, build with ReportLab instead.

Run commands from your work folder, and run bundled scripts by the full path shown when the skill loads; do not change into the skill directory.

Prefer a saved `.py` file for repeatable generation. If using a heredoc, quote its delimiter (`<<'PY'`) so shell expansion cannot alter dollar amounts or other document content.

## Choose an approach

| Need                                                                                           | Approach                                                      |
| ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| A document a person reads: proposal, one-pager, letter, resume, report, invoice, handout, menu | Write HTML and CSS, print it with `agent-browser pdf`         |
| Hundreds of pages generated from data, or every element at fixed coordinates                   | Write a ReportLab Platypus script                             |
| SVG to vector PDF, or SVG in a generated document                                              | Inline it in HTML and print, or `svglib` in ReportLab         |
| Read a PDF, or turn it into Markdown                                                           | `darkline text` or `darkline export --to md`                  |
| A table out of a PDF                                                                           | `darkline export --to md` or `--to xlsx`                      |
| A scanned PDF or a photo of a page                                                             | Add `--ocr auto` to `text` or `export`                        |
| Find text, or every email, phone, card or IBAN                                                 | `darkline find`                                               |
| Fill an interactive form                                                                       | `darkline forms`, then `darkline form fill`                   |
| Fill a scanned or non-interactive form                                                         | Use `overlay-form.py`                                         |
| Remove text for good                                                                           | `darkline redact`                                             |
| Merge, split, reorder, rotate, delete or insert pages                                          | `darkline merge`, `split`, `pages`, `rotate`                  |
| Watermark, page numbers, Bates numbers                                                         | `darkline stamp`, `darkline number`                           |
| Change a word or a line already on the page                                                    | `darkline replace` or `darkline edit-text`                    |
| Images into a PDF, or an image onto a page                                                     | `darkline images-to-pdf`, `darkline add-image`                |
| Make a file smaller, or under an upload limit                                                  | `darkline compress` (`--target 2M`)                           |
| Two versions: what changed                                                                     | `darkline diff`                                               |
| Confirm a finished PDF                                                                         | `check-pdf.py`, then `darkline render` every page and read it |

## Recipe: design in HTML, print with the browser

CSS gives you a grid, real tables, a type scale, running headers and page breaks without placing anything by coordinate, so trying a different layout is an edit rather than a rewrite. The browser is Chromium, so what you check is what prints.

**Decide the design first**, in a comment at the top of the file: who reads it and what they do next; the one element that should be loudest; what recedes; and the structure the content falls into. Hierarchy comes from size, weight and gray, not from making every heading bold. Structure is usually a grid: labels in a narrow column with their content aligned in a second one, a table wherever there are figures to compare or add up, a timeline as rows rather than paragraphs. "Simple" or "minimal" means few type sizes, one or two grays, and generous space, not the absence of a grid. "Neutral" means white paper and gray ink; tint the page only when asked.

**Write `<job>/<name>.html`** on these mechanics:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>Document title</title>
    <style>
      @page {
        size: letter;
        margin: 0.75in;
        @bottom-right {
          content: counter(page) " of " counter(pages);
          font-size: 8pt;
          color: #888;
        }
      }
      html {
        font-family:
          -apple-system, "Segoe UI", "Helvetica Neue", Arial, sans-serif;
        font-size: 10pt;
        line-height: 1.45;
        color: #1c1c1c;
      }
      table {
        width: 100%;
        border-collapse: collapse;
        font-variant-numeric: tabular-nums;
      }
      h2 {
        break-after: avoid;
      }
      tr,
      figure {
        break-inside: avoid;
      }
    </style>
  </head>
  <body>
    ...
  </body>
</html>
```

- `@page` sets the paper: `letter` (8.5 x 11 in, 7 in wide inside 0.75 in margins), `A4`, or `landscape` after either. Size type and space in `pt` or `in`; body text between 9 and 11pt.
- Margin boxes (`@top-left`, `@bottom-center`, ...) carry running headers, footers and page numbers; `counter(pages)` is the total. `break-before: page` starts a new page.
- When the request gives a page count, design for it from the start. If the print runs over, cut or tighten copy and spacing before shrinking type. A one-page document fills its page or ends deliberately, never with an empty band below.
- A background on `html` or `body` stops at the print margins and leaves a white frame. A tinted sheet needs `@page { margin: 0 }` with the margin moved to padding on a wrapper, which gives up the margin boxes.
- A chart is inline SVG drawn from the data, computed by a short script, never a screenshot.
- The system font stack above is always there. A web font from Google Fonts works when the computer is online; confirm in the rendered pages that it printed.

**Print, check, render and look.** Add `--pages <count>` to `check-pdf.py` only when the request named a page count, such as `--pages 1` for a one-pager. After editing the HTML, run `agent-browser open` again before printing, or you print the old page.

```bash
agent-browser open <job>/<name>.html
agent-browser pdf <job>/<name>.pdf
python <pdf-skill-path>/scripts/check-pdf.py <job>/<name>.pdf
mkdir -p <job>/pdf-preview
darkline render <job>/<name>.pdf --dpi 110 -o "<job>/pdf-preview/page-{page}.png"
```

**Review it as a designer would, then revise.** Is exactly one thing loudest? Do labels, dates and footers recede? Do columns and numbers line up down the page? Are figures in a table, right-aligned, with any total set apart? If a revision still reads like a word processor's defaults, change the structure, not the numbers. Keep the HTML beside the PDF in the job's folder, so a later change is an edit to the page and a reprint.

## Recipe: read a PDF

```bash
darkline info "$INSTRUMENT_ATTACHMENTS/report.pdf" --json
darkline text "$INSTRUMENT_ATTACHMENTS/report.pdf" -p 1-3
darkline export "$INSTRUMENT_ATTACHMENTS/report.pdf" --to md -o report/report.md
```

`info` gives the page count, metadata, and per page what it is made of: a page with no text is a scan or a drawing. `text` is the words in reading order (`--layout` keeps columns side by side). `export --to md` keeps headings, lists, footnotes and tables as Markdown tables, and is the way to hand a long PDF to yourself to read; read the Markdown, not the raw text.

A scan has no text to read until it is recognised. Add `--ocr auto` to `text` or `export`: it recognises the pages and images with no text and leaves the rest as they are. The first recognition on a Mac can take half a minute while the system loads its models; later pages take a fraction of a second. Nothing here writes a searchable text layer back into the PDF; say so if one is asked for.

To find text: `darkline find <file> "phrase"` counts matches per page; `--regex` takes a pattern, `--pattern email` (or `phone`, `card`, `iban`, `date`, `url`) finds a kind of text with each match checked, and `--detail text` shows each match in context. `darkline grep "phrase" <folder>` searches many PDFs at once.

## Recipe: pull a table out

```bash
darkline export "$INSTRUMENT_ATTACHMENTS/report.pdf" -p 21 --to md -o table/page-21.md
darkline export "$INSTRUMENT_ATTACHMENTS/report.pdf" -p 21 --to xlsx -o table/page-21.xlsx
```

Find the page first (`darkline find <file> "Table 3" --detail text`), then export just that page. Markdown gives the table to read or to turn into CSV with a short script; `--to xlsx` writes each table as a worksheet with numbers as numbers. A table that comes out split or merged wrongly usually reads better with `--tables stream` (columns found by alignment) or `--tables lattice` (ruled tables only). Render the page and compare a few rows, totals included, before handing the numbers on.

## Recipe: fill an interactive form

```bash
darkline forms "$INSTRUMENT_ATTACHMENTS/form.pdf" --json
mkdir -p form && darkline render "$INSTRUMENT_ATTACHMENTS/form.pdf" -p 1 -o "form/blank-{page}.png"
darkline form fill "$INSTRUMENT_ATTACHMENTS/form.pdf" \
  --set 'topmostSubform[0].Page1[0].f1_01[0]=Alice Example' \
  --set 'topmostSubform[0].Page1[0].c1_1[0]=true' \
  -o form/filled.pdf --json
darkline forms form/filled.pdf --filled
```

`forms` lists each field's `name`, `type`, current `value`, choice `options`, and every widget's `page` and `rect` (`[left, top, right, bottom]` in points from the page's top-left). Field names are often codes such as `f1_04[0]`, so render the blank page and match each widget's rect to the label printed beside it before deciding what goes where.

A check box takes `true` or `false`, or one of its on-states; a choice field takes one of its options. With many values, put them in a JSON object and pass `--json-values values.json`.

Then confirm: in the `--json` report, every entry under `details.values` shows `to` as the value you set, and `forms --filled` lists them back. Render the filled pages and look. Darkline draws each field's appearance, so the values show in every viewer, and a form's XFA layer is dropped so no viewer shows the blank XFA copy instead.

## Recipe: redact

```bash
darkline find "$INSTRUMENT_ATTACHMENTS/contract.pdf" '\d{3}-\d{2}-\d{4}' --regex --detail text
darkline redact "$INSTRUMENT_ATTACHMENTS/contract.pdf" --regex '\d{3}-\d{2}-\d{4}' --remove-hidden -o redacted/contract.pdf
darkline find redacted/contract.pdf '\d{3}-\d{2}-\d{4}' --regex --detail count
```

Preview the matches with `find` first, so the pattern catches what was meant and nothing else. `redact` takes `--text` (case- and whitespace-flexible, across line breaks), `--regex`, `--pattern email|phone|card|iban|date|url`, or `--area PAGE:x,y,w,h` (points from the top-left), each repeatable. It removes the text, image pixels and annotations under each area, draws a black box (`--fill`), and re-extracts to prove the text is gone; it refuses to write when any remains. Never pass `--allow-incomplete`. `--remove-hidden` also takes the text out of bookmarks and the document's properties. Finish with the `find` above, which must report 0 matches, and render the pages to look.

## Recipe: data-generated document with ReportLab

Use Platypus when the document is a program's output at a scale where markup would be a program anyway, such as hundreds of pages of generated tables, or when every element sits at fixed coordinates. Let flowables place the content; hand-set `drawString` positions are how lines end up printed over each other. Keep the generation script so layout fixes are repeatable.

```python
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

output = Path("report.pdf")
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

## Recipe: fit a raster image in a Platypus document

ReportLab does not automatically constrain images to the document frame. Add the fitted image to `story` before `doc.build(story)`.

```python
import os

from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image as PDFImage


def fitted_image(path: str, max_width: float, max_height: float) -> PDFImage:
    width, height = ImageReader(path).getSize()
    scale = min(max_width / width, max_height / height, 1)
    return PDFImage(path, width=width * scale, height=height * scale)


story.append(
    fitted_image(
        os.path.join(os.environ["INSTRUMENT_ATTACHMENTS"], "chart.png"),
        frame_width,
        frame_height * 0.55,
    )
)
```

For mixed Markdown and images, `create-pdf.py` is a quick convenience. Put a Markdown image on its own line: `![alt](path)`. Raster images embed directly; SVG inputs are drawn as vectors with `svglib`.

## Recipe: SVG as vector PDF

For a page that is the SVG, or a designed document that holds one, put the SVG in the HTML page (inline `<svg>`, or `<img src="chart.svg">` beside the page) and print it as in the HTML recipe above. The browser draws SVG fully, CSS and text included, and prints it as vectors. Size the page to the drawing with `@page { size: <width> <height>; margin: 0; }` when the PDF should be the SVG alone.

To place an SVG in a ReportLab document while keeping it vector, read it with `svglib`, which turns it into a ReportLab drawing:

```python
import os
from pathlib import Path

from reportlab.graphics import renderPDF
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from svglib.svglib import svg2rlg

output = Path("chart-page.pdf")
output.parent.mkdir(parents=True, exist_ok=True)

drawing = svg2rlg(os.path.join(os.environ["INSTRUMENT_ATTACHMENTS"], "chart.svg"))
scale = min(504 / drawing.width, 315 / drawing.height)
drawing.scale(scale, scale)
drawing.width, drawing.height = drawing.width * scale, drawing.height * scale

page = canvas.Canvas(str(output), pagesize=letter)
# ReportLab measures from the bottom-left: this puts the drawing's top 72 points below the page's top.
renderPDF.draw(drawing, page, 54, letter[1] - 72 - drawing.height)
page.save()
```

In a Platypus story, append the scaled `drawing` as a flowable, as with an image.

PDF cannot preserve SVG or CSS animation. The renderer produces a static representation and may ignore animation styling. Tell the user when converting an animated source.

`svglib` does not fully honor stylesheets, class selectors or filters; the browser does. Render and inspect the PDF after conversion. If critical colors, strokes, or text styling are lost, make a PDF-specific copy of the SVG, inline the required presentation attributes on it, and regenerate the PDF. Do not modify an already delivered SVG just to make its PDF rendering work.

## Recipe: fill a non-interactive form

If `darkline forms` lists no fields, render the blank form and measure each entry area in PDF points. Coordinates for `overlay-form.py` start at the page's top-left; each box is `[x, top, width, height]`.

```json
{
  "fields": [
    {
      "page": 1,
      "box": [144, 96, 220, 18],
      "text": "Alice Example",
      "fontSize": 10,
      "minFontSize": 8,
      "align": "left",
      "color": "#000000"
    },
    {
      "page": 1,
      "box": [412, 214, 12, 12],
      "text": "X",
      "fontSize": 10,
      "align": "center"
    }
  ]
}
```

Validate before writing, then create a new PDF:

```bash
python <pdf-skill-path>/scripts/overlay-form.py "$INSTRUMENT_ATTACHMENTS/form.pdf" fields.json --validate-only
python <pdf-skill-path>/scripts/overlay-form.py "$INSTRUMENT_ATTACHMENTS/form.pdf" fields.json filled-form.pdf
```

The script writes page content, not editable form controls. It rejects rotated pages, overlapping or out-of-page boxes, and text that cannot fit at the minimum font size. Normalize page rotation before using it. Use only built-in PDF font aliases unless a task-specific script embeds the required font.

## Recipe: pages, stamps and edits

```bash
darkline merge a.pdf b.pdf -o merged.pdf
mkdir -p parts && darkline split merged.pdf --ranges '1-3;4-9;10-' -o 'parts/{stem}-{n}.pdf'
darkline pages in.pdf --delete 2-3 --rotate 90 --rotate-pages 1 -o out.pdf
darkline stamp in.pdf --text DRAFT --diagonal --opacity 0.2 -o draft.pdf
darkline number in.pdf --position bottom-right -o numbered.pdf
darkline compress in.pdf --target 2M -o small.pdf
darkline replace in.pdf --query 'Acme Inc.' --with 'Acme LLC' -o renamed.pdf
```

- `split` takes `--every N`, `--at 5,10` (a new file at each page), or `--ranges` separated by `;`, and its output pattern takes `{stem}`, `{n}`, `{start}` and `{end}`.
- `pages` reorders (`-p 3,1,2`), deletes, rotates, inserts blank pages (`--insert-blank`) or another file's pages (`--insert-file`, `--src-pages`, `--before`).
- `number --bates ACME-` numbers pages for legal production, counting on across every file given.
- `replace` changes text everywhere it matches, as an editor would, set in the page's own font where it has the letters. `edit-text --page N --match '<exact run>' --text '<new>'` changes one run; `darkline runs <file> -p N` lists them. Render the page after either and look: a longer word can run past its line.
- `add-text --page N --at x,y,w,h --text '...'` and `add-image --page N --box x,y,w,h --image logo.png` place new content; `images-to-pdf *.jpg --page-size letter -o scans.pdf` makes a PDF from images.
- `metadata set in.pdf --title '...' --author '...' -o out.pdf` sets properties; `metadata get` reads them.

## ReportLab layout traps

- `Paragraph` content uses XML-like markup. Escape dynamic text with `xml.sax.saxutils.escape` before adding intentional tags.
- Built-in fonts have limited glyph coverage. Register and use a suitable TTF font when the document needs characters they do not contain.
- Do not use Unicode subscript or superscript numerals with built-in fonts; they may render as black boxes. Use `<sub>` and `<super>` inside `Paragraph`.
- ReportLab canvas coordinates start at the bottom-left. darkline's boxes and `overlay-form.py`'s start at the top-left. Confirm coordinates before mixing them.
- Set table column widths explicitly. Use `Paragraph` cells for wrapping and `repeatRows=1` for multi-page tables.
- `KeepTogether` fails when its contents cannot fit on one page. Use it only for small groups; use heading styles with `keepWithNext` for section titles.
- A `SimpleDocTemplate` frame has six points of padding on each edge. Subtract 12 points from `doc.width` and `doc.height` when sizing full-frame content.
- Page dimensions are points: 72 points equal one inch. Use `letter`, `A4`, `landscape(...)`, or an explicit `(width, height)` tuple.

## Script index

Use these scripts only for operations they directly cover. Read [`reference.md`](reference.md) for their complete arguments before invoking one.

- `check-pdf.py`: Check a finished PDF for defects that are easy to miss in a render: lines printed over each other, text off the page, type too small to read, the wrong page count, a stranded last page, and a one-page document that stops partway down.
- `create-pdf.py`: Create a quick PDF from simple text or Markdown using reportlab.
- `overlay-form.py`: Place flattened text into top-left coordinate boxes on a non-interactive PDF form.

## Check, then look

After every creation or meaningful change, check the PDF that was actually written, then render every page:

```bash
PDF_PATH=<job>/report.pdf
python <pdf-skill-path>/scripts/check-pdf.py "$PDF_PATH"
mkdir -p pdf-preview
darkline render "$PDF_PATH" --dpi 150 -o "pdf-preview/page-{page}.png"
```

`check-pdf.py` prints one `FAIL` line per measured problem: lines printed over each other, text off the page, type under 6pt, the wrong page count, a stranded last page, and, with `--pages 1`, a one-pager that stops partway down. Fix each one in the source, never by hiding it, and run it again until it prints `pass`.

Then read every rendered PNG with the file-reading tool and compare it with the request. The check measures geometry, not design: clipped content, broken tables, missing images, literal markup, black boxes, weak spacing, and blurry graphics are yours to see. Do not deliver until the check passes and the latest look finds nothing to fix.

For a change to an existing PDF (a fill, a redaction, an edit), render the pages it touched and look, and `darkline diff before.pdf after.pdf --json` lists every change in text, pages and form values when you need to show what changed.
