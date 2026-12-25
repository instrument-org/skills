# Script reference

Complete command-line usage for the scripts indexed in `SKILL.md`.

## `convert.py` Convert, resize and compress pictures, iPhone HEIC included, with their colors kept and upright.

```text
usage: convert.py [-h] --output OUTPUT [--to {jpg,png,webp}]
                  [--max-side MAX_SIDE] [--max-kb MAX_KB] [--quality QUALITY]
                  [--background BACKGROUND] [--keep-location] [--overwrite]
                  pictures [pictures ...]

Convert, resize and compress pictures, iPhone HEIC included, with their colors
kept and upright.

positional arguments:
  pictures              Pictures to convert

options:
  -h, --help            show this help message and exit
  --output OUTPUT       Folder to write into
  --to {jpg,png,webp}   Format to write (default: jpg)
  --max-side MAX_SIDE   Longest side in pixels; never enlarges
  --max-kb MAX_KB       Largest file, in KB: lowers quality, then size
  --quality QUALITY     JPEG and WebP quality (default: 90)
  --background BACKGROUND
                        Color behind see-through parts in a JPEG (default:
                        #FFFFFF)
  --keep-location       Keep where a photo was taken; it is left out otherwise
  --overwrite           Replace files already there
```
