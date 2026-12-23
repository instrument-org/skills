import { describe, expect, it } from "vitest";
import { lockProblems, withoutLockOptions } from "./python-lock.ts";

const NOW = new Date("2026-12-23T12:00:00Z");

const entry = (name: string, ...files: string[]) => `[[package]]
name = "${name}"
version = "1.0.0"
source = { registry = "https://pypi.org/simple" }
wheels = [
${files.map((file) => `    { url = "https://files.example/${name}.whl", hash = "sha256:00"${file} },`).join("\n")}
]
`;
const uploaded = (at: string) => `, size = 10, upload-time = "${at}"`;

describe("lockProblems", () => {
  it("names a package with any file out for less than a week", () => {
    const lock = [
      'version = 1\nrequires-python = ">=3.11"\n',
      entry("old", uploaded("2026-12-16T11:59:59Z")),
      // A wheel added to an older release is as new as its upload.
      entry(
        "added-to",
        uploaded("2026-01-02T00:00:00Z"),
        uploaded("2026-12-20T09:30:00.5Z"),
      ),
      '[[package]]\nname = "skill-pdf"\nversion = "0.0.0"\nsource = { virtual = "." }\n',
    ].join("\n");
    expect(lockProblems(lock, NOW)).toEqual([
      "uv.lock has added-to 1.0.0, published less than 7 days ago",
    ]);
  });

  it("names a package whose file has no upload time", () => {
    expect(lockProblems(entry("silent", ""), NOW)).toEqual([
      "uv.lock doesn't say when silent 1.0.0 was published",
    ]);
  });
});

describe("lockProblems on what PyPI's times can't vouch for", () => {
  it.each([
    'git = "https://github.com/acme/tidy?rev=main#0123abc"',
    'url = "https://files.example/tidy.whl"',
    'registry = "https://pypi.example/simple"',
  ])("names a package from { %s }", (source) => {
    const lock = entry("tidy", uploaded("2026-01-02T00:00:00Z")).replace(
      'registry = "https://pypi.org/simple"',
      () => source,
    );
    expect(lockProblems(lock, NOW)).toEqual([
      "uv.lock takes tidy 1.0.0 from somewhere other than PyPI",
    ]);
  });

  it("names a package whose upload time can't be read", () => {
    expect(lockProblems(entry("odd", uploaded("long ago")), NOW)).toHaveLength(
      1,
    );
  });
});

describe("withoutLockOptions", () => {
  it("takes out the cutoff and nothing else", () => {
    const rest = entry("old", uploaded("2026-12-01T00:00:00Z"));
    const head = 'version = 1\nrequires-python = ">=3.11"\n\n';
    const options = '[options]\nexclude-newer = "2026-12-16T12:00:00Z"\n\n';
    expect(withoutLockOptions(head + options + rest)).toBe(head + rest);
    expect(withoutLockOptions(head + rest)).toBe(head + rest);
  });
});
