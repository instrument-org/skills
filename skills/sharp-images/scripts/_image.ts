import { mkdir, stat, writeFile } from "node:fs/promises";
import { dirname, extname } from "node:path";
import sharp from "sharp";
import type { Sharp } from "sharp";

export type OutputFormat = "avif" | "gif" | "jpeg" | "png" | "tiff" | "webp";

const FORMAT_BY_EXTENSION: Record<string, OutputFormat> = {
  ".avif": "avif",
  ".gif": "gif",
  ".jpeg": "jpeg",
  ".jpg": "jpeg",
  ".png": "png",
  ".tif": "tiff",
  ".tiff": "tiff",
  ".webp": "webp",
};

// Formats without an alpha channel: transparent input must be flattened onto a
// background before encoding, or Sharp drops the transparency to black.
const OPAQUE_FORMATS = new Set<OutputFormat>(["jpeg"]);

// What the formats that hold several images hold. A scan's pages written as
// frames would flicker past, so they are kept only in a format of their kind.
const PAGE_KINDS: Partial<Record<string, "frame" | "page">> = {
  gif: "frame",
  tiff: "page",
  webp: "frame",
};

// Sharp's own limit, which it holds all the pages it opens to together.
const MAX_PAGE_PIXELS = 0x3fff * 0x3fff;

/** The format a file name's extension names, if it is one Sharp writes here. */
export function formatOf(filePath: string): OutputFormat | undefined {
  return FORMAT_BY_EXTENSION[extname(filePath).toLowerCase()];
}

/**
 * Open an image the way up its EXIF orientation says: encoding drops that tag,
 * so a phone photo opened without it comes out sideways. Reads the first frame
 * or page alone.
 */
export function openImage(input: Buffer) {
  return sharp(input, { autoOrient: true });
}

/**
 * Open an image with every frame or page `outputFormat` can hold. When only
 * the first can be written, `firstOnly` says so, for the script to print.
 */
export async function openPages(
  input: Buffer,
  outputFormat: OutputFormat | undefined,
): Promise<{ firstOnly?: string; image: Sharp; pageCount: number }> {
  const { format, orientation = 1, pages = 1 } = await sharp(input).metadata();
  const image = openImage(input);
  if (pages === 1) return { image, pageCount: 1 };

  const kind = PAGE_KINDS[format] ?? "page";
  const firstOnly = `${kind} 1 of ${pages} only`;
  if (kind !== PAGE_KINDS[outputFormat ?? format]) {
    return { firstOnly, image, pageCount: 1 };
  }

  const options = {
    animated: true,
    limitInputPixels: MAX_PAGE_PIXELS * pages,
  };
  // Sharp opens several pages as one tall image, so it cannot turn them, and
  // reading even their metadata fails when their sizes differ.
  const readable =
    orientation === 1 &&
    (await sharp(input, options)
      .metadata()
      .then(
        () => true,
        () => false,
      ));
  return readable
    ? { image: sharp(input, options), pageCount: pages }
    : {
        firstOnly: `${firstOnly}: the ${kind}s differ in size or are stored turned, so Sharp cannot write them together`,
        image,
        pageCount: 1,
      };
}

/**
 * Encode to `format`, onto a solid background when the format has no alpha.
 * With no format Sharp keeps the input's, whatever the output file is named.
 */
export function encodeImage(
  pipeline: Sharp,
  {
    background = "#ffffff",
    flatten = false,
    format,
    options = {},
  }: {
    background?: string;
    flatten?: boolean;
    format: OutputFormat | undefined;
    options?: Record<string, unknown>;
  },
) {
  const flattened =
    flatten || (format && OPAQUE_FORMATS.has(format))
      ? pipeline.flatten({ background })
      : pipeline;
  return format ? flattened.toFormat(format, options) : flattened;
}

/** Whether two paths reach one file, through links or another spelling. */
async function isSameFile(first: string, second: string) {
  const [a, b] = await Promise.all(
    [first, second].map((filePath) =>
      stat(filePath, { bigint: true }).catch(() => undefined),
    ),
  );
  return (
    a !== undefined && b !== undefined && a.dev === b.dev && a.ino === b.ino
  );
}

/**
 * Write an image, creating its folder. Refuses to replace an image it was
 * made from unless `overwrite` is set.
 */
export async function saveImage({
  data,
  inputPaths,
  outputPath,
  overwrite = false,
}: {
  data: Buffer;
  inputPaths: readonly string[];
  outputPath: string;
  overwrite?: boolean;
}) {
  if (!overwrite) {
    for (const inputPath of inputPaths) {
      if (await isSameFile(inputPath, outputPath)) {
        throw new Error(
          `The output would replace the original, ${inputPath}. Pass --output <path> to write a new file, or --overwrite to replace it.`,
        );
      }
    }
  }
  await mkdir(dirname(outputPath), { recursive: true });
  await writeFile(outputPath, data);
}
