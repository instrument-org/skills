---
name: barcodes
description: "Read and generate barcodes and QR codes. Use when an image may hold a code to decode, or the user wants a printable code."
compatibility: "Outside Instrument: Node 22.18 or newer, and `npm install --omit=dev` in this skill's folder before its scripts run."
---

# Barcodes

Use the supplied scripts for ordinary one-code scans and PNG generation. Write TypeScript against `zxing-wasm` when the task needs SVG, full scan metadata, recovery options, multiple symbols, or format-specific controls.

## Choose an approach

| Need                                                           | Approach                  |
| -------------------------------------------------------------- | ------------------------- |
| Decode one clear code                                          | Run `read-barcode.ts`     |
| Generate a standard PNG                                        | Run `generate-barcode.ts` |
| Print-quality SVG or custom error correction                   | Use the writer API        |
| Positions, orientation, raw bytes, or damaged-code diagnostics | Use the reader API        |

This skill's folder is read-only, and its `zxing-wasm` dependency resolves only for its own scripts. Put custom TypeScript in your work folder, add the package there with `pnpm add zxing-wasm`, and run the script by its path from the work folder.

Common formats include `QRCode`, `Code128`, `Code39`, `DataMatrix`, `Aztec`, `PDF417`, `EAN13`, `EAN8`, `UPCA`, `UPCE`, `ITF`, `ITF14`, and `DataBar`. Format-specific capacity, checksum, and character rules still apply.

## Recipes

### Generate vector and raster versions

Save this as `<job>/generate.ts` in your work folder, then run `node <job>/generate.ts <job>/check-in`, naming the outputs without an extension.

```ts
import { readFile, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { prepareZXingModule, writeBarcode } from "zxing-wasm/writer";

// zxing-wasm fetches its WASM from a CDN unless handed the installed copy.
const wasm = createRequire(import.meta.url).resolve(
  "zxing-wasm/writer/zxing_writer.wasm",
);
await prepareZXingModule({
  fireImmediately: true,
  overrides: { wasmBinary: (await readFile(wasm)).buffer },
});

const output = process.argv[2];
const payload = "https://example.com/check-in";
const result = await writeBarcode(payload, {
  addQuietZones: true,
  format: "QRCode",
  options: "ecLevel=H",
  scale: 8,
});

if (result.error || !result.image || !result.svg) {
  throw new Error(result.error || "Barcode writer returned no image");
}

await Promise.all([
  writeFile(`${output}.svg`, result.svg),
  writeFile(`${output}.png`, Buffer.from(await result.image.arrayBuffer())),
]);
```

SVG is preferable for print and document composition. Keep the PNG for visual inspection and round-trip decoding.

### Decode every code with positions

Save this as `<job>/read.ts` in your work folder, then run `node <job>/read.ts "<path to codes.png>" <job>/barcodes.json`.

```ts
import { readFile, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { prepareZXingModule, readBarcodes } from "zxing-wasm/reader";

// zxing-wasm fetches its WASM from a CDN unless handed the installed copy.
const wasm = createRequire(import.meta.url).resolve(
  "zxing-wasm/reader/zxing_reader.wasm",
);
await prepareZXingModule({
  fireImmediately: true,
  overrides: { wasmBinary: (await readFile(wasm)).buffer },
});

const [source, output] = process.argv.slice(2);
const results = await readBarcodes(await readFile(source), {
  maxNumberOfSymbols: 0,
  returnErrors: true,
  tryDenoise: true,
  tryHarder: true,
  tryInvert: true,
  tryRotate: true,
});

const report = results.map((result) => ({
  error: result.error || null,
  format: result.format,
  inverted: result.isInverted,
  mirrored: result.isMirrored,
  orientation: result.orientation,
  position: result.position,
  text: result.text,
  valid: result.isValid,
}));

await writeFile(output, JSON.stringify(report, null, 2));
```

Restrict `formats` when the expected type is known. It reduces false positives and can make difficult scans faster.

### Build a Wi-Fi QR payload safely

The barcode writer encodes the exact string it receives. Escape structured payload values before composing them.

```ts
const escapeWifi = (value: string) => value.replace(/([\\;,":])/g, "\\$1");

const payload = [
  "WIFI:",
  `T:${escapeWifi("WPA")};`,
  `S:${escapeWifi("Studio;Guest")};`,
  `P:${escapeWifi("correct,horse:battery")};`,
  ";",
].join("");
```

Do not log passwords or other sensitive payloads. Round-trip decoding proves the encoded text, not that another application accepts the protocol syntax.

## Traps

- Preserve a quiet zone and strong foreground/background contrast.
- Do not resize a raster barcode with smoothing. Generate it at an integer module scale or use SVG.
- Linear formats may require digits, fixed lengths, or valid checksums.
- A clean generated image is not representative of a skewed or blurred photo. Try rotation, inversion, noise reduction, cropping, or a separate image cleanup.
- The upstream writer API is less stable than the reader API. Keep writer options local and verify after dependency upgrades.
- `read-barcode.ts` intentionally returns only text and format. Use the reader recipe when location or diagnostics matter.

## Verification

- Decode every generated raster and compare the result to the exact payload.
- Inspect the PNG or SVG for clipping, missing quiet zones, and low contrast.
- For print, test at the intended physical size instead of relying on preview.
- For photographs, verify the reported position encloses the visible code.
- Treat invalid results and checksum errors as failures, not partial success.

## Script index

Full command options and exported helper signatures are in [`reference.md`](reference.md).

- `generate-barcode.ts`: Generate a barcode or QR code image from text content
- `read-barcode.ts`: Read and decode barcodes or QR codes from an image file
