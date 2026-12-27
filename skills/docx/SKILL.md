---
name: docx
description: "For any job on a Word document (.docx), new or sent by the person, with templates, tracked changes (redlines) and comments. Load it first, before opening or building the file."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`. Looking at a document's pages also needs a network connection and, on PATH, agent-browser (npm) and darkline (https://github.com/anomalyco/darkline/releases). The `office` command is Instrument's own; LibreOffice's `soffice` does the same jobs."
---

# DOCX

The names, paths, order, wording and style the person asked for win over anything here, and so does the look of a document of theirs. For `python`, `python-docx`, `docxtpl` and Pillow are installed. `<job>` is a folder you name for this job.

| Job                                                                               | Use                                                                                                                                                                                   |
| --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| New letter, memo, report, proposal                                                | `python-docx` on the styles `compose.py` sets up (below)                                                                                                                              |
| Swap words, keep all the rest                                                     | `python "<docx-skill-path>/scripts/edit.py" "<path to report.docx>" --find "Acme Inc" --replace "Acme LLC" --output <job>/report.docx`                                                |
| Any other change to their document                                                | `python-docx` on the file itself, saved under a new name                                                                                                                              |
| This month's version of last month's report                                       | A new file beside the old one, which stays as it was under its own name                                                                                                               |
| Redline, suggest edits, or any change to a contract                               | Tracked changes with `redline.py` (below)                                                                                                                                             |
| Read it: clause numbers, tables, tracked changes, comments, footnotes, text boxes | `read_file` on the .docx. If it answers "Cannot read binary file", `python "<docx-skill-path>/scripts/extract-text.py" "<path to contract.docx>"`. Never a loop over `doc.paragraphs` |
| What changed between two versions, tracked or not                                 | `python "<docx-skill-path>/scripts/compare.py" "<path to ours.docx>" "<path to theirs.docx>"` first. A change in a footnote never shows in a `diff` of `doc.paragraphs`               |
| Fill a template that has `{{ name }}` tags                                        | `fill-template.py template.docx --list-placeholders`, then `fill-template.py template.docx <job>/out.docx --values-file values.json`                                                  |
| Old `.doc` to `.docx`, or a PDF of it                                             | `office convert file.doc --to docx`, `office convert report.docx --to pdf`                                                                                                            |
| PDF to an editable Word file                                                      | `darkline export "<path to file.pdf>" --to docx -o <job>/file.docx` (add `--ocr auto` for a scan): text and tables come across, fonts and layout do not                               |

Every script takes `--help`.

## A new document

Run it as `python <job>/build.py "<docx-skill-path>/scripts"`:

```python
import sys

sys.path.insert(0, sys.argv[1])
from compose import add_field, add_numbered, add_table, new_document

doc = new_document(heading="<typeface>", text="<typeface>", accent="<RRGGBB>", size=<points>, line=<spacing>, margin=<inches>)  # page=(8.27, 11.69) for A4
doc.add_paragraph("Quarterly Review", style="Title")
doc.add_paragraph("For the operating team", style="Subtitle")
doc.add_heading("Highlights", level=1)
doc.add_paragraph("Retention stayed above target", style="List Bullet")
add_numbered(doc, "Expand the pilot")  # counts from 1 again after anything but a numbered item
add_table(doc, [("Region", "Visits", "Sales"), ("East", "1,240", "$61,000"), ("West", "980", "$47,500"), ("Total", "2,220", "$108,500")],
          widths=[3.5, 1.5, 1.5], figures={1, 2}, total={1, 2})  # inches; figures align right; total: the columns the last row adds up, which are checked
