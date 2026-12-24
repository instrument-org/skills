import { execFile } from "node:child_process";
import { mkdtemp, readFile, symlink, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { promisify } from "node:util";
import { describe, expect, it } from "vitest";
import { convertNumbers } from "../scripts/numbers-bridge.ts";

function temporaryPath(extension: string) {
  return path.join(
    os.tmpdir(),
    `numbers-bridge-${Date.now()}-${Math.random().toString(36).slice(2)}${extension}`,
  );
}

describe("convertNumbers", () => {
  it("round-trips CSV data through an Apple Numbers file", async () => {
    const csvPath = temporaryPath(".csv");
    const numbersPath = temporaryPath(".numbers");
    const jsonPath = temporaryPath(".json");
    await writeFile(csvPath, "Name,Score\nAlice,95\nBob,82\n", "utf-8");

    await convertNumbers({ inputPath: csvPath, outputPath: numbersPath });
    await convertNumbers({ inputPath: numbersPath, outputPath: jsonPath });

    expect(JSON.parse(await readFile(jsonPath, "utf-8"))).toEqual([
      { Name: "Alice", Score: 95 },
      { Name: "Bob", Score: 82 },
    ]);
  });

  it("runs from a linked folder and creates the output's folder", async () => {
    const folder = await mkdtemp(path.join(os.tmpdir(), "numbers-bridge-"));
    const csvPath = path.join(folder, "scores.csv");
    const outputPath = path.join(folder, "job", "scores.json");
    await writeFile(csvPath, "Name,Score\nAlice,95\n", "utf-8");
    await symlink(
      path.join(import.meta.dirname, "../scripts"),
      path.join(folder, "scripts"),
      "junction",
    );

    await promisify(execFile)(process.execPath, [
      path.join(folder, "scripts/numbers-bridge.ts"),
      csvPath,
      "--output",
      outputPath,
    ]);

    expect(JSON.parse(await readFile(outputPath, "utf-8"))).toEqual([
      { Name: "Alice", Score: 95 },
    ]);
  });
});
