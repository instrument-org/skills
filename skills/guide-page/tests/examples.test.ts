import { execFileSync } from "node:child_process";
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

// The command SKILL.md gives for filling a page with guide.css and kit.js.
const fillCommand = () => {
  const skill = fs.readFileSync(path.join(SKILL_DIR, "SKILL.md"), "utf8");
  const line =
    /^```sh\n(node -e '.*' guide\.html "<guide-page-skill-path>")\n```$/m.exec(
      skill,
    )?.[1];
  const script = line && /^node -e '(.*)' guide\.html/.exec(line)?.[1];
  if (!script) {
    throw new Error("SKILL.md has no fill command");
  }
  return script;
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

  it("has guide.css and kit.js as SKILL.md's fill command writes them", () => {
    const copy = path.join(
      fs.mkdtempSync(path.join(os.tmpdir(), "guide-page-")),
      name,
    );
    fs.writeFileSync(copy, html);
    execFileSync(process.execPath, ["-e", fillCommand(), copy, SKILL_DIR]);
    expect(fs.readFileSync(copy, "utf8")).toBe(html);
    expect(html).toContain(
      fs.readFileSync(path.join(SKILL_DIR, "kit.js"), "utf8"),
    );
  });
});

it("finds the two examples", () => {
  expect(EXAMPLES).toEqual(["health-records.html", "tidy-downloads.html"]);
});
