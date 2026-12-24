/**
 * Convert an image to a different format (jpeg, png, webp, avif, etc.)
 * @note Transparent input converted to jpeg is flattened onto white.
 * @note Frames are kept between gif and webp, and pages from tiff to tiff. Anything else writes the first, and the script says so.
 */
import { realpathSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { parse, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { cac } from "cac";
import {
  encodeImage,
  openPages,
  saveImage,
  type OutputFormat,
} from "./_image.ts";

const OUTPUT_FORMATS = new Set<OutputFormat>([
  "avif",
  "gif",
  "jpeg",
  "png",
  "tiff",
  "webp",
]);

const FORMAT_EXTENSIONS: Partial<Record<OutputFormat, string>> = {
  avif: ".avif",
  gif: ".gif",
  jpeg: ".jpg",
  png: ".png",
  tiff: ".tiff",
  webp: ".webp",
};

export async function convertImage({
  inputPath,
  outputPath,
  format,
  quality,
  overwrite,
}: {
  format: OutputFormat;
  inputPath: string;
  outputPath: string;
  overwrite?: boolean;
  quality?: number;
}) {
  const buffer = await readFile(inputPath);
  const { firstOnly, image } = await openPages(buffer, format);
  const result = await encodeImage(image, {
    format,
    options: quality !== undefined ? { quality } : {},
  }).toBuffer({ resolveWithObject: true });
  await saveImage({
    data: result.data,
    inputPaths: [inputPath],
    outputPath,
    overwrite,
  });

  return {
    bytes: result.data.byteLength,
    firstOnly,
    format,
    height: result.info.pageHeight ?? result.info.height,
    outputPath,
    width: result.info.width,
  };
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href
) {
  const cli = cac("convert");
  cli.usage("photo.jpg --format webp --output photo.webp");
  cli.option("--format <fmt>", "Target output image format");
  cli.option("--quality <1-100>", "Encoder quality");
  cli.option("--output <path>", "Output image path");
  cli.option("--overwrite", "Allow replacing the input image");
  cli.help();
  const { args, options } = cli.parse();
  if (options.help) process.exit(0);

  if (!args[0] || !options.format) {
    cli.outputHelp();
    process.exit(1);
  }

  const format = options.format as string;
  if (!OUTPUT_FORMATS.has(format as OutputFormat)) {
    throw new Error(
      `Invalid format "${format}". Valid: ${[...OUTPUT_FORMATS].join(", ")}`,
    );
  }

  const validFormat = format as OutputFormat;
  const inputPath = resolve(args[0]);
  const quality = options.quality ? Number(options.quality) : undefined;
  const parsed = parse(inputPath);
  const ext = FORMAT_EXTENSIONS[validFormat] ?? `.${validFormat}`;
  const outputPath = options.output
    ? resolve(options.output)
    : resolve(parsed.dir, `${parsed.name}${ext}`);

  const result = await convertImage({
    format: validFormat,
    inputPath,
    outputPath,
    overwrite: options.overwrite,
    quality,
  });
  const displayOutput = options.output ?? `${parsed.name}${ext}`;
  console.log(
    `Converted → ${displayOutput} (${result.format}, ${result.width}×${result.height}, ${result.bytes} bytes)`,
  );
  if (result.firstOnly) console.log(`Wrote ${result.firstOnly}`);
}
