---
name: powerpoint
description: "For any job on a PowerPoint deck (.pptx), new, from a template, or sent by the person. Load it first, before opening or building the file."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`. Drawing slides needs a network connection, agent-browser (open the page by its full file:// address) and darkline from https://github.com/anomalyco/darkline/releases on PATH. Where a step names `office`, install LibreOffice and use scripts/soffice.py."
---

# PowerPoint

The names, paths, order, wording and style the person asked for win over anything here, and so does the look of a deck or template of theirs. For `python`, `python-pptx`, `lxml` and Pillow are installed. `<job>` is a folder you name for this job.

| Job                                                                             | Use                                                                                                                                                                                                      |
| ------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| New deck                                                                        | `python-pptx` with the functions in `compose.py` (below)                                                                                                                                                 |
| Swap words on the slides, keep all the rest                                     | `python "<powerpoint-skill-path>/scripts/replace.py" "<path to deck.pptx>" <job>/deck.pptx --find "Acme Inc" --replace "Acme LLC"`                                                                       |
| Any other change to their deck                                                  | `python-pptx` on the file itself, saved under a new name                                                                                                                                                 |
| This quarter's version of last quarter's deck                                   | A new file beside the old one, which stays as it was under its own name                                                                                                                                  |
| New deck out of a template's own slides, or slides copied, dropped or reordered | `slides.py` (below)                                                                                                                                                                                      |
| Read it: slide text, tables, chart figures, notes, comments, hidden slides      | `read_file` on the .pptx. If it answers "Cannot read binary file", or for the data sheet behind a chart, `extract-text.py deck.pptx`. Shape positions and numbers for a change: `inventory.py deck.pptx` |
| Old `.ppt` to `.pptx`, or a PDF of it                                           | `office convert old.ppt --to pptx`, `office convert deck.pptx --to pdf`                                                                                                                                  |

Every script takes `--help`.

## A new deck

Run it as `python <job>/build.py "<powerpoint-skill-path>/scripts"`:

```python
import sys

sys.path.insert(0, sys.argv[1])
from compose import add_bars, add_closing, add_figures, add_picture, add_points, add_slide, add_table, new_deck, save_deck

deck = new_deck(heading="<typeface>", body="<typeface>", text="<RRGGBB>", background="<RRGGBB>", accents=["<RRGGBB>"])
add_slide(deck, "Title Slide", "Open a second store in September", {1: "For the board, March 4\nResults of the pilot store"})

results = add_slide(deck, "Title Only", "The pilot store paid its way in ten months")
add_figures(results, [("$3.6M", "sales in its first year"), ("310", "customers in the first week"), ("94%", "of members renewed")],
            "A second store costs $210,000 to open, and the board decides on March 4.\nAt the pilot's pace it would pay that back in under a year.", highlight="$3.6M")

sales = add_slide(deck, "Chart and Takeaway", "Sales grew every quarter", {
    14: "$1.1M",
    15: "in Q4, up from $0.7M in Q1\nHalf of it came from members",
    16: "Till records, January to December",
}, notes="Say that Q4 had one more trading week.")
add_bars(sales, "Sales by quarter", ["Q1", "Q2", "Q3", "Q4"], [0.7, 0.8, 1.0, 1.1], highlight="Q4", number_format='$0.0"M"')

costs = add_slide(deck, "Title Only", "Wages are the cost to watch")
add_table(costs, [("Cost", "Pilot", "Second store"), ("Rent", "$310K", "$280K"), ("Wages", "$640K", "$720K"), ("Total", "$950K", "$1,000K")],
          widths=[5, 3, 3], figures={1, 2}, total={1, 2}, highlight="Wages")  # total: the columns the last row adds up, which are checked

opening = add_slide(deck, "Title Only", "Three things have to happen by August")
add_points(opening, [("Sign the lease", "By April 9, or the landlord offers it to someone else"), ("Fit out", "Ten weeks from May 3, with the pilot store's builder"), ("Hire six people", "Two move over from the pilot store, four are new")])

