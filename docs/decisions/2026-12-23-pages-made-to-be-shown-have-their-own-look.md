# Pages made to be shown have their own look

Status: accepted, 2026-12-23. Adds to [`2026-10-24-pages-are-neutral-with-four-feels-and-two-layouts.md`](2026-10-24-pages-are-neutral-with-four-feels-and-two-layouts.md) and, for these pages only, replaces [`2026-09-10-pages-follow-the-reader-theme.md`](2026-09-10-pages-follow-the-reader-theme.md). The four feels stay the default.

## Context

Every page the skill made looked like every other one. The feels are neutral and the skill allowed no color outside its tokens, which is right for a report and wrong for a page whose job is to be looked at: the website's six example pages differed in content and were hard to tell apart as pictures. The same models, asked for thirty first screens with a ground, a typeface and a drawing chosen from each subject, made pages people wanted to open.

The risk in letting a page choose is ending up with no art direction: whatever a model does by default, on a stylesheet that no longer has a say.

## Decision

- `data-feel="own"` is a fifth feel, for a page made to be shown: to customers, guests, a class or an event, an explainer people pass around, or a page whose whole answer is one picture. A report, a comparison, a plan and anything made of tables keep one of the four, and so does a page the agent is unsure about.
- **The stylesheet still draws the page.** The page sets five tokens (`--ground --ink --accent --accent-ink --head-font`) and `foundation.css` derives the rest, so every element, class and check works as it does in any feel.
- **The art direction is a method.** `references/look.md` says how to choose: take the color, type and picture from the subject, one picture carries the first screen, three colors and two typefaces, and a list of the looks a model falls into by habit. It has no palettes and no samples, since an agent copies what it is shown.
- **The check enforces what a file can show:** a `look` in the direction comment that says where the look comes from, the scheme, the five tokens, and at most two typefaces. The probe measures contrast against the page's own ground.
- **One scheme.** `data-scheme="light"` or `"dark"` pins the page for every reader. A look built on a colored ground has no second theme, and drawing one doubles the work for a version its maker never looks at. The share widget draws no theme button on such a page. Print still gets white paper and dark ink.

## Options weighed

- **More neutral feels, or a set of palettes to pick from.** The October decision already found that extra feels overlapped, and a palette picked from a list has nothing to do with the subject.
- **Lift the color rule and let any page set anything.** Reports would drift from each other, and nothing would hold a page to a direction.
- **Follow the reader's theme with `light-dark()` pairs.** The author has to design two looks, and the one they don't see is the one that breaks.
