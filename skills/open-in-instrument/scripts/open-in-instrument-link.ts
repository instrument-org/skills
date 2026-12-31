/**
 * Print the reply line that links outputs to Instrument: one line per output, or one link for several outputs of the same piece of work
 * @note Prints Markdown to stdout and warnings to stderr; inside Instrument, where INSTRUMENT_WORK is set, prints only each absolute path, one per line. It reads only whether each path exists and is a folder, and opens nothing.
 */
import { readFileSync, realpathSync, statSync } from "node:fs";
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
const INSIDE_INSTRUMENT_CHAT =
  "This chat is in Instrument, so there is no link to give. Suggest the words in your reply.";
const INSIDE_INSTRUMENT =
  "This chat is in Instrument, so there is no link to give. Name the path in your reply, with no link line.";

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
    realpath,
    stat,
    tempRoots,
  }: {
    cwd: string;
    home: string;
    platform: NodeJS.Platform;
    realpath: (absolutePath: string) => string;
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
  const fromHomeOf = (target: string) =>
    homeRoot && under(target, homeRoot)
      ? target.slice(homeRoot.length)
      : undefined;
  const shownFromHome = fromHomeOf(full);
  const display = shownFromHome === undefined ? full : "~" + shownFromHome;

  // A file reached through a link into iCloud Drive (`~/wireframes` leading
  // to `~/Library/Mobile Documents/com~apple~CloudDocs/…`) is linked at the
  // path it really has, which is the same on each of the person's Macs
  // whether or not the link is there, and which an iPhone can find in its
  // own iCloud Drive. The reply still shows the path as written.
  const real = platform === "darwin" && kind ? realpath(absolute) : absolute;
  const linked =
    real !== absolute &&
    homeRoot &&
    under(real, p.join(homeRoot, "Library", "Mobile Documents"))
      ? kind === "folder" && !real.endsWith(p.sep)
        ? real + p.sep
        : real
      : full;
  const fromHome = fromHomeOf(linked);

  // The link's form of the path: forward slashes, and on Windows the drive leads: /C:/Users/Sam.
  const slashed = win ? linked.replaceAll("\\", "/") : linked;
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
 * An output as one value of a website link, the same as an app link's, which
 * the website hands to the app as it is.
 */
const webValue = appValue;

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
  realpath = realpathOrSelf,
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
  /** Where a path really leads, links followed. */
  realpath?: (absolutePath: string) => string;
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
            ...resolveOutput(input, {
              cwd,
              home,
              platform,
              realpath,
              stat,
              tempRoots,
            }),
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
      warnings: [...warnings, INSIDE_INSTRUMENT],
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
    realpath: (absolutePath) => absolutePath,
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
      // A path from home is written as the app reads it, `~/…`, with no slash before it.
      link =
        OPEN_URL +
        (only.appSlashPath.startsWith("~")
          ? only.appPath.slice(1)
          : only.linkPath);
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

/** The most a new chat's words may run to; past it Instrument opens nothing. */
const LONGEST_CHAT = 2000;

/** How much of a new chat's words the line shows before it shortens them. */
const SHOWN_CHAT = 80;

/**
 * The line that starts a new chat in Instrument with `words` typed and not
 * sent: through the website's open page, which shows the words before it
 * hands them over, or straight into the app. Inside Instrument, where the
 * person is already in the app, only the words.
 */
export function buildChatReply({
  words,
  title,
  links = "web",
  insideInstrument = false,
}: {
  words: string;
  title?: string;
  links?: Links;
  insideInstrument?: boolean;
}): { markdown: string; warnings: string[] } {
  const text = words.trim();
  if (!text) throw new Error("Give the words the chat starts with.");
  const warnings =
    text.length > LONGEST_CHAT
      ? [
          `The words are ${text.length} characters, and Instrument opens no chat from a link past ${LONGEST_CHAT}. Shorten them.`,
        ]
      : [];
  if (insideInstrument) {
    return { markdown: text, warnings: [...warnings, INSIDE_INSTRUMENT_CHAT] };
  }
  // Listed in the desktop app repository's links-sent-to-the-app.test.ts,
  // as every app link shape this script builds is.
  const link =
    links === "app"
      ? `${APP_PROTOCOL}://new?text=${encode(text)}`
      : `${OPEN_URL}new?text=${encode(text)}`;
  const oneLine = text.replaceAll(/\s+/g, " ");
  const shown =
    oneLine.length > SHOWN_CHAT
      ? `${oneLine.slice(0, SHOWN_CHAT - 1).trimEnd()}…`
      : oneLine;
  const heading = title?.trim() || "New chat";
  return {
    markdown: `**${escapeMarkdown(heading)}** · “${escapeMarkdown(shown)}” · [${LABEL}](${link})`,
    warnings,
  };
}

/**
 * Where links go: as --links says when it was given, else through the website,
 * which hands the link to the app when it is installed. Many terminals and chat
 * apps open only web links, so an instrument:// link is opt-in.
 * A --links value that is neither app nor web counts as the website, with a warning.
 */
export function resolveLinks({ flag }: { flag?: string }): {
  links: Links;
  warning?: string;
} {
  const value = flag?.trim().toLowerCase();
  if (value === "app" || value === "web") return { links: value };
  if (value) {
    return {
      links: "web",
      warning: `--links says ${JSON.stringify(value)}, which is neither app nor web, so links go through the website.`,
    };
  }
  return { links: "web" };
}

const USAGE = `open-in-instrument-link

Usage:
  $ node open-in-instrument-link.ts <path> [--title <title>] [--group <work>] [--project <project>]
  $ node open-in-instrument-link.ts <path> <path>... --title <work> [--from <agent>] [--group <work>]
  $ node open-in-instrument-link.ts --left <path or URL> --right <path or URL>... --title <work> [--group <work>]
  $ node open-in-instrument-link.ts --chat <words> [--title <title>]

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
  --chat <words>   Link a new chat in Instrument with these words typed and
                   not sent, in place of paths. --title names it
  --links <where>  Where the link goes: web (instrument.work/open, the
                   default) or app (instrument://). Pass app only when the
                   person's instructions ask for app links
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
        chat: { type: "string" },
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
  const namesTabs =
    positionals.length > 0 ||
    Boolean(values.left?.length) ||
    Boolean(values.right?.length);
  if (values.chat !== undefined && namesTabs) {
    console.error(
      "--chat starts a chat and takes no paths. Link the outputs with one command and the chat with another.",
    );
    process.exit(1);
  }
  if (values.chat === undefined && !namesTabs) {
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
    const { markdown, warnings } =
      values.chat !== undefined
        ? buildChatReply({
            words: values.chat,
            title: values.title,
            links,
            insideInstrument,
          })
        : buildReply({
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
