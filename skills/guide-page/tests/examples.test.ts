import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { gunzipSync } from "node:zlib";
import { describe, expect, it } from "vitest";

const SKILL_DIR = fileURLToPath(new URL("..", import.meta.url));
const EXAMPLES = fs
  .readdirSync(path.join(SKILL_DIR, "examples"))
  .filter((name) => name.endsWith(".html"));

const read = (name: string) =>
  fs.readFileSync(path.join(SKILL_DIR, "examples", name), "utf8");

const attributesOf = (tag: string) =>
  Object.fromEntries(
    [...tag.matchAll(/([\w-]+)(?:="([^"]*)")?/g)]
      .slice(1)
      .map(([, key, value]) => [key, value ?? ""]),
  );

// Each element carrying `attribute`, as its opening tag's attributes.
const elementsWith = (html: string, attribute: string) =>
  [...html.matchAll(new RegExp(`<[a-z]+\\b[^>]*\\s${attribute}\\b[^>]*>`, "g"))]
    .map(([tag]) => attributesOf(tag))
    .filter((attributes) => attribute in attributes);

const fill = (page: string) =>
  spawnSync(process.execPath, [path.join(SKILL_DIR, "fill.mjs"), page], {
    encoding: "utf8",
  });

const scratch = (name: string, html: string) => {
  const file = path.join(
    fs.mkdtempSync(path.join(os.tmpdir(), "guide-page-")),
    name,
  );
  fs.writeFileSync(file, html);
  return file;
};

describe.each(EXAMPLES)("%s", (name) => {
  const html = read(name);

  it("declares itself a guide", () => {
    const block =
      /<script type="application\/json" id="instrument-page">([\s\S]*?)<\/script>/.exec(
        html,
      )?.[1];
    const declaration: unknown = JSON.parse(block ?? "");
    expect(declaration).toMatchObject({
      id: expect.stringMatching(/^[a-z0-9][a-z0-9.-]*$/),
      kind: "guide",
      version: expect.any(Number),
    });
  });

  it("names each step once, and continues and choices name what is there", () => {
    const steps = elementsWith(html, "data-step").map(
      (attributes) => attributes["data-step"],
    );
    expect(steps.length).toBeGreaterThan(0);
    expect(new Set(steps).size).toBe(steps.length);
    for (const { "data-continues": continues } of elementsWith(
      html,
      "data-continues",
    )) {
      expect(steps).toContain(continues);
    }
    const prompts = new Set(
      elementsWith(html, "data-prompt").map(
        (attributes) => attributes["data-prompt"],
      ),
    );
    for (const { "data-choice": choice } of elementsWith(html, "data-choice")) {
      expect(prompts).toContain(choice);
    }
  });

  it("unpacks every file it comes with to the bytes its hash names", () => {
    const blocks = [
      ...html.matchAll(
        /<script type="application\/octet-stream"([^>]*)>([\s\S]*?)<\/script>/g,
      ),
    ];
    for (const [, tag = "", content = ""] of blocks) {
      const attributes = attributesOf(`<script${tag}`);
      expect(attributes["data-guide-file"]).toMatch(/^[\w.-]+$/);
      const packed = Buffer.from(content.replace(/\s+/g, ""), "base64");
      const bytes =
        attributes["data-encoding"] === "gzip-base64"
          ? gunzipSync(packed)
          : packed;
      expect(createHash("sha256").update(bytes).digest("hex")).toBe(
        attributes["data-sha256"],
      );
    }
  });

  it("is what fill.mjs writes, pictures included", () => {
    const copy = scratch(name, html);
    expect(fill(copy).stdout).toMatch(/^filled .*, \d pictures\n$/);
    expect(fs.readFileSync(copy, "utf8")).toBe(html);
    expect(html).toContain(
      fs.readFileSync(path.join(SKILL_DIR, "kit.js"), "utf8"),
    );
    expect(html.match(/<svg[^>]*data-guide-art="main"/g)).toHaveLength(1);
  });
});

describe("fill.mjs", () => {
  const page = (kind: string, picture: unknown) =>
    `<style data-guide-css></style><figure><script type="application/json" data-guide-picture="${kind}">${JSON.stringify(picture)}</script></figure><script data-guide-kit></script>`;

  it("names each thing wrong with a picture and leaves the page as it was", () => {
    const html = page("main", {
      cards: [
        { photo: { show: "unicorn" } },
        { bill: { title: "A title much too long to read" } },
        { photo: { draw: "<image href='x.png'/>" } },
        { chart: {} },
      ],
      color: "pink",
    });
    const copy = scratch("guide.html", html);
    const { status, stdout } = fill(copy);
    expect(status).toBe(1);
    expect(stdout.replace(/show one of .*/, "show one of …").split("\n"))
      .toMatchInlineSnapshot(`
        [
          "FAIL picture 1 (main): the main picture has one to three cards",
          "FAIL picture 1 (main): "alt" says what the picture shows, in a sentence",
          "FAIL picture 1 (main): "color" is one of green, blue, sand, clay, moss",
          "FAIL picture 1 (main): there is no drawing named "unicorn"; draw it yourself with "draw", or show one of …",
          "FAIL picture 1 (main): bill needs "amount"",
          "FAIL picture 1 (main): bill "title" is 29 characters, "A title much too long to read"; use 18 or fewer",
          "FAIL picture 1 (main): "draw" is SVG shapes only: circle, ellipse, g, line, path, polygon, polyline, rect, not <image>",
          "FAIL picture 1 (main): "draw" has no links, styles or scripts",
          "FAIL picture 1 (main): a card is one of photo, bill, bubble, day, list, recording, map, folder, not {"chart":{}}",
          "",
        ]
      `);
    expect(fs.readFileSync(copy, "utf8")).toBe(html);
  });

  it("draws the writer's own words and shapes safely, in colors by name", () => {
    const copy = scratch(
      "guide.html",
      page("main", {
        alt: 'Tom & "Jo" <3',
        cards: [
          {
            photo: { caption: "A & B", draw: "<rect fill='sky' width='300'/>" },
          },
        ],
        color: "moss",
      }),
    );
    expect(fill(copy).status).toBe(0);
    const html = fs.readFileSync(copy, "utf8");
    expect(html).toContain('aria-label="Tom &amp; &quot;Jo&quot; &lt;3"');
    expect(html).toContain(">A &amp; B</text>");
    expect(html).toContain(`<rect fill="#a9cbe6" width='300'/>`);
  });
});

it("lists in SKILL.md the drawings and colors there are", async () => {
  const skill = fs.readFileSync(path.join(SKILL_DIR, "SKILL.md"), "utf8");
  const listed = (after: string) =>
    [...(skill.split(after)[1]?.split(".")[0] ?? "").matchAll(/`(\w+)`/g)].map(
      ([, name]) => name,
    );
  const { COLORS, DRAWINGS }: Record<string, object> = await import(
    new URL("../lib/drawings.mjs", import.meta.url).href
  );
  expect(listed("The drawings `show` takes:")).toEqual(Object.keys(DRAWINGS));
  expect(listed("Name colors in `fill` and `stroke`:")).toEqual(
    Object.keys(COLORS),
  );
});

it("finds the two examples", () => {
  expect(EXAMPLES).toEqual(["health-records.html", "tidy-downloads.html"]);
});
