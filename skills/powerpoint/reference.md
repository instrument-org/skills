# Script reference

Complete command-line usage for the scripts indexed in `SKILL.md`.

## `compose.py` Start a new deck in the typefaces and colors you choose, and add slides to it; import it.

```text
usage: compose.py [-h]

Start a new deck in the typefaces and colors you choose, and add slides to it; import it.

  import sys; sys.path.insert(0, sys.argv[1])  # this scripts folder, given on the command line
  from compose import add_bars, add_closing, add_figures, add_picture, add_points, add_slide, add_table, add_text, new_deck, save_deck

Fonts and colors are set in the theme and named by slot, so a slide keeps its
look when someone edits it. A deck, a slide and a shape are python-pptx's own:
use its methods for whatever these functions do not do.

options:
  -h, --help  show this help message and exit
```

## `create.py` Start a deck with its fonts and colors in the theme, empty or with text slides from JSON.

```text
usage: create.py [-h] --output OUTPUT [--input INPUT] [--content CONTENT]
                 [--title TITLE] [--fonts HEADING BODY] [--text HEX]
                 [--background HEX] [--accents HEX [HEX ...]] [--muted HEX]
                 [--surface HEX] [--title-size PT]

Start a deck with its fonts and colors set in the theme, empty or with text
slides from JSON

options:
  -h, --help            show this help message and exit
  --output OUTPUT       Output .pptx path
  --input INPUT         JSON file with slide definitions
  --content CONTENT     JSON string with slide definitions
  --title TITLE         Presentation title (metadata)
  --fonts HEADING BODY  Heading and body fonts
  --text HEX            Text color
  --background HEX      Slide background; darker than the text for a dark deck
  --accents HEX [HEX ...]
                        One to five accent colors, the main one first; charts
                        use them in order, and ACCENT_6 is a gray for the bars
                        a chart is not about
  --muted HEX           Secondary text color (default: the text color, mixed
                        into the background as far as small text stays
                        readable)
  --surface HEX         Card and panel fill (default: mixed from text and
                        background)
  --title-size PT       Slide title size; body sizes follow it (default: 30)
```

## `extract-text.py` Extract text from a PowerPoint presentation (.pptx): slides, speaker notes, charts and the data behind them, SmartArt, and the layout and master text slides show.

```text
usage: extract-text.py [-h] [--json] input

Extract text from a .pptx file

positional arguments:
  input       Input .pptx file

options:
  -h, --help  show this help message and exit
  --json      Output structured JSON with per-slide text
```

## `inventory.py` Inventory all text shapes in a .pptx file.

```text
usage: inventory.py [-h] [--output OUTPUT] input

Inventory text shapes in a .pptx

positional arguments:
  input            Input .pptx file

options:
  -h, --help       show this help message and exit
  --output OUTPUT  Save JSON to file (default: stdout)
```

## `preview.py` Write an HTML page that draws every slide of a deck, for the agent's browser to open, print and look at.

```text
usage: preview.py [-h] [--output OUTPUT] input

Write an HTML page that draws every slide of a .pptx for the browser to print
and look at

positional arguments:
  input            Input .pptx file

options:
  -h, --help       show this help message and exit
  --output OUTPUT  HTML file to write (default: <input>.preview.html beside
                   the deck)
```

## `replace.py` Replace text in a .pptx presentation using an inventory JSON.

```text
usage: replace.py [-h] [--find FIND] [--replace REPLACE_WITH] [--overwrite]
                  input [replacements_or_output] [output]

Replace text in a .pptx file

positional arguments:
  input                 Input .pptx file
  replacements_or_output
                        Replacements JSON file (inventory mode) or output path
                        (find/replace mode)
  output                Output .pptx file (inventory mode)

options:
  -h, --help            show this help message and exit
  --find FIND           Text to find (simple mode)
  --replace REPLACE_WITH
                        Replacement text (simple mode)
  --overwrite           Save over the input when no output path is given
```

## `slides.py` Duplicate, delete and reorder a deck's slides, which python-pptx cannot do.

```text
usage: slides.py [-h] --order ORDER [--prune-layouts] input output

Duplicate, delete and reorder a deck's slides

positional arguments:
  input            Input .pptx or .potx
  output           Output file; must differ from the input

options:
  -h, --help       show this help message and exit
  --order ORDER    Final order as 1-based slide numbers, such as 1,3,3,2:
                   repeat a number to duplicate that slide, leave one out to
                   delete it
  --prune-layouts  Also drop layouts no remaining slide uses
```

## `soffice.py` Convert a deck with LibreOffice (soffice) without letting it touch the original or reach outside the file.

```text
usage: soffice.py [-h] [--to TO] [--outdir OUTDIR] [--timeout TIMEOUT] input

Convert a deck with LibreOffice, from a copy with outside links blanked and a
throwaway profile

positional arguments:
  input              Deck to convert (.pptx, .ppt, .potx, .odp)

options:
  -h, --help         show this help message and exit
  --to TO            Target format, as soffice --convert-to takes it (default:
                     pdf; pptx converts a legacy .ppt)
  --outdir OUTDIR    Folder for the converted file (default: current folder)
  --timeout TIMEOUT  Seconds before giving up (default: 180)
```

## `thumbnail.py` Render a deck's slides as a thumbnail grid image.

```text
usage: thumbnail.py [-h] [--cols COLS] [--dpi DPI] [--width WIDTH]
                    input [output_prefix]

Render a deck's slides as a thumbnail grid

positional arguments:
  input          The PDF printed from a preview.py page, or a .pptx when
                 LibreOffice is installed
  output_prefix  Output filename prefix (default: thumbnails)

options:
  -h, --help     show this help message and exit
  --cols COLS
  --dpi DPI
  --width WIDTH  Width of each slide in pixels (default: 280)
```

## `validate.py` Check a saved .pptx for the package faults PowerPoint refuses or offers to repair.

```text
usage: validate.py [-h] [--original ORIGINAL] [--json] input

Check a .pptx for package faults PowerPoint repairs or refuses, and for faults
a reader would see

positional arguments:
  input                The .pptx or .potx to check

options:
  -h, --help           show this help message and exit
  --original ORIGINAL  The template or source deck it was built from; its own
                       faults are not reported
  --json               Emit JSON
```
