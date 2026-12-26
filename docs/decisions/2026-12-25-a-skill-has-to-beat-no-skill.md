# A skill has to beat no skill

Status: accepted, 2026-12-25.

## Context

Skills were added when a job seemed to need one, and none was ever compared with an agent left alone. Running the same jobs in the app with a skill, with an earlier version of it and with no skill at all showed that the difference is rarely where the text was longest:

- **An agent already does most small jobs.** Zipping a folder, opening a locked archive, making and reading barcodes, resizing photos and checking contrast came out right without a skill, and the skills for them often never loaded.
- **What it gets wrong, it gets wrong the same way every time and says it is fine.** It converts a phone's photo and drops the color profile, so the photo dulls. It picks chart colors by eye and calls them safe for color-blind readers. It turns a Word file into Markdown and loses the footnote. It whitens the wall in a passport photo when asked, which passport offices refuse.
- **A skill can do harm.** The cutout guidance sent an agent to a model too big for most computers, which was killed, while agents with no skill drew the missing outline by hand and finished.
- **Text that teaches a library adds little.** Cutting the Word, Excel and PDF skills by about half, and the PowerPoint one by a tenth, changed no check. But a model judging blind liked the shorter text's budgets and decks less than those made with no skill. Functions that lay out a slide, and a few lines on where a budget's inputs, result and chart go, turned that around.

## Decision

- A skill stays when agents without it fail the same check in most runs, or when it holds a fact, a measurement or a tool they cannot work out. It goes when they do as well without it.
- `zip`, `barcodes` and `sharp-images` are gone. `images` is one skill for pictures, built around the color profile, with the few calls for barcodes in it.
- The Office and PDF skills are short: a table for choosing, the exact commands, the mistakes that stay silent, and one check to run. Slides and Word documents are laid out by functions a program imports, and a workbook by a few lines of advice, because those are what won.
- `wireframe` and `excalidraw` stay, though most chats never load them. Without the first, an agent makes one phone to click through where every screen was wanted side by side. Without the second, it writes a web page of its own where a board was asked for.
- docx, pdf, powerpoint and spreadsheet stay apart. Agents picked the right one every time, and one skill for all four would load four times the text for a job on one file.
- A script measures what an agent would judge by eye: colors against color-blind vision, a cutout against the photo, a redline against the original.

## Options weighed

- **One Office skill, or one skill that routes to the rest.** Choosing was never the problem, and the list of descriptions costs far less than loading a wrong body.
- **More skills, to match what other assistants ship.** Jobs no skill covers, such as minutes from a recording, a shift schedule or a board update, came out right in about nine checks of ten. The one check that failed in most runs, a changed footnote in a lease sent back unmarked, went into docx as `compare.py`.
- **Skills for connected apps, lookups and shopping.** Ten such jobs, three runs each, went wrong the same way every time in one: reading Slack, the agent took the first page of a channel for all of it. That is true of any service that answers in pages, so the app says it with the answer rather than a skill saying it beforehand. The services were stand-ins on one computer, so this says nothing about the quirks of the real ones, and Amazon turned the test browser away.
- **Judging a skill by how often it loads.** A better description made a skill load more often with no better result, and one person's chats say little about another's.

## Limits

These rules come from runs on Claude Haiku 5.5, the smallest model the app supports, on macOS. Windows lacks tools the runs had. A skill's claim is checked again when the app's smallest supported model changes.

Seven of the jobs were run again on two larger models, Claude Sonnet 5.6 (twice each way) and Claude Opus 5.6 (once each way):

- Without skills, both kept a phone photo's colors, chose chart colors that hold up for color-blind readers, cut out the whole subject and found the changed footnote in the lease. For those jobs a skill is there for the small model, though on the larger ones it still saved about a third of the time over the seven jobs.
- Asked for a whiteboard with no skill, one run of three wrote a web page instead of a board.
- Judged blind, the budgets made with the skill won every comparison. The decks did on Sonnet; on Opus the deck made with no skill won, since it worked out what the money comes to per ride and the other did not.
- Ten more Opus decks showed the skill was right to leave that out. The money was for a year and the rides for six months, and the skill says not to compare the two: none of three decks made with it put the figure in front of the council, and two of three made without it did. Where the cost and the count both covered six months, every deck showed the cost per visit, with the skill or without. The decks with the skill took 65 to 90 seconds and the others 101 to 188. They also look much alike, since they share its slide layouts.
