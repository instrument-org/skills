// The wheels of every Python skill's uv.lock, as check:skill reads them, in a
// task of its own that is never cached: a new Python release can leave a lock
// without a wheel while no file here changes.

import { globSync, readFileSync } from "node:fs";
import { basename, dirname, join } from "node:path";
import { newestPythonMinor, wheelProblems } from "./python-wheels.ts";

const newest = newestPythonMinor();
const locks = globSync(join(import.meta.dirname, "../skills/*/uv.lock")).sort();
const problems = locks.flatMap((lock) => {
  const skill = basename(dirname(lock));
  return wheelProblems(readFileSync(lock, "utf-8"), { newest, skill }).map(
    (problem) => `${skill}: ${problem}`,
  );
});

if (problems.length > 0) {
  console.log(problems.join("\n"));
  process.exit(1);
}
console.log(`${locks.length} skills' wheels cover Python up to 3.${newest}`);
