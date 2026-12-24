---
name: skills-commit-message
description: Generate a git commit message matching the Instrument Skills registry's scope-first commit style. Use when the user asks for a commit message, wants to commit changes, or asks how to describe their changes. Knows the repo's scopes (skill names like instrument-page, wireframe, pdf, docx, plus sites/skills/dx/ci/docs) and real examples from the commit history.
---

# Commit Message

## Format

`scope: clear, concise description of what changed`

- **Scope:** the main area touched -- a skill name (`instrument-page`, `wireframe`, `open-in-instrument`, `pdf`, `docx`, `spreadsheet`), `sites` for site guides, `skills` for cross-cutting changes across multiple skills, or a workflow area (`dx`, `ci`, `docs`). Prioritize scope over type.
- **No conventional types.** Drop `feat:`/`fix:`/`refactor:`/`chore:` etc. Let the description imply the nature of the change.
- **Description:** lowercase, no period, under ~72 chars. Start with a concrete verb and name the skill or capability affected, then the observable behavior: `add Apple Numbers support`, `document screenshot locations`, `generate skill reference files`.
- **Standalone subject:** write a history label, not a sentence from the implementation story. Avoid starting with articles or pronouns; personification, metaphors, comparisons, and contrast clauses belong in the body. Prefer the skill behavior over an implementation detail unless that detail is the public contract.
- **Plain verbs, not `draw`:** history since mid-2026 uses `draw` for icons, layout, rendering, and content alike; don't copy it. Pick the verb for what changed:
  - An icon: `use <icon> for <thing>`, or `change <thing> icon to <icon>` for a swap: `use the starter's icon weight for wireframe cursors`.
  - How something looks or is laid out: `show <thing> as <form>`, or name the property: `show wireframe marks on an overlay`, `make frames true size`.
  - When or how it paints: `render`: `render a page from its first frame instead of holding it hidden`.
  - Where its content comes from: `build`, `read`, or `load` from a source: `build a wireframe page from shell.html and main.html`.
- **Check:** someone scanning `git log --oneline` should identify the skill and behavior without reading the diff or task. Rewrite the subject if they cannot.
- **Body:** use a body for context, rationale, follow-on detail, or edge cases an agent will need later. Keep that detail out of the subject.
- **Trailers:** a commit that makes a choice ends with decision trailers (below). Styling, copy, and mechanical commits carry none.

## Decision trailers

The final paragraph, one `Key: value` per line. Never wrap a value onto a second line: git then reads none of the block as trailers. Write only lines the session actually supports; skip any you would have to invent. When the session never weighed another way, the commit carries no `Rejected:`.

| Trailer                               | Records                                                                                                                                                                                                     |
| ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Rejected: <alternative> \| <reason>` | An alternative raised or tried in the session before the change was made, by the user or the agent. Never one thought up while writing the message. Repeatable.                                             |
| `Commits-to:`                         | A shape, contract, or invariant later code has to keep honoring.                                                                                                                                            |
| `Not-tested:`                         | What was not checked: never run by a real agent, not rendered in the consumer app, a known gap left open. Required when the change never ran where its behavior shows (a real agent run, the consumer app). |
| `Related: <sha>`                      | A commit this one reverses or extends.                                                                                                                                                                      |
| `Tested:`                             | Only a check beyond the unit suites: a real agent run, a rendered example, the skill installed in the consumer app. Never test counts.                                                                      |
| `Review: <file> <letter>` | A `docs/reviews/` finding this commit fixes, as `2026-10-21-last-day A`. The same commit sets that finding's `Status:` to fixed. |
| `Follow-up: <file>` | A `docs/follow-ups/` file whose check this commit collects evidence for. The same commit adds or updates that file. |
| `Report: <fingerprint>` | A problem report or feedback this commit fixes, as `feedback:hr7mi75dukkl`; `Report: <fingerprint> (partly)` for one it fixes in part, and `Related-report: <fingerprint>` for one it only touches. The reports worker reads it from `main` and resolves the report itself (`AGENTS.md`, Problem reports). |
| `Slack: <link>` | The Slack thread this commit was made for, when a teammate asked in Slack rather than in a report: the link to the thread's first message, as `https://<workspace>.slack.com/archives/C0123ABCD/p1730000000123456`. No issue needed. The reports worker replies once in that thread when the commit reaches `main`; never post there yourself (`AGENTS.md`, Problem reports). |

Every reason stands without the session. `Rejected: a second PDF engine | user dropped it` is chat history; `Rejected: a second PDF engine | pdfium already renders every page type the skill accepts` is a reason.

An illustrative commit:

```plaintext
pdf: fill form fields from a JSON map

<body>

Rejected: flatten the form after filling | users edit the filled PDF afterwards
Commits-to: field names in the map match the PDF's own names exactly
Tested: filled the three sample forms and opened them in Preview
Not-tested: XFA forms
```

## Examples

```plaintext
wireframe: list every frame by label and lines when a page is built
spreadsheet: add Apple Numbers support
skills: move to generated SKILL.md based on cac CLIs
dx: drop unsafe eslint --cache from editor settings
```

Use comma-separated scopes only when changes genuinely span two areas. A repo-wide change takes `dx`, `ci` or `docs`.

## What the message describes

- If conversation context describes recent work, use that as the primary signal -- don't let unrelated staged or unstaged changes dilute the subject.
- Otherwise, describe the changes this session made, and commit only those paths. Staged or unstaged changes you did not make belong to another session.
