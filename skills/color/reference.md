# Script reference

Complete command-line usage for the scripts indexed in `SKILL.md`.

## `chart-palette.py` Check chart series colors, or add to them, so they stay distinct in grayscale and to color-blind readers.

```text
usage: chart-palette.py [-h] [--count COUNT] [--background BACKGROUND]
                        [--json]
                        [colors ...]

Check chart series colors, or add to them, so they stay distinct in grayscale
and to color-blind readers.

positional arguments:
  colors                Series colors in hex, in the order they are drawn;
                        none to have all of them picked

options:
  -h, --help            show this help message and exit
  --count COUNT         Add colors until there are this many
  --background BACKGROUND
                        Chart background (default: #FFFFFF); repeat it for
                        colors that work on each
  --json                Print JSON output
```

## `check-contrast.py` Check WCAG contrast for a foreground and opaque background color.

```text
usage: check-contrast.py [-h] [--target {normal,large,ui,aaa}] [--json]
                         foreground background

Check WCAG contrast for a foreground/background pair.

positional arguments:
  foreground            Foreground hex color, including optional alpha
  background            Opaque background hex color

options:
  -h, --help            show this help message and exit
  --target {normal,large,ui,aaa}
                        Required contrast target (default: normal)
  --json                Print JSON output
```

## `generate-palette.py` Generate an sRGB-gamut-mapped OKLCH shade scale from a hex color.

```text
usage: generate-palette.py [-h] [--json] color

Generate an sRGB-gamut-mapped OKLCH shade scale.

positional arguments:
  color       Opaque source color in hex notation

options:
  -h, --help  show this help message and exit
  --json      Print JSON output
```
