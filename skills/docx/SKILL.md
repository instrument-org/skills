---
name: docx
description: "For any job on a Word document (.docx), new or sent by the person, with templates, tracked changes (redlines) and comments. Load it first, before opening or building the file."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`. Looking at a document's pages also needs a network connection and, on PATH, agent-browser (npm) and darkline (https://github.com/anomalyco/darkline/releases). The `office` command is Instrument's own; LibreOffice's `soffice` does the same jobs."
---

# DOCX

Use `python-docx` and `docxtpl` directly for composed documents and custom edits. The bundled scripts are conveniences for closed extraction, replacement, template filling, and simple documents.

## Dependencies

`python-docx`, `docxtpl` and Pillow are already installed for `python`. Pages are laid out for review in the task's browser (`agent-browser`) by the same renderer Instrument shows Word files with.

## Choose an approach

| Need                                                         | Approach                            |
| ------------------------------------------------------------ | ----------------------------------- |
| Create a structured or polished document                     | Compose it with `python-docx`       |
| Modify styles, sections, tables, images, headers, or footers | Edit with `python-docx`             |
| Fill a user-authored Word template                           | Use `docxtpl` or `fill-template.py` |
| Redline: edits the reader accepts or rejects in Word         | Tracked changes with `redline.py`   |
| Review comments anchored to text                             | `doc.add_comment` on isolated runs  |
| Extract text or perform cross-run find-and-replace           | Use the bundled script              |
| Create a quick headings-and-paragraphs document              | `create.py` is acceptable           |

## Create a styled document

Decide the look before writing code, from what the document is for, who reads it, and any document or brand of theirs it should match:

- **Typeface:** serif for a letter, proposal or anything read at length; sans for a memo, report or form that is scanned. Georgia's figures sit at uneven heights, so give a document of number tables another face.
- **Accent:** one color for the title, headings and table header. Text stays black.
- **Density:** to fit a page, 10 pt at 1.1 lines with 0.8 to 1 in margins; to be read through, 11 pt at 1.3 with 1.2 in or more. A one-page memo holds a table of about eight rows and three or four two-line points: merge rows that are zero for most choices, and cut words before you shrink type.

`compose.py` puts those choices on Word's styles, so headings, lists and tables match and the person can restyle them. The rest is `python-docx`. Run it as `python <job>/build.py "<docx-skill-path>/scripts"`:

```python
import sys
from pathlib import Path

from docx.shared import Pt

sys.path.insert(0, sys.argv[1])
from compose import add_field, add_table, new_document

doc = new_document(
    heading="<typeface>", text="<typeface>", accent="<RRGGBB>", size=<points>, line=<spacing>, margin=<inches>
)  # page=(8.27, 11.69) for A4; US Letter otherwise
doc.add_paragraph("Quarterly Review", style="Title")
doc.add_paragraph("Prepared for the operating team", style="Subtitle")
doc.add_heading("Highlights", level=1)
paragraph = doc.add_paragraph()
paragraph.add_run("Revenue grew 18%. ").bold = True
paragraph.add_run("Retention remained above target.")
add_table(
    doc,
    [("Metric", "Current", "Target"), ("Revenue", "1.2M USD", "1.1M USD"), ("Retention", "94%", "92%")],
    widths=[3, 1.5, 1.5],
    figures={1, 2},  # columns of numbers, which align right
)
after = doc.add_paragraph("Both measures cover the last three months.")
after.paragraph_format.space_before = Pt(10)  # a table leaves no space below it
doc.add_heading("Next steps", level=1)
for text in ["Expand the pilot", "Review results in 30 days"]:
    doc.add_paragraph(text, style="List Bullet")

