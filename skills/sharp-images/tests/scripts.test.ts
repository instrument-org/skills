import { execFile } from "node:child_process";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import sharp from "sharp";
import { beforeAll, describe, expect, it } from "vitest";
import { adjustImage } from "../scripts/adjust.ts";
import { annotateImage } from "../scripts/annotate.ts";
import { compositeImages } from "../scripts/composite.ts";
import { convertImage } from "../scripts/convert.ts";
import { cropImage } from "../scripts/crop.ts";
import { getImageMetadata } from "../scripts/get-metadata.ts";
import { optimizeImage } from "../scripts/optimize.ts";
import { resizeImage } from "../scripts/resize.ts";
import { rotateImage } from "../scripts/rotate.ts";

let testPng: string;
let testPngWithAlpha: string;

beforeAll(async () => {
  const buffer = await sharp({
    create: {
      background: { b: 0, g: 0, r: 255 },
      channels: 3,
      height: 200,
      width: 300,
    },
  })
    .png()
    .toBuffer();

  testPng = path.join(os.tmpdir(), "image-test-input.png");
  await fs.writeFile(testPng, buffer);

  const alphaBuffer = await sharp({
    create: {
      background: { alpha: 0.5, b: 255, g: 0, r: 0 },
      channels: 4,
      height: 100,
      width: 100,
    },
  })
    .png()
    .toBuffer();

  testPngWithAlpha = path.join(os.tmpdir(), "image-test-alpha.png");
  await fs.writeFile(testPngWithAlpha, alphaBuffer);
});

describe("resizeImage", () => {
  it("resizes to a specific width", async () => {
    const outputPath = path.join(os.tmpdir(), "resize-width.png");
    const result = await resizeImage({
      inputPath: testPng,
      outputPath,
      width: 50,
    });

    expect(result.width).toBe(50);
    expect(result.bytes).toBeGreaterThan(0);

    const stat = await fs.stat(outputPath);
    expect(stat.size).toBe(result.bytes);
  });

  it("resizes to a specific height", async () => {
    const outputPath = path.join(os.tmpdir(), "resize-height.png");
    const result = await resizeImage({
      inputPath: testPng,
      outputPath,
      height: 50,
    });

    expect(result.height).toBe(50);
    expect(result.bytes).toBeGreaterThan(0);
  });

  it("resizes with contain fit and background", async () => {
    const outputPath = path.join(os.tmpdir(), "resize-contain.png");
    const result = await resizeImage({
      background: "#ff0000",
      fit: "contain",
      height: 100,
      inputPath: testPng,
      outputPath,
      width: 100,
    });

    expect(result.width).toBe(100);
    expect(result.height).toBe(100);
    expect(result.fit).toBe("contain");
  });

  it("resizes with fill fit mode", async () => {
    const outputPath = path.join(os.tmpdir(), "resize-fill.png");
    const result = await resizeImage({
      fit: "fill",
      height: 30,
      inputPath: testPng,
      outputPath,
      width: 80,
    });

    expect(result.width).toBe(80);
    expect(result.height).toBe(30);
  });

  it("respects withoutEnlargement", async () => {
    const outputPath = path.join(os.tmpdir(), "resize-no-enlarge.png");
    const result = await resizeImage({
      inputPath: testPng,
      outputPath,
      width: 500,
      withoutEnlargement: true,
    });

    expect(result.width).toBe(300);
  });

  it("encodes to the format named by the output extension", async () => {
    const outputPath = path.join(os.tmpdir(), "resize-format.jpg");
    await resizeImage({ inputPath: testPng, outputPath, width: 50 });

    const metadata = await sharp(outputPath).metadata();
    expect(metadata.format).toBe("jpeg");
  });

  it("flattens transparent input when the target format has no alpha", async () => {
    const outputPath = path.join(os.tmpdir(), "resize-alpha-to-jpg.jpg");
    await resizeImage({ inputPath: testPngWithAlpha, outputPath, width: 50 });

    const metadata = await sharp(outputPath).metadata();
    expect(metadata.format).toBe("jpeg");
    expect(metadata.hasAlpha).toBe(false);
  });

  it("preserves alpha when the target format supports it", async () => {
    const outputPath = path.join(os.tmpdir(), "resize-alpha-to-png.png");
    await resizeImage({ inputPath: testPngWithAlpha, outputPath, width: 50 });

    const metadata = await sharp(outputPath).metadata();
    expect(metadata.format).toBe("png");
    expect(metadata.hasAlpha).toBe(true);
  });

  it("flattens transparency onto the background when flatten is set", async () => {
    const outputPath = path.join(os.tmpdir(), "resize-alpha-flatten.png");
    await resizeImage({
      background: "#ffffff",
      flatten: true,
      inputPath: testPngWithAlpha,
      outputPath,
      width: 50,
    });

    const metadata = await sharp(outputPath).metadata();
    expect(metadata.format).toBe("png");
    expect(metadata.hasAlpha).toBe(false);
  });
});

