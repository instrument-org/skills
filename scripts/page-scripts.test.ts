import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { describe, expect, it } from "vitest";
import { findChrome, launch } from "../tools/page-check/chrome.mjs";

const SKILLS = join(import.meta.dirname, "../skills");
const PAGE = join(SKILLS, "instrument-page/page.mjs");

const run = (args: string[], cwd: string, input?: string) => {
  const { status, stdout } = spawnSync(process.execPath, args, {
    cwd,
    encoding: "utf8",
    input,
  });
  return { status, stdout };
};
const failsIn = (stdout: string) =>
  stdout.split("\n").filter((line) => line.startsWith("FAIL"));

// Both kits are imported by scripts an agent writes, and a piped script's own
// path is "-", which is no file.
it.each([
  "instrument-page/kits/storyboard/scripts/panels.mjs",
  "instrument-page/kits/whiteboard/scripts/board.mjs",
])("%s imports into a script piped to Node", (script) => {
  const url = pathToFileURL(join(SKILLS, script)).href;
  expect(
    run(
      ["--input-type=module", "-"],
      tmpdir(),
      `await import(${JSON.stringify(url)}); console.log("imported");`,
    ),
  ).toEqual({ status: 0, stdout: "imported\n" });
});

describe("wireframe's build.mjs", () => {
  const BUILD = join(SKILLS, "wireframe/build.mjs");
  const part = (frames: string) => {
    const dir = mkdtempSync(join(tmpdir(), "wireframe-build-"));
    writeFileSync(
      join(dir, "part.frames.html"),
      `<script>meta({ title: "T", line: "l", source: "s", groups: { A: { mark: "A" } } });</script>\n${frames}\n`,
    );
    return dir;
  };
  const frame = (title: string) =>
    `<script>frame({ group: "A", title: "${title}", note: "n", pick: true, body: "<p>hi</p>" });</script>`;

  it("names the first star when a group has a second, and says what to delete", () => {
    const dir = part(`${frame("Paying")}\n${frame("Paid")}`);
    const { stdout } = run([BUILD, "part.frames.html", "page.html"], dir);
    expect(failsIn(stdout)).toMatchInlineSnapshot(`
      [
        "FAIL part.frames.html: line 3: frame "Paid" didn't draw: "Paying" already has the star in group \`A\`, and a group takes one; keep \`pick: true\` on the one you'd choose and delete it from the other",
      ]
    `);
  });

  it("labels the current design in a set A Now, and counts the new frames without it", () => {
    const now = (title: string) =>
      `<script>frame({ group: "A", title: "${title}", note: "n", now: true, body: "<p>hi</p>" });</script>`;
    const labelsOf = (frames: string) =>
      run([BUILD, "part.frames.html", "page.html"], part(frames))
        .stdout.split("\n")
        .filter((line) => / {2}line/.test(line));
    expect(labelsOf(`${now("Paying")}\n${frame("Paying")}`))
      .toMatchInlineSnapshot(`
        [
          "1  A Now  Paying  line 2",
          "2  A1     Paying  line 3",
        ]
      `);
    expect(labelsOf(`${now("Paying")}\n${now("Paid")}\n${frame("Paying")}`))
      .toMatchInlineSnapshot(`
        [
          "1  A Now 1  Paying  line 2",
          "2  A Now 2  Paid  line 3",
          "3  A1       Paying  line 4",
        ]
      `);
  });

  it("lists frames outside any group by page number alone", () => {
    const dir = part(
      ["One", "Two"]
        .map(
          (title) =>
            `<script>frame({ title: "${title}", note: "n", body: "<p>hi</p>" });</script>`,
        )
        .join("\n"),
    );
    const { stdout } = run([BUILD, "part.frames.html", "page.html"], dir);
    expect(stdout).toMatch(/^1 {2}One {2}line 2\n2 {2}Two {2}line 3\n/);
  });

  it("draws the current design beside its replacement, and checks both drawings", () => {
    const dir = part(
      `<script>frame({ group: "A", title: "Card", note: "n", ...sideBySide("<p>old</p>", "<p>new</p>", { w: 420, h: 260 }) });</script>`,
    );
    const { stdout } = run([BUILD, "part.frames.html", "page.html"], dir);
    expect(failsIn(stdout)).toEqual([]);
    expect(stdout).toContain("1 of 1 frames drawn");

    const broken = part(
      `<script>frame({ group: "A", title: "Card", note: "n", ...sideBySide("<p>undefined</p>", "<p>new</p>") });</script>`,
    );
    expect(
      failsIn(run([BUILD, "part.frames.html", "page.html"], broken).stdout),
    ).toEqual([expect.stringContaining(`draws "undefined" in its beside`)]);
  });

  it("creates the folder it writes into", () => {
    const dir = part(frame("Paying"));
    const page = join("finished work", "page.html");
    expect(run([BUILD, "part.frames.html", page], dir).status).toBe(0);
    expect(readFileSync(join(dir, page), "utf8")).toContain("Paying");
  });
});