footer = doc.sections[0].footer.paragraphs[0]
footer.add_run("Quarterly Review, page ")
add_field(footer, "PAGE")  # NUMPAGES is the total
doc.core_properties.title, doc.core_properties.author = "Quarterly Review", "<who it is from>"
output = Path("<job>/quarterly-review.docx")
output.parent.mkdir(parents=True, exist_ok=True)
doc.save(output)
```

Adjust one style with `doc.styles[...]`. To change its font or color, call `set_style(doc, "Heading 2", font="<typeface>", size=12, color="<RRGGBB>", bold=False)` from the same module, with only what changes: the default styles name theme fonts and colors that win over any set beside them.

Add an image with `doc.add_picture(path, width=Inches(6))`, which keeps its proportions. It needs a raster file: compose one with Pillow, or convert one you have with `ffmpeg`.

## Edit an existing document

A report made over for a new month, year or client is a new file beside the last one, even when they say "update". The last one stays as it was, under its own name.

Load the original file and make the smallest structural change possible. A script takes the paths of what it reads as arguments, as in `python <job>/edit.py "<path to report.docx>"`: written inside a Python file, a path from the shell does not open on Windows.

```python
import sys
from pathlib import Path

from docx import Document

doc = Document(sys.argv[1])
doc.add_heading("Appendix", level=1)
Path("<job>").mkdir(parents=True, exist_ok=True)
doc.save("<job>/report.docx")
```

Word often splits visible text across formatting runs. Replacing `paragraph.text` discards run formatting. Use `edit.py` for plain replacement across runs, links, tables, text boxes, headers, footers and notes, or explicitly rebuild runs when the desired formatting is known. It says on stderr where it left a match, such as a comment or a link's address: read that.

## Redline with tracked changes

When the person asks to redline, mark up, or suggest edits, or the document is a contract or anything someone else will review, record every edit as a tracked change: an edit made with plain `python-docx` is invisible in Word's review pane and cannot be rejected. Import `redline.py` and keep composing with `python-docx`.

Every reader sees an author's name on each change and comment, so choose it: the person or firm they say the markup is from, else the name you go by here (not your model's). Name it in your reply.

Word generates most clause numbers, so `paragraph.text` and the document's XML do not hold them. Read them with `extract-text.py`, which prints each paragraph with the number Word shows, and call a clause by that number or by its heading, never by one you counted.

```bash
python <job>/redline_contract.py "<docx-skill-path>/scripts" "<path to contract.docx>" "<author>"
```

```python
import sys
from pathlib import Path

from docx import Document

scripts, contract, author = sys.argv[1:]
sys.path.insert(0, scripts)
from redline import Redline, resolve, view_text

doc = Document(contract)
rl = Redline(doc, author=author)  # one author and timestamp for the whole pass
for paragraph in doc.paragraphs:
    rl.replace(paragraph, "thirty (30) days", "forty-five (45) days")  # count of replacements
    if paragraph.text.startswith("Non-compete."):
        rl.delete_paragraph(paragraph)
rl.insert_paragraph_after(doc.paragraphs[-1], "Either party may end this agreement with 60 days' notice.")
output = Path("<job>/contract-redlined.docx")
output.parent.mkdir(parents=True, exist_ok=True)
doc.save(output)

