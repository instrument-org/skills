/**
 * Resize an image to specified dimensions with configurable fit mode
 * @note If neither --width nor --height is provided, the script prints image metadata instead of resizing.
 * @note `--fit contain` scales the image to fit within the target dimensions and pads the remainder with background color. `--fit cover` fills the target dimensions by cropping.
 * @note `--background` only fills the padding area added by `contain`; it does not touch the image's own pixels. Pass `--flatten` to composite existing transparency onto `--background` (e.g. a cut-out PNG onto solid white with no checkerboard). Removing an opaque background still needs a separate tool.
 * @note Output format follows the output file extension. Transparent input written to a format without alpha (e.g. `.jpg`) is flattened onto `--background` (default white), not left to turn black.
 */
import { realpathSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { parse, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { cac } from "cac";
import sharp from "sharp";
import type { FitEnum } from "sharp";
import { encodeImage, formatOf, openPages, saveImage } from "./_image.ts";

type Fit = keyof FitEnum;

const VALID_FITS = new Set<Fit>([
  "contain",
  "cover",
  "fill",
  "inside",
  "outside",
]);

export async function resizeImage({
  inputPath,
  outputPath,
  width,
  height,
  fit = "cover",
  withoutEnlargement,
  background,
  kernel,
  position,
  flatten,
  overwrite,
}: {
  background?: string;
  fit?: Fit;
  flatten?: boolean;
  height?: number;
  inputPath: string;
  kernel?:
    | "cubic"
    | "lanczos2"
    | "lanczos3"
    | "linear"
    | "mitchell"
    | "nearest";
  outputPath: string;
  overwrite?: boolean;
  position?: string;
  width?: number;
  withoutEnlargement?: boolean;
}) {
  const buffer = await readFile(inputPath);
  const format = formatOf(outputPath);
  const { firstOnly, image, pageCount } = await openPages(buffer, format);
  if (pageCount > 1 && (position === "attention" || position === "entropy")) {
    throw new Error(
      `--position ${position} picks a crop for one image, and this one has ${pageCount} frames or pages. Pass --position center, or a side such as north.`,
    );
  }
  const pipeline = image.resize({
    background,
    fit,
    height,
    kernel,
    position,
    width,
    withoutEnlargement,
  });

  const resized = await encodeImage(pipeline, {
    background,
    flatten,
    format,
  }).toBuffer({ resolveWithObject: true });

  await saveImage({
    data: resized.data,
    inputPaths: [inputPath],
    outputPath,
    overwrite,
  });

  return {
    bytes: resized.data.byteLength,
    firstOnly,
    fit,
    height: resized.info.pageHeight ?? resized.info.height,
    outputPath,
    width: resized.info.width,
  };
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href
) {
  const cli = cac("resize");
  cli.usage("photo.jpg --width 800 --height 600 --output resized.jpg");
  cli.option("--width <px>", "Target width in pixels");
  cli.option("--height <px>", "Target height in pixels");
  cli.option("--fit <mode>", "Resize fit mode", { default: "cover" });
  cli.option("--output <path>", "Output image path");
  cli.option("--overwrite", "Allow replacing the input image");
  cli.option("--background <color>", "Background color for contain fit");
  cli.option(
    "--flatten",
    "Composite transparency onto --background (default white)",
  );
  cli.option("--kernel <kernel>", "Resize kernel");
  cli.option("--no-enlarge", "Prevent upscaling smaller inputs");
  cli.option("--position <position>", "Gravity/crop position");
  cli.help();
  const { args, options } = cli.parse();
  if (options.help) process.exit(0);

  if (!args[0]) {
    cli.outputHelp();
    process.exit(1);
  }

  const inputPath = resolve(args[0]);
  const width = options.width ? Number(options.width) : undefined;
  const height = options.height ? Number(options.height) : undefined;

  if (!width && !height) {
    const metadata = await sharp(inputPath).metadata();
    console.log(JSON.stringify(metadata, null, 2));
    process.exit(0);
  }

  const fit = options.fit as string;
  if (!VALID_FITS.has(fit as Fit)) {
    throw new Error(
      `Invalid fit mode "${fit}". Valid: ${[...VALID_FITS].join(", ")}`,
    );
  }

  const parsed = parse(inputPath);
  const outputPath = options.output
    ? resolve(options.output)
    : resolve(parsed.dir, `${parsed.name}-resized${parsed.ext}`);

  const result = await resizeImage({
    background: options.background,
    fit: fit as Fit,
    flatten: options.flatten,
    height,
    inputPath,
    kernel: options.kernel as "lanczos3" | undefined,
    outputPath,
    overwrite: options.overwrite,
    position: options.position,
    width,
    withoutEnlargement: !options.enlarge,
  });
  const displayOutput = options.output ?? `${parsed.name}-resized${parsed.ext}`;
  console.log(
    `Resized → ${displayOutput} (${result.width}×${result.height}, ${result.fit}, ${result.bytes} bytes)`,
  );
  if (result.firstOnly) console.log(`Wrote ${result.firstOnly}`);
}
