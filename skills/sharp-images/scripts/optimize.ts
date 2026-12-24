/**
 * Re-encode an image to reduce file size
 * @note Keeps the format unless --output names another. When re-encoding in the same format saves nothing or would lose pages, the output is the original's bytes, and the script says so.
 */
import { realpathSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { parse, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { cac } from "cac";
import sharp from "sharp";
import {
  encodeImage,
  formatOf,
  openPages,
  saveImage,
  type OutputFormat,
} from "./_image.ts";

export async function optimizeImage({
  inputPath,
  outputPath,
  quality,
  effort,
  progressive,
  lossless,
  overwrite,
}: {
  effort?: number;
  inputPath: string;
  lossless?: boolean;
  outputPath: string;
  overwrite?: boolean;
  progressive?: boolean;
  quality?: number;
}) {
  const buffer = await readFile(inputPath);
  const metadata = await sharp(buffer).metadata();
  // Sharp reads an AVIF as "heif", which it cannot write without a codec.
  const inputFormat = metadata.format === "heif" ? "avif" : metadata.format;
  const format = formatOf(outputPath) ?? (inputFormat as OutputFormat);

  const options: Record<string, unknown> = {};
  if (quality !== undefined) options.quality = quality;
  if (effort !== undefined) options.effort = effort;
  if (progressive !== undefined) options.progressive = progressive;
  if (lossless !== undefined) options.lossless = lossless;

  const { firstOnly, image } = await openPages(buffer, format);
  const encoded = await encodeImage(image, {
    format,
    options,
  }).toBuffer({ resolveWithObject: true });
  const originalBytes = buffer.byteLength;
  const encodedBytes = encoded.data.byteLength;
  const keptOriginal =
    format === inputFormat &&
    (firstOnly !== undefined || encodedBytes >= originalBytes);
  const data = keptOriginal ? buffer : encoded.data;

  await saveImage({
    data,
    inputPaths: [inputPath],
    outputPath,
    overwrite,
  });

  return {
    bytes: data.byteLength,
    encodedBytes,
    firstOnly,
    format,
    height: encoded.info.pageHeight ?? encoded.info.height,
    keptOriginal,
    originalBytes,
    outputPath,
    savedBytes: originalBytes - data.byteLength,
    savedPercent: Math.round(
      ((originalBytes - data.byteLength) / originalBytes) * 100,
    ),
    width: encoded.info.width,
  };
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href
) {
  const cli = cac("optimize");
  cli.usage("photo.jpg --quality 80 --output optimized.jpg");
  cli.option("--quality <1-100>", "Encoder quality");
  cli.option("--effort <0-10>", "Encoder effort/speed tradeoff");
  cli.option("--progressive", "Enable progressive encoding if supported");
  cli.option("--lossless", "Enable lossless mode if supported");
  cli.option("--output <path>", "Output image path");
  cli.option("--overwrite", "Allow replacing the input image");
  cli.help();
  const { args, options } = cli.parse();
  if (options.help) process.exit(0);

  if (!args[0]) {
    cli.outputHelp();
    process.exit(1);
  }

  const inputPath = resolve(args[0]);
  const parsed = parse(inputPath);
  const outputPath = options.output
    ? resolve(options.output)
    : resolve(parsed.dir, `${parsed.name}-optimized${parsed.ext}`);

  const result = await optimizeImage({
    effort: options.effort ? Number(options.effort) : undefined,
    inputPath,
    lossless: options.lossless,
    outputPath,
    overwrite: options.overwrite,
    progressive: options.progressive,
    quality: options.quality ? Number(options.quality) : undefined,
  });
  const displayOutput =
    options.output ?? `${parsed.name}-optimized${parsed.ext}`;
  const image = `${displayOutput} (${result.format}, ${result.width}×${result.height}`;
  if (result.keptOriginal && result.firstOnly) {
    console.log(
      `Not optimized: re-encoding would write ${result.firstOnly}. Kept the original's bytes → ${displayOutput}`,
    );
  } else if (result.keptOriginal) {
    console.log(
      `Not smaller: re-encoding takes ${result.encodedBytes} bytes and the original ${result.originalBytes}. Kept the original's bytes → ${image})`,
    );
  } else if (result.savedBytes < 0) {
    console.log(
      `Larger as ${result.format} → ${image}, ${result.originalBytes} → ${result.bytes} bytes, ${-result.savedPercent}% larger)`,
    );
  } else {
    console.log(
      `Optimized → ${image}, ${result.originalBytes} → ${result.bytes} bytes, ${result.savedPercent}% saved)`,
    );
  }
  if (result.firstOnly && !result.keptOriginal) {
    console.log(`Wrote ${result.firstOnly}`);
  }
}