reopened = Document(output)
print(view_text(reopened, "accept"))  # the text if every change is accepted
print(view_text(reopened, "reject"))  # must read as the original
```

`replace` marks only the words that differ (`1,000 USD` to `5,000 USD` deletes `1,000` and inserts `5,000`), keeps the formatting of the text it replaces, and splits formatting runs as needed; pass `""` to delete. For a list of plain edits, `redline.py --edits edits.json` applies them across the body, tables, text boxes, headers, footers and notes, says on stderr where it left a match, and saves nothing if any edit matches nothing.

The markup, for edits `redline.py` does not cover (another author's deletion, a field, deleting a paragraph that holds a content control):

- An insertion is `<w:ins w:id=".." w:author=".." w:date="..">` around runs; a deletion is `<w:del ...>` around runs whose text is `<w:delText>`, never `<w:t>`. `w:id` is unique in the document.
- A deleted paragraph mark, `<w:pPr><w:rPr><w:del .../></w:rPr></w:pPr>`, joins the paragraph to the next one, so deleting a paragraph outright is that plus a `<w:del>` around every run. An inserted mark (`<w:ins .../>` there) is how a new paragraph is recorded. The `<w:ins/>` or `<w:del/>` comes first in that `w:rPr`; the schema fixes the order.
- To reject another author's insertion, nest a `<w:del>` inside their `<w:ins>`; to restore their deletion, add a new `<w:ins>` after their `<w:del>`. Never edit text inside their revisions.

`paragraph.text` and `paragraph.runs` skip runs inside `<w:ins>` and `<w:del>`, so on a redlined document they show neither version: read text through `view_text`, and search for text to redline before you redline near it. For a clean copy with every change accepted, run `resolve(doc.element.body, "accept")` and save under a new name; it settles text revisions only, not formatting changes. Run `validate.py --original <the original> --author "<author>"` on the result (see Quality gate): it fails on any text that differs from the original without a tracked change recording it.

## Add review comments

`python-docx` anchors a comment to whole runs, so isolate the phrase first:

```python
runs = Redline(doc, author).isolate(paragraph, "1,000 USD")
initials = "".join(word[0] for word in author.split())
comment = doc.add_comment(runs, text="This cap is below the industry norm.", author=author, initials=initials)
comment.add_paragraph("A second paragraph, if needed.")
```

Reopen the document and check `doc.comments`. `python-docx` writes no reply threads (Word keeps those in `commentsExtended.xml`); to answer a comment, add a new comment on the same text.

## Fill a Word template

`docxtpl` preserves a user-authored design while substituting structured data:

```python
import sys
from pathlib import Path

from docxtpl import DocxTemplate
from jinja2.sandbox import ImmutableSandboxedEnvironment

