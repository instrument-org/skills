---
name: pdf
description: "For any job on a PDF (.pdf), new or sent by the person: read, OCR, fill in, redact, merge, split, stamp, edit, design. Load it first, before opening or building the file."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`. Needs the `darkline` command, from https://github.com/anomalyco/darkline/releases, and `agent-browser` to print HTML."
---

# PDF

Two tools do the work. A PDF someone will read is a designed page, and the best layout engine here is the browser: write a new document as HTML and CSS, print it with `agent-browser pdf`, check it, and look at what printed. A PDF that already exists is read with `read_file`, and everything else done to it is a `darkline` command, except redacting, which is `redact.py`. The Python libraries below are for generating a document from data and for drawing.

## Runtime

`darkline` is a shell command that comes with Instrument. `darkline <command> --help` gives a command's flags and `darkline commands` lists every command.

- A command that writes a PDF takes `-o <file>` and never overwrites its input unless given `--in-place`. A folder named in `-o` must exist first: `mkdir -p` it.
- Pages are 1-based: `-p 1-5,9`, `3-`, `last`, `odd`. A range past the last page is an error, not a shorter range, so read `page_count` from `darkline info <file> --json` before naming pages near the end.
- `--json` gives machine output; read it rather than parsing the human lines.
- Quote every path; the files people send often have spaces in their names.

`python` has `reportlab`, `svglib`, and Pillow; do not install them. `agent-browser`, the task's browser, is a shell command; where it is not available, build with ReportLab instead.

Run commands from your work folder, and run bundled scripts by the full path shown when the skill loads; do not change into the skill directory.

If using a heredoc for Python, quote its delimiter (`<<'PY'`) so shell expansion cannot alter dollar amounts or other document content.

## Choose an approach

| Need                                                                                           | Approach                                                         |
| ---------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| A document a person reads: proposal, one-pager, letter, resume, report, invoice, handout, menu | Write HTML and CSS, print it with `agent-browser pdf`            |
| Hundreds of pages generated from data, or every element at fixed coordinates                   | Write a ReportLab Platypus script                                |
| SVG to vector PDF, or SVG in a generated document                                              | Inline it in HTML and print, or `svglib` in ReportLab            |
| Read a PDF, or answer a question from it                                                       | `read_file` on the PDF, with `pages` for some of it              |
| Turn a PDF into a Markdown file                                                                | `darkline export --to md`                                        |
| Turn a PDF into an editable Word document                                                      | `darkline export --to docx`                                      |
| A table out of a PDF                                                                           | `darkline export --to md` or `--to xlsx`                         |
| A scanned PDF or a photo of a page                                                             | Add `--ocr auto` to `text` or `export`                           |
| Find text, or every email, phone, card or IBAN                                                 | `darkline find`                                                  |
| Fill an interactive form                                                                       | `darkline forms`, then `darkline form fill`                      |
| Fill a scanned or non-interactive form                                                         | Use `overlay-form.py`                                            |
| Remove text for good, scanned pages included                                                   | `redact.py`                                                      |
| Merge, split, reorder, rotate, delete or insert pages                                          | `darkline merge`, `split`, `pages`, `rotate`                     |
| Watermark, page numbers, Bates numbers                                                         | `darkline stamp`, `darkline number`                              |
| Change a word or a line already on the page                                                    | `darkline replace` or `darkline edit-text`                       |
| Images into a PDF, or an image onto a page                                                     | `darkline images-to-pdf`, `darkline add-image`                   |
| Make a file smaller, or under an upload limit                                                  | `darkline compress` (`--target 2M`)                              |
| Add or remove a password                                                                       | `darkline encrypt`, `decrypt` (password in a file; see `--help`) |
| Two versions: what changed                                                                     | `darkline diff`                                                  |
| Confirm a finished PDF                                                                         | `check-pdf.py`, then `darkline render` every page and read it    |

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

Open the PDF itself with `read_file`: it gives each page's text and a picture of the page, so a chart, a scan, a crossed-out line or a ticked box is there to see. Do not turn it into text or images first. Past 20 pages, find the ones that matter with `darkline find "<file>" "phrase" --detail text` and pass them as `pages`. Where `read_file` does not open PDFs, or for a Markdown or text file to keep, use the commands below.

```bash
mkdir -p report
darkline info "<path to report.pdf>" --json
darkline text "<path to report.pdf>" -p 1-3
darkline export "<path to report.pdf>" --to md -o report/report.md
```

`info` gives the page count, metadata, and per page what it is made of: a page with no text is a scan or a drawing. `text` is the words in reading order (`--layout` keeps columns side by side). `export --to md` keeps headings, lists, footnotes and tables as Markdown tables. `--to docx` carries the same structure into Word, not the page's design; check it for headings that became body text and running headers that landed in it.

A scan has no text to read until it is recognized. Add `--ocr auto` to `text` or `export`: it recognizes the pages and images with no text and leaves the rest as they are. The first page on a Mac can take half a minute; later ones take a fraction of a second. On Linux it fails with `no OCR engine`: render the pages and read the images yourself. Nothing here writes a searchable text layer back into the PDF; say so if one is asked for.

To find text: `darkline find <file> "phrase"` counts matches per page; `--regex` takes a pattern, `--pattern email` (or `phone`, `card`, `iban`, `date`, `url`) finds a kind of text with each match checked, and `--detail text` shows each match in context. `darkline grep "phrase" <folder>` searches many PDFs at once.

## Recipe: pull a table out

```bash
mkdir -p table
darkline export "<path to report.pdf>" -p 21 --to md -o table/page-21.md
darkline export "<path to report.pdf>" -p 21 --to xlsx -o table/page-21.xlsx
```

Find the page first (`darkline find <file> "Table 3" --detail text`), then export just that page. Markdown gives the table to read or to turn into CSV with a short script; `--to xlsx` writes each table as a worksheet with numbers as numbers. A table that comes out split or merged wrongly usually reads better with `--tables stream` (columns found by alignment) or `--tables lattice` (ruled tables only). Render the page and compare a few rows, totals included, before handing the numbers on.

## Recipe: fill an interactive form

```bash
darkline forms "<path to form.pdf>" --json
mkdir -p form && darkline render "<path to form.pdf>" -p 1 -o "form/blank-{page}.png"
darkline form fill "<path to form.pdf>" \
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
darkline find "<path to contract.pdf>" '\d{3}-\d{2}-\d{4}' --regex --detail text
python <pdf-skill-path>/scripts/redact.py "<path to contract.pdf>" --regex '\d{3}-\d{2}-\d{4}' --text 'Alice Example' --output redacted/contract.pdf
mkdir -p redacted/preview && darkline render redacted/contract.pdf --dpi 110 -o "redacted/preview/page-{page}.png"
```

Preview the matches with `find` first (on a scan, read `darkline ocr`), so the pattern catches what was meant and nothing else. `redact.py` takes `--text` (any case and spacing, across line breaks), `--regex`, `--pattern email|phone|card|iban|date|url`, or `--area PAGE:x,y,w,h` (points from the top-left), each repeatable. It blacks out matches in the text and, by OCR, in scanned pages and images, takes the words out of bookmarks and the document's properties, and reads the result back both ways. When a term matches nowhere it writes nothing. `darkline redact` by itself cannot see words in a picture, and writes a file and exits 0 when nothing matched. OCR can miss a word: look at every page the script says it read that way, cover what is left with `--area`, and tell the person which pages those were.

## Recipe: data-generated document with ReportLab

Use Platypus when the document is a program's output at a scale where markup would be a program anyway, such as hundreds of pages of generated tables, or when every element sits at fixed coordinates. Let flowables place the content; hand-set `drawString` positions are how lines end up printed over each other. Before writing one, read [`reportlab.md`](reportlab.md): a Platypus template, long tables, fitting raster images, SVG through `svglib`, and the layout traps.

For mixed Markdown and images, `create-pdf.py` is a quick convenience. Put a Markdown image on its own line: `![alt](path)`. Raster images embed directly; SVG inputs are drawn as vectors with `svglib`.

## Recipe: SVG as vector PDF

For a page that is the SVG, or a designed document that holds one, put the SVG in the HTML page (inline `<svg>`, or `<img src="chart.svg">` beside the page) and print it as in the HTML recipe above. It prints as vectors, CSS and text included. Size the page to the drawing with `@page { size: <width> <height>; margin: 0; }` when the PDF should be the SVG alone.

A PDF cannot hold SVG or CSS animation; say so when the source is animated.

## Recipe: fill a non-interactive form

If `darkline forms` lists no fields, render the blank form and measure each entry area in PDF points. Coordinates start at the page's top-left; each box is `[x, top, width, height]`.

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
python <pdf-skill-path>/scripts/overlay-form.py "<path to form.pdf>" form/fields.json --validate-only
python <pdf-skill-path>/scripts/overlay-form.py "<path to form.pdf>" form/fields.json form/filled.pdf
```