describe("cropImage", () => {
  it("extracts a region with explicit coordinates", async () => {
    const outputPath = path.join(os.tmpdir(), "crop-region.png");
    const result = await cropImage({
      height: 50,
      inputPath: testPng,
      left: 10,
      outputPath,
      top: 10,
      width: 100,
    });

    expect(result.width).toBe(100);
    expect(result.height).toBe(50);
  });

  it("smart crops with entropy strategy", async () => {
    const outputPath = path.join(os.tmpdir(), "crop-entropy.png");
    const result = await cropImage({
      height: 100,
      inputPath: testPng,
      outputPath,
      strategy: "entropy",
      width: 100,
    });

    expect(result.width).toBe(100);
    expect(result.height).toBe(100);
  });

  it("smart crops with attention strategy", async () => {
    const outputPath = path.join(os.tmpdir(), "crop-attention.png");
    const result = await cropImage({
      height: 80,
      inputPath: testPng,
      outputPath,
      strategy: "attention",
      width: 80,
    });

    expect(result.width).toBe(80);
    expect(result.height).toBe(80);
  });
});

describe("rotateImage", () => {
  it("rotates by 90 degrees", async () => {
    const outputPath = path.join(os.tmpdir(), "rotate-90.png");
    const result = await rotateImage({
      angle: 90,
      inputPath: testPng,
      outputPath,
    });

    expect(result.width).toBe(200);
    expect(result.height).toBe(300);
  });

  it("flips vertically", async () => {
    const outputPath = path.join(os.tmpdir(), "flip.png");
    const result = await rotateImage({
      flip: true,
      inputPath: testPng,
      outputPath,
    });

    expect(result.width).toBe(300);
    expect(result.height).toBe(200);
  });

  it("flops horizontally", async () => {
    const outputPath = path.join(os.tmpdir(), "flop.png");
    const result = await rotateImage({
      flop: true,
      inputPath: testPng,
      outputPath,
    });

    expect(result.width).toBe(300);
    expect(result.height).toBe(200);
  });

  it("rotates by arbitrary angle with background", async () => {
    const outputPath = path.join(os.tmpdir(), "rotate-45.png");
    const result = await rotateImage({
      angle: 45,
      background: "#000000",
      inputPath: testPng,
      outputPath,
    });

    expect(result.width).toBeGreaterThan(300);
    expect(result.height).toBeGreaterThan(200);
  });
});

describe("convertImage", () => {
  it.each(["jpeg", "webp", "avif", "tiff", "gif"] as const)(
    "converts PNG to %s",
    async (format) => {
      const ext = {
        avif: "avif",
        gif: "gif",
        jpeg: "jpg",
        tiff: "tiff",
        webp: "webp",
      }[format];
      const outputPath = path.join(os.tmpdir(), `convert-${format}.${ext}`);
      const result = await convertImage({
        format,
        inputPath: testPng,
        outputPath,
      });

      expect(result.format).toBe(format);
      expect(result.bytes).toBeGreaterThan(0);
      expect(result.width).toBe(300);
      expect(result.height).toBe(200);
    },
  );

  it("converts with custom quality", async () => {
    const outputPath = path.join(os.tmpdir(), "convert-quality.webp");
    const result = await convertImage({
      format: "webp",
      inputPath: testPng,
      outputPath,
      quality: 50,
    });

    expect(result.format).toBe("webp");
    expect(result.bytes).toBeGreaterThan(0);
  });
});

