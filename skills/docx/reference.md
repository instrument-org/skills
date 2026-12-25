# Script reference

Complete command-line usage for the scripts indexed in `SKILL.md`.

## `compare.py` List what changed in the wording between two versions of a Word document (.docx), changes nobody tracked included.

```text
usage: compare.py [-h] before after

List what changed in the wording between two versions of a Word document (.docx), changes nobody tracked included.

It compares every text a reader sees: paragraphs with their clause numbers,
table rows, text boxes, headers, footers, footnotes and endnotes. In a passage
that changed, [-words taken out-] and {+words put in+} are marked. It tells a
passage that only moved from one that is new, and leaves out the look: fonts,
spacing, and straight or curly quotes. Tracked insertions count as in the text
and tracked deletions as out of it.

positional arguments:
  before      The earlier .docx, such as the one you sent
  after       The later .docx, such as the one that came back

options:
  -h, --help  show this help message and exit
```

## `compose.py` Start a new Word document in the typeface, accent and density you choose; import it.

```text
usage: compose.py [-h]

Start a new Word document in the typeface, accent and density you choose; import it.

  import sys; sys.path.insert(0, sys.argv[1])  # this scripts folder, given on the command line
  from compose import add_field, add_numbered, add_table, new_document, set_style

Everything is set on Word styles, so the rest is plain python-docx: `add_heading`,
`add_paragraph(style="List Bullet")`. Call `set_style` again, or edit
`doc.styles[...]`, for whatever a document needs different.

options:
  -h, --help  show this help message and exit
```

## `create.py` Create a Word document (.docx) from Markdown or structured JSON.

```text
usage: create.py [-h] --output OUTPUT [--content CONTENT] [--input INPUT]
                 [--title TITLE] [--author AUTHOR] [--typeface TYPEFACE]
                 [--accent RRGGBB]

Create a Word document

options:
  -h, --help           show this help message and exit
  --output OUTPUT      Output .docx path
  --content CONTENT    Markdown text content
  --input INPUT        Input Markdown or JSON file
  --title TITLE        Document title (metadata)
  --author AUTHOR      Document author (metadata)
  --typeface TYPEFACE  Typeface (default: Arial)
  --accent RRGGBB      Heading color (default: 000000)
```

## `edit.py` Edit an existing Word document: add content, modify paragraphs, or do find-and-replace.

```text
usage: edit.py [-h] [--output OUTPUT] [--overwrite] [--append APPEND]
               [--style STYLE] [--heading LEVEL] [--find FIND]
               [--replace REPLACE] [--add-table JSON]
               input

Edit a Word document

positional arguments:
  input              Input .docx file

options:
  -h, --help         show this help message and exit
  --output OUTPUT    Output .docx path
  --overwrite        Save over the input
  --append APPEND    Text to append as a new paragraph
  --style STYLE      Paragraph style for --append
  --heading LEVEL    Append as heading at this level (1-6)
  --find FIND        Text to find
  --replace REPLACE  Replacement text for --find
  --add-table JSON   Append a table from a JSON array of row arrays
```

## `extract-text.py` Extract text from a Word document (.docx), with the clause and list numbers Word shows.

```text
usage: extract-text.py [-h] [--json] [--include-tables] input

Extract text from a .docx file

positional arguments:
  input             Input .docx file

options:
  -h, --help        show this help message and exit
  --json            Output structured JSON with paragraphs and styles
  --include-tables  Include table cell text (default: included)
```

## `fill-template.py` Fill a .docx Jinja2 template using docxtpl -- supports {{ var }}, {% for %}, {% if %}.

```text
usage: fill-template.py [-h] [--values VALUES] [--values-file VALUES_FILE]
                        [--list-placeholders] [--overwrite]
                        input [output]

Fill a .docx Jinja2 template with docxtpl

positional arguments:
  input                 Input .docx template (Jinja2: {{ var }} substitution,
                        for/if blocks supported)
  output                Output .docx file (omit with --list-placeholders)

options:
  -h, --help            show this help message and exit
  --values VALUES       JSON object mapping variable names to values
  --values-file VALUES_FILE
                        Path to a JSON file with variable values
  --list-placeholders   Print all {{ variable }} names found in the template
                        and exit
  --overwrite           Allow the output to replace the template
```

## `preview.py` Write an HTML page that lays out a Word document page by page, to print from the browser.

```text
usage: preview.py [-h] [--output OUTPUT] input

Write an HTML page that lays out a .docx page by page for the browser to print
and look at

positional arguments:
  input            Input .docx file

options:
  -h, --help       show this help message and exit
  --output OUTPUT  HTML file to write (default: <input>.preview.html beside
                   the document)
```

## `redline.py` Make tracked changes (redlines) in an existing Word document: replace, delete or insert text.

```text
usage: redline.py [-h] [--author AUTHOR] [--edits EDITS] [--output OUTPUT]
                  [--overwrite] [--show {accept,reject}]
                  input

Make tracked changes in a Word document

positional arguments:
  input                 Input .docx file

options:
  -h, --help            show this help message and exit
  --author AUTHOR       Name Word shows on every revision
  --edits EDITS         JSON file with a list of edits
  --output OUTPUT       Output .docx path (required with --edits)
  --overwrite           Allow --output to replace the input
  --show {accept,reject}
                        Print the body text with all tracked changes accepted
                        or rejected, and exit
```

## `render-pages.py` Render the PDF printed from a preview.py page to one PNG per page.

```text
usage: render-pages.py [-h] [--output OUTPUT] [--dpi DPI] input

Render the PDF printed from a preview.py page to one PNG per page

positional arguments:
  input            PDF printed from the preview page with agent-browser pdf

options:
  -h, --help       show this help message and exit
  --output OUTPUT  Output directory (default: .)
  --dpi DPI        Resolution (default: 110)
```

## `validate.py` Validate a Word document's XML before delivering it, and with --author check that every edit against the original is tracked.

```text
usage: validate.py [-h] [--original ORIGINAL] [--author AUTHOR] [--json] input

Validate a Word document's XML

positional arguments:
  input                .docx file to check

options:
  -h, --help           show this help message and exit
  --original ORIGINAL  The document it was edited from; its own errors are not
                       reported
  --author AUTHOR      The name you redlined under; turns on the check that
                       every edit against --original is tracked
  --json               Print problems as JSON
```
