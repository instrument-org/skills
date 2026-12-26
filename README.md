<div align="center">
  <a href="https://instrument.work/?utm_source=github-readme&utm_content=skills">
    <img src=".github/assets/readme-banner.png" width="100%" alt="Instrument: AI for everyday work" />
  </a>
  <br />
  <br />
  <p>
    <a href="https://instrument.work/download?utm_source=github-readme&utm_content=skills"><img alt="Download for Mac, Windows and Linux" src="https://img.shields.io/badge/Download-Mac%20%C2%B7%20Windows%20%C2%B7%20Linux-0e7869?style=for-the-badge&labelColor=0a4a42&color=0e7869" /></a>
    <a href="https://instrument.work/discord?utm_source=github-readme&utm_content=skills"><img alt="Discord" src="https://img.shields.io/badge/Discord-Join-0e7869?style=for-the-badge&labelColor=0a4a42&color=0e7869&logo=discord&logoColor=white" /></a>
    <a href="LICENSE"><img alt="Apache 2.0 license" src="https://img.shields.io/badge/License-Apache%202.0-0e7869?style=for-the-badge&labelColor=0a4a42&color=0e7869" /></a>
  </p>
  <p>
    <a href="https://instrument.work/?utm_source=github-readme&utm_content=skills">Website</a> ·
    <a href="https://instrument.work/pages?utm_source=github-readme&utm_content=skills">Instrument Pages</a> ·
    <a href="https://github.com/instrument-org/instrument">App repository</a> ·
    <a href="https://instrument.work/discord?utm_source=github-readme&utm_content=skills">Discord</a>
  </p>
</div>

## The skills inside Instrument

