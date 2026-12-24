import { describe, expect, it } from "vitest";
import { newestPythonMinor, wheelProblems } from "./python-wheels.ts";

const EVERYWHERE = [
  "macosx_11_0_arm64",
  "macosx_10_13_x86_64",
  "win_amd64",
  "manylinux_2_28_x86_64",
  "manylinux2014_aarch64.manylinux_2_17_aarch64",
];

const locked = (name: string, tags: string[], rest = "") => `[[package]]
name = "${name}"
version = "1.0.0"
source = { registry = "https://pypi.org/simple" }
wheels = [
${tags.map((tag) => `    { url = "https://files.example/ab/${name}-1.0.0-${tag}.whl" },`).join("\n")}
]
${rest}
`;

const lock = (
  requires: string,
  { dependencies = "", extras = "" },
  ...packages: string[]
) =>
  [
    `version = 1\nrequires-python = "${requires}"\n`,
    `[[package]]\nname = "skill-docx"\nversion = "0.0.0"\nsource = { virtual = "." }\ndependencies = [${dependencies}]\n${extras && `\n[package.optional-dependencies]\n${extras}\n`}`,
    ...packages,
  ].join("\n");

const builtFor = (...minors: number[]) =>
  minors.flatMap((minor) =>
    EVERYWHERE.map((tag) => `cp3${minor}-cp3${minor}-${tag}`),
  );

const check = (
  source: string,
  {
    exceptions = [],
    newest = 15,
  }: Partial<Parameters<typeof wheelProblems>[1]> = {},
) => wheelProblems(source, { exceptions, newest, skill: "docx" });

describe("wheelProblems", () => {
  const lxml = locked("lxml", builtFor(11, 12, 13, 14));
  const wantsLxml = { dependencies: '{ name = "lxml" }' };

  it("judges an open-ended requires-python by the newest Python", () => {
    const open = lock(">=3.11", wantsLxml, lxml);
    expect(check(open, { newest: 14 })).toEqual([]);
    expect(check(open)).toEqual([
      "uv.lock has no wheel of lxml 1.0.0 for Python 3.15 on any system; lock a version that has one, or narrow requires-python",
    ]);
    expect(check(lock(">=3.11, <3.15", wantsLxml, lxml))).toEqual([]);
  });

  it("follows extras, and what a package pulls in", () => {
    const source = lock(
      ">=3.14",
      { extras: 'read = [{ name = "outer", extra = ["fast"] }]' },
      locked(
        "outer",
        ["py2.py3-none-any"],
        '[package.optional-dependencies]\nfast = [{ name = "inner" }]',
      ),
      locked("inner", ["cp314-cp314-win_amd64"]),
      locked("unreached", []),
    );
    expect(check(source, { newest: 14 })).toEqual([
      "uv.lock has no wheel of inner 1.0.0 for Python 3.14 on macOS arm64, macOS x64, Linux x64, and Linux arm64; lock a version that has one, or narrow requires-python",
    ]);
  });

  it.each([
    ["sys_platform != 'win32' or platform_machine != 'AMD64'", "Windows x64"],
    ["sys_platform == 'win32' or sys_platform == 'linux'", "macOS"],
    ["python_full_version < '3.15' and sys_platform == 'linux'", "Windows"],
    [
      "(python_full_version == '3.14.*') and platform_machine in 'arm64'",
      "Linux",
    ],
  ])("leaves out what { marker = %s } leaves out", (marker, without) => {
    const source = lock(
      ">=3.14",
      { dependencies: `{ name = "bare", marker = "${marker}" }` },
      locked("bare", []),
    );
    const [problem] = check(source);
    expect(problem).toContain("bare 1.0.0");
    expect(problem).not.toContain(without);
  });

  it.each([
    [["cp38-abi3"], true],
    [["cp315-abi3"], false],
    [["py3-none"], true],
    [["cp314-cp314t"], false],
    [["cp313-none"], false],
  ])("reads %j as loading in Python 3.14: %s", (tags, loads) => {
    const wheels = tags.flatMap((tag) =>
      EVERYWHERE.map((on) => `${tag}-${on}`),
    );
    const source = lock(">=3.14", wantsLxml, locked("lxml", wheels));
    expect(check(source, { newest: 14 }).length === 0).toBe(loads);
  });

  it.each([
    ["macosx_11_0_universal2", "Windows x64, Linux x64, and Linux arm64"],
    ["macosx_14_0_arm64", "any system"],
    ["manylinux_2_39_x86_64", "any system"],
    ["musllinux_1_2_x86_64", "any system"],
  ])("reads what %s is missing", (tag, systems) => {
    const wheels = [`cp314-cp314-${tag}`];
    const source = lock(">=3.14", wantsLxml, locked("lxml", wheels));
    expect(check(source, { newest: 14 })).toEqual([
      `uv.lock has no wheel of lxml 1.0.0 for Python 3.14 on ${systems}; lock a version that has one, or narrow requires-python`,
    ]);
  });

  it("passes a stated exception, and names one nothing needs", () => {
    const noIntelMac = builtFor(14).filter(
      (tag) => !/macosx.*x86_64/.test(tag),
    );
    const exceptions = [{ on: "macOS x64", packages: ["lxml"], skill: "docx" }];
    const without = lock(">=3.14", wantsLxml, locked("lxml", noIntelMac));
    expect(check(without, { newest: 14 })).toHaveLength(1);
    expect(check(without, { exceptions, newest: 14 })).toEqual([]);
    const withOne = lock(">=3.14", wantsLxml, locked("lxml", builtFor(14)));
    expect(check(withOne, { exceptions, newest: 14 })).toEqual([
      "scripts/python-wheels.ts excepts lxml on macOS x64, which needs no exception",
    ]);
  });

  it("holds an exception for older macOS to a wheel for the newer one", () => {
    const exceptions = [
      { macOS: 14, on: "macOS arm64", packages: ["lxml"], skill: "docx" },
    ];
    const problems = (arm64: string[]) => {
      const others = builtFor(14).filter((tag) => !tag.endsWith("_0_arm64"));
      const wheels = [...others, ...arm64];
      const source = lock(">=3.14", wantsLxml, locked("lxml", wheels));
      return check(source, { exceptions, newest: 14 });
    };
    expect(problems(["cp314-cp314-macosx_14_0_arm64"])).toEqual([]);
    const missing = [
      "uv.lock has no wheel of lxml 1.0.0 for Python 3.14 on macOS arm64; lock a version that has one, or narrow requires-python",
    ];
    expect(problems([])).toEqual(missing);
    expect(problems(["cp314-cp314-macosx_15_0_arm64"])).toEqual(missing);
  });

  it("says so when it meets a marker or a requires-python it can't read", () => {
    const odd = '{ name = "lxml", marker = "platform_release > \'20\'" }';
    expect(check(lock(">=3.11", { dependencies: odd }, lxml))).toEqual([
      `uv.lock can't be checked for wheels: can't read "platform_release" in marker "platform_release > '20'"`,
    ]);
    expect(check(lock("==3.12.*", wantsLxml, lxml))).toEqual([
      `uv.lock can't be checked for wheels: can't read requires-python "==3.12.*"`,
    ]);
  });
});

it("reads the newest released Python from uv", () => {
  expect(newestPythonMinor()).toBeGreaterThanOrEqual(14);
});
