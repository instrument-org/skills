---
name: powerpoint
description: "For any job on a PowerPoint deck (.pptx), new, from a template, or sent by the person. Load it first, before opening or building the file."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`. Drawing slides needs a network connection, agent-browser (open the page by its full file:// address) and darkline from https://github.com/anomalyco/darkline/releases on PATH. Where a step names `office`, install LibreOffice and use scripts/soffice.py."
---

# PowerPoint

Use `python-pptx` directly for composed presentations and custom edits. The bundled scripts do what it cannot: set a theme, duplicate, delete and reorder slides, check the deck, and draw it so you can look.

## Dependencies

`python-pptx`, `lxml` and Pillow are already installed; run Python with `python`. Slides are drawn for review in `agent-browser` by the renderer Instrument shows decks with. `office render deck.pptx` draws them with LibreOffice instead, offline and as a PDF export would; its first use downloads about 300 MB. For a deck you did not make, use `soffice.py`, which blanks the deck's links to outside files first. `office convert old.ppt --to pptx` converts a legacy deck.

## Choose an approach

| Need                           | Approach                                                             |
| ------------------------------ | -------------------------------------------------------------------- |
| Compose a designed deck        | `create.py` for its theme, then `python-pptx` on its layouts         |
| Extend an existing template    | Load it with `Presentation(...)` and use its layouts or named shapes |
| Build from a template's slides | `slides.py --order`, then fill the slides with `python-pptx`         |
| Create a quick text-only deck  | `create.py --input` with slides as JSON                              |
| Extract or inventory content   | Use `extract-text.py` or `inventory.py`                              |
| Replace plain text across runs | Use `replace.py --find ... --replace ...`                            |

## Compose a deck

Decide the look first, from the subject and who will read it: heading and body fonts, text and background colors, one main accent and few others. `create.py` puts it in the theme, where every slide inherits it:

```bash
python <powerpoint-skill-path>/scripts/create.py --output <job>/start.pptx --fonts "<heading>" "<body>" --text "<hex>" --background "<hex>" --accents "<hex>" "<hex>"
python <job>/build.py "<path to photo.png>"
```

It writes a 13.333 x 7.5 in deck with no slides and prints each layout's placeholders and frames. A title goes in the title placeholder, never a text box: outline view, screen readers and the master find it only there. Name colors by theme slot and no fonts:

```python
import sys

from pptx import Presentation
from pptx.chart.data import ChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_MARK
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

prs = Presentation("<job>/start.pptx")
layouts = {layout.name: layout for layout in prs.slide_layouts}

def add_slide(layout, title, texts, notes=""):  # texts: by placeholder index, a paragraph a line
    slide = prs.slides.add_slide(layouts[layout])
    slide.shapes.title.text = title
    for index, text in texts.items():
        slide.placeholders[index].text = text
    if notes:
        slide.notes_slide.notes_text_frame.text = notes
    return slide

def add_text(slide, text, left, top, width, height, size=18, color=MSO_THEME_COLOR.TEXT_1, bold=False):
    frame = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height)).text_frame
    frame.word_wrap, frame.margin_left, frame.text = True, 0, text
    for run in (run for paragraph in frame.paragraphs for run in paragraph.runs):  # paragraph.font does not hold when edited
        run.font.size, run.font.bold, run.font.color.theme_color = Pt(size), bold, color
