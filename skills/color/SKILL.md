---
name: color
description: "Load before choosing or checking colors, a few hex codes in a reply included: chart colors picked by eye look alike to color-blind readers. Its scripts pick chart colors and measure them, check WCAG contrast, and build shade scales from a brand color."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`, or with any Python 3.9 or newer, since they need no packages."
---

# Color

Measure colors, never judge them by eye: run the script and report what it printed.

| Need                                   | Run                                                       |
| -------------------------------------- | --------------------------------------------------------- |
| Colors for a chart's series            | `chart-palette.py --count 6`, with the brand colors first |
| Whether text or an outline can be read | `check-contrast.py "<text>" "<behind it>"`                |
| Lighter and darker shades of one color | `generate-palette.py "<color>"`                           |

## Chart colors

```bash
python <color-skill-path>/scripts/chart-palette.py --count 6 --background "#FFFFFF" --background "#16202B"
python <color-skill-path>/scripts/chart-palette.py "#2563EB" "#D97706" --count 5
```

Give one `--background` for each the chart is shown on, and one set of colors comes back that works on them all. Colors you name come first and stay as they are; `--count` adds the rest. Every pair is compared as people with each kind of color blindness see it, neighbors in grayscale too, and each color with the backgrounds. It exits 1 naming what fails: reorder or replace those. Past six or seven series color cannot carry the difference, so label the lines directly or group the small ones as "Other".

## Contrast

Text needs 4.5:1, large text (24 px, or 19 px bold) 3:1, and an icon, a control's outline or a chart line 3:1; `--target` checks one of these. A see-through text color goes in as `#RRGGBBAA`; what is behind it has to be the solid color that shows. Check hover, disabled and dark-theme pairs on their own. A screenshot's main colors don't say which is text and which is behind it, so read the page's styles or the pixels.

To fix a pair that fails, take the nearest shade from `generate-palette.py` that passes, and check it. The scale keeps the hue, and the color you gave is its 500; its numbers promise nothing about contrast.

## Scripts

Complete options are in [`reference.md`](reference.md).

- `chart-palette.py`: Check chart series colors, or add to them, so they stay distinct in grayscale and to color-blind readers.
- `check-contrast.py`: Check WCAG contrast for a foreground and opaque background color.
- `generate-palette.py`: Generate an sRGB-gamut-mapped OKLCH shade scale from a hex color.
