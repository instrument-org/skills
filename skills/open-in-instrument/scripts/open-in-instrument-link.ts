/**
 * Print the reply line that links outputs to Instrument: one line per output, or one link for several outputs of the same piece of work
 * @note Prints Markdown to stdout and warnings to stderr; inside Instrument, where INSTRUMENT_WORK is set, prints only each absolute path, one per line. It reads only whether each path exists and is a folder, and whether Instrument is installed where its installer puts it, and opens nothing.
 */
import { readdirSync, readFileSync, realpathSync, statSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

const OPEN_URL = "https://instrument.work/open#";
/** The most tabs Instrument opens from one link; it says how many it left. */
const MOST_TABS = 20;
/** The longest group name Instrument takes from a link; a longer one names no group. */
const LONGEST_GROUP_NAME = 80;
const APP_PROTOCOL = "instrument";
const LABEL = "Open in Instrument";
const PREFERENCE_FILE = "agent-links";

type Kind = "file" | "folder" | undefined;

/** Where a link goes: to the website's open page, or straight into the app. */
export type Links = "app" | "web";

function statKind(target: string): Kind {
  const stat = statSync(target, { throwIfNoEntry: false });
  if (!stat) return undefined;
  return stat.isDirectory() ? "folder" : "file";
}

/**
 * The folder a link names as where its agent worked: `cwd`, or inside a git
 * worktree the same place in the checkout the worktree was made from, since
 * a project names the checkout among its folders and never the worktree,
 * which can be anywhere and gone tomorrow.
 */
export function checkoutFolderOf(cwd: string): string {
  for (let dir = cwd; ; dir = path.dirname(dir)) {
    const dotGit = path.join(dir, ".git");
    const kind = statKind(dotGit);
    if (kind === "folder") return cwd;
    if (kind === "file") {
      let gitdir;
      try {
        gitdir = /^gitdir:\s*(.+?)\s*$/m.exec(
          readFileSync(dotGit, "utf8"),
        )?.[1];
      } catch {
        return cwd;
      }
      const checkout = gitdir
        ? /^(.*)[\\/]\.git[\\/]worktrees[\\/][^\\/]+[\\/]?$/.exec(
            path.resolve(dir, gitdir),
          )?.[1]
        : undefined;
      return checkout ? path.join(checkout, path.relative(dir, cwd)) : cwd;
    }
    if (path.dirname(dir) === dir) return cwd;
  }
}

function realpathOrSelf(target: string) {
  try {
    return realpathSync(target);
  } catch {
    return target;
  }
}

function defaultTempRoots(platform: NodeJS.Platform) {
  const roots = [tmpdir(), realpathOrSelf(tmpdir())];
  if (platform !== "win32") {
    roots.push(
      "/tmp",
      "/var/tmp",
      "/var/folders",
      "/private/tmp",
      "/private/var/tmp",
      "/private/var/folders",
    );
  }
  return roots;
}

/** encodeURIComponent, plus the characters it leaves that end a Markdown link or read as emphasis. */
function encode(value: string) {
  return encodeURIComponent(value).replace(
    /[!'()*]/g,
    (c) => `%${c.charCodeAt(0).toString(16).toUpperCase()}`,
  );
}

function escapeMarkdown(text: string) {
  return text.replace(/[\\`*_[\]]/g, "\\$&");
}

function inlineCode(text: string) {
  return text.includes("`") ? `\`\` ${text} \`\`` : `\`${text}\``;
}

/** A file the app shows as a web page, which can be opened at a place in it. */
const PAGE = /\.html?$/i;

/**
 * A page path followed by a place in the page, a query and or a fragment
 * (`board.html?frame=3`, `notes.html#costs`), split where the page before
 * it exists and the whole input does not, so a file whose name holds a `?`
 * or `#` stays a file.
 */
function pageAndPlace(
  input: string,
  exists: (candidate: string) => boolean,
): { input: string; place: string } {
  const at = input.search(/[?#]/);
  if (at < 0 || exists(input)) return { input, place: "" };
  const page = input.slice(0, at);
  return PAGE.test(page) && exists(page)
    ? { input: page, place: input.slice(at) }
    : { input, place: "" };
}

/** A place in a page as a link carries it: encodeURI, plus what ends a Markdown link. */
function encodePlace(place: string) {
  return encodeURI(place).replace(
    /[!'()*]/g,
    (c) => `%${c.charCodeAt(0).toString(16).toUpperCase()}`,
  );
}

function resolveOutput(
  input: string,
  {
    cwd,
    home,
    platform,
    stat,
    tempRoots,
  }: {
    cwd: string;
    home: string;
    platform: NodeJS.Platform;
    stat: (absolutePath: string) => Kind;
    tempRoots: readonly string[];
  },
) {
  const win = platform === "win32";
  const p = win ? path.win32 : path.posix;

  const absoluteOf = (written: string) => {
    let expanded = written;
    if (
      written === "~" ||
      written.startsWith("~/") ||
      (win && written.startsWith("~\\"))
    ) {
      expanded = home + written.slice(1);
    }
    // A Git Bash path such as /c/Users/Sam reaches Node unconverted when quoted oddly.
    const msys = win ? /^\/([A-Za-z])(\/|$)/.exec(expanded) : null;
    if (msys) expanded = `${msys[1]}:/${expanded.slice(3)}`;

    const resolved = p.resolve(cwd, expanded);
    const drive = win ? /^([A-Za-z]):/.exec(resolved) : null;
    return {
      absolute: drive ? drive[1]!.toUpperCase() + resolved.slice(1) : resolved,
      drive,
    };
  };

  const page = pageAndPlace(
    input,
    (candidate) => stat(absoluteOf(candidate).absolute) !== undefined,
  );
  const { place } = page;
  const { absolute, drive } = absoluteOf(page.input);

  const kind = stat(absolute);
  const full =
    kind === "folder" && !absolute.endsWith(p.sep)
      ? absolute + p.sep
      : absolute;

  // What the reply shows: the path from the home folder as ~ when it is under it.
  const homeRoot = home.endsWith(p.sep) ? home.slice(0, -1) : home;
  const under = (child: string, parent: string) =>
    win
      ? child.toLowerCase().startsWith(parent.toLowerCase() + p.sep)
      : child.startsWith(parent + p.sep);
  const fromHome =
    homeRoot && under(full, homeRoot) ? full.slice(homeRoot.length) : undefined;
  const display = fromHome === undefined ? full : "~" + fromHome;

  // The link's form of the path: forward slashes, and on Windows the drive leads: /C:/Users/Sam.
  const slashed = win ? full.replaceAll("\\", "/") : full;
  const slashPath = drive ? `/${slashed}` : slashed;
  const segments = slashPath.split("/");
  const linkPath = segments
    .map((segment, index) => (index === 1 && drive ? segment : encode(segment)))
    .join("/");
  // The app reads a leading ~ as the home folder of the computer the link is
  // opened on, so a link to a synced folder opens on each of the person's
  // computers whatever their user name there.
  const appSlashPath =
    fromHome === undefined
      ? slashPath
      : "~" + (win ? fromHome.replaceAll("\\", "/") : fromHome);
  const appPath = `${fromHome === undefined ? "" : "/"}${appSlashPath
    .split("/")
    .map(encode)
    .join("/")}`;

  const inTemp = tempRoots.some((root) => {
    const rel = win
      ? p.relative(root.toLowerCase(), absolute.toLowerCase())
      : p.relative(root, absolute);
    return !rel.startsWith("..") && !p.isAbsolute(rel);
  });

  return {
    full,
    display: display + place,
    place: encodePlace(place),
    name: p.basename(absolute),
    slashPath,
    linkPath,
    appSlashPath,
    appPath,
    exists: kind !== undefined,
    inTemp,
  };
}

/** A tab's side in the tab group the link opens, where the link names one. */
export type Side = "left" | "right";

/** A web page or an address in the app, which a link opens as a tab beside the files. */
const LINK_VALUE = /^(?:https?|instrument):\/\//i;

/**
 * An output as one value of an app link: its path, or for a page opened at a
 * place in it, its `instrument://file/` address carrying the place, since a
 * plain path value is read whole as a file's name.
 */
function appValue(output: ReturnType<typeof resolveOutput>) {
  return output.place
    ? `${APP_PROTOCOL}://file${output.appPath}${output.place}`
    : output.appSlashPath;
}

/**
 * An output as one value of a website link: its absolute path, or for a page
 * opened at a place in it, its `instrument://file/` address carrying the
 * place, which the website hands to the app as it is.
 */
function webValue(output: ReturnType<typeof resolveOutput>) {
  return output.place
    ? `${APP_PROTOCOL}://file${output.linkPath}${output.place}`
    : output.slashPath;
}

export function buildReply({
  paths,
  left = [],
  right = [],
  title,
  from,
  group,
  project,
  links = "web",
  insideInstrument = false,
  cwd = process.cwd(),
  workFolder = cwd,
  home = homedir(),
  platform = process.platform,
  stat = statKind,
  tempRoots = defaultTempRoots(platform),
}: {
  paths: readonly string[];
  /** Outputs, web pages or app addresses on the left side of the tab group. */
  left?: readonly string[];
  /** Outputs, web pages or app addresses on the right side of the tab group. */
  right?: readonly string[];
  title?: string;
  from?: string;
  /** The name of the tab group the outputs belong in, which opens them in the group with that name. */
  group?: string;
  /** The Instrument project, by name or id, a tab group the link makes is in, where the person named one. */
  project?: string;
  links?: Links;
  /** The person is already in the app, so only the paths are printed. */
  insideInstrument?: boolean;
  cwd?: string;
  /** The folder the link names as where its agent worked (`checkoutFolderOf`). */
  workFolder?: string;
  home?: string;
  platform?: NodeJS.Platform;
  stat?: (absolutePath: string) => Kind;
  tempRoots?: readonly string[];
}): { markdown: string; warnings: string[] } {
  const asked = [
    ...paths.map((input) => ({ input, side: undefined })),
    ...left.map((input) => ({ input, side: "left" as const })),
    ...right.map((input) => ({ input, side: "right" as const })),
  ];
  if (asked.length === 0) throw new Error("Give at least one path.");

  const seen = new Set<string>();
  const tabs = asked
    .map(({ input, side }) =>
      LINK_VALUE.test(input)
        ? { kind: "link" as const, side, value: input }
        : {
            kind: "path" as const,
            side,
            ...resolveOutput(input, { cwd, home, platform, stat, tempRoots }),
          },
    )
    .filter((tab) => {
      const key = `${tab.side ?? ""}:${tab.kind === "link" ? tab.value : tab.full}`;
      return !seen.has(key) && seen.add(key);
    });
  const outputs = tabs.flatMap((tab) => (tab.kind === "path" ? [tab] : []));

  const warnings: string[] = [];
  for (const output of outputs) {
    if (!output.exists) {
      warnings.push(
        `${output.full} does not exist, so its link opens nothing. Check the path, or link the output once it is written.`,
      );
    } else if (output.inTemp) {
      warnings.push(
        `${output.full} is in a temporary folder, which gets cleaned up, and its link stops working then. Write an output the person will want later into their project or a folder they named, and link that copy.`,
      );
    }
  }

  if (tabs.length > MOST_TABS) {
    warnings.push(
      `This link names ${tabs.length} tabs, and Instrument opens the first ${MOST_TABS} of a link. Link fewer, or link the folder that holds them.`,
    );
  }
  const groupName = group?.trim().replaceAll(/\s+/g, " ");
  if (groupName !== undefined && groupName.length > LONGEST_GROUP_NAME) {
    warnings.push(
      `The group name is ${groupName.length} characters, and Instrument takes no group name longer than ${LONGEST_GROUP_NAME}, so the link opens its tabs in no group. Name the work in two to four words.`,
    );
  }

  if (insideInstrument) {
    return {
      markdown: tabs
        .map((tab) => (tab.kind === "path" ? tab.full : tab.value))
        .join("\n"),
      warnings,
    };
  }

  // Each app link shape built below is listed in the desktop app
  // repository's `apps/studio/src/electron-main/lib/links-sent-to-the-app.test.ts`;
  // a new one goes there first and ships once the installed release reads it.
  const name = title?.trim();
  const word = group?.trim() || undefined;
  const projectName = project?.trim() || undefined;
  const agent = from?.trim();
  // Where the tab group goes: its name, the project it is in, and the folder
  // this ran in, which Instrument reads as the project with that folder, so a
  // group lands in the person's project without the agent knowing of it.
  const worked = resolveOutput(".", {
    cwd: workFolder,
    home,
    platform,
    stat: () => "folder",
    tempRoots,
  }).appSlashPath.replace(/(?<=.)\/$/, "");
  const groupParams = [
    ...(word === undefined ? [] : [`group=${encode(word)}`]),
    ...(projectName === undefined ? [] : [`project=${encode(projectName)}`]),
    `cwd=${encode(worked)}`,
  ];
  const [only] = tabs;
  if (tabs.length === 1 && only?.kind === "path" && only.side === undefined) {
    const heading = name || only.name || only.full;
    const inGroup = word !== undefined || projectName !== undefined;
    let link;
    if (links === "app") {
      link = inGroup
        ? `${APP_PROTOCOL}://files?path=${encode(appValue(only))}&${groupParams.join("&")}`
        : `${APP_PROTOCOL}://file${only.appPath}${only.place}`;
    } else if (!inGroup && !only.place) {
      link = OPEN_URL + only.linkPath;
    } else {
      const params = name ? [`title=${encode(name)}`] : [];
      if (agent) params.push(`from=${encode(agent)}`);
      if (inGroup) params.push(...groupParams);
      params.push(`f=${encode(webValue(only))}`);
      link = OPEN_URL + params.join("&");
    }
    return {
      markdown: `**${escapeMarkdown(heading)}** · ${inlineCode(only.display)} · [${LABEL}](${link})`,
      warnings,
    };
  }

  if (!name) {
    throw new Error(
      "Several outputs, a side or a web page need --title, naming the piece of work they belong to.",
    );
  }
  let link;
  if (links === "app") {
    const params = tabs.map(
      (tab) =>
        `${tab.side ?? "path"}=${encode(tab.kind === "path" ? appValue(tab) : tab.value)}`,
    );
    params.push(...groupParams);
    link = `${APP_PROTOCOL}://files?${params.join("&")}`;
  } else {
    const params = [`title=${encode(name)}`];
    if (agent) params.push(`from=${encode(agent)}`);
    params.push(...groupParams);
    for (const tab of tabs) {
      params.push(
        `${tab.side ?? "f"}=${encode(tab.kind === "path" ? webValue(tab) : tab.value)}`,
      );
    }
    link = OPEN_URL + params.join("&");
  }
  const count = outputs.length === tabs.length ? "files" : "tabs";
  const lines = [
    `**${escapeMarkdown(name)}** · ${tabs.length} ${count} · [${LABEL}](${link})`,
    "",
    ...tabs.map(
      (tab) =>
        `- ${inlineCode(tab.kind === "path" ? tab.display : tab.value)}${tab.side ? ` · ${tab.side}` : ""}`,
    ),
  ];
  return { markdown: lines.join("\n"), warnings };
}

/** What the release build is called on disk: the bundle, the install folder, the executable and its desktop entry. */
const APP_PRODUCT_NAME = "Instrument";
const APP_EXECUTABLE = "instrument";

/**
 * Where each system's installer puts the app, from electron-builder's config:
 * the macOS bundle in either Applications folder, the NSIS per-user and
 * per-machine folders on Windows, and on Linux the deb and rpm install folder
 * and the desktop entry they register.
 */
export function installPaths({
  platform,
  home,
  env,
}: {
  platform: NodeJS.Platform;
  home: string;
  env: Readonly<Record<string, string | undefined>>;
}) {
  if (platform === "darwin") {
    return [
      `/Applications/${APP_PRODUCT_NAME}.app`,
      path.posix.join(home, "Applications", `${APP_PRODUCT_NAME}.app`),
    ];
  }
  if (platform === "win32") {
    const localAppData =
      env.LOCALAPPDATA || path.win32.join(home, "AppData", "Local");
    const programFiles = env.ProgramFiles || "C:\\Program Files";
    return [
      path.win32.join(
        localAppData,
        "Programs",
        APP_PRODUCT_NAME,
        `${APP_PRODUCT_NAME}.exe`,
      ),
      path.win32.join(
        programFiles,
        APP_PRODUCT_NAME,
        `${APP_PRODUCT_NAME}.exe`,
      ),
    ];
  }
  return [
    `/opt/${APP_PRODUCT_NAME}/${APP_EXECUTABLE}`,
    `/usr/share/applications/${APP_EXECUTABLE}.desktop`,
  ];
}

/** An AppImage is integrated by a desktop entry of any name in the person's own applications folder, claiming the app's scheme. */
function appImageEntries(home: string) {
  return path.posix.join(home, ".local", "share", "applications");
}
const SCHEME_HANDLER = new RegExp(
  `x-scheme-handler/${APP_EXECUTABLE}(?:;|\\s|$)`,
  "m",
);

/**
 * Whether the release app is installed where its installer puts it. On Linux
 * an AppImage has no fixed place, so the person's desktop entries are read for
 * the one that claims the instrument: scheme. Nothing is run.
 */
export function appInstalled({
  platform,
  home,
  env,
  exists,
  listDir,
  readFile,
}: {
  platform: NodeJS.Platform;
  home: string;
  env: Readonly<Record<string, string | undefined>>;
  exists: (file: string) => boolean;
  listDir: (dir: string) => string[];
  readFile: (file: string) => string;
}) {
  if (installPaths({ platform, home, env }).some(exists)) return true;
  if (platform === "darwin" || platform === "win32") return false;
  const dir = appImageEntries(home);
  let entries: string[];
  try {
    entries = listDir(dir);
  } catch {
    return false;
  }
  return entries.some((name) => {
    if (!name.endsWith(".desktop")) return false;
    try {
      return SCHEME_HANDLER.test(readFile(path.posix.join(dir, name)));
    } catch {
      return false;
    }
  });
}

/**
 * Where links go: as --links says when it was given, else straight into the
 * app when it is installed on this machine, else through the website.
 * A --links value that is neither app nor web counts as the website, with a warning.
 */
export function resolveLinks({
  flag,
  env = process.env,
  platform = process.platform,
  home = homedir(),
  exists = (file) => statSync(file, { throwIfNoEntry: false }) !== undefined,
  listDir = (dir) => readdirSync(dir),
  readFile = (file) => readFileSync(file, "utf-8"),
}: {
  flag?: string;
  env?: Readonly<Record<string, string | undefined>>;
  platform?: NodeJS.Platform;
  home?: string;
  exists?: (file: string) => boolean;
  listDir?: (dir: string) => string[];
  readFile?: (file: string) => string;
}): { links: Links; warning?: string } {
  const value = flag?.trim().toLowerCase();
  if (value === "app" || value === "web") return { links: value };
  if (value) {
    return {
      links: "web",
      warning: `--links says ${JSON.stringify(value)}, which is neither app nor web, so links go through the website.`,
    };
  }
  const installed = appInstalled({
    platform,
    home,
    env,
    exists,
    listDir,
    readFile,
  });
  return { links: installed ? "app" : "web" };
}

const USAGE = `open-in-instrument-link

Usage:
  $ node open-in-instrument-link.ts <path> [--title <title>] [--group <work>] [--project <project>]
  $ node open-in-instrument-link.ts <path> <path>... --title <work> [--from <agent>] [--group <work>]
  $ node open-in-instrument-link.ts --left <path or URL> --right <path or URL>... --title <work> [--group <work>]

Prints the Markdown to paste into your reply. One path prints one line; several
paths print one link that opens them together, then each path on its own line.
Relative paths resolve against the current folder. Warnings go to stderr.
Inside Instrument, where INSTRUMENT_WORK is set, it prints only each absolute
path, one per line, with no link: the person is already in the app.

Options:
  --title <title>  Names the output, or for several the piece of work (default: the file name)
  --from <agent>   Names you as you would introduce yourself; used with several paths
  --group <name>   The tab group's name: what the work is for, never a site or
                   file name, the same on every link about it; Instrument
                   opens them all in the group with that name
  --project <name> The Instrument project a new tab group is in, by name,
                   where the person told you which. Without it, Instrument
                   picks the project with the folder this command ran in
  --left <value>   A tab on the left side of the tab group: a path, a web
                   page's URL, or an instrument:// address. Repeat for more
  --right <value>  A tab on the right side, as --left. Paths given without
                   either go where Instrument places them
  --links <where>  Where the link goes: app (instrument://) or web
                   (instrument.work/open). Without it, app when Instrument is
                   installed on this machine, else web. Pass web only when the
                   person said the reply is for someone else
  -h, --help       Display this message`;

// Agents reach the script through a symlinked skill folder, so the file it was
// invoked by is compared where it really leads.
if (
  import.meta.url === pathToFileURL(realpathOrSelf(process.argv[1] ?? "")).href
) {
  let parsed;
  try {
    parsed = parseArgs({
      allowPositionals: true,
      options: {
        title: { type: "string" },
        from: { type: "string" },
        group: { type: "string" },
        project: { type: "string" },
        left: { type: "string", multiple: true },
        right: { type: "string", multiple: true },
        links: { type: "string" },
        help: { type: "boolean", short: "h" },
      },
    });
  } catch (error) {
    console.error(error instanceof Error ? error.message : error);
    console.error(USAGE);
    process.exit(1);
  }
  const { values, positionals } = parsed;
  if (values.help) {
    console.log(USAGE);
    process.exit(0);
  }
  if (
    positionals.length === 0 &&
    !values.left?.length &&
    !values.right?.length
  ) {
    console.error(USAGE);
    process.exit(1);
  }
  try {
    const insideInstrument = Boolean(process.env.INSTRUMENT_WORK);
    let links: Links = "web";
    if (!insideInstrument) {
      const resolved = resolveLinks({ flag: values.links });
      links = resolved.links;
      if (resolved.warning) console.error(`warning: ${resolved.warning}`);
    }
    const { markdown, warnings } = buildReply({
      paths: positionals,
      left: values.left ?? [],
      right: values.right ?? [],
      title: values.title,
      from: values.from,
      group: values.group,
      project: values.project,
      links,
      workFolder: checkoutFolderOf(process.cwd()),
      insideInstrument,
    });
    for (const warning of warnings) console.error(`warning: ${warning}`);
    console.log(markdown);
  } catch (error) {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  }
}