describe("optimizeImage", () => {
  it("re-encodes a PNG with reduced quality", async () => {
    const outputPath = path.join(os.tmpdir(), "optimize-png.png");
    const result = await optimizeImage({
      inputPath: testPng,
      outputPath,
      quality: 50,
    });

    expect(result.format).toBe("png");
    expect(result.bytes).toBeGreaterThan(0);
    expect(result.originalBytes).toBeGreaterThan(0);
  });

  it("re-encodes a JPEG for optimization", async () => {
    const jpegPath = path.join(os.tmpdir(), "optimize-input.jpg");
    await convertImage({
      format: "jpeg",
      inputPath: testPng,
      outputPath: jpegPath,
    });

    const outputPath = path.join(os.tmpdir(), "optimize-jpeg.jpg");
    const result = await optimizeImage({
      inputPath: jpegPath,
      outputPath,
      quality: 60,
    });

    expect(result.format).toBe("jpeg");
    expect(result.bytes).toBeGreaterThan(0);
  });
});

describe("compositeImages", () => {
  it("overlays one image on another", async () => {
    const outputPath = path.join(os.tmpdir(), "composite-basic.png");
    const result = await compositeImages({
      gravity: "center",
      inputPath: testPng,
      outputPath,
      overlayPath: testPngWithAlpha,
    });

    expect(result.width).toBe(300);
    expect(result.height).toBe(200);
    expect(result.bytes).toBeGreaterThan(0);
  });

  it("overlays with exact positioning", async () => {
    const outputPath = path.join(os.tmpdir(), "composite-positioned.png");
    const result = await compositeImages({
      inputPath: testPng,
      left: 10,
      outputPath,
      overlayPath: testPngWithAlpha,
      top: 10,
    });

    expect(result.width).toBe(300);
    expect(result.height).toBe(200);
  });

  it("overlays with reduced opacity", async () => {
    const outputPath = path.join(os.tmpdir(), "composite-opacity.png");
    const result = await compositeImages({
      inputPath: testPng,
      opacity: 0.5,
      outputPath,
      overlayPath: testPngWithAlpha,
    });

    expect(result.bytes).toBeGreaterThan(0);
    const pixel = await sharp(outputPath)
      .extract({ height: 1, left: 150, top: 100, width: 1 })
      .raw()
      .toBuffer();
    expect([...pixel]).toEqual([191, 0, 64, 255]);
  });

  it("applies opacity to overlays without an alpha channel", async () => {
    const overlayPath = path.join(os.tmpdir(), "composite-overlay.jpg");
    const outputPath = path.join(os.tmpdir(), "composite-jpeg-opacity.png");
    await sharp({
      create: {
        background: { b: 255, g: 0, r: 0 },
        channels: 3,
        height: 100,
        width: 100,
      },
    })
      .jpeg({ quality: 100 })
      .toFile(overlayPath);

    await compositeImages({
      inputPath: testPng,
      opacity: 0.5,
      outputPath,
      overlayPath,
    });

    const pixel = await sharp(outputPath)
      .extract({ height: 1, left: 150, top: 100, width: 1 })
      .raw()
      .toBuffer();
    expect(pixel[0]).toBeGreaterThanOrEqual(126);
    expect(pixel[0]).toBeLessThanOrEqual(129);
    expect(pixel[1]).toBe(0);
    expect(pixel[2]).toBeGreaterThanOrEqual(126);
    expect(pixel[2]).toBeLessThanOrEqual(129);
    expect(pixel[3]).toBe(255);
  });

  it.each([-0.1, 1.1, Number.NaN])(
    "rejects opacity outside the unit interval",
    async (opacity) => {
      await expect(
        compositeImages({
          inputPath: testPng,
          opacity,
          outputPath: path.join(
            os.tmpdir(),
            `composite-opacity-${opacity}.png`,
          ),
          overlayPath: testPngWithAlpha,
        }),
      ).rejects.toThrow("Opacity must be between 0 and 1");
    },
  );
});

