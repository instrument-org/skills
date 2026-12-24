<div align="center">
  <a href="https://instrument.work/?utm_source=github-readme&utm_content=skills">
    <img src=".github/assets/readme-banner.png" width="100%" alt="Instrument: AI for everyday work" />
  </a>
  <br />
  <br />
  <p>
    <a href="https://instrument.work/download?utm_source=github-readme&utm_content=skills"><img alt="Download for Mac, Windows and Linux" src="https://img.shields.io/badge/Download-Mac%20%C2%B7%20Windows%20%C2%B7%20Linux-0e7869?style=for-the-badge&labelColor=0a4a42&color=0e7869" /></a>
    <a href="https://instrument.work/discord"><img alt="Discord" src="https://img.shields.io/badge/Discord-Join-0e7869?style=for-the-badge&labelColor=0a4a42&color=0e7869&logo=discord&logoColor=white" /></a>
    <a href="LICENSE"><img alt="Apache 2.0 license" src="https://img.shields.io/badge/License-Apache%202.0-0e7869?style=for-the-badge&labelColor=0a4a42&color=0e7869" /></a>
  </p>
  <p>
    <a href="https://instrument.work/?utm_source=github-readme&utm_content=skills">Website</a> ·
    <a href="https://instrument.work/pages?utm_source=github-readme&utm_content=skills">Instrument Pages</a> ·
    <a href="https://github.com/instrument-org/instrument">App repository</a> ·
    <a href="https://instrument.work/discord">Discord</a>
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
| [markdown](skills/markdown)                         | Converts HTML pages and fragments to Markdown                                              |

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

A skill's scripts run from its own folder. TypeScript skills list their packages in `package.json`, and Python skills in `pyproject.toml` with a committed `uv.lock`, so `uv run --project <skill>` gives a script what it needs. Instrument provides Node.js and Python itself; elsewhere, install Node.js and [uv](https://docs.astral.sh/uv/).

## Contributing

[AGENTS.md](AGENTS.md) covers how a skill is built, tested and landed, and [docs/](docs/README.md) records the decisions behind them. Questions and ideas are welcome in the [Instrument Discord](https://instrument.work/discord) or the app's [discussions](https://github.com/instrument-org/instrument/discussions).

## License

The skills are open source under the [Apache 2.0 license](LICENSE).
