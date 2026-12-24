import { spawnSync } from "node:child_process";
import {
  mkdirSync,
  mkdtempSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { parseFrontmatter, variableProblems } from "./check-skill.ts";

let dir = "";
beforeEach(() => {
  dir = mkdtempSync(join(tmpdir(), "check skill "));
});
afterEach(() => rmSync(dir, { force: true, recursive: true }));

describe("parseFrontmatter", () => {
  const skill = (...fields: string[]) =>
    `---\n${fields.join("\n")}\n---\n\n# Title\n`;

  it("reads quoted, folded and nested values", () => {
    expect(
      parseFrontmatter(
        skill(
          "name: docx",
          'description: "Word files: read, write"',
          "compatibility: >-\n  Outside the app,\n  install uv.",
          'metadata:\n  hosts: "a.com b.com"',
        ),
      ),
    ).toEqual({
      frontmatter: {
        compatibility: "Outside the app, install uv.",
        description: "Word files: read, write",
        metadata: { hosts: "a.com b.com" },
        name: "docx",
      },
    });
  });

  it.each([
    [
      "an unquoted colon",
      skill("name: docx", "description: Word files: read, write"),
      "Frontmatter is not valid YAML: Nested mappings are not allowed in compact mappings at line 2, column 14:",
    ],
    [
      "a field given twice",
      skill("name: docx", "name: pdf"),
      "Frontmatter is not valid YAML: Map keys must be unique at line 2, column 1:",
    ],
    [
      "a value that is not text",
      skill("name: 12"),
      '"name" field is not text; quote it',
    ],
    ["no closing line", "---\nname: docx\n", "Missing YAML frontmatter"],
  ])("refuses %s", (_, content, error) => {
    expect(parseFrontmatter(content)).toEqual({ error });
  });
});

describe("variableProblems", () => {
  const write = (file: string, text: string) => {
    mkdirSync(dirname(join(dir, file)), { recursive: true });
    writeFileSync(join(dir, file), text);
  };

  it("names a variable nothing sets, and the last-loaded skill's folder", () => {
    write("SKILL.md", 'cp "$INSTRUMENT_ATTACHMENTS/a" "$INSTRUMENT_WORK"');
    write("references/more.md", "$INSTRUMENT_ATTACHMENTS");
    write("scripts/read.py", 'os.environ["INSTRUMENT_SKILL_DIR"]');
    write("tests/test_read.py", "INSTRUMENT_MADE_UP");
    write("node_modules/a/index.js", "INSTRUMENT_MADE_UP");
    expect(variableProblems("docx", dir)).toEqual([
      expect.stringMatching(
        /^INSTRUMENT_ATTACHMENTS is set by nothing \(SKILL\.md, references.more\.md\); there are INSTRUMENT_CHAT, /,
      ),
      expect.stringMatching(
        /^INSTRUMENT_SKILL_DIR is .* \(scripts.read\.py\); .*<docx-skill-path>/,
      ),
    ]);
  });

  it("lets open-in-instrument say what INSTRUMENT_SKILL_DIR is", () => {
    write("SKILL.md", "`$INSTRUMENT_SKILL_DIR` inside Instrument");
    expect(variableProblems("open-in-instrument", dir)).toEqual([]);
  });
});

it("runs when started through a link in a folder with a space", () => {
  symlinkSync(import.meta.dirname, join(dir, "scripts"));
  const { stdout } = spawnSync(
    process.execPath,
    [join(dir, "scripts/check-skill.ts"), "--skill", "no-such-skill"],
    { encoding: "utf-8" },
  );
  expect(stdout).toContain("Missing SKILL.md");
});
