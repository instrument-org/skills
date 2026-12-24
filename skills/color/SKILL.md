---
name: color
description: "Choose, generate, and check colors. Use for palettes, shade scales, light and dark themes, chart colors, and WCAG contrast checks."
compatibility: "Outside Instrument: run scripts with `uv run --project <this folder> python <script>`, or with any Python 3.9 or newer, since they need no packages."
---

# Color

Use the bundled scripts for exact pairwise contrast checks and deterministic OKLCH shade generation. Use design judgment to assign semantic roles and review the colors in their actual context.

## Choose an approach

| Need                                      | Approach                                       |
| ----------------------------------------- | ---------------------------------------------- |
| Check a known foreground/background pair  | Run `check-contrast.py`                        |
| Generate a shade scale from a brand color | Run `generate-palette.py`, then check pairs    |
| Audit an interface or screenshot          | Identify actual rendered pairs, then test each |
| Choose or check chart series colors       | Run `chart-palette.py`                         |
| Build theme tokens                        | Start with semantic roles, then choose colors  |

Dominant colors in a screenshot do not reveal which pixels are foreground and background. Trace the rendered CSS or inspect the exact pixels for each text, icon, border, and surface pair. Account for opacity by checking the composited foreground against its real background.

## Recipe: build semantic tokens

Generate candidates from the brand color:

```bash
python <color-skill-path>/scripts/generate-palette.py "#2563EB" --json > blue-palette.json
```

Assign roles from the interface requirements instead of treating shade numbers as semantics:

```css
:root {
  --surface: #ffffff;
  --text: #172554;
  --border: #bfdbfe;
  --action: #2563eb;
  --action-text: #ffffff;
}
```

Check every rendered pair, including hover, active, disabled, selected, focus, and dark-theme states:

```bash
python <color-skill-path>/scripts/check-contrast.py "#172554" "#FFFFFF"
python <color-skill-path>/scripts/check-contrast.py "#FFFFFF" "#2563EB"
python <color-skill-path>/scripts/check-contrast.py "#93C5FD" "#172554" --target ui
```

The generated scale preserves the source hue and uses OKLCH lightness steps, but gamut mapping can reduce chroma. The source color remains shade 500. The script rejects colors too close to black or white to support lighter and darker steps around that anchor. Shade labels are candidates, not guarantees about contrast or intended use.

## Recipe: choose chart series colors

```bash
python <color-skill-path>/scripts/chart-palette.py "#2563EB" --count 5 --background "#FFFFFF"
```

Pass the colors you have, in the order the series are drawn; `--count` adds the rest. It compares every pair as people with each kind of color blindness see it, neighbors in grayscale too, and each color with the background, then exits 1 naming what fails. Reorder or replace those, or group small series as "Other": past six, hue cannot carry the difference. Run it again for a dark theme's background.

## Recipe: audit an interface

1. Inventory semantic roles and interactive states in both themes.
2. Resolve transparency against the final surface.
3. Check normal text at 4.5:1, qualifying large text at 3:1, and meaningful UI boundaries at 3:1. Check 7:1 only when AAA is an explicit target.
4. Verify information survives grayscale and is not encoded by color alone.
5. Inspect the actual interface at ordinary and increased zoom. Contrast math does not detect tiny type, thin strokes, glare, or poor visual hierarchy.

For charts, use position, labels, line styles, markers, or patterns in addition to hue.

## Traps

- Do not infer accessibility from palette swatches. Test actual pairs.
- HSL lightness is not perceptually uniform. Prefer OKLCH for generated ramps.
- Disabled content that still communicates information must remain readable.
- Brand compliance does not override legibility or redundant encoding.

## Verification

- Record the tested foreground, composited background, target, ratio, and pass state.
- Recheck every state after changing a token because one token may feed several components.
- Inspect light and dark themes visually at the requested output size.
- For print or exported documents, inspect the exported artifact, not only the source application.

## Script index

Complete command options are in [`reference.md`](reference.md).

- `chart-palette.py`: Check chart series colors, or add to them, so they stay distinct in grayscale and to color-blind readers.
- `check-contrast.py`: Check WCAG contrast for a foreground and opaque background color.
- `generate-palette.py`: Generate an sRGB-gamut-mapped OKLCH shade scale from a hex color.
