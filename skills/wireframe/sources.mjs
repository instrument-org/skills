// Says where a built page comes from, in a comment near the top of its head, so
// whoever opens the page to change it, a person or an agent, changes its
// sources and builds again. A change made in the built page itself works in the
// browser, so nothing warns about it, and the next build drops it. A project's
// own kit build calls this too, the way it calls repo.mjs.
import os from "node:os";
import path from "node:path";

const home = os.homedir();
const MARK = "<!-- Built page:";

/** A path under the home folder as ~/…, the way a person would type it. */
const tilde = (/** @type {string} */ p) =>
  p === home || p.startsWith(home + path.sep) ? `~${p.slice(home.length)}` : p;

/** One shell word: as it is when it needs no quotes, else single-quoted (and then without ~, which quotes keep from expanding). */
const word = (/** @type {string} */ abs) => {
  const short = tilde(abs);
  if (/^[\w@%+=:,./~-]+$/.test(short)) return short;
  return `'${abs.replace(/'/g, `'\\''`)}'`;
};

/**
 * The command that is building this page, from `argv`, with each argument that
 * is not a flag made an absolute path, so it runs again from any folder.
 * @param {string[]} [argv]
 * @param {string} [cwd]
 */
export function buildCommand(argv = process.argv, cwd = process.cwd()) {
  const [, script = "", ...args] = argv;
  const words = [script, ...args].map((a) =>
    a.startsWith("-") ? a : word(path.resolve(cwd, a)),
  );
  return ["node", ...words].join(" ");
}

/**
 * Puts the comment naming `sources` and `command` after the page's
 * `instrument:idea` and `instrument:repo` metas. Leaves a page that already
 * has one as it is.
 * @param {string} html
 * @param {{ sources: string[], command: string, cwd?: string }} from
 */
export function tagSources(html, { sources, command, cwd = process.cwd() }) {
  if (!sources.length || html.includes(MARK)) return html;
  // A path or command holding --> would end the comment early.
  const safe = (/** @type {string} */ s) => s.replace(/-->/g, "- ->");
  const note = (/** @type {string} */ indent) =>
    [
      `${indent}${MARK} don't edit this file. It is generated from`,
      ...sources.map(
        (s) => `${indent}       ${safe(tilde(path.resolve(cwd, s)))}`,
      ),
      `${indent}     Change those and build again with`,
      `${indent}       ${safe(command)}`,
      `${indent}     A change made here is lost at the next build. -->`,
    ].join("\n");
  const meta =
    /^([ \t]*)<meta name="instrument:repo"[^>]*>$/m.exec(html) ??
    /^([ \t]*)<meta name="instrument:idea"[^>]*>$/m.exec(html);
  if (meta) {
    const end = meta.index + meta[0].length;
    return `${html.slice(0, end)}\n${note(meta[1] ?? "")}${html.slice(end)}`;
  }
  return html.replace(/<head>/, (h) => `${h}\n${note("    ")}`);
}