add_closing(deck, "Open a second store in September", "If yes, we sign the lease by April 9", [
    ("Sales held up", "They grew every quarter, and half came from members who renew."),
    ("$210,000", "It fits out the store and staffs its first year."),
    ("Wages", "They run highest of the costs, so hire after the first quarter's figures."),
])
save_deck(deck, "<job>/deck.pptx")
```

- `add_picture(slide, "<path to photo.png>", "<alt text>", left, top, width, height)` fits a picture in a frame, in inches.
- `add_text(slide, "<words>", left, top, width, height, size=20)` puts words where the layout has no place for them.
- `add_bars` draws one series, as bars across with `kind=XL_CHART_TYPE.BAR_CLUSTERED` or, past about 12 points, a line with `LINE_MARKERS`. For several series, build the chart with `python-pptx`, `ACCENT_1` to `ACCENT_5` by series and a legend with `include_in_layout = False`, then `match_deck(slide, chart)`: without it the chart is a white card on a dark deck, which `office render` does not show.
- The rest is plain `python-pptx`, with colors by theme slot, never hex, and no font names: `TEXT_1`, `TEXT_2` (muted), `BACKGROUND_1`, `BACKGROUND_2` (cards, with `TEXT_1` text on them), `ACCENT_1`. In a light deck `Title Slide`, `Section Header` and the left of `Closing` are dark: anything you add there takes `BACKGROUND_1`.

What the room should see:

- One message a slide, said by its title in one line, about 45 characters: "East and North carried the quarter", not "Regional results". Check it against every number on the slide: a line that rises and then falls did not climb all year.
- The question they came for, by the second slide: what you ask of them and what it costs, so they know what the results are for.
- The evidence, large, and what it means for them in a sentence beside it: a chart, `add_figures`, a table with the row that matters picked out, or a picture. "$2.59" and "4 stations" mean nothing alone.
- Times, steps, choices, things to bring: `add_points`, each two to four words in bold and its detail, not a list of bullets or loose lines of text.
- Type to read from the back: text at 20 to 24 pt, nothing under 14 pt, the slide filled to about 6.5 of its 7.5 in. A half-empty slide wants its evidence larger, or belongs with the next one.
- An end that helps them decide: `add_closing` with the reasons the results give for it, what it costs, and what to settle or watch, each a sentence, not the totals again and not "Thank you". When the room has to choose, it shows the choices, each with its figure. A cost for a year is not compared with a result for half of one unless you say so.
- Nothing on the slides that the person's material does not support. A gap they should know about goes in your reply and the notes, not on the slide.

## A deck from a template's slides

`python-pptx` cannot copy or reorder slides. Give the final order by slide number, as `extract-text.py` prints them; repeat a number to copy that slide, leave one out to delete it. Do this first, then fill the result with `python-pptx`:

```bash
python "<powerpoint-skill-path>/scripts/slides.py" "<path to template.pptx>" <job>/deck.pptx --order 1,4,4,7,9
```

## What goes wrong without an error

- A title in a text box looks right but is missing from outline view and for screen readers. Put it in the title placeholder (`slide.shapes.title`) of a layout that has one, on every slide.
- An empty placeholder shows "Click to add text" to anyone who edits the deck. Remove it, as `save_deck` does.
- Assigning `shape.text` or `text_frame.text` on a slide of theirs flattens its runs to one look. Change `run.text`, or use `replace.py`, which finds words split across runs.
- `replace.py` covers notes, charts and SmartArt too, and says on stderr where it left a match. Read it. After a template fill, look in `extract-text.py`'s output for the old name, `lorem`, `TODO` and `[insert`.
- When the template shows four people and you have three, delete the fourth's picture and boxes, not only the text.
- Deleting an animated shape leaves the slide's `p:timing` pointing at it, and PowerPoint offers to repair the deck. Remove that element from `slide.element` too.
- A typed `•` in a bulleted placeholder shows two bullets.
- A font missing on their computer is swapped and lines wrap elsewhere. Name Arial, Verdana, Georgia (its digits sit at uneven heights, so not for titles with figures) or Times New Roman, unless their template uses another.

## Check before you hand it over

```bash
python "<powerpoint-skill-path>/scripts/validate.py" <job>/deck.pptx
office render <job>/deck.pptx
```

`valid` means PowerPoint opens it without repair; anything listed under `invalid` has to be fixed. Below that come lines such as `slide 3: ...`, which are what a reader would see: a missing title, an empty placeholder, faint or small text, text past its frame, a half-empty slide, a chart that does not pick out what its title names. They do not fail the check, so read them: fix each one on slides you made, and leave the person's own slides as they are. For a deck made from theirs add `--original "<path to their deck>"`, and only what you brought in is listed.

Then read every slide image `office render` writes: overlap, clipped text, stretched pictures, titles that jump. Fix the script, build and look again. If LibreOffice cannot be downloaded, [`references/preview.md`](references/preview.md) draws the slides in the browser; if neither works, say that no one has looked at the slides.

## Script reference

Full options are in [`reference.md`](reference.md).

- `compose.py`: Start a new deck in the typefaces and colors you choose, and add slides to it; import it.
- `create.py`: Start a deck with its fonts and colors in the theme, empty or with text slides from JSON.
- `extract-text.py`: Extract text from a PowerPoint presentation (.pptx): slides, speaker notes, charts and the data behind them, SmartArt, and the layout and master text slides show.
- `inventory.py`: Inventory all text shapes in a .pptx file.
- `preview.py`: Write an HTML page that draws every slide of a deck, for the agent's browser to open, print and look at.
- `replace.py`: Replace text in a .pptx presentation using an inventory JSON.
- `slides.py`: Duplicate, delete and reorder a deck's slides, which python-pptx cannot do.
- `soffice.py`: Convert a deck with LibreOffice (soffice) without letting it touch the original or reach outside the file.
- `thumbnail.py`: Render a deck's slides as a thumbnail grid image.
- `validate.py`: Check a saved .pptx for the package faults PowerPoint refuses or offers to repair.
