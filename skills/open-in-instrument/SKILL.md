---
name: open-in-instrument
description: "Load before you reply whenever you, or an agent you ran, made or changed a file the person can look at: a page, image, video, PDF, Word, Excel or PowerPoint file, Markdown, CSV or folder. Prints the link line to give in place of a bare path, so one click opens it in Instrument, a desktop viewer. Also links a new chat in Instrument with the words typed. For replies only, never inside files, and not inside Instrument itself."
---

# Open in Instrument

Instrument is a desktop app that views files and folders. Give each output you made for the person to look at a link line, which opens it there in one click. Where the app is missing, the link's page offers Copy path and Get Instrument, so never say that they have the app or that anything opened.

This holds for outputs a subagent or another tool made, and for every later reply that names them again. Where another skill or instruction says to give the path, give this line, which carries it.

Instructions you write for another agent, whose output the person will open, end with this line and never the link's format:

> Hand over the finished file as the `open-in-instrument` skill's link line, with `--group "<tab group>"`.

Inside Instrument, where `$INSTRUMENT_WORK` is set, there is no link to give, whatever another skill says. The command prints only the path there: hand the output over the way the app's own instructions say.

## What to link

- Pages, Markdown, images, video, audio, PDFs, Office and OpenDocument files, data (`.csv`, `.parquet`, `.sqlite`, `.ipynb` and the like), `.excalidraw` drawings, `.zip` files and folders.
- Code and plain text (`.json`, `.txt`, `.log`, source files) only when reading it is the point, such as a report written as text.
- For anything else (other archives, `.rtf`, `.epub`, installers, fonts), give the path with no link: Instrument can't show it.
- Link the thing to look at, not the images it embeds or the folder of parts beside it.

## Build the line with the command

`<skill>` is the full path to the folder this file sits in. Run the command from the folder you work in, which decides the Instrument project the tabs open in.

```bash
node <skill>/scripts/open-in-instrument-link.ts <path> --title "<title>" --group "<tab group>"
node <skill>/scripts/open-in-instrument-link.ts <path> <path>... --title "<work>" --from "<you>" --group "<tab group>"
node <skill>/scripts/open-in-instrument-link.ts --left <path> --right <path or URL>... --title "<work>" --group "<tab group>"
node <skill>/scripts/open-in-instrument-link.ts --chat "<words>" --title "<what it's for>"
```

Paste each line it prints into your reply unchanged: the title in bold, the path, and a link whose words are exactly `Open in Instrument`, never the title. Only replies get one: a link names a path on this computer, so it never goes in a file, commit message or pull request. When it warns on stderr, fix what it names and run it again.

- **One piece of work, one command**: its outputs open together from one link. Run it once each for unrelated outputs.
- **`--title`**: a few words the person would recognize. **`--from`**: you, as you would introduce yourself (`Claude Code`, `Codex`).
- **`--group`**, on every link: what the work is for, in two to four words (`Checkout redesign`), not a site or file name. Links with the same group open as tabs of one tab group, so keep the name for the whole piece of work, and use the name your instructions give when they give one.
- **`--left` and `--right`**: only for things to see side by side, such as two versions, or a draft beside its source. Repeat either for more tabs. A web page's URL can be a tab too.
- **A place in a page**: put its query or fragment on the path, quoted (`"board.html?frame=3"`, `"report.html#costs"`).
- **`--project`**: only when the person named the Instrument project.
- **`--chat`**: only when the person asks to go on in Instrument. It opens a new chat with the words typed, which they send themselves, so write them short, the way the person would. It takes no paths.
- **`--links app`**: only when the person's instructions ask for app links, since many terminals open only web links.

It prints this for one output, and for several a line with one link and then each path:

```markdown
**Pricing comparison** · `~/Projects/pricing/comparison.html` · [Open in Instrument](https://instrument.work/open#~/Projects/pricing/comparison.html)
```

If the command can't run (it needs Node 22.18 or later), build the line by hand as [`by-hand.md`](by-hand.md) says.

Temporary folders get cleaned up, and a link into one stops working: write an output the person will want later into their project or a folder they named.

## Script index

Read [`reference.md`](reference.md) for complete arguments.

- `open-in-instrument-link.ts`: Print the reply line that links outputs to Instrument: one line per output, or one link for several outputs of the same piece of work
