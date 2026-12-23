// Locks a Python skill's dependencies, on releases at least a week old:
//
//   pnpm lock:python <skill> [uv lock flags, as --upgrade-package <name>]

import { spawnSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { lockCutoff, withoutLockOptions } from "./python-lock.ts";

const [skill, ...flags] = process.argv.slice(2);
const folder = join(import.meta.dirname, "../skills", skill ?? "");

if (!skill || !existsSync(join(folder, "pyproject.toml"))) {
  console.error("usage: pnpm lock:python <skill> [uv lock flags]");
  process.exit(1);
}

const { status } = spawnSync(
  "uv",
  [
    "lock",
    "--directory",
    folder,
    "--exclude-newer",
    lockCutoff(new Date()).toISOString(),
    ...flags,
  ],
  { stdio: "inherit" },
);
if (status !== 0) {
  process.exit(status ?? 1);
}

const lockfile = join(folder, "uv.lock");
writeFileSync(lockfile, withoutLockOptions(readFileSync(lockfile, "utf-8")));
