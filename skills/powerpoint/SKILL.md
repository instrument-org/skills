---
name: powerpoint
description: "For any job on a PowerPoint deck (.pptx), new, from a template, or sent by the person. Load it first, before opening or building the file."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`. Drawing slides needs a network connection, agent-browser (open the page by its full file:// address) and darkline from https://github.com/anomalyco/darkline/releases on PATH. Where a step names `office`, install LibreOffice and use scripts/soffice.py."
---

# PowerPoint

Use `python-pptx` directly for composed presentations and custom edits. The bundled scripts cover what it cannot do: set a theme, duplicate, delete and reorder slides, check the saved package, and draw the slides so you can look at them.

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

Decide the look first, from the subject and who will read it: heading and body fonts, text and background colors, one main accent and few others. `create.py` puts it in the theme, so every slide inherits it and the deck can be restyled in one place:

```bash
python <powerpoint-skill-path>/scripts/create.py --output <job>/start.pptx --fonts "<heading>" "<body>" --text "<hex>" --background "<hex>" --accents "<hex>" "<hex>"
python <job>/build.py "<path to photo.png>"
```

It writes a 13.333 x 7.5 in deck with no slides and prints each layout's placeholders and frames. A title goes in the title placeholder, never a text box: outline view, screen readers and the master find it only there. Compose the rest freely, naming colors by theme slot and no fonts:

```python
import sys

from pptx import Presentation
from pptx.chart.data import ChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.dml import MSO_THEME_COLOR
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

prs = Presentation("<job>/start.pptx")
layouts = {layout.name: layout for layout in prs.slide_layouts}

slide = prs.slides.add_slide(layouts["Title Only"])
slide.shapes.title.text = "Retention held at 94% while revenue grew by half"

metric = slide.shapes.add_textbox(Inches(0.67), Inches(1.75), Inches(4), Inches(2))
metric.name = "Retention"
frame = metric.text_frame
frame.word_wrap = True
frame.margin_left = 0
number, label = frame.paragraphs[0], frame.add_paragraph()
number.text, label.text = "94%", "of customers renewed"
number.font.size, label.font.size = Pt(72), Pt(18)
number.font.color.theme_color = MSO_THEME_COLOR.ACCENT_1
label.font.color.theme_color = MSO_THEME_COLOR.TEXT_2

slide.notes_slide.notes_text_frame.text = "Discuss expansion of the pilot."
```

- Slots: `TEXT_1`, `TEXT_2` (muted), `BACKGROUND_1`, `BACKGROUND_2` (cards; set their text to `TEXT_1`, since a shape's own text starts light), `ACCENT_1` to `ACCENT_6`.
- Move or resize a frame for every slide on `prs.slide_master` or the layout, not slide by slide.
- In a light deck the Title Slide and Section Header layouts have a dark background, in the text color. Their placeholders are light already; anything else you put there takes `BACKGROUND_1`.
- Delete a placeholder you leave empty; PowerPoint shows "Click to add text" in it.

## Add a native chart

Charts take the theme's accents in order. The rest is set here, since a bare chart has no title or values and sits on a white card:

```python
data = ChartData(number_format='$0.0"M"')
data.categories = ["Q1", "Q2", "Q3", "Q4"]
data.add_series("Revenue", (2.4, 2.8, 3.1, 3.6))
chart = slide.shapes.add_chart(
    XL_CHART_TYPE.COLUMN_CLUSTERED,
    Inches(5.4), Inches(1.75), Inches(7.27), Inches(4.95),
    data,
).chart
chart.font.size = Pt(14)
chart.font.color.theme_color = MSO_THEME_COLOR.TEXT_2
chart.has_title = True
chart.chart_title.text_frame.text = "Revenue by quarter"
chart.has_legend = False  # one series; for more, True and chart.legend.include_in_layout = False
plot = chart.plots[0]
plot.vary_by_categories = False
plot.gap_width = 60
plot.has_data_labels = True
plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END  # clustered bars and pies only
chart.value_axis.minimum_scale = 0
chart.value_axis.visible = False  # the labels carry the values
chart.value_axis.has_major_gridlines = False

# No white card, and the master's color mapping, which a dark deck swaps.
space = chart._chartSpace
clear = f'<c:spPr {nsdecls("c", "a")}><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>'
space.chart.plotArea.append(parse_xml(clear))
space.chart.addnext(parse_xml(clear))
mapping = prs.slide_master.element.find(qn("p:clrMap")).attrib
space.chart.addprevious(space.makeelement(qn("c:clrMapOvr"), dict(mapping)))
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