describe("page.mjs checks weekdays", () => {
  const weekdays = (text: string, inputs = "") => {
    const dir = mkdtempSync(join(tmpdir(), "page-weekday-"));
    writeFileSync(
      join(dir, "page.html"),
      `<!doctype html>\n<html lang="en"><head><title>T</title></head><body><p>${text}</p></body></html>`,
    );
    writeFileSync(join(dir, "request.md"), inputs);
    return failsIn(
      run([PAGE, "page.html", "--inputs", "request.md"], dir).stdout,
    )
      .filter((line) => line.startsWith("FAIL weekday"))
      .map((line) => line.replace(/ -> .*/, ""));
  };

  it.each([
    ["Launch Tuesday 8 December. Review Friday 15 January 2027."],
    ["Launch Tuesday, December 8. Review Friday, January 15, 2027."],
    ["Launch Tuesday, December 8, 2026. Review Friday, January 15."],
    ["Winter 2026: launch Tuesday 8 December, review Friday 15 January."],
    ["Launch Tuesday 8 December 2026, for the 2027 plan and 2027 budget."],
  ])("passes %s", (text) => {
    expect(weekdays(text)).toEqual([]);
  });

  it("takes the year from the inputs when the page names none", () => {
    expect(
      weekdays(
        "Launch Tuesday 8 December.",
        "8 Dec 2026, then January 2027, February 2027",
      ),
    ).toEqual([]);
  });

  it.each([
    [
      "Launch Monday 8 December. Review Friday 15 January 2027.",
      `FAIL weekday: "Monday 8 December": Dec 8, 2026 is a Tuesday`,
    ],
    [
      "Review Thursday 15 January 2027.",
      `FAIL weekday: "Thursday 15 January 2027": Jan 15, 2027 is a Friday`,
    ],
    [
      "Launched in 2026, on Monday, December 8.",
      `FAIL weekday: "Monday, December 8": Dec 8, 2026 is a Tuesday`,
    ],
  ])("fails %s", (text, fail) => {
    expect(weekdays(text)).toEqual([fail]);
  });
});

it.skipIf(!findChrome().bin)(
  "the share copy leaves out the share widget's own element",
  { timeout: 60000 },
  async () => {
    const dir = mkdtempSync(join(tmpdir(), "page-widget-"));
    // The widget adds its element at DOMContentLoaded, ahead of the copy when
    // its script arrives before the body does, as this one always does.
    writeFileSync(
      join(dir, "page.html"),
      `<!doctype html>
<html lang="en"><head><title>T</title><script>document.addEventListener("DOMContentLoaded", () => document.body.append(document.createElement("instrument-page")));</script></head>
<body><h1>T</h1><p>The last line.</p></body></html>`,
    );
    run([PAGE, "page.html"], dir);
    const chrome = await launch();
    try {
      await chrome.page.navigate(pathToFileURL(join(dir, "page.html")).href);
      const body = await chrome.page.evaluate(
        `new DOMParser().parseFromString(window.__instrumentSource, "text/html").body.innerHTML.replace(/<script[^]*?<.script>/g, "").trim()`,
      );
      expect(body).toBe("<h1>T</h1><p>The last line.</p>");
    } finally {
      chrome.close();
    }
  },
);
