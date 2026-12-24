/**
 * Read format, dimensions, color space, and file size of an image
 * @note Width and height are of the image turned upright by its EXIF orientation, as every script here reads it.
 */
import { realpathSync } from "node:fs";
import { stat } from "node:fs/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { cac } from "cac";
import sharp from "sharp";

export async function getImageMetadata({ inputPath }: { inputPath: string }) {
  const metadata = await sharp(inputPath).metadata();
  const fileStats = await stat(inputPath);

  return {
    channels: metadata.channels,
    density: metadata.density,
    format: metadata.format,
    hasAlpha: metadata.hasAlpha,
    height: metadata.autoOrient.height,
    size: fileStats.size,
    space: metadata.space,
    width: metadata.autoOrient.width,
  };
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href
) {
  const cli = cac("get-metadata");
  cli.usage("<filePath>");
  cli.help();

  const { args, options } = cli.parse();
  if (options.help) process.exit(0);

  const filePath = args[0];
  if (!filePath) throw new Error("Missing <filePath>");

  const inputPath = resolve(filePath);
  const metadata = await getImageMetadata({ inputPath });
  console.log(`Metadata for ${filePath}:`);
  console.log(JSON.stringify(metadata, null, 2));
}