describe("annotateImage", () => {
  it("draws bounding boxes on an image", async () => {
    const outputPath = path.join(os.tmpdir(), "annotate-basic.png");
    const result = await annotateImage({
      annotations: [
        { height: 40, label: "Region A", left: 10, top: 10, width: 80 },
        { color: "#00FF00", height: 30, left: 150, top: 50, width: 60 },
      ],
      inputPath: testPng,
      outputPath,
    });

    expect(result.width).toBe(300);
    expect(result.height).toBe(200);
    expect(result.annotationCount).toBe(2);
    expect(result.bytes).toBeGreaterThan(0);
  });

  it("renders without labels", async () => {
    const outputPath = path.join(os.tmpdir(), "annotate-no-labels.png");
    const result = await annotateImage({
      annotations: [{ height: 50, left: 0, top: 0, width: 50 }],
      inputPath: testPng,
      outputPath,
    });

    expect(result.annotationCount).toBe(1);
    expect(result.bytes).toBeGreaterThan(0);
  });

  it("applies custom stroke width and font size", async () => {
    const outputPath = path.join(os.tmpdir(), "annotate-custom.png");
    const result = await annotateImage({
      annotations: [
        { height: 60, label: "Big", left: 20, top: 20, width: 100 },
      ],
      fontSize: 24,
      inputPath: testPng,
      outputPath,
      strokeWidth: 4,
    });

    expect(result.annotationCount).toBe(1);
    expect(result.bytes).toBeGreaterThan(0);
  });
});

describe("adjustImage", () => {
  it("adjusts brightness", async () => {
    const outputPath = path.join(os.tmpdir(), "adjust-bright.png");
    const result = await adjustImage({
      brightness: 1.5,
      inputPath: testPng,
      outputPath,
    });

    expect(result.width).toBe(300);
    expect(result.height).toBe(200);
  });

  it("applies blur", async () => {
    const outputPath = path.join(os.tmpdir(), "adjust-blur.png");
    const result = await adjustImage({
      blur: 5,
      inputPath: testPng,
      outputPath,
    });

    expect(result.bytes).toBeGreaterThan(0);
  });

  it("converts to grayscale", async () => {
    const outputPath = path.join(os.tmpdir(), "adjust-gray.png");
    const result = await adjustImage({
      grayscale: true,
      inputPath: testPng,
      outputPath,
    });

    expect(result.bytes).toBeGreaterThan(0);
  });

  it("negates colors", async () => {
    const outputPath = path.join(os.tmpdir(), "adjust-negate.png");
    const result = await adjustImage({
      inputPath: testPng,
      negate: true,
      outputPath,
    });

    expect(result.bytes).toBeGreaterThan(0);
  });

  it("sharpens image", async () => {
    const outputPath = path.join(os.tmpdir(), "adjust-sharpen.png");
    const result = await adjustImage({
      inputPath: testPng,
      outputPath,
      sharpen: 2,
    });

    expect(result.bytes).toBeGreaterThan(0);
  });

  it("applies multiple adjustments", async () => {
    const outputPath = path.join(os.tmpdir(), "adjust-multi.png");
    const result = await adjustImage({
      brightness: 1.2,
      inputPath: testPng,
      outputPath,
      saturation: 0.8,
      sharpen: 1,
    });

    expect(result.width).toBe(300);
    expect(result.height).toBe(200);
  });

  it("normalizes contrast", async () => {
    const outputPath = path.join(os.tmpdir(), "adjust-normalize.png");
    const result = await adjustImage({
      inputPath: testPng,
      normalize: true,
      outputPath,
    });

    expect(result.bytes).toBeGreaterThan(0);
  });
});