template = DocxTemplate(sys.argv[1])
template.render(
    {
        "client": "Acme Corp",
        "items": [{"name": "Discovery", "amount": 2500}],
        "approved": True,
    },
    jinja_env=ImmutableSandboxedEnvironment(autoescape=True),
    autoescape=True,
)
output = Path("<job>/filled.docx")
output.parent.mkdir(parents=True, exist_ok=True)
template.save(output)
```

Type `{{ variable }}`, `{% if %}` and, inside one paragraph or cell, `{% for %}` straight into the Word template. To repeat whole Word structures, use `docxtpl` structural tags in dedicated wrapper paragraphs or rows. For a repeated table row, put `{%tr for item in items %}` in its own row, the `{{ item.name }}` and other expressions in the next row, and `{%tr endfor %}` in a third row. Use `{%p ... %}` the same way to repeat a whole paragraph. The tag-only wrapper rows or paragraphs are removed during rendering.

Keep each control tag in one Word run as required by `docxtpl`; Word can split visually continuous text into multiple XML runs. Always render in `ImmutableSandboxedEnvironment`: a template is untrusted input, and the default Jinja environment lets an expression in it run commands on the user's machine. Keep `autoescape=True` so values containing `&`, `<`, or `>` remain valid Word XML. When sending Python through a shell heredoc, quote its delimiter as `<<'PY'` so shell expansion cannot alter currency text or template expressions.

## Format traps

- `python-docx` reads only `.docx`. `office convert file.doc --to docx` converts a legacy file first, and `office convert report.docx --to pdf` makes a PDF. Their first use downloads LibreOffice, about 300 MB.
- `mkdir -p <job> && darkline export "<path to file.pdf>" --to docx -o <job>/file.docx` turns a PDF into a Word file to edit (`--ocr auto` for a scan, which comes out empty without it). Text, lists and tables come across; fonts, colors and alignment do not, some headings arrive as bold text or numbered items, and short lines or a page footer can run into the text. Check it against the PDF, and rebuild it with `python-docx` when it has to look like the original.
- A `\n` in run text becomes a line break inside the paragraph, not a new paragraph. Add a paragraph per paragraph, and use the `List Bullet` or `List Number` style for lists, never a typed `•`. Every `List Number` paragraph shares one count, so a second numbered list carries on from the first: use `add_numbered(doc, text)` from `compose.py` for each item, which starts again at 1 after anything but a numbered item.
- A table's column widths are stored twice: Word goes by the cells, LibreOffice by the columns. `add_table` sets both; on a table made any other way set `table.autofit = False`, `column.width` on each column and `cell.width` on each cell, and keep the sum within the margins. The label column gets the most room, so no label wraps while a column of figures stands half empty.
- Cell shading written as XML uses `<w:shd w:val="clear" w:fill="D9E2F3"/>`; `w:val="solid"` paints the cell in the pattern color, black by default.
- A table of contents and the navigation pane list only built-in heading styles (`add_heading`) or styles with an outline level.
- Named styles and table styles must exist in the document or its template. Built-in styles such as `Normal`, `Heading 1`, and `Table Grid` are portable.
- Page numbers are fields (`add_field` above). Keep the ones a document already has unless the task is to rebuild them.
- Name fonts both Word and the preview have, such as Arial, Georgia, Verdana and Times New Roman. A font missing where the document is opened is substituted, Aptos on older Word included, and the preview substitutes it too, so line breaks and page breaks there are only exact for fonts this computer has.

## Quality gate

Build and check the document in its job folder, and copy it to where it goes only once it passes. Run `validate.py` on every document you deliver; for an edited one, pass `--original` so errors the file already had are not reported, and `--author` when you redlined it:

```bash
python "<docx-skill-path>/scripts/validate.py" <job>/report.docx --original "<path to the original>" --author "<author>"
```

Reopening with `python-docx` proves only that `python-docx` can read the file: Word refuses or repairs markup it accepts, such as `<w:t>` inside a deletion, an undefined relationship id, or a comment marker naming no comment. Always reopen the saved document with `Document(...)` and verify expected paragraphs, styles, tables, images, sections, metadata, and filled values. Then look at every page:

```bash
python "<docx-skill-path>/scripts/preview.py" <job>/report.docx --output <job>/report.preview.html
agent-browser open <job>/report.preview.html
agent-browser wait --fn "document.body.dataset.ready || document.body.dataset.error"
agent-browser pdf <job>/report.preview.pdf
python "<docx-skill-path>/scripts/render-pages.py" <job>/report.preview.pdf --output <job>/report-pages
```

`render-pages.py` exits 1 with a `FAIL overflow` line for each page whose body text runs past its bottom margin. The preview can keep that text on the page, or cut it off the bottom of the image, where Word moves it to the next page, so a page count from the preview alone can be one short. Fix it before saying the document fits.

Read every page image and check for clipping, awkward page breaks, tables running past the margins, missing images, and missing glyphs. Fix the generator, rebuild, and look again. The preview needs a network connection to load its renderer; if `document.body.dataset.error` is set or the page never becomes ready, run `office render <job>/report.docx` and read its page images instead. It draws the pages with LibreOffice as a PDF export would, offline. If that fails too, say plainly that the document itself was not rendered.

## Script reference

Use scripts for bounded convenience operations. Full options are in [`reference.md`](reference.md).

- `compose.py`: Start a new Word document in the typeface, accent and density you choose; import it.
- `create.py`: Create a Word document (.docx) from Markdown or structured JSON.
- `edit.py`: Edit an existing Word document: add content, modify paragraphs, or do find-and-replace.
- `extract-text.py`: Extract text from a Word document (.docx), with the clause and list numbers Word shows.
- `fill-template.py`: Fill a .docx Jinja2 template using docxtpl -- supports {{ var }}, {% for %}, {% if %}.
- `preview.py`: Write an HTML page that lays out a Word document page by page, to print from the browser.
- `redline.py`: Make tracked changes (redlines) in an existing Word document: replace, delete or insert text.
- `render-pages.py`: Render the PDF printed from a preview.py page to one PNG per page.
- `validate.py`: Validate a Word document's XML before delivering it, and with --author check that every edit against the original is tracked.
