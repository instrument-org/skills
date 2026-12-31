# A page shows what a chat reply cannot, in several kinds of drawing

Status: accepted, 2026-12-31. Changes two things in [`2026-11-14-instrument-page-leads-with-the-readers-answer.md`](2026-11-14-instrument-page-leads-with-the-readers-answer.md): the drawings on a page differ in kind, and a page that fits on one screen no longer has to stop there. The rest of that method stands, and so do the look, the plain section labels and the list of phrasings to avoid from [`2026-10-24-pages-are-neutral-with-four-feels-and-two-layouts.md`](2026-10-24-pages-are-neutral-with-four-feels-and-two-layouts.md).

## Context

The method made a page lead with its answer, but nothing asked it to show more than a chat reply would. Many pages came out as a headline, bullets and a plain table, or drew the same bars several times. In two blind rounds the person the pages are for mostly chose the page with more kinds of drawing, and their reasons were variety, density, use of the width, and a gain over reading the same answer in chat. They made an exception for a sheet to print.

## Decision

- `SKILL.md` opens with the test, that a page shows something a chat reply can't, and says which form fits which facts.
- The direction comment gains `draws`: the page's drawings, each of a different kind, chosen before the page is written. Tables and lists don't count.
- The unit's parts still keep their order down the page, so the reader learns it once. Only the kind of drawing changes.
- Real screenshots come before drawings wherever the material has them.
- A drawing shows only what the material gives. A sheet to print, or a page asked to stay plain, needs no drawings.

## Options weighed

- **Only shorten the skill.** Pages had no more variety.
- **Ask for drawings without asking for different kinds.** One page drew the same bars four times and lost to the old skill.
- **Shorten the new text further.** Claude Sonnet 5.6 did as well with it. Claude Haiku 5.5 began listing tables and numbered steps as drawings and went most of the way back to one drawing a page, so "each of a different kind, chosen before you write" stays, with the line that tables and lists don't count.

## Results

Pages for nine invented jobs, one of them with real screenshots to show, made in Claude Code with only this skill:

|                                       | Skill before | Skill now  |
| ------------------------------------- | ------------ | ---------- |
| Kinds of drawing per page, Sonnet 5.6 | 1.5          | 3.5        |
| Kinds of drawing per page, Haiku 5.5  | 1.0          | 2.3        |
| Facts right, Sonnet                   | 105 of 110   | 107 of 110 |
| Facts right, Haiku                    | 57 of 61     | 92 of 98   |
| Median seconds, Sonnet                | 59           | 81         |
| Median seconds, Haiku                 | 75           | 80         |

- That is 18 pages each way on Sonnet, and 10 before and 16 after on Haiku. One sentence, on real screenshots, was reworded after the Sonnet pages; six more pages on three of the jobs kept every fact.
- No page failed the layout check, and the sheet to print stayed plain.
- With real screenshots to show, every page used them. Sonnet showed all five and Haiku three to five.
- An earlier draft had dropped three of the seven phrasings to avoid. With the whole list back, headings such as "What the gap costs" and "X, not Y" were about half as common.

## Limits

- One person did the blind picking, on invented jobs, which they found hard to judge.
- The model that ranked pages was told what that person's reasons were, so it says whether pages meet them and not whether anyone else would agree.
- Haiku sometimes leaves a drawing unlabeled, such as dots on a date line with the dates only in the list below it. The layout check does not catch that.
- Nothing was run inside the Instrument app, or on Claude Opus, GPT or Grok models.
