# Script reference

Complete command-line usage for the scripts indexed in `SKILL.md`.

## `adjust.ts` Adjust image color, brightness, blur, sharpen, and other visual properties

Exports:

- `adjustImage({ inputPath, outputPath, brightness, saturation, hue, lightness, sharpen, blur, gamma, grayscale, negate, normalize, tint, threshold, median, overwrite, }: { blur?: number; brightness?: number; gamma?: number; grayscale?: boolean; hue?: number; inputPath: string; lightness?: number; median?: number; negate?: boolean; normalize?: boolean; outputPath: string; overwrite?: boolean; saturation?: number; sharpen?: number; threshold?: number; tint?: string; }): Promise<{ bytes: number; height: number; outputPath: string; width: number; }>`

```text
adjust

Usage:
  $ adjust photo.jpg --brightness 1.2 --output adjusted.jpg

Options:
  --brightness <n>     Brightness multiplier
  --saturation <n>     Saturation multiplier
  --hue <deg>          Hue rotation in degrees
  --sharpen <sigma>    Sharpen sigma value
  --blur <sigma>       Blur sigma value
  --gamma <n>          Gamma correction value
  --grayscale          Convert output to grayscale
  --negate             Invert image colors
  --normalize          Normalize contrast
  --tint <color>       Apply tint color
  --threshold <0-255>  Threshold value
  --median <size>      Median filter window size
  --lightness <n>      Lightness multiplier
  --output <path>      Output image path
  --overwrite          Allow replacing the input image
  -h, --help           Display this message
```

## `annotate.ts` Draw labeled bounding box annotations on an image

Exports:

- `annotateImage({ inputPath, outputPath, annotations, fontSize, strokeWidth, overwrite, }: { annotations: Annotation[]; fontSize?: number; inputPath: string; outputPath: string; overwrite?: boolean; strokeWidth?: number; }): Promise<{ annotationCount: number; bytes: number; height: number; outputPath: string; width: number; }>`

```text
annotate

Usage:
  $ annotate photo.jpg --json '[{"left":10,"top":10,"width":100,"height":50,"label":"Cat"}]' --output annotated.jpg

Options:
  --json <inlineJson>  Inline JSON annotations array
  --json-file <path>   Path to annotations JSON file
  --stroke-width <px>  Annotation stroke width in pixels
  --font-size <px>     Annotation label font size in pixels
  --output <path>      Output image path
  --overwrite          Allow replacing the input image
  -h, --help           Display this message
```

> [!NOTE]
> One of --json (inline JSON array) or --json-file (path to JSON file) is required. Each annotation object: `{ left, top, width, height, label?, color? }`. Colors cycle automatically when omitted.

## `composite.ts` Overlay one image on top of another with configurable position and blend mode. Requires an existing file as the base image.

Exports:

- `compositeImages({ inputPath, outputPath, overlayPath, gravity, top, left, blend, tile, opacity, overwrite, }: { blend?: Blend; gravity?: Gravity; inputPath: string; left?: number; opacity?: number; outputPath: string; overwrite?: boolean; overlayPath: string; tile?: boolean; top?: number; }): Promise<{ bytes: number; height: number; outputPath: string; width: number; }>`

```text
composite

Usage:
  $ composite base.jpg --overlay logo.png --output result.jpg

Options:
  --overlay <image>  Overlay image path
  --gravity <pos>    Overlay gravity position
  --top <px>         Overlay top offset in pixels
  --left <px>        Overlay left offset in pixels
  --blend <mode>     Sharp blend mode
  --opacity <0-1>    Overlay opacity
  --tile             Tile the overlay image
  --output <path>    Output image path
  --overwrite        Allow replacing the input image
  -h, --help         Display this message
```

## `convert.ts` Convert an image to a different format (jpeg, png, webp, avif, etc.)

Exports:

- `convertImage({ inputPath, outputPath, format, quality, overwrite, }: { format: OutputFormat; inputPath: string; outputPath: string; overwrite?: boolean; quality?: number; }): Promise<{ bytes: number; firstOnly: string | undefined; format: OutputFormat; height: number; outputPath: string; width: number; }>`

```text
convert

Usage:
  $ convert photo.jpg --format webp --output photo.webp

Options:
  --format <fmt>     Target output image format
  --quality <1-100>  Encoder quality
  --output <path>    Output image path
  --overwrite        Allow replacing the input image
  -h, --help         Display this message
```

> [!NOTE]
> Transparent input converted to jpeg is flattened onto white.
> Frames are kept between gif and webp, and pages from tiff to tiff. Anything else writes the first, and the script says so.

## `crop.ts` Crop an image to exact dimensions, with optional auto-crop strategy

Exports:

- `cropImage({ inputPath, outputPath, left, top, width, height, strategy, overwrite, }: { height: number; inputPath: string; left?: number; outputPath: string; overwrite?: boolean; strategy?: Strategy; top?: number; width: number; }): Promise<{ bytes: number; height: number; outputPath: string; width: number; }>`

