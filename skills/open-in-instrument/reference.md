# Script reference

Complete command-line usage for the scripts indexed in `SKILL.md`.

## `open-in-instrument-link.ts` Print the reply line that links outputs to Instrument: one line per output, or one link for several outputs of the same piece of work

Exports:

- `buildChatReply({ words, title, links, insideInstrument, }: { words: string; title?: string; links?: Links; insideInstrument?: boolean; }): { markdown: string; warnings: string[]; }`
- `buildReply({ paths, left, right, title, from, group, project, links, insideInstrument, cwd, workFolder, home, platform, realpath, stat, tempRoots, }: { paths: readonly string[]; left?: readonly string[]; right?: readonly string[]; title?: string; from?: string; group?: string; project?: string; links?: Links; insideInstrument?: boolean; cwd?: string; workFolder?: string; home?: string; platform?: NodeJS.Platform; realpath?: (absolutePath: string) => string; stat?: (absolutePath: string) => Kind; tempRoots?: readonly string[]; }): { markdown: string; warnings: string[]; }`
- `checkoutFolderOf(cwd: string): string`
- `resolveLinks({ flag }: { flag?: string; }): { links: Links; warning?: string; }`

```text
open-in-instrument-link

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
  -h, --help       Display this message
```

> [!NOTE]
> Prints Markdown to stdout and warnings to stderr; inside Instrument, where INSTRUMENT_WORK is set, prints only each absolute path, one per line. It reads only whether each path exists and is a folder, and opens nothing.