photo = prs.slides.add_slide(layouts["Title Only"])
photo.shapes.title.text = "The pilot store opened in May"
contain_image(photo, sys.argv[1], "Customers at the pilot store's counter", Inches(0.67), Inches(1.75), Inches(12), Inches(4.95))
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

Inspect the deck and target shapes by name. Run as `python <job>/edit.py "<path to deck.pptx>"`:

```python
import sys

from pptx import Presentation

prs = Presentation(sys.argv[1])
shapes = {shape.name: shape for shape in prs.slides[0].shapes}
shapes["Subtitle 2"].text_frame.paragraphs[0].runs[0].text = "Updated subtitle"
prs.save("<job>/updated.pptx")
```

Assigning `shape.text` or `text_frame.text` collapses the paragraphs to one unstyled run, erasing run-level formatting; assign `run.text` instead. `replace.py` finds text split across runs and gives it the first run's formatting. Inventory keys are shape positions in that exact deck, not durable across revisions. Give each list item its own paragraph and let bullets come from the layout; a literal `•` in the text shows two bullets.

## Design a deck

- One message per slide, written as its title: "East and North carried the quarter", not "Regional results".
- One loud element per slide (the number, the chart, the claim) and everything else quieter in size and gray.
- Titles stay where the layout puts them on every content slide; vary the body layout across slides instead.
- Figures go in native charts, set up as above.
- Body text at 14pt or more on a 13.33 in slide, 0.5 in clear of every edge, and no slide that is only a title and bullets when a chart, a number or a picture would carry it.
- Left-align body text and lists, and end no title with a period.
- No accent line under a title and no decorative bar or stripe along a slide's or card's edge, which read as generated filler; set a card apart with a tint or whitespace.

## Layout traps

- Name fonts every computer has, such as Arial, Georgia, Verdana and Times New Roman. Any other is substituted where it is missing, Aptos on older Office included, and in the preview too, so text fit there is exact only for fonts this computer has.
- Text frames do not reliably shrink text to fit. Reserve enough height and inspect the rendered result.
- Text boxes have inner padding; set `text_frame.margin_left = 0` (and the other margins) when text must line up with a shape or line at the same x.

## Quality gate

Run `validate.py` on the saved deck, with `--original <template>` when it was built from one so the template's own schema errors are not reported. Reopen it with `Presentation(...)` and verify slide count, a `slide.shapes.title` on every slide, shape bounds, expected text, tables, charts, images, and notes. For a template-built deck, search what `extract-text.py` prints for leftover placeholder copy (`lorem`, `ipsum`, `xxx`, `TODO`, `[insert`). Then look at every slide:

```bash
python <powerpoint-skill-path>/scripts/validate.py <job>/deck.pptx
python <powerpoint-skill-path>/scripts/preview.py <job>/deck.pptx
agent-browser open <job>/deck.preview.html
agent-browser wait --fn "document.body.dataset.ready || document.body.dataset.error"
agent-browser pdf <job>/deck.preview.pdf
python <powerpoint-skill-path>/scripts/thumbnail.py <job>/deck.preview.pdf <job>/deck-thumbs
```

Read the grid, and run `thumbnail.py --cols 1 --width 1200` on the same PDF for a slide that needs a closer look. Check for clipping, overlap, text running out of its box, tiny text, distorted images, poor contrast, and titles that move between slides. Fix the generator, rebuild, and look again. The preview needs a network connection to load its renderer; if `document.body.dataset.error` is set or the page never becomes ready, run `office render <job>/deck.pptx` and read its page images instead (`soffice.py` for a deck you did not make). If that fails too, say that the deck was checked structurally only.

## Script reference

Full options are in [`reference.md`](reference.md).

- `create.py`: Start a deck with its fonts and colors in the theme, empty or with text slides from JSON.
- `extract-text.py`: Extract text from a PowerPoint presentation (.pptx).
- `inventory.py`: Inventory all text shapes in a .pptx file.
- `preview.py`: Write an HTML page that draws every slide of a deck, for the agent's browser to open, print and look at.
- `replace.py`: Replace text in a .pptx presentation using an inventory JSON.
- `slides.py`: Duplicate, delete and reorder a deck's slides, which python-pptx cannot do.
- `soffice.py`: Convert a deck with LibreOffice (soffice) without letting it touch the original or reach outside the file.
- `thumbnail.py`: Render a deck's slides as a thumbnail grid image.
- `validate.py`: Check a saved .pptx for the package faults PowerPoint refuses or offers to repair.
