# Script reference

Complete command-line usage for the scripts indexed in `SKILL.md`.

## `check-pdf.py` Check a finished PDF for defects that are easy to miss in a render: lines printed over each other, text off the page, type too small to read, the wrong page count, a stranded last page, and a one-page document that stops partway down.

```text
usage: check-pdf.py [-h] [--pages PAGES] input

Check a finished PDF for overlapping lines, text off the page, tiny type, the
wrong page count, a stranded last page, and a one-pager that stops partway
down

positional arguments:
  input          PDF file to check

options:
  -h, --help     show this help message and exit
  --pages PAGES  Page count the request asked for, e.g. 1 for a one-pager;
                 also checks that a one-page document fills its page
```

## `create-pdf.py` Create a quick PDF from simple text or Markdown using reportlab.

```text
usage: create-pdf.py [-h] --output OUTPUT [--content CONTENT] [--input INPUT]
                     [--title TITLE] [--author AUTHOR]

Create a quick PDF from simple text or Markdown. The supported Markdown subset
is headings, basic bold/italic, and local images via ![alt](path) on their own
line (raster formats and SVG).

options:
  -h, --help         show this help message and exit
  --output OUTPUT    Output PDF path
  --content CONTENT  Text content
  --input INPUT      Input text or Markdown file
  --title TITLE
  --author AUTHOR
```

## `overlay-form.py` Place flattened text into top-left coordinate boxes on a non-interactive PDF form.

```text
usage: overlay-form.py [-h] [--validate-only] input fields [output]

Place flattened text into a non-interactive PDF form.

positional arguments:
  input            Input PDF file
  fields           JSON file describing text boxes
  output           Output PDF file

options:
  -h, --help       show this help message and exit
  --validate-only  Validate field data without writing a PDF
```