footer = doc.sections[0].footer.paragraphs[0]
footer.add_run("Quarterly Review, page ")
add_field(footer, "PAGE")
doc.core_properties.title, doc.core_properties.author = "Quarterly Review", "<who it is from>"
doc.save("<job>/quarterly-review.docx")
```

The rest is plain `python-docx`. To restyle, call `set_style(doc, "Heading 2", font=..., size=..., color=..., bold=...)` from the same module.

What the reader should see:

- A look chosen for this document: serif for a letter or anything read at length, sans for a memo, report or form that is scanned; one accent color for title, headings and table header; black text.
- The point first: what you recommend or found, in two or three sentences under the title, before the background. Then headings that say something, and figures that get compared in a table, not in a sentence.
- Words that match the figures: a month that dips means it did not rise every month. Work every sum, difference and percentage out in the script, never in your head.
- Type that fits the job: 10 pt at 1.1 with 0.8 to 1 in margins to hold one page, 11 pt at 1.3 with 1.2 in margins to be read through. When it runs over, cut words before you shrink type.
- Tables inside the margins, the label column widest so labels do not wrap, and space after the table (`paragraph_format.space_before` on what follows).

## Redline

```bash
python "<docx-skill-path>/scripts/redline.py" "<path to contract.docx>" --author "<name>" --edits <job>/edits.json --output <job>/contract-redlined.docx
```

```json
[
  { "find": "thirty (30) days", "replace": "forty-five (45) days" },
  {
    "insert_after": "Either party may terminate",
    "text": "Notice must be in writing."
  },
  { "delete_paragraph": "Non-compete." }
]
```

- Each edit applies everywhere its text appears, in tables, headers, footers and notes too, so quote enough to match only what you mean. One that matches nothing saves nothing: copy the text exactly, curly quotes included. Put insertions before deletions.
- `--author` is the name shown on every change: the person or firm the markup is from, else the name you go by here. Say in your reply which you used.
- To comment, from Python: `runs = Redline(doc, author).isolate(paragraph, "1,000 USD")`, then `doc.add_comment(runs, text="...", author=author, initials="...")`.
- For a clean copy, `resolve(doc.element.body, "accept")` from the same module settles the body's wording; tracked formatting stays, so take out each `w:rPrChange` and `w:pPrChange` too, and save it under a new name.

## What goes wrong without an error

- `doc.paragraphs` leaves out footnotes, endnotes, text boxes, headers and every table, so text read or compared that way misses a change in one of them. Read with `read_file` or `extract-text.py`, and compare with `compare.py`.
- An edit made with plain `python-docx` is not a tracked change, so the other side cannot see or reject it.
- Clause numbers are not in the text. Word generates them, so `paragraph.text` lacks them and counting paragraphs gives the wrong one. Cite the numbers `read_file` or `extract-text.py` shows.
- `paragraph.text` and `.runs` skip text inside tracked changes. On a document that already has some, read it with `redline.py <file> --show accept` or `--show reject`.
- Assigning `paragraph.text` flattens bold, links and size to one look. Change `run.text`, or use `edit.py`, which finds words split across runs.
- `edit.py` and `redline.py` say on stderr where they left a match, such as a comment or a link's address. Read it, and change those by hand or tell the person.
- A table's widths are stored on its cells (Word) and on its columns (LibreOffice). On a table not made by `add_table`, set `table.autofit = False` and both.
- In a document of theirs, a font set on a built-in style loses to the theme font named beside it. Use `set_style` from `compose.py`, which removes that.
- Every `List Number` paragraph shares one count, so a second list carries on from the first unless you use `add_numbered`.
- A font missing on the reader's computer is swapped and the page breaks move. Name Arial, Georgia (its digits sit at uneven heights, so not for tables of numbers), Verdana or Times New Roman, unless the person's own document uses another.

## Check before you hand it over

```bash
python "<docx-skill-path>/scripts/validate.py" <job>/report.docx
office render <job>/report.docx
```

`OK` means Word opens it without repair. Each `FAIL` line is something Word would refuse, repair or draw at the wrong width, though `python-docx` opens it. For an edited document add `--original "<path to the original>"`, so only what you brought in is listed; for a redline add `--author "<name>"` too, and it also fails on any change that is not tracked.

Then read every page image `office render` writes: text cut off, tables past the margin, a heading alone at the foot of a page, one line stranded on the last. Fix, build and look again. If LibreOffice cannot be downloaded, [`references/preview.md`](references/preview.md) draws the pages in the browser; if neither works, say that no one has looked at the pages.

## Script reference

Full options are in [`reference.md`](reference.md).

- `compare.py`: List what changed in the wording between two versions of a Word document (.docx), changes nobody tracked included.
- `compose.py`: Start a new Word document in the typeface, accent and density you choose; import it.
- `create.py`: Create a Word document (.docx) from Markdown or structured JSON.
- `edit.py`: Edit an existing Word document: add content, modify paragraphs, or do find-and-replace.
- `extract-text.py`: Extract text from a Word document (.docx), with the clause and list numbers Word shows.
- `fill-template.py`: Fill a .docx Jinja2 template using docxtpl -- supports {{ var }}, {% for %}, {% if %}.
- `preview.py`: Write an HTML page that lays out a Word document page by page, to print from the browser.
- `redline.py`: Make tracked changes (redlines) in an existing Word document: replace, delete or insert text.
- `render-pages.py`: Render the PDF printed from a preview.py page to one PNG per page.
- `validate.py`: Validate a Word document's XML before delivering it, and with --author check that every edit against the original is tracked.
