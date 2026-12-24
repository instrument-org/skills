// Whether everything a skill's uv.lock names installs, without a compiler, on
// every Python its requires-python allows and every computer the skill runs on.
//
// Read from the lockfile alone: its dependency graph, its environment markers
// and the tags in its wheels' names. A dry run of uv answers the same question
// one Python, one system and one extra at a time, over the network.
//
// The app installs with `--no-build` on one Python, so a missing wheel fails
// there; elsewhere uv picks the newest Python that requires-python allows, so a
// lock with no wheel for that one asks the person for a compiler.

import { execFileSync } from "node:child_process";
import { parse } from "smol-toml";

type System = "Linux" | "macOS" | "Windows";

interface Platform {
  arch: "arm64" | "x64";
  /** The values markers compare. */
  markers: Record<
    "os_name" | "platform_machine" | "platform_system" | "sys_platform",
    string
  >;
  system: System;
}

const platform = (
  system: System,
  arch: Platform["arch"],
  platform_machine: string,
): Platform => ({
  arch,
  markers: {
    os_name: system === "Windows" ? "nt" : "posix",
    platform_machine,
    platform_system: system === "macOS" ? "Darwin" : system,
    sys_platform: { Linux: "linux", macOS: "darwin", Windows: "win32" }[system],
  },
  system,
});

/** The computers the app is built for; Windows on ARM runs its x64 build. */
const PLATFORMS = [
  platform("macOS", "arm64", "arm64"),
  platform("macOS", "x64", "x86_64"),
  platform("Windows", "x64", "AMD64"),
  platform("Linux", "x64", "x86_64"),
  platform("Linux", "arm64", "aarch64"),
];

const nameOf = ({ arch, system }: Platform) => `${system} ${arch}`;

/**
 * The newest system a wheel may ask for: the oldest macOS the app runs on, its
 * `LSMinimumSystemVersion`, and the glibc uv assumes of Linux.
 */
const MACOS_MAJOR = 13;
const GLIBC_MINOR = 28;

interface Exception {
  /** The macOS release a wheel is there for, when only older ones lack it. */
  macOS?: number;
  /** As `nameOf` writes it. */
  on: string;
  packages: string[];
  skill: string;
}

/**
 * Packages a skill locks knowing they have no wheel on one system. One that
 * has a wheel there, or is locked no more, fails the check until it is taken
 * out.
 */
const EXCEPTIONS: Exception[] = [
  // The extras' locked releases start at macOS 14. In the app the agent
  // installs them with pip, which takes older ones on macOS 13.
  {
    macOS: 14,
    on: "macOS arm64",
    packages: ["av", "onnxruntime", "torch"],
    skill: "local-ml",
  },
  // Each stopped building for Intel Macs, and the skill's extras need releases
  // newer than its last.
  {
    on: "macOS x64",
    packages: ["llvmlite", "numba", "onnxruntime", "torch"],
    skill: "local-ml",
  },
];

interface Dependency {
  extra?: string[];
  marker?: string;
  name: string;
  version?: string;
}

/** The parts of a uv.lock read here. */
interface Lock {
  package: {
    dependencies?: Dependency[];
    name: string;
    "optional-dependencies"?: Record<string, Dependency[]>;
    source: { virtual?: string };
    version: string;
    wheels?: { url: string }[];
  }[];
  "requires-python": string;
}

type LockedPackage = Lock["package"][number];

/** The minor version of the newest released Python 3 uv can install. */
export function newestPythonMinor(): number {
  const listed = execFileSync(
    "uv",
    ["python", "list", "--only-downloads", "--output-format", "json"],
    { encoding: "utf-8" },
  );
  // uv's JSON arrives untyped; only the version is read.
  const versions = JSON.parse(listed) as { version: string }[];
  // A release is numbers alone; `3.16.0a1` is not one yet.
  const minors = versions.flatMap(({ version }) =>
    /^3\.\d+\.\d+$/.test(version) ? [Number(version.split(".")[1])] : [],
  );
  if (minors.length === 0) throw new Error("uv lists no Python to install");
  return Math.max(...minors);
}

/** The Python 3 minor versions a requires-python allows, up to the newest. */
function allowedMinors(requires: string, newest: number): number[] {
  let from: number | undefined;
  let to = newest;
  for (const part of requires.split(",").map((text) => text.trim())) {
    const [, operator, minor] = /^(>=|<)3\.(\d+)$/.exec(part) ?? [];
    if (operator === ">=") from = Number(minor);
    else if (operator === "<") to = Math.min(to, Number(minor) - 1);
    else throw new Error(`can't read requires-python "${requires}"`);
  }
  if (from === undefined) {
    throw new Error(`requires-python "${requires}" names no oldest Python`);
  }
  return Array.from({ length: to - from + 1 }, (_, i) => from + i);
}

function compareVersions(a: string, b: string): number {
  const [left, right] = [a, b].map((text) => text.split(".").map(Number));
  if ([...left!, ...right!].some(Number.isNaN)) {
    throw new Error(`can't compare versions "${a}" and "${b}"`);
  }
  for (let i = 0; i < Math.max(left!.length, right!.length); i++) {
    const difference = (left![i] ?? 0) - (right![i] ?? 0);
    if (difference !== 0) return difference;
  }
  return 0;
}