[Instrument](https://instrument.work/?utm_source=github-readme&utm_content=skills) is an AI workspace for everyday work: a desktop app for Mac, Windows and Linux that puts your ChatGPT, Claude or Grok subscription to use in hundreds of apps, and keeps every chat and memory as plain files on your computer.

This repository holds the skills its agent reads when it needs to do something well: make a page, edit a Word file, fill a PDF form, read a barcode. Instrument ships every one of them. Each is a plain [Agent Skill](https://agentskills.io), a folder with a `SKILL.md`, so Claude Code, Codex and any other agent that reads skills can use them too, with or without Instrument installed.

## Start here

### [Instrument Pages](skills/instrument-page)

Turns a long or visual answer into one self-contained web page you can open, print or share: a plan, a comparison, a pick, steps, a timeline, figures, a map, a board or a small tool. The page leads with the point, is checked at desktop and phone sizes, and shares at its own `instrument.page` link.

```bash
npx skills add https://instrument.work
```

### [Open in Instrument](skills/open-in-instrument)

Gives every file an agent hands you a link that opens it in Instrument in one click: pages, Markdown, images, video, PDFs, Office files, data and whole folders. When the app isn't installed, the link's page offers the path to copy instead.

```bash
npx skills add instrument-org/skills --skill open-in-instrument
```

## Every skill

Install any of them the same way: `npx skills add instrument-org/skills --skill <name>`.

### Pages and drawings

| Skill                                           | What it does                                                                                                               |
| ----------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| [instrument-page](skills/instrument-page)       | Makes a checked, shareable page from a long or visual answer, with kits for maps, playgrounds, storyboards and whiteboards |
| [guide-page](skills/guide-page)                 | Makes a guide someone else can follow, where each step's button writes the request for their own agent                     |
| [wireframe](skills/wireframe)                   | Draws product screens as true-size frames across states, or one live prototype screen to click through                     |
| [excalidraw](skills/excalidraw)                 | Writes and edits `.excalidraw` whiteboards you can rearrange yourself                                                      |
| [open-in-instrument](skills/open-in-instrument) | Links each output so it opens in Instrument in one click                                                                   |

### Documents

| Skill                                               | What it does                                                                               |
| --------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| [docx](skills/docx)                                 | Reads, creates and edits Word documents, including templates, tracked changes and comments |
| [pdf](skills/pdf)                                   | Designs PDFs in HTML, extracts text and tables, merges, splits, fills forms and watermarks |
| [powerpoint](skills/powerpoint)                     | Reads, creates and edits PowerPoint decks, including decks built from templates            |
| [spreadsheet](skills/spreadsheet)                   | Reads, creates, edits and analyzes Excel, Numbers, CSV, TSV and Parquet files              |
| [document-to-markdown](skills/document-to-markdown) | Converts PDF, Word, PowerPoint, Excel and data files to Markdown for reading and search    |

### Media and files

| Skill                                   | What it does                                                                                                                                           |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| [sharp-images](skills/sharp-images)     | Resizes, crops, converts, compresses and edits images                                                                                                  |
| [local-ml](skills/local-ml)             | Runs AI models on your computer with no API key: background removal, photo enlarging, object detection, transcription, text-to-speech, text embeddings |
| [media-download](skills/media-download) | Downloads video, audio, captions and metadata from links with yt-dlp                                                                                   |
| [color](skills/color)                   | Builds palettes, shade scales, light and dark themes and chart colors, and checks contrast                                                             |
| [barcodes](skills/barcodes)             | Reads barcodes and QR codes from images and makes printable ones                                                                                       |
| [zip](skills/zip)                       | Creates, extracts and lists zip archives                                                                                                               |

### Site guides

[`sites/`](sites) holds a skill for each website the agent should know well, such as [amazon](sites/amazon): which addresses go straight to a page, what each page shows, and which steps charge you or send something for you. Instrument points its agent to a guide when its browser lands on that site.

## Using a skill outside Instrument

`npx skills add` copies a skill's files and installs none of its packages; these commands do. `<skill>` is the folder it made, such as `.claude/skills/pdf`. Adding the skill again empties that folder, packages included.

**Python skills** (color, docx, document-to-markdown, local-ml, pdf, powerpoint, spreadsheet) need [uv](https://docs.astral.sh/uv/), which downloads Python and the locked packages the first time. Your own Python runs in the same environment with the same command.

```bash
uv run --project <skill> python <skill>/scripts/<script>.py --help
```

Each of local-ml's features is an extra, named in its `pyproject.toml`: `uv run --project <skill> --extra upscale python <skill>/scripts/upscale-image.py photo.jpg`. On a Mac they need Apple silicon and macOS 14 or newer.

**TypeScript skills** (barcodes, sharp-images, zip, and spreadsheet for Numbers files) need [Node.js](https://nodejs.org) 22.18 or newer. For spreadsheet, npm 12 also needs `--allow-remote=all`, since SheetJS publishes its package on its own site.

```bash
npm install --omit=dev --prefix <skill>
node <skill>/scripts/<script>.ts --help
```

guide-page, instrument-page, open-in-instrument and wireframe need Node.js and nothing installed.

**Programs** that Instrument provides as commands, and some skills call:

- `darkline` reads, draws and edits PDFs, for pdf, for PDFs in document-to-markdown, and to look at pages in docx and powerpoint. Put the file for your computer from its [releases](https://github.com/anomalyco/darkline/releases) in a folder on your `PATH`. On an Apple silicon Mac:

  ```bash
  mkdir -p ~/.local/bin && curl -fsSL https://github.com/anomalyco/darkline/releases/download/v1.6.1/darkline-1.6.1-darwin-arm64.tar.gz | tar -xz -C ~/.local/bin darkline
  ```

- `agent-browser` opens and prints pages. It takes a page on your computer by its full `file://` address: `npm install -g agent-browser && agent-browser install`.
- `office` is Instrument's own, over [LibreOffice](https://www.libreoffice.org/download/). With LibreOffice installed, `soffice --headless --convert-to pdf --outdir <folder> <file>` does the converting, to `docx`, `xlsx` or `pptx` as well.
- `ffmpeg` and `yt-dlp`, for media, come from [FFmpeg](https://ffmpeg.org/download.html) and [yt-dlp](https://github.com/yt-dlp/yt-dlp#installation).

## Contributing

[AGENTS.md](AGENTS.md) covers how a skill is built, tested and landed, and [docs/](docs/README.md) records the decisions behind them. Questions and ideas are welcome in the [Instrument Discord](https://instrument.work/discord?utm_source=github-readme&utm_content=skills) or the app's [discussions](https://github.com/instrument-org/instrument/discussions).

## License

The skills are open source under the [Apache 2.0 license](LICENSE).
