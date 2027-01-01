# A look of its own

Most pages keep one of the four feels: a report, a comparison, a review, a plan, an audit, notes, anything made of tables, and anything the reader comes back to. They're neutral so that the content is what stands out, and they follow the reader's light or dark theme.

A page made to be shown can have its own colors and typeface. That's a page for customers, guests, a class or an event, an explainer people will pass around, or a page whose whole answer is one picture. Also use one when the person asks for a certain look or gives you their brand's colors. When you aren't sure, keep a feel.

Everything else in SKILL.md still applies: the angle, the first screen, one unit repeated, plain words, and both halves of the check. A look changes the colors, the type and the picture, and nothing else.

## Decide the look before you write

Add `look` to the direction comment: the ground, the type and the one picture, and what in the subject each comes from.

```html
<!-- direction: reader="..." after="..." point="..." look="the ground and where it comes from, the typeface and where it comes from, the one picture and what it shows" send="..." leave="..." unit="..." conflicts="none" -->
<html lang="en" data-layout="wide" data-feel="own" data-scheme="light"></html>
```

- **Take it from the subject.** A color, a typeface or a drawing that comes from the thing itself (the cup, the night drive to the cabin, the instruction sheet, the highlighter on the lease) belongs to this page. One you could move to any other page doesn't. If you can't say where it comes from, keep a feel.
- **Avoid the looks a model reaches for on its own:** a cream page with a thin serif and a rust accent, near-black with one neon color, a purple gradient, glowing blobs, everything in rounded cards, and a small capitalized label above every heading.
- **One picture carries the page.** It fills at least half of the first screen and it is the answer: the amounts drawn to scale, the thing itself, the mechanism moving. Decoration beside a list of text isn't a picture.

## Color and type

Set these five in one `:root` block in the first `<style>`, and the stylesheet works out the rest (`--paper`, `--ink-2`, `--muted`, `--line`, `--fill`, `--wash`, `--accent-text`), so headings, tables, notes, tags and buttons already match.

```css
:root {
  --ground: <fills the whole page>;
  --ink: <the words, from the ground's family>;
  --accent: <the thing the headline names>;
  --accent-ink: <words on the accent>;
  --head-font: "<a typeface from the subject>", <serif or sans-serif>;
}
```

- **Three colors do the work**: a ground that fills the whole page, an ink from the same family rather than plain black, and one accent for the thing the headline names. A colored ground is most of the look, so commit to it.
- Colors a drawing needs (milk, coffee, a night sky) are named in the same block, `--milk`, and used by name. Everywhere else, use tokens, never hex. `data-tone` and `data-c` still mark meaning.
- **One typeface for headings and one for text**, or one for both, from Google Fonts with a `<link>` in the head. Text uses the heading's typeface until you set `--body-font`. Set `--head-weight` and `--head-track` to suit it, and `--radius` if the subject has corners of its own.
- The `h1` is big: `font-size: clamp(2.5rem, 6vw, 5rem)` with a line height near 1, over two or three lines.
- `data-scheme` is `light` or `dark`, whichever the ground is. The page looks the same for every reader, so there is no second theme to draw and no theme button.

## The first screen

The headline goes above the picture, beside it, or on it. In an own look the page's side margins are wider and sections have no rule above them, so the ground runs through.

**Beside it**: wrap the header's words and the picture in one `div` inside a top-level `section class="hero"`, which starts at the page's top edge, and give the `div` your own grid.

```html
<style>
  .first {
    display: grid;
    grid-template-columns: 5fr 7fr;
    gap: 3rem;
    align-items: center;
  }
  .first > * {
    margin: 0;
  }
  @media screen and (max-width: 760px) {
    .first {
      grid-template-columns: 1fr;
    }
  }
</style>
<section class="hero">
  <div class="first">
    <hgroup>...</hgroup>
    <figure>...</figure>
  </div>
</section>
```

**On it**: a scene that fills the first screen edge to edge takes `class="full"`, which lets a block reach both sides of the window. Set `--page-top: 0px` in `:root` so it starts at the top, then pad the words by `var(--gutter)` so they line up with the rest of the page.

- Text blocks and lists stop at a reading width even in the wide layout. Where a headline or a table should run the full column, give it `max-width: none`.
- Start your own class names with a word from the subject (`.glass`, `.shelf-key`). The stylesheet already uses many short ones, and its styles would show through yours: `.key`, `.code`, `.label`, `.match`, `.today`, `.center`, `.pin`, and every layout class SKILL.md lists.

## Draw it well

- Draw to one scale, from the numbers, in SVG or CSS. Give things their real proportions, and one direction of light.
- Use flat shapes with a few honest details, such as the rim of the glass or the grain of the shelf. If something can't be drawn well this way, use a photograph the person gave you, or choose another picture.
- Put labels beside what they name, in HTML or at 14px or more on a desk, with a short line where one is needed.
- On a phone the picture is redrawn or restacked for the width, not shrunk. Put the headline first, then the picture.
- When the subject moves, the picture moves on open, and it still makes sense when it is still: that's what a link preview, a printout and a reader with reduced motion will see.
- Write phone rules as `@media screen and (max-width: ...)`, so a narrow sheet of paper doesn't pick them up. A printout has a white ground, so a pale color of your own that carries meaning needs a darker value in `@media print`.

## Below the first screen

The look continues without starting over. Keep the same ground, or move it once when the subject does, such as a day that goes from dawn to night. The grays are worked out once for the page's ground, so a section on another ground sets `--ink`, `--ink-2`, `--muted`, `--line` and `--paper` again. Where two full-width colors meet, set `body { row-gap: 0 }` and pad the sections. Each unit has its own small picture, drawn like the first. Leave space around things instead of boxing them, and use a panel only where something really is a separate object, such as a ticket or a quoted clause.

## Before you hand it over

- Cover the words in the screenshot. Can you still tell what the page is about? If not, the picture isn't carrying it.
- Imagine the same look on a page about something else. If it fits just as well, it came from habit: go back to the subject.
- The check requires `look`, `data-scheme`, the five colors and type settings, and no more than two typefaces. The probe measures contrast against your ground: when it fails, move the ink or the accent, and leave the words as they are. It can't measure words over a gradient or a drawing, so look at those yourself, at phone width too.