```text
crop

Usage:
  $ crop photo.jpg --width 800 --height 600 --output cropped.jpg

Options:
  --width <px>                    Crop width in pixels
  --height <px>                   Crop height in pixels
  --left <px>                     Left offset in pixels
  --top <px>                      Top offset in pixels
  --strategy <entropy|attention>  Auto-crop strategy
  --output <path>                 Output image path
  --overwrite                     Allow replacing the input image
  -h, --help                      Display this message
```

> [!NOTE]
> Without --left/--top uses smart auto-crop (entropy or attention strategy). With --left/--top does a precise pixel-coordinate extract
> Autocrop strategies find the most visually salient region and crop aggressively toward it -- subjects that fill the frame will be cut off. Use `resize` with `--fit contain` to preserve the full image instead.

## `get-metadata.ts` Read format, dimensions, color space, and file size of an image

Exports:

- `getImageMetadata({ inputPath }: { inputPath: string; }): Promise<{ channels: Channels; density: number | undefined; format: keyof FormatEnum; hasAlpha: boolean; height: number; size: number; space: keyof ColourspaceEnum; width: number; }>`

```text
get-metadata

Usage:
  $ get-metadata <filePath>

Options:
  -h, --help  Display this message
```

> [!NOTE]
> Width and height are of the image turned upright by its EXIF orientation, as every script here reads it.

## `optimize.ts` Re-encode an image to reduce file size

Exports:

- `optimizeImage({ inputPath, outputPath, quality, effort, progressive, lossless, overwrite, }: { effort?: number; inputPath: string; lossless?: boolean; outputPath: string; overwrite?: boolean; progressive?: boolean; quality?: number; }): Promise<{ bytes: number; encodedBytes: number; firstOnly: string | undefined; format: OutputFormat; height: number; keptOriginal: boolean; originalBytes: number; outputPath: string; savedBytes: number; savedPercent: number; width: number; }>`

```text
optimize

Usage:
  $ optimize photo.jpg --quality 80 --output optimized.jpg

Options:
  --quality <1-100>  Encoder quality
  --effort <0-10>    Encoder effort/speed tradeoff
  --progressive      Enable progressive encoding if supported
  --lossless         Enable lossless mode if supported
  --output <path>    Output image path
  --overwrite        Allow replacing the input image
  -h, --help         Display this message
```

> [!NOTE]
> Keeps the format unless --output names another. When re-encoding in the same format saves nothing or would lose pages, the output is the original's bytes, and the script says so.

## `resize.ts` Resize an image to specified dimensions with configurable fit mode

Exports:

- `resizeImage({ inputPath, outputPath, width, height, fit, withoutEnlargement, background, kernel, position, flatten, overwrite, }: { background?: string; fit?: Fit; flatten?: boolean; height?: number; inputPath: string; kernel?: "cubic" | "lanczos2" | "lanczos3" | "linear" | "mitchell" | "nearest"; outputPath: string; overwrite?: boolean; position?: string; width?: number; withoutEnlargement?: boolean; }): Promise<{ bytes: number; firstOnly: string | undefined; fit: keyof FitEnum; height: number; outputPath: string; width: number; }>`

```text
resize

Usage:
  $ resize photo.jpg --width 800 --height 600 --output resized.jpg

Options:
  --width <px>           Target width in pixels
  --height <px>          Target height in pixels
  --fit <mode>           Resize fit mode (default: cover)
  --output <path>        Output image path
  --overwrite            Allow replacing the input image
  --background <color>   Background color for contain fit
  --flatten              Composite transparency onto --background (default white)
  --kernel <kernel>      Resize kernel
  --no-enlarge           Prevent upscaling smaller inputs (default: true)
  --position <position>  Gravity/crop position
  -h, --help             Display this message
```

> [!NOTE]
> If neither --width nor --height is provided, the script prints image metadata instead of resizing.
> `--fit contain` scales the image to fit within the target dimensions and pads the remainder with background color. `--fit cover` fills the target dimensions by cropping.
> `--background` only fills the padding area added by `contain`; it does not touch the image's own pixels. Pass `--flatten` to composite existing transparency onto `--background` (e.g. a cut-out PNG onto solid white with no checkerboard). Removing an opaque background still needs a separate tool.
> Output format follows the output file extension. Transparent input written to a format without alpha (e.g. `.jpg`) is flattened onto `--background` (default white), not left to turn black.

## `rotate.ts` Rotate or flip an image

Exports:

- `rotateImage({ inputPath, outputPath, angle, flip, flop, background, overwrite, }: { angle?: number; background?: string; flip?: boolean; flop?: boolean; inputPath: string; outputPath: string; overwrite?: boolean; }): Promise<{ bytes: number; height: number; outputPath: string; width: number; }>`

```text
rotate

Usage:
  $ rotate photo.jpg --angle 90 --output rotated.jpg

Options:
  --angle <degrees>     Rotation angle in degrees
  --background <color>  Background fill color
  --flip                Flip image vertically
  --flop                Flip image horizontally
  --output <path>       Output image path
  --overwrite           Allow replacing the input image
  -h, --help            Display this message
```