describe("getImageMetadata", () => {
  it("returns metadata for a PNG", async () => {
    const metadata = await getImageMetadata({ inputPath: testPng });

    expect(metadata.width).toBe(300);
    expect(metadata.height).toBe(200);
    expect(metadata.format).toBe("png");
    expect(metadata.channels).toBe(3);
    expect(metadata.size).toBeGreaterThan(0);
    expect(metadata.hasAlpha).toBe(false);
  });

  it("returns metadata for a JPEG", async () => {
    const jpegPath = path.join(os.tmpdir(), "metadata-test.jpg");
    await convertImage({
      format: "jpeg",
      inputPath: testPng,
      outputPath: jpegPath,
    });

    const metadata = await getImageMetadata({ inputPath: jpegPath });

    expect(metadata.format).toBe("jpeg");
    expect(metadata.width).toBe(300);
    expect(metadata.height).toBe(200);
  });

  it("detects alpha channel", async () => {
    const metadata = await getImageMetadata({ inputPath: testPngWithAlpha });

    expect(metadata.hasAlpha).toBe(true);
    expect(metadata.channels).toBe(4);
  });
});

const SKILL_DIR = fileURLToPath(new URL("..", import.meta.url));
const run = promisify(execFile);

async function makeFolder() {
  return fs.mkdtemp(path.join(os.tmpdir(), "sharp-images-"));
}

/** A 60x40 picture, red above blue, stored lying on its side as a phone does. */
async function writePhonePhoto(folder: string) {
  const inputPath = path.join(folder, "phone.jpg");
  const upright = await sharp({
    create: { background: "#ff0000", channels: 3, height: 40, width: 60 },
  })
    .composite([
      {
        input: {
          create: { background: "#0000ff", channels: 3, height: 20, width: 60 },
        },
        left: 0,
        top: 20,
      },
    ])
    .png()
    .toBuffer();
  await sharp(upright)
    .rotate(-90)
    .withMetadata({ orientation: 6 })
    .jpeg({ quality: 100 })
    .toFile(inputPath);
  return inputPath;
}

async function writeAnimation(folder: string) {
  const inputPath = path.join(folder, "animation.gif");
  const frames = await Promise.all(
    ["red", "green", "blue"].map((background) =>
      sharp({ create: { background, channels: 3, height: 40, width: 40 } })
        .png()
        .toBuffer(),
    ),
  );
  await sharp(frames, { join: { animated: true } }).toFile(inputPath);
  return inputPath;
}

/** A TIFF of flat pages, each `width` by `height`. */
async function writeScan(
  folder: string,
  {
    count = 3,
    height = 40,
    orientation = 1,
    width = 40,
  }: {
    count?: number;
    height?: number;
    orientation?: number;
    width?: number;
  } = {},
) {
  const inputPath = path.join(folder, "scan.tiff");
  const page = await sharp({
    create: { background: "#dddddd", channels: 3, height, width },
  })
    .png()
    .toBuffer();
  await sharp(Array<Buffer>(count).fill(page), {
    join: { animated: true },
    limitInputPixels: false,
  })
    .withMetadata({ orientation })
    .tiff({ compression: "packbits" })
    .toFile(inputPath);
  return inputPath;
}

/**
 * A TIFF of two gray pages, 6x4 and 3x2, as a camera stores a photo and its
 * preview. Written by hand, since Sharp only writes pages of one size.
 */
async function writePhotoWithPreview(folder: string) {
  const inputPath = path.join(folder, "preview.tif");
  const chunks = [Buffer.from("49492a0008000000", "hex")];
  let offset = 8;
  for (const [index, [width, height]] of (
    [
      [6, 4],
      [3, 2],
    ] as const
  ).entries()) {
    const entries = [
      [256, width],
      [257, height],
      [258, 8],
      [259, 1],
      [262, 1],
      [273, offset + 2 + 9 * 12 + 4],
      [277, 1],
      [278, height],
      [279, width * height],
    ] as const;
    const directory = Buffer.alloc(2 + entries.length * 12 + 4);
    directory.writeUInt16LE(entries.length, 0);
    for (const [row, [tag, value]] of entries.entries()) {
      directory.writeUInt16LE(tag, 2 + row * 12);
      directory.writeUInt16LE(4, 4 + row * 12);
      directory.writeUInt32LE(1, 6 + row * 12);
      directory.writeUInt32LE(value, 10 + row * 12);
    }
    const pixels = Buffer.alloc(width * height, 200);
    offset += directory.length + pixels.length;
    directory.writeUInt32LE(index === 0 ? offset : 0, directory.length - 4);
    chunks.push(directory, pixels);
  }
  await fs.writeFile(inputPath, Buffer.concat(chunks));
  return inputPath;
}