```

- Slots: `TEXT_1`, `TEXT_2` (muted), `BACKGROUND_1`, `BACKGROUND_2` (cards; set their text to `TEXT_1`, since a shape's own text starts light), `ACCENT_1` to `ACCENT_5`, and `ACCENT_6` (gray, for the other bars).
- Move or restyle a frame on `prs.slide_master` or the layout, not slide by slide.
- In a light deck Title Slide, Section Header and the left of Closing are dark, with light placeholders; anything else you put there takes `BACKGROUND_1`.

## Add a native chart

The Chart and Takeaway layout has frames for the chart, one key figure, what it means, and the source. `highlight` is the bar the title is about:

```python
def add_bars(slide, title, categories, values, highlight=None, number_format="#,##0", kind=XL_CHART_TYPE.COLUMN_CLUSTERED):
    data = ChartData(number_format=number_format)
    data.categories = categories
    data.add_series(title, values)
    chart = slide.placeholders[13].insert_chart(kind, data).chart  # elsewhere: slide.shapes.add_chart(kind, x, y, cx, cy, data)
    chart.font.size = Pt(14)
    chart.font.color.theme_color = MSO_THEME_COLOR.TEXT_2
    chart.has_title = True
    chart.chart_title.text_frame.text = title
    chart.has_legend = False  # with more series: True, and chart.legend.include_in_layout = False
    plot = chart.plots[0]
    plot.vary_by_categories = False
    plot.gap_width = 60
    plot.has_data_labels = True
    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END  # clustered bars and pies only
    chart.value_axis.minimum_scale = 0
    chart.value_axis.visible = False  # the labels carry the values
    chart.value_axis.has_major_gridlines = False
    chart.category_axis.major_tick_mark = XL_TICK_MARK.NONE
    chart.category_axis.format.line.color.theme_color = MSO_THEME_COLOR.TEXT_2
    chart.category_axis.reverse_order = kind == XL_CHART_TYPE.BAR_CLUSTERED  # horizontal bars start at the bottom
    if highlight:
        bars = plot.series[0]
        for part, slot in (bars, MSO_THEME_COLOR.ACCENT_6), (bars.points[categories.index(highlight)], MSO_THEME_COLOR.ACCENT_1):
            part.format.fill.solid()
            part.format.fill.fore_color.theme_color = slot

    # No white card, and the master's color mapping, which a dark deck swaps.
    space = chart._chartSpace
    clear = f'<c:spPr {nsdecls("c", "a")}><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>'
    space.chart.plotArea.append(parse_xml(clear))
    space.chart.addnext(parse_xml(clear))
    mapping = prs.slide_master.element.find(qn("p:clrMap")).attrib
    space.chart.addprevious(space.makeelement(qn("c:clrMapOvr"), dict(mapping)))

revenue = add_slide("Chart and Takeaway", "Revenue grew every quarter and ended on its best", {
    14: "$3.6M",
    15: "in Q4, up from $2.4M in Q1\nRenewals held at 94%",
    16: "Billing system, January to December",
}, notes="Discuss expansion of the pilot.")
add_bars(revenue, "Revenue by quarter", ["Q1", "Q2", "Q3", "Q4"], (2.4, 2.8, 3.1, 3.6), highlight="Q4", number_format='$0.0"M"')
```

## Fit an image without distortion

```python
from PIL import Image

def contain_image(slide, path, alt, left, top, width, height):
    with Image.open(path) as image:
        scale = min(width / image.width, height / image.height)
        size = int(image.width * scale), int(image.height * scale)
    x, y = left + (width - size[0]) // 2, top + (height - size[1]) // 2
    picture = slide.shapes.add_picture(path, x, y, *size)
    picture._element.nvPicPr.cNvPr.set("descr", alt)
    return picture

photo = add_slide("Title Only", "The pilot store opened in May", {})
contain_image(photo, sys.argv[1], "Customers at the pilot store's counter", Inches(0.67), Inches(1.75), Inches(7.9), Inches(4.95))
add_text(photo, "310 customers came in the first week, twice the plan", 9, 1.75, 3.67, 2, size=24, bold=True)
```

## Close on the decision

End on the Closing layout: the decision, or the point to remember, as its title, what happens next, and two to four facts behind it, each a figure and then its meaning. When the deck asks the audience to choose, give 14 the choices, each its figure and then its name and what it gets them, and make the title the one you recommend.

```python
closing = add_slide("Closing", "Open a second store in September", {
    13: "The board votes on March 4",
    14: "$210,000\nto fit out and staff the first year\n11 months\nto pay back at the pilot's pace",
})
for meaning in closing.placeholders[14].text_frame.paragraphs[1::2]:
    meaning.level = 1

for slide in prs.slides:  # an empty placeholder shows "Click to add text"
    for holder in list(slide.placeholders):
        if holder.has_text_frame and not holder.text_frame.text:
            holder.element.getparent().remove(holder.element)
prs.save("<job>/deck.pptx")
```

## Build from a template's slides

python-pptx can only add a slide from a layout, so a deck built from a template's own slides starts with `slides.py`: give the final order as slide numbers (as `extract-text.py` prints them), repeating one to duplicate it and leaving one out to delete it. It keeps the package consistent and gives each duplicate its own notes and charts. `--prune-layouts` also drops layouts no slide uses.

```bash
python <powerpoint-skill-path>/scripts/extract-text.py "<path to template.pptx>"
python <powerpoint-skill-path>/scripts/slides.py "<path to template.pptx>" <job>/deck.pptx --order 1,4,4,4,7,9
```

Do the structural pass first and fill content after, on the output: a duplicate is a copy of its source as it stands. Then edit with `python-pptx` as below, and finish with `validate.py <job>/deck.pptx --original <template>`.

- When the template shows four team members and you have three, delete the fourth member's whole group (picture and text boxes), not only its text, then look for orphaned shapes in the preview.
- Deleting an animated shape leaves the slide's `<p:timing>` pointing at it, and PowerPoint offers to repair the deck; remove the slide's `p:timing` element too (`slide.element.find(qn("p:timing"))`, `qn` from `pptx.oxml.ns`).
- Template art is often SVG or EMF, which `add_picture` cannot read (`UnidentifiedImageError`). To reuse a template's icon or picture, duplicate a slide that already has it.
- Editing the XML directly, go through the `lxml` elements python-pptx gives you (`shape.element`, `slide.element`). Never round-trip a part through `xml.etree.ElementTree`, which renames namespace prefixes and leaves a deck PowerPoint cannot open.

## Edit an existing template

A deck made over for a new month, year or client is a new file beside the last one, even when they say "update". The last one stays as it was, under its own name.

Inspect the deck and target shapes by name. Run as `python <job>/edit.py "<path to deck.pptx>"`:

```python
import sys

