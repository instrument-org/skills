// Starts every script a skill ships the way an installer leaves it: through a
// symlink to the skill's folder, which `npx skills add` makes, with a space in
// the path. A script that compares its own address with the one it was started
// by, and gets that wrong, prints nothing and exits 0, which reads as success.
// One in a `scripts` folder must also exit 0, since one missing a package says
// so and exits 1. Python starts with `-I`, as agents often run it, which leaves
// a script's own folder off the import path.

import { execFile } from "node:child_process";
import {
  cpSync,
  existsSync,
  globSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  symlinkSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { basename, dirname, extname, join } from "node:path";
import { promisify } from "node:util";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

const run = promisify(execFile);
const SKILLS = join(import.meta.dirname, "../skills");
const PYTHON = "3.12";

/**
 * Whether a file is one to run: everything in a `scripts` folder but the `_`
 * modules its scripts share, and elsewhere a file that reads its arguments.
 */
function isScript(path: string): boolean {
  if (basename(dirname(path)) === "scripts") {
    return !basename(path).startsWith("_");
  }
  return /process\.argv(?:\.slice|\[)|__name__ == "__main__"/.test(
    readFileSync(join(SKILLS, path), "utf-8"),
  );
}

const scripts = globSync("**/*.{mjs,py,ts}", {
  cwd: SKILLS,
  exclude: ["**/{.venv,node_modules,tests}/**", "**/*.{config,d}.ts"],
})
  .filter(isScript)
  .sort();

let root = "";
const environments = new Map<string, Promise<unknown>>();

beforeAll(() => {
  root = mkdtempSync(join(tmpdir(), "skill scripts "));
  mkdirSync(join(root, "linked skills"));
  mkdirSync(join(root, "work"));
  for (const skill of new Set(scripts.map(skillOf))) {
    const copy = join(root, "all skills", skill);
    cpSync(join(SKILLS, skill), copy, {
      filter: (from) => !/^(\.venv|node_modules|tests)$/.test(basename(from)),
      recursive: true,
    });
    const packages = join(SKILLS, skill, "node_modules");
    if (existsSync(packages)) symlinkSync(packages, join(copy, "node_modules"));
    symlinkSync(copy, join(root, "linked skills", skill));
  }
});

afterAll(() => rmSync(root, { force: true, recursive: true }));

const skillOf = (script: string) => script.split(/[\\/]/)[0]!;

/** The program and arguments that start a script, once its skill's packages are in place. */
async function starting(script: string): Promise<[string, string[]]> {
  const path = join(root, "linked skills", script);
  if (extname(script) !== ".py") return [process.execPath, [path]];
  const skill = join(root, "linked skills", skillOf(script));
  if (!existsSync(join(skill, "uv.lock"))) {
    return [
      "uv",
      ["run", "--no-project", "--python", PYTHON, "python", "-I", path],
    ];
  }
  // In the copy, since the skill's own environment is the one its tests may be
  // running in.
  const environment =
    environments.get(skill) ??
    run("uv", ["sync", "--locked", "--python", PYTHON, "--project", skill]);
  environments.set(skill, environment);
  await environment;
  return ["uv", ["run", "--no-sync", "--project", skill, "python", "-I", path]];
}

describe.concurrent("a skill's script says something", () => {
  it.each(scripts)(
    "%s",
    async (script) => {
      const [program, args] = await starting(script);
      const { INSTRUMENT_WORK: _, ...env } = process.env;
      const { code, killed, stderr, stdout } = await run(
        program,
        [...args, "--help"],
        {
          // A script with no `--help` may write a file by that name.
          cwd: mkdtempSync(join(root, "work", "job ")),
          // Nothing listens there, so one that takes it for a page to share
          // reaches nobody.
          env: {
            ...env,
            INSTRUMENT_SHARE_ENDPOINT: "http://127.0.0.1:9/share",
          },
          timeout: 60_000,
        },
      ).then(
        (output) => ({ ...output, code: 0, killed: false }),
        // What execFile rejects with; its error carries the output too.
        (error: {
          code: number | string | null;
          killed: boolean;
          stderr: string;
          stdout: string;
        }) => error,
      );
      const said = `${stdout}${stderr}`.trim();
      expect(killed, `still running after a minute, having said: ${said}`).toBe(
        false,
      );
      expect(said, "printed nothing for --help").not.toBe("");
      expect(said, "crashed").not.toMatch(
        /^Traceback \(most recent|^Node\.js v\d/m,
      );
      if (basename(dirname(script)) === "scripts") {
        expect(code, said).toBe(0);
      }
    },
    120_000,
  );
});
