---
name: open-in-instrument
description: "Use whenever your reply names something you, or an agent you ran, made or changed on the person's computer: an HTML page, folder, image, video, Markdown, PDF or other file. Gives each one a link line in place of a bare path, so one click opens it in Instrument, a desktop viewer, through a web page that still helps when the app is not installed. Also links a new chat in Instrument with the words typed, when the person wants to go on with something there. In replies only, never inside files, and not inside Instrument itself."
---

# Open in Instrument

Instrument is a desktop app that views the kinds of file listed under What Instrument opens, and folders. When you made something of those kinds for the person to look at, give each output a link that opens it there in one click. The link goes to a page on instrument.work that hands the path to the app if it is there and offers Copy path and Get Instrument if not. So the link is right either way, and you never need to know whether the person has the app. Don't tell them they have it, or that anything opened: you can't know either.

This holds for outputs a subagent or another tool made that you pass on, and for every later reply that names them again. When you hand another agent work it will link, name this skill in its instructions and never a link's format: an agent given a format builds links from it by hand and skips the command. Outside Instrument, when another skill or instruction says to give or return the path, give it as this line: the line carries the path.

Inside Instrument, where `$INSTRUMENT_WORK` is set, the person is already in the app and its chat opens a file you name: hand the output over the way the app's own instructions say, with no link line, even when another skill says to use this one. There the command prints only each absolute path.

`<skill>` below is the full path to this skill's folder: `$INSTRUMENT_SKILL_DIR` inside Instrument, and the folder this file sits in anywhere else. Run the command from your work folder.

## What Instrument opens

Link only these. For any other file, give the path with no link: the app would show only a card with the file's icon, its facts and a button to open it in another app, which is worse than no link.

- Pages: `.html`, `.htm`
- Markdown: `.md`, `.markdown`, `.mdx`, `.mdown`, `.mkd`
- Images: `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.avif`, `.svg`, `.heic`, `.heif`, `.bmp`, `.tif`, `.tiff`, `.ico`
- Video: `.mp4`, `.m4v`, `.mov`, `.webm`, `.ogv`
- Audio: `.mp3`, `.m4a`, `.aac`, `.wav`, `.flac`, `.ogg`, `.oga`, `.opus`
- PDF: `.pdf`, and Illustrator `.ai` saved PDF-compatible
- Office: `.docx`, `.docm`, `.doc`, `.dotx`, `.dotm`, `.dot`, `.xlsx`, `.xlsm`, `.xls`, `.xlsb`, `.xltx`, `.xltm`, `.xlt`, `.pptx`, `.pptm`, `.ppt`, `.ppsx`, `.ppsm`, `.pps`, `.potx`, `.potm`, `.pot`
- OpenDocument, view only and less faithful than Office files: `.odt`, `.ott`, `.fodt`, `.odp`, `.otp`, `.fodp`, `.odg`, `.otg`, `.fodg`
- Data: `.csv`, `.tsv`, `.jsonl`, `.ndjson`, `.parquet`, `.sqlite`, `.sqlite3`, `.db`, `.ipynb`
- Drawings: `.excalidraw`
- Folders: a folder of outputs opens as a browsable listing with thumbnails
- Code and plain text, `.json`, `.txt`, `.log` and source files, open as highlighted text. Link one only when reading it is the point, such as a report written as text.

Shown as a preview image only, not the document: Apple `.pages`, `.numbers` and `.key`, and Photoshop `.psd` on macOS and Windows (on Linux, `.psd` gets the card). A `.zip` opens as a listing of its members. Other archives, `.rtf` and `.epub` do not open.

## Build the line with the command

```bash
node <skill>/scripts/open-in-instrument-link.ts <path> --title "<title>" --group "<group name>" [--project "<project>"]
node <skill>/scripts/open-in-instrument-link.ts <path> <path>... --title "<work>" --from "<you>" --group "<group name>"
node <skill>/scripts/open-in-instrument-link.ts --left <path> --right <path or URL>... --title "<work>" --group "<group name>"
```

Paste what it prints into your reply as it is. It resolves relative paths against the current folder and `~` to the home folder, writes Windows paths in the link's form, ends a folder with a slash, and shows a path under the home folder as `~/…`. The link keeps that `~`, so it opens on each of the person's computers whatever their user name there. A path through a symlink into iCloud Drive is linked where it really is, the same on every Mac and on an iPhone. On stderr it warns about a path that does not exist or sits in a temporary folder, a link of more than the 20 tabs the app opens from one link, and a group name longer than the 80 characters the app takes: fix what it names, then run it again.