The script writes page content, not editable form controls. It rejects rotated pages (normalize the rotation first), overlapping or out-of-page boxes, and text that cannot fit at the minimum font size. `font` takes only its built-in PDF font aliases, such as `helv` and `tiro`.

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
- `replace` changes text everywhere it matches, as an editor would, set in the page's own font where it has the letters. Read the count it prints: after `0 replaced` it still writes the file and exits 0, and words in a scan never match. `edit-text --page N --match '<exact run>' --text '<new>'` changes one run; `darkline runs <file> -p N` lists them. Render the page after either and look: a longer word can run past its line.
- `add-text --page N --at x,y,w,h --text '...'` and `add-image --page N --box x,y,w,h --image logo.png` place new content; `images-to-pdf *.jpg --page-size letter -o scans.pdf` makes a PDF from images.
- `metadata set in.pdf --title '...' --author '...' -o out.pdf` sets properties; `metadata get` reads them.

## Script index

Use these scripts only for operations they directly cover. Read [`reference.md`](reference.md) for their complete arguments before invoking one.

- `check-pdf.py`: Check a finished PDF for defects that are easy to miss in a render: lines printed over each other, text off the page, type too small to read, the wrong page count, a stranded last page, and a one-page document that stops partway down.
- `create-pdf.py`: Create a quick PDF from simple text or Markdown using reportlab.
- `overlay-form.py`: Place flattened text into top-left coordinate boxes on a non-interactive PDF form.
- `redact.py`: Remove words from a PDF for good, from its text and from pictures of text: scanned pages, and images on pages that have text of their own.

## Check, then look

After every creation or meaningful change, run `check-pdf.py` on the PDF that was actually written, then render every page, with the commands in the HTML recipe.

`check-pdf.py` prints one `FAIL` line per measured problem: lines printed over each other, text off the page, type under 6pt, the wrong page count, a stranded last page, and, with `--pages 1`, a one-pager that stops partway down. Fix each one in the source, never by hiding it, and run it again until it prints `pass`.

Then read every rendered PNG with the file-reading tool and compare it with the request. The check measures geometry, not design: clipped content, broken tables, missing images, literal markup, black boxes, weak spacing, and blurry graphics are yours to see. Do not deliver until the check passes and the latest look finds nothing to fix.

For a change to an existing PDF, render the pages it touched and look; `darkline diff before.pdf after.pdf --json` lists every change in text, pages and form values.