function holds(
  left: string,
  operator: string,
  right: string,
  version: boolean,
) {
  if (operator === "in") return right.includes(left);
  if (operator === "not in") return !right.includes(left);
  if (version && right.endsWith(".*") && /^[!=]=$/.test(operator)) {
    const within = `${left}.`.startsWith(right.slice(0, -1));
    return operator === "==" ? within : !within;
  }
  if (!version && !/^[!=]=$/.test(operator)) {
    throw new Error(`can't order "${left}" and "${right}"`);
  }
  const order = version ? compareVersions(left, right) : Number(left !== right);
  switch (operator) {
    case "==":
      return order === 0;
    case "!=":
      return order !== 0;
    case "<":
      return order < 0;
    case "<=":
      return order <= 0;
    case ">":
      return order > 0;
    case ">=":
      return order >= 0;
    default:
      throw new Error(`can't read marker operator "${operator}"`);
  }
}

/** A dependency's environment marker on one computer and Python. Throws on one it can't read. */
function markerHolds(
  marker: string,
  { markers }: Platform,
  minor: number,
): boolean {
  const variables: Record<string, string> = {
    ...markers,
    implementation_name: "cpython",
    platform_python_implementation: "CPython",
    // The last patch release there could be, since uv installs the latest.
    python_full_version: `3.${minor}.99`,
    python_version: `3.${minor}`,
  };
  const tokens =
    marker.match(/'[^']*'|"[^"]*"|not\s+in\b|\w+|[<>=!~]+|[()]|\S/g) ?? [];
  let at = 0;

  const value = () => {
    const token = tokens[at++] ?? "";
    if (/^['"]/.test(token)) return { text: token.slice(1, -1) };
    const text = variables[token];
    if (text === undefined) {
      throw new Error(`can't read "${token}" in marker "${marker}"`);
    }
    return { text, version: token.startsWith("python_") };
  };
  const comparison = (): boolean => {
    if (tokens[at] === "(") {
      at++;
      const inner = either();
      if (tokens[at++] !== ")")
        throw new Error(`can't read marker "${marker}"`);
      return inner;
    }
    const left = value();
    const operator = (tokens[at++] ?? "").replace(/\s+/, " ");
    const right = value();
    return holds(
      left.text,
      operator,
      right.text,
      Boolean(left.version ?? right.version),
    );
  };
  // Both sides are always read, so the tokens are used up either way.
  const both = (): boolean => {
    let result = comparison();
    while (tokens[at] === "and") {
      at++;
      result = comparison() && result;
    }
    return result;
  };
  const either = (): boolean => {
    let result = both();
    while (tokens[at] === "or") {
      at++;
      result = both() || result;
    }
    return result;
  };

  const result = either();
  if (at !== tokens.length) throw new Error(`can't read marker "${marker}"`);
  return result;
}

/** Whether a wheel's `py-abi` tags load in CPython 3.<minor>. */
function loadsIn(pythons: string[], abis: string[], minor: number): boolean {
  return pythons.some((python) => {
    const [, kind, digits = ""] = /^(cp|py)3(\d*)$/.exec(python) ?? [];
    if (!kind) return false;
    const exact = kind === "cp" && Number(digits) === minor;
    const older = Number(digits) <= minor;
    return abis.some((abi) =>
      abi === "none"
        ? exact || (kind === "py" && older)
        : abi === "abi3"
          ? kind === "cp" && older
          : exact && abi === python,
    );
  });
}

const LEGACY_MANYLINUX: Record<string, number> = {
  manylinux1: 5,
  manylinux2010: 12,
  manylinux2014: 17,
};

/** Whether a wheel's platform tag installs on a computer. */
function installsOn(
  tag: string,
  { arch, system }: Platform,
  macOS: number,
): boolean {
  if (tag === "any") return true;
  if (system === "Windows") return tag === "win_amd64";
  if (system === "macOS") {
    const [, major, built] = /^macosx_(\d+)_\d+_(\w+)$/.exec(tag) ?? [];
    return (
      Number(major) <= macOS &&
      (arch === "arm64"
        ? ["arm64", "universal2"]
        : ["fat3", "fat64", "intel", "universal", "universal2", "x86_64"]
      ).includes(built!)
    );
  }
  const [, kind, minor, built] =
    /^(manylinux(?:1|2010|2014|_2_(\d+)))_(x86_64|aarch64)$/.exec(tag) ?? [];
  return (
    kind !== undefined &&
    Number(minor ?? LEGACY_MANYLINUX[kind]) <= GLIBC_MINOR &&
    built === (arch === "arm64" ? "aarch64" : "x86_64")
  );
}

/** Whether a wheel, by its file name, installs on a computer and Python. */
function wheelInstalls(
  file: string,
  platform: Platform,
  minor: number,
  macOS: number,
): boolean {
  const tags = file
    .replace(/\.whl$/, "")
    .split("-")
    .slice(-3);
  const [pythons = [], abis = [], platforms = []] = tags.map((tag) =>
    tag.split("."),
  );
  return (
    loadsIn(pythons, abis, minor) &&
    platforms.some((tag) => installsOn(tag, platform, macOS))
  );
}

/** Every package installed on one computer and Python with one of the skill's extras, or with none. */
function installed(
  lock: Lock,
  platform: Platform,
  minor: number,
  skillExtra?: string,
): Set<LockedPackage> {
  const root = lock.package.find(({ source }) => source.virtual === ".");
  if (!root) throw new Error("uv.lock doesn't name the skill itself");
  const found = new Set<LockedPackage>();
  const seen = new Set<string>();
  const visit = (locked: LockedPackage, extra?: string) => {
    const key = `${locked.name} ${locked.version} ${extra}`;
    if (seen.has(key)) return;
    seen.add(key);
    if (locked !== root) found.add(locked);
    const wanted =
      extra === undefined
        ? locked.dependencies
        : locked["optional-dependencies"]?.[extra];
    for (const { extra: extras = [], marker, name, version } of wanted ?? []) {
      if (marker && !markerHolds(marker, platform, minor)) continue;
      const matches = lock.package.filter(
        (other) =>
          other.name === name &&
          (version === undefined || other.version === version),
      );
      if (matches.length !== 1) {
        throw new Error(`uv.lock names ${matches.length} packages as ${name}`);
      }
      visit(matches[0]!);
      for (const each of extras) visit(matches[0]!, each);
    }
  };
  visit(root);
  if (skillExtra !== undefined) visit(root, skillExtra);
  return found;
}

const listed = (items: string[]) => new Intl.ListFormat("en").format(items);

/**
 * What in a uv.lock has no wheel for a Python and a computer it could be
 * installed on, a line for the packages that lack the same ones.
 */
export function wheelProblems(
  source: string,
  {
    exceptions = EXCEPTIONS,
    newest,
    skill,
  }: { exceptions?: Exception[]; newest: number; skill: string },
): string[] {
  try {
    // uv writes the file; `Lock` names only what is read here.
    const lock = parse(source) as unknown as Lock;
    const excepted = new Map<string, Pick<Exception, "macOS">>(
      exceptions
        .filter((exception) => exception.skill === skill)
        .flatMap(({ macOS, on, packages }) =>
          packages.map((name) => [`${name} on ${on}`, { macOS }]),
        ),
    );
    const unused = new Set(excepted.keys());
    const extras = lock.package.flatMap((locked) =>
      locked.source.virtual === "."
        ? Object.keys(locked["optional-dependencies"] ?? {})
        : [],
    );
    // For each package, the systems it has no wheel for, by Python.
    const missing = new Map<LockedPackage, Map<number, string[]>>();
    for (const minor of allowedMinors(lock["requires-python"], newest)) {
      for (const each of PLATFORMS) {
        const wanted = new Set(
          [undefined, ...extras].flatMap((extra) => [
            ...installed(lock, each, minor, extra),
          ]),
        );
        for (const locked of wanted) {
          const files = (locked.wheels ?? []).map(({ url }) =>
            decodeURIComponent(url.slice(url.lastIndexOf("/") + 1)),
          );
          const hasWheel = (macOS: number) =>
            files.some((file) => wheelInstalls(file, each, minor, macOS));
          if (hasWheel(MACOS_MAJOR)) continue;
          const name = `${locked.name} on ${nameOf(each)}`;
          const exception = excepted.get(name);
          unused.delete(name);
          if (exception && (!exception.macOS || hasWheel(exception.macOS))) {
            continue;
          }
          const byMinor = missing.get(locked) ?? new Map<number, string[]>();
          missing.set(locked, byMinor);
          byMinor.set(minor, [...(byMinor.get(minor) ?? []), nameOf(each)]);
        }
      }
    }

    const packagesByGap = new Map<string, string[]>();
    for (const [{ name, version }, byMinor] of missing) {
      const pythonsBySystems = new Map<string, string[]>();
      for (const [minor, systems] of byMinor) {
        const on =
          systems.length === PLATFORMS.length ? "any system" : listed(systems);
        pythonsBySystems.set(on, [
          ...(pythonsBySystems.get(on) ?? []),
          `3.${minor}`,
        ]);
      }
      const gap = [...pythonsBySystems]
        .map(([on, pythons]) => `Python ${listed(pythons)} on ${on}`)
        .join("; ");
      packagesByGap.set(gap, [
        ...(packagesByGap.get(gap) ?? []),
        `${name} ${version}`,
      ]);
    }
    return [
      ...[...packagesByGap].map(
        ([gap, packages]) =>
          `uv.lock has no wheel of ${listed(packages)} for ${gap}; lock a version that has one, or narrow requires-python`,
      ),
      ...[...unused].map(
        (exception) =>
          `scripts/python-wheels.ts excepts ${exception}, which needs no exception`,
      ),
    ];
  } catch (error) {
    return [
      `uv.lock can't be checked for wheels: ${error instanceof Error ? error.message : error}`,
    ];
  }
}