- One output: one line. `--title` names it in a few words the person would recognize; without it, the file name.
- Several outputs from one piece of work: one command, one link that opens them together. `--title` names the work and is required; `--from` names you as you would introduce yourself (`Claude Code`, `Codex`).
- `--group` is the name of the tab group the output belongs in: what the work is for, in two to four words the person would recognize (`Checkout redesign`, `Best running shoes`), never what the output already shows, such as a site (`Amazon.com`) or a file's name. Instrument opens every link with the same group name as tabs of one tab group, the name shown under the group's title, so each new version lands beside the last instead of in a group of its own; a group the person named by hand catches links with its name too. Pass it on every link, with the same name on every later link about that work in this conversation, and a new name only when the work changes. When your instructions name the group, use that name as given. When you hand another agent work it will link, name the group in its instructions.
- Every link carries the folder the command ran in, and Instrument puts a tab group the link makes in the project that has that folder among its folders, so run the command from the folder you work in. `--project` names the Instrument project instead, by its name: pass it only when the person told you which project the work belongs in.
- Things the person will want side by side, such as a draft beside the sources it draws on or two versions to compare: `--left` and `--right` put each on that side of the one tab group the link opens. Repeat either for more tabs. Use them only when the side matters; paths given without them go where Instrument places them.
- A web page's URL can be a tab too, with or without a side, such as the live site beside a draft of its redesign.
- A page opens at a place in it when the path carries the query or fragment the page reads, such as a wireframe's frame (`board.html?frame=3`) or a heading's id (`report.html#costs`): quote it so the shell keeps the `?` and `#`. Both link forms carry the place; on the website, the person clicks Open in Instrument to go on.
- Unrelated outputs: run the command once per output.
- Link the thing to look at, not its supporting files: the page, not the images it embeds or the folder of parts beside it.

## The line

One output:

```markdown
**Pricing comparison** · `~/Projects/pricing/comparison.html` · [Open in Instrument](https://instrument.work/open#~/Projects/pricing/comparison.html)
```

Several outputs from one piece of work:

```markdown
**Onboarding emails** · 2 files · [Open in Instrument](https://instrument.work/open#title=Onboarding%20emails&from=Codex&f=~%2FProjects%2Femails%2Fwelcome.html&f=~%2FProjects%2Femails%2Fimages%2F)

- `~/Projects/emails/welcome.html`
- `~/Projects/emails/images/`
```

The link's words are always exactly `Open in Instrument`. Never link the title or any other words to Instrument, and add no emoji.

## Start a chat in Instrument

When the person wants to go on with something in Instrument, such as having it set up the apps on their computer or carry on a piece of work there, give them a link that opens a new chat with the words typed. Instrument never sends it: they read the words, change them if they like, and press Send.

```bash
node <skill>/scripts/open-in-instrument-link.ts --chat "<words>" --title "<what it's for>"
```

- Write the words the way the person would type them, short enough to read at a glance.
- Link a chat only when the person asks to continue in Instrument or asks for a next step to do there, never after every output.
- A chat link takes no paths: link the outputs with one command and the chat with another.
- Inside Instrument there is no link to give: suggest the words in your reply.

## Where the link goes

The command links through the website, which hands the link to Instrument when it is installed and otherwise offers Copy path and Get Instrument. Pass `--links app` to link straight into the app, as `instrument://`, only when the person's instructions ask for app links: many terminals and chat apps open only web links, so an `instrument://` link can do nothing when clicked.

## Write the link by hand only if the command can't run

The command needs Node 22.18 or later. Without it, build the same line yourself. Use the website form, which works whether or not the app is installed:

- One output: `https://instrument.work/open#` and then the absolute path with forward slashes, or under the home folder `~/` and the rest, each segment encoded with `encodeURIComponent`, plus `(` `)` `'` `!` `*` as `%28` `%29` `%27` `%21` `%2A` so the Markdown link holds. A space is `%20`, `#` is `%23`, `+` is `%2B`, `%` is `%25`. On Windows the drive leads: `/C:/Users/Sam/report.pdf`. A folder ends with `/`.
- Several: `https://instrument.work/open#title=<work>&from=<you>&group=<work>&f=<path>&f=<path>`, each value encoded whole the same way (so `/` is `%2F`), the paths in the order you list them. One output with a group takes this form too, with one `f`. `left=` and `right=` in place of `f=` put a tab on that side, and take a web page's URL as well as a path.
- A new chat: `https://instrument.work/open#new?text=<words>`, the words encoded whole the same way.

Never write `instrument://` by hand: the app reads only `path`, `left`, `right` and `group`, so the website form's `f` opens nothing there.

## Only in replies to the person

Write these links only in your replies in this conversation. Never put them in files you write (pages, docs, READMEs, commit messages, pull requests): a link names a path on this computer, which means nothing to anyone else.

## Keep outputs where they last

Temporary and scratch folders get cleaned up, and a link into one stops working. If the person will want an output later, write it into their project or a folder they named, and link that copy.

## Script index

Read [`reference.md`](reference.md) for complete arguments.

- `open-in-instrument-link.ts`: Print the reply line that links outputs to Instrument: one line per output, or one link for several outputs of the same piece of work