/** Every script that writes, asked for a plain edit. */
const WRITERS: [
  string,
  (paths: {
    inputPath: string;
    outputPath: string;
    overwrite?: boolean;
  }) => Promise<{ height: number; width: number }>,
][] = [
  ["adjust", (paths) => adjustImage({ ...paths, brightness: 1 })],
  ["annotate", (paths) => annotateImage({ ...paths, annotations: [] })],
  [
    "composite",
    (paths) => compositeImages({ ...paths, opacity: 0, overlayPath: testPng }),
  ],
  ["convert", (paths) => convertImage({ ...paths, format: "jpeg" })],
  [
    "crop",
    (paths) => cropImage({ ...paths, height: 40, left: 0, top: 0, width: 60 }),
  ],
  ["optimize", (paths) => optimizeImage({ ...paths, quality: 80 })],
  ["resize", (paths) => resizeImage({ ...paths, width: 60 })],
  ["rotate", (paths) => rotateImage({ ...paths, angle: 0 })],
];

describe("every script that writes", () => {
  // The overlay must fit the 60x40 photo.
  beforeAll(async () => {
    testPng = path.join(await makeFolder(), "small.png");
    await sharp({
      create: { background: "#00ff00", channels: 3, height: 10, width: 10 },
    }).toFile(testPng);
  });

  it.each(WRITERS)("%s creates the output's folder", async (_name, edit) => {
    const folder = await makeFolder();
    const inputPath = await writePhonePhoto(folder);
    const outputPath = path.join(folder, "new", "job", "out.jpg");
    await edit({ inputPath, outputPath });
    expect((await fs.stat(outputPath)).size).toBeGreaterThan(0);
  });

  it.each(WRITERS)(
    "%s replaces its input only when asked",
    async (_name, edit) => {
      const folder = await makeFolder();
      const inputPath = await writePhonePhoto(folder);
      const before = await fs.readFile(inputPath);
      const outputPath = path.join(folder, "link.jpg");
      await fs.link(inputPath, outputPath);

      await expect(edit({ inputPath, outputPath: inputPath })).rejects.toThrow(
        /--output <path>.*--overwrite/,
      );
      await expect(edit({ inputPath, outputPath })).rejects.toThrow(
        /would replace the original/,
      );
      expect((await fs.readFile(inputPath)).equals(before)).toBe(true);

      await edit({ inputPath, outputPath: inputPath, overwrite: true });
      expect((await sharp(inputPath).metadata()).format).toBe("jpeg");
    },
  );

  it.each(WRITERS)("%s keeps a phone photo upright", async (_name, edit) => {
    const folder = await makeFolder();
    const inputPath = await writePhonePhoto(folder);
    const outputPath = path.join(folder, "out.jpg");

    expect(await edit({ inputPath, outputPath })).toMatchObject({
      height: 40,
      width: 60,
    });
    const { data, info } = await sharp(outputPath, { autoOrient: true })
      .raw()
      .toBuffer({ resolveWithObject: true });
    expect([info.width, info.height]).toEqual([60, 40]);
    const at = (x: number, y: number) => {
      const i = (y * info.width + x) * info.channels;
      return { blue: data[i + 2] ?? 0, red: data[i] ?? 0 };
    };
    expect(at(30, 3).red).toBeGreaterThan(at(30, 3).blue);
    expect(at(30, 36).blue).toBeGreaterThan(at(30, 36).red);
  });

  it.each(WRITERS.filter(([name]) => name !== "convert"))(
    "%s encodes the format its output is named for",
    async (_name, edit) => {
      const folder = await makeFolder();
      const inputPath = await writePhonePhoto(folder);
      const outputPath = path.join(folder, "out.png");
      await edit({ inputPath, outputPath });
      expect((await sharp(outputPath).metadata()).format).toBe("png");
    },
  );
});

