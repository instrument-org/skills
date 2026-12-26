---
name: pdf
description: "For any job on a PDF (.pdf), new or sent by the person: read, OCR, fill in, redact, merge, split, stamp, edit, design. Load it first, before opening or building the file."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`. Needs the `darkline` command, from https://github.com/anomalyco/darkline/releases, and `agent-browser` to print HTML."
---

# PDF

The names, paths, order, wording and style the person asked for win over anything here. Read a PDF that exists with `read_file`, which gives each page's text and a picture of it, so a chart, a scan, a crossed-out line or a ticked box is there to see; everything else done to it is `darkline`, a shell command. A new one is a web page printed with `agent-browser pdf`. `<job>` is a folder you name for this job: make it first, since `darkline` writes only into a folder that exists. Quote every path.

| Job                                                                            | Use                                                                                                                                                                                                               |
| ------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| New document someone reads or prints: letter, report, resume, invoice, handout | HTML and CSS, printed (below)                                                                                                                                                                                     |
| Hundreds of pages from data, or everything at fixed coordinates                | ReportLab, installed for `python`; read [`reportlab.md`](reportlab.md) first                                                                                                                                      |
| Page count, and what each page is made of                                      | `darkline info in.pdf --json`                                                                                                                                                                                     |
| Read it, or answer a question from it                                          | `read_file` on the PDF itself; past 20 pages, find the ones that matter with `darkline find` and pass them as `pages`; when only a look would tell (a chart, a signature, a stamp), read every page, 20 at a time |
| Markdown or text to keep, or `read_file` does not open PDFs                    | `darkline export in.pdf --to md -o <job>/in.md`, or `darkline text in.pdf -p 1-3`                                                                                                                                 |
| Text out of a scan or photo                                                    | the same, with `--ocr auto`                                                                                                                                                                                       |
| Table to a spreadsheet, or PDF to Word                                         | `darkline export in.pdf -p 21 --to xlsx -o <job>/t.xlsx`, or `--to docx`                                                                                                                                          |
| Find words, or every email, phone, card, IBAN                                  | `darkline find in.pdf "phrase" --detail text`, or `--regex`, or `--pattern email`                                                                                                                                 |
| Fill a form                                                                    | `darkline forms in.pdf --json`; no fields listed means overlay (below)                                                                                                                                            |
| Remove text for good, scans included                                           | `redact.py` (below)                                                                                                                                                                                               |
| Merge, split                                                                   | `darkline merge a.pdf b.pdf -o out.pdf`, `darkline split in.pdf --ranges '1-3;4-' -o '<job>/{stem}-{n}.pdf'`                                                                                                      |
| Reorder, delete, rotate                                                        | `darkline pages in.pdf -p 3,1,2 -o out.pdf`, `--delete 2-3`, `--rotate 90 --rotate-pages 1`                                                                                                                       |
| Stamp, page or Bates numbers                                                   | `darkline stamp in.pdf --text DRAFT --diagonal --opacity 0.2 -o out.pdf`, `darkline number in.pdf --bates ACME- -o out.pdf`                                                                                       |
| Change words on the page                                                       | `darkline replace in.pdf --query 'Acme Inc.' --with 'Acme LLC' -o out.pdf`                                                                                                                                        |
| Under an upload limit, or images to a PDF                                      | `darkline compress in.pdf --target 2M -o out.pdf`, `darkline images-to-pdf *.jpg --page-size letter -o out.pdf`                                                                                                   |
| What changed between two                                                       | `darkline diff a.pdf b.pdf --json`                                                                                                                                                                                |

`darkline commands` lists the rest, and `darkline <command> --help` gives the flags.

## A new document

Write `<job>/<name>.html`, with a `<title>` and `lang`, then:

```bash
agent-browser open <job>/<name>.html
agent-browser pdf <job>/<name>.pdf
python "<pdf-skill-path>/scripts/check-pdf.py" <job>/<name>.pdf
darkline render <job>/<name>.pdf --dpi 110 -o "<job>/page-{page}.png"
```

After each edit run `open` again, or the old page prints.

```css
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
  font:
    10pt/1.45 -apple-system,
    "Segoe UI",
    "Helvetica Neue",
    Arial,
    sans-serif;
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
```

`A4` or `letter landscape` go in `size`. A background stops at the print margins and leaves a white frame: for a tinted sheet use `margin: 0` and pad a wrapper instead.

What the reader should see:

- One thing loudest, and labels, dates and footers in gray. Hierarchy from size, weight and gray, with few sizes, not from bold everywhere.
- A structure to look along: labels in a narrow column with their content aligned in a second, figures in a table, right-aligned, with the total set apart.
- White paper, gray ink and room around things, unless they asked for more.
- The page count they asked for: cut words before type, keep body text at 9 to 11 pt, and let a single page fill its sheet.

If it looks like a word processor's defaults, change the structure, not the spacing. Leave the HTML beside the PDF.

## Fill a form

With fields: names are often codes such as `f1_04[0]`, so render the blank page and match each field's `rect` to the label beside it. Then `darkline form fill in.pdf --set 'name=Alice Example' --set 'agree=true' -o <job>/filled.pdf`, or `--json-values values.json`, and `darkline forms <job>/filled.pdf --filled` to read it back.

Without fields: render the page, measure each blank in points from its top-left (pixels x 72 / dpi), and write `fields.json`:

```json
{
  "fields": [
    {
      "page": 1,
      "box": [144, 96, 220, 18],
      "text": "Alice Example",
      "fontSize": 10,
      "align": "left"
    }
  ]
}
```

```bash
python "<pdf-skill-path>/scripts/overlay-form.py" in.pdf <job>/fields.json <job>/filled.pdf
```

`box` is `[x, top, width, height]`; a tick is an `X` in a small box. Leave signatures, dates of signing and anything you were not told blank, and list them.

## Redact

```bash
darkline find in.pdf '\d{3}-\d{2}-\d{4}' --regex --detail text
python "<pdf-skill-path>/scripts/redact.py" in.pdf --regex '\d{3}-\d{2}-\d{4}' --text 'Alice Example' --output <job>/redacted.pdf
```

`--pattern email` and `--area PAGE:x,y,w,h` work too, each repeatable. Look at what `find` matches first. The script also reads scanned pages and pictures, and writes nothing when a term matches nowhere. Look at every page it says it read by OCR, cover a word it missed with `--area`, and tell the person which pages those were.

## What goes wrong without an error

- A black box drawn over text leaves the text in the file. Only `redact.py` takes it out; `darkline redact` alone cannot see words in a scan, and writes a file even when it matched nothing.
- `replace` writes a file when it changed nothing. Read its `N replaced` line, and look at the page: a longer word can run past its line.
- `text` and `export` give nothing for a scanned page unless you add `--ocr auto`, and nothing here can put searchable text back into a scan. Check recognized figures against the page image.
- A table can come out split or merged. Compare a few rows and the total with the rendered page; `--tables stream` or `--tables lattice` often reads it better.

## Check before you hand it over

For a new document `check-pdf.py` prints `pass`, or a `FAIL` line for each thing it measured with the fix after the arrow: lines printed over each other, text off the page, type under 6 pt, a last page with a few stranded lines. Add `--pages 1` when they asked for one page, and it also fails a second page or a sheet left part empty. Fix the source and print again.

It cannot see design, so after any job render every page you made or changed and read the images: text outside its box, cut-off content, missing pictures, black squares for letters.

## Script reference

Full options are in [`reference.md`](reference.md).

- `check-pdf.py`: Check a finished PDF for defects that are easy to miss in a render: lines printed over each other, text off the page, type too small to read, the wrong page count, a stranded last page, and a one-page document that stops partway down.
- `create-pdf.py`: Create a quick PDF from simple text or Markdown using reportlab.
- `overlay-form.py`: Place flattened text into top-left coordinate boxes on a non-interactive PDF form.
- `redact.py`: Remove words from a PDF for good, from its text and from pictures of text: scanned pages, and images on pages that have text of their own.