from pptx import Presentation

prs = Presentation(sys.argv[1])
shapes = {shape.name: shape for shape in prs.slides[0].shapes}
shapes["Subtitle 2"].text_frame.paragraphs[0].runs[0].text = "Updated subtitle"
prs.save("<job>/updated.pptx")
```

Assigning `shape.text` or `text_frame.text` collapses the paragraphs to one unstyled run, erasing run-level formatting; assign `run.text` instead. `replace.py` finds text split across runs and gives it the first run's formatting. It changes the notes, charts and the data behind them, SmartArt, and the layout text slides show as well, and says on stderr where it left a match, such as alt text or the file's properties: read that. Inventory keys are shape positions in that exact deck, not durable across revisions. Give each list item its own paragraph and let bullets come from the layout; a literal `•` in the text shows two bullets.

## Design a deck

- One message per slide, written as its title: "East and North carried the quarter", not "Regional results". When it ranks something ("earns the most"), check it against every number on the slide, sums included.
- One loud element per slide (the number, the chart, the claim), everything else quieter.
- Numbers people compare (votes, months, prices) go in a native chart, never in drawn bars or a row of big numbers.
- Fill the space under the title: text at 20 to 24pt, a table with rows tall enough to reach about 6.5 in, notes at 14pt.
- Titles stay where the layout puts them; vary the body.
- Left-align body text, and end no title with a period.
- No accent line under a title or decorative stripe along a slide's or card's edge; set a card apart with a tint or whitespace.
- Name fonts every computer has, such as Arial, Georgia (its digits sit at uneven heights), Verdana and Times New Roman. Any other is substituted where it is missing, Aptos on older Office and in the preview included.

## Quality gate

Run `validate.py` on the saved deck, with `--original <template>` when it was built from one. Fix what it lists, faint text and half-empty slides included, and run it again. For a template-built deck, search what `extract-text.py` prints for leftover placeholder copy (`lorem`, `ipsum`, `xxx`, `TODO`, `[insert`). Then look at each slide:

```bash
python <powerpoint-skill-path>/scripts/validate.py <job>/deck.pptx
python <powerpoint-skill-path>/scripts/preview.py <job>/deck.pptx
agent-browser open <job>/deck.preview.html
agent-browser wait --fn "document.body.dataset.ready || document.body.dataset.error"
agent-browser pdf <job>/deck.preview.pdf
python <powerpoint-skill-path>/scripts/thumbnail.py <job>/deck.preview.pdf <job>/deck-thumbs
```

Read the grid, and run `thumbnail.py --cols 1 --width 1200` on the same PDF for a slide that needs a closer look. Check for clipping, overlap, distorted images, and titles that move between slides. Fix the generator, rebuild, and look again. The preview loads its renderer over the network; if `document.body.dataset.error` is set or the page never becomes ready, read the page images of `office render <job>/deck.pptx` instead. If that fails too, say that no one has looked at the slides.

## Script reference

Full options are in [`reference.md`](reference.md).

- `create.py`: Start a deck with its fonts and colors in the theme, empty or with text slides from JSON.
- `extract-text.py`: Extract text from a PowerPoint presentation (.pptx): slides, speaker notes, charts and the data behind them, SmartArt, and the layout and master text slides show.
- `inventory.py`: Inventory all text shapes in a .pptx file.
- `preview.py`: Write an HTML page that draws every slide of a deck, for the agent's browser to open, print and look at.
- `replace.py`: Replace text in a .pptx presentation using an inventory JSON.
- `slides.py`: Duplicate, delete and reorder a deck's slides, which python-pptx cannot do.
- `soffice.py`: Convert a deck with LibreOffice (soffice) without letting it touch the original or reach outside the file.
- `thumbnail.py`: Render a deck's slides as a thumbnail grid image.
- `validate.py`: Check a saved .pptx for the package faults PowerPoint refuses or offers to repair.
