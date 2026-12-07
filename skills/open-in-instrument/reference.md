# Script reference

Complete command-line usage for the scripts indexed in `SKILL.md`.

## `open-in-instrument-link.ts` Print the reply line that links outputs to Instrument: one line per output, or one link for several outputs of the same piece of work

Exports:

- `appInstalled({ platform, home, env, exists, listDir, readFile, }: { platform: NodeJS.Platform; home: string; env: Readonly<Record<string, string | undefined>>; exists: (file: string) => boolean; listDir: (dir: string) => string[]; readFile: (file: string) => string; }): boolean`
- `buildReply({ paths, left, right, title, from, group, project, links, insideInstrument, cwd, workFolder, home, platform, stat, tempRoots, }: { paths: readonly string[]; left?: readonly string[]; right?: readonly string[]; title?: string; from?: string; group?: string; project?: string; links?: Links; insideInstrument?: boolean; cwd?: string; workFolder?: string; home?: string; platform?: NodeJS.Platform; stat?: (absolutePath: string) => Kind; tempRoots?: readonly string[]; }): { markdown: string; warnings: string[]; }`
- `checkoutFolderOf(cwd: string): string`
- `installPaths({ platform, home, env, }: { platform: NodeJS.Platform; home: string; env: Readonly<Record<string, string | undefined>>; }): string[]`
- `resolveLinks({ flag, env, platform, home, exists, listDir, readFile, }: { flag?: string; env?: Readonly<Record<string, string | undefined>>; platform?: NodeJS.Platform; home?: string; exists?: (file: string) => boolean; listDir?: (dir: string) => string[]; readFile?: (file: string) => string; }): { links: Links; warning?: string; }`

```text
open-in-instrument-link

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
  -h, --help       Display this message
```

> [!NOTE]
> Prints Markdown to stdout and warnings to stderr; inside Instrument, where INSTRUMENT_WORK is set, prints only each absolute path, one per line. It reads only whether each path exists and is a folder, and whether Instrument is installed where its installer puts it, and opens nothing.