describe("convertImage and resizeImage", () => {
  it("puts transparent input on white when converting to JPEG", async () => {
    const folder = await makeFolder();
    const inputPath = path.join(folder, "clear.png");
    await sharp({
      create: {
        background: { alpha: 0, b: 0, g: 0, r: 0 },
        channels: 4,
        height: 8,
        width: 8,
      },
    }).toFile(inputPath);
    const outputPath = path.join(folder, "clear.jpg");
    await convertImage({ format: "jpeg", inputPath, outputPath });
    expect([...(await sharp(outputPath).raw().toBuffer())].slice(0, 3)).toEqual(
      [255, 255, 255],
    );
  });

  it("keeps every frame of an animation", async () => {
    const folder = await makeFolder();
    const inputPath = await writeAnimation(folder);
    const webp = path.join(folder, "out.webp");
    const gif = path.join(folder, "out.gif");
    const converted = await convertImage({
      format: "webp",
      inputPath,
      outputPath: webp,
    });
    const resized = await resizeImage({
      inputPath,
      outputPath: gif,
      width: 20,
    });

    expect(converted.height).toBe(40);
    expect(resized.height).toBe(20);
    expect((await sharp(webp).metadata()).pages).toBe(3);
    expect((await sharp(gif).metadata()).pages).toBe(3);
  });
});

describe("a file of several pages", () => {
  it("becomes a still of page 1 in a format that holds frames", async () => {
    const folder = await makeFolder();
    const inputPath = await writeScan(folder);
    for (const format of ["gif", "webp", "jpeg"] as const) {
      const outputPath = path.join(folder, `out.${format}`);
      const result = await convertImage({ format, inputPath, outputPath });
      expect(result.firstOnly).toBe("page 1 of 3 only");
      expect((await sharp(outputPath).metadata()).pages ?? 1).toBe(1);
    }
  });

  it("keeps its pages past Sharp's pixel limit for one image", async () => {
    const folder = await makeFolder();
    const inputPath = await writeScan(folder, {
      height: 10_000,
      width: 10_000,
    });
    const outputPath = path.join(folder, "out.tiff");
    const result = await resizeImage({ inputPath, outputPath, width: 20 });
    expect(result).toMatchObject({ firstOnly: undefined, height: 20 });
    expect((await sharp(outputPath).metadata()).pages).toBe(3);
    // Three pages of 100 megapixels each: about a second alone, longer on a busy computer.
  }, 30_000);

  it.each([
    ["differ in size", writePhotoWithPreview, { height: 4, width: 6 }],
    [
      "are stored turned",
      (folder: string) =>
        writeScan(folder, { count: 2, orientation: 6, width: 60 }),
      { height: 60, width: 40 },
    ],
  ])("gives page 1 when its pages %s", async (_why, write, size) => {
    const folder = await makeFolder();
    const inputPath = await write(folder);
    const convert = (format: "tiff" | "webp") =>
      convertImage({
        format,
        inputPath,
        outputPath: path.join(folder, `out.${format}`),
      });
    expect(await convert("webp")).toMatchObject({
      ...size,
      firstOnly: "page 1 of 2 only",
    });
    const converted = await convert("tiff");
    expect(converted).toMatchObject(size);
    expect(converted.firstOnly).toMatch(/^page 1 of 2 only: the pages differ/);

    const { stdout } = await run(process.execPath, [
      path.join(SKILL_DIR, "scripts/resize.ts"),
      ...[inputPath, "--width", "4"],
      ...["--output", path.join(folder, "small.tiff")],
    ]);
    expect(stdout).toContain("\nWrote page 1 of 2 only: the pages differ");

    const optimized = path.join(folder, "optimized.tiff");
    const result = await optimizeImage({ inputPath, outputPath: optimized });
    expect(result.keptOriginal).toBe(true);
    expect((await sharp(optimized).metadata()).pages).toBe(2);
  });

  it.each(["attention", "entropy"])(
    "names --position center when asked for %s",
    async (position) => {
      const folder = await makeFolder();
      const inputPath = await writeAnimation(folder);
      const options = { height: 10, inputPath, position, width: 20 };
      await expect(
        resizeImage({ ...options, outputPath: path.join(folder, "out.gif") }),
      ).rejects.toThrow(/3 frames or pages\. Pass --position center/);
      const still = path.join(folder, "out.png");
      expect(
        await resizeImage({ ...options, outputPath: still }),
      ).toMatchObject({ firstOnly: "frame 1 of 3 only", height: 10 });
    },
  );
});

describe("optimizeImage's result", () => {
  it("is the original when re-encoding saves nothing", async () => {
    const folder = await makeFolder();
    const inputPath = path.join(folder, "small.jpg");
    await sharp(testPng).jpeg({ quality: 10 }).toFile(inputPath);
    const outputPath = path.join(folder, "out.jpg");

    const result = await optimizeImage({ inputPath, outputPath, quality: 100 });
    expect(result.encodedBytes).toBeGreaterThan(result.originalBytes);
    expect(result).toMatchObject({
      bytes: result.originalBytes,
      keptOriginal: true,
      savedBytes: 0,
      savedPercent: 0,
    });
    expect(
      (await fs.readFile(outputPath)).equals(await fs.readFile(inputPath)),
    ).toBe(true);

    const { stdout } = await run(process.execPath, [
      path.join(SKILL_DIR, "scripts/optimize.ts"),
      inputPath,
      "--quality",
      "100",
      "--output",
      outputPath,
    ]);
    expect(stdout).toMatch(/^Not smaller: re-encoding takes \d+ bytes/);
  });

  it("is the new format's bytes when the output names one", async () => {
    const folder = await makeFolder();
    const inputPath = path.join(folder, "small.webp");
    await sharp(testPng).webp({ quality: 10 }).toFile(inputPath);
    const outputPath = path.join(folder, "out.png");
    const result = await optimizeImage({ inputPath, outputPath });
    expect(result).toMatchObject({ format: "png", keptOriginal: false });
    expect((await sharp(outputPath).metadata()).format).toBe("png");
  });

  it("keeps every frame of an animation and every page of a TIFF", async () => {
    const folder = await makeFolder();
    const animation = await writeAnimation(folder);
    const scan = path.join(folder, "scan.tiff");
    await sharp(animation, { animated: true })
      .tiff({ compression: "none" })
      .toFile(scan);
    for (const inputPath of [animation, scan]) {
      const outputPath = path.join(folder, `out${path.extname(inputPath)}`);
      const result = await optimizeImage({ inputPath, outputPath });
      expect(result.height).toBe(40);
      expect((await sharp(outputPath).metadata()).pages).toBe(3);
    }
  });

  it("reads and writes an AVIF", async () => {
    const folder = await makeFolder();
    const inputPath = path.join(folder, "small.avif");
    await sharp(testPng).avif().toFile(inputPath);
    const outputPath = path.join(folder, "out.avif");
    const result = await optimizeImage({ inputPath, outputPath });
    expect(result.format).toBe("avif");
  });
});

describe("the command line", () => {
  it("runs every script through a symlinked skill folder", async () => {
    const link = path.join(await makeFolder(), "sharp-images");
    await fs.symlink(SKILL_DIR, link, "junction");
    const scripts = (await fs.readdir(path.join(link, "scripts"))).filter(
      (name) => !name.startsWith("_"),
    );
    expect(scripts).toHaveLength(9);
    const outputs = await Promise.all(
      scripts.map(async (name) => {
        const script = path.join(link, "scripts", name);
        return (await run(process.execPath, [script, "--help"])).stdout;
      }),
    );
    for (const stdout of outputs) expect(stdout).toContain("Usage:");
  });

  it("does not enlarge with --no-enlarge", async () => {
    const outputPath = path.join(await makeFolder(), "out.png");
    const script = path.join(SKILL_DIR, "scripts/resize.ts");
    const resize = (...options: string[]) =>
      run(process.execPath, [
        script,
        testPng,
        "--width",
        "50",
        "--output",
        outputPath,
        ...options,
      ]);
    await resize("--no-enlarge");
    expect((await sharp(outputPath).metadata()).width).toBe(10);
    await resize();
    expect((await sharp(outputPath).metadata()).width).toBe(50);
  });
});
