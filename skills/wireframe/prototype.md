# A prototype instead of frames

Frames are for comparing states side by side. When the reader needs to use one screen instead, clicking into it, opening and closing things, or scrubbing through it over time, make a prototype: one screen drawn at its true size, scaled down only as far as the window needs, with everything on it live. There's no grid and no marks: the page looks as an enlarged frame does, on a black ground. A replay of something that happened over time is the usual case, with a scrubber under the screen.

```
node <skill>/new.mjs 2026-10-28-chat-replay-field-research.html "Chat replay: field research" --prototype
```

Then edit `SCREEN` under `// ---- the screen` in the page's module script, and fill in `#line`, the one line under the title. `SCREEN` needs `w`, `h` and `draw()`, which returns the screen's HTML from whatever state you keep beside it. `controls()`, if there is one, returns what goes under the screen at true size, such as a scrubber or a row of buttons, so they never shrink with the drawing. They sit on the black ground in the dark scheme, so color them with the tokens (`border-border`, `text-muted-foreground`, `bg-accent`), never a fixed light color, and let the row wrap for a phone. Change your state in your own listeners on `document`, and call `redraw()` to draw the screen again. For anything that changes every frame, like a scrubber being dragged, write to `#screen` directly instead of redrawing the controls, so the slider under the pointer isn't replaced mid-drag.

When the prototype offers versions to choose between, declare them in `options`, never as buttons of your own. The page draws a button for each in its color, with its letter, its name and a star on the one with `pick: true`, shows the open one's `note` under the title, steps through them with the arrow keys, and opens at one from `?option=A`. Your `draw()` reads `option`, the key of the open one. Declare it beside `options`, starting at the pick.

```js
const options = {
  now: {
    mark: "Now",
    tone: "gray",
    note: "The tabs make room for what you hold.",
  },
  A: {
    mark: "A",
    name: "Arrow",
    note: "Nothing moves, and an arrow marks the gap.",
  },
  B: {
    mark: "B",
    name: "Steady line",
    note: "Nothing moves, and a line glides between tabs.",
    pick: true,
  },
};
let option = "B";
```

Give `SCREEN` an `opened()` to put state back when an option opens, such as a replay's clock. Keep names to two or three words, since more than about four options wrap on a phone, and leave playback, such as a scrubber, in `controls()`.

When the reader has two or more questions to answer, such as which layout and which situation to try it in, declare `choices` in place of `options`. Each question is a titled list at the left of the screen, any pick goes with any other, and `?layout=side` opens the page at one. `chosen` holds the key picked in each, and your `draw()` reads it.

```js
const choices = {
  layout: {
    name: "Layout",
    options: {
      side: { mark: "A", name: "Side panel", pick: true },
      full: { mark: "B", name: "Full page" },
    },
  },
  example: {
    name: "Example order",
    options: {
      small: { name: "One item" },
      large: {
        name: "Twelve items",
        note: "The total stays put as the list scrolls.",
      },
    },
  },
};
const chosen = { layout: "side", example: "small" };
```

The designs to decide between take a `mark`, a color and a star on the one with `pick: true`, exactly as `options` do, so the reader can name one back. The situations to try them in take none.

`SCREEN.opened(question)` runs as a pick is made. `SCREEN.off(question)` returns why a question doesn't apply to the other picks ("One item needs no list"), or nothing: its list dims and the reason shows in place of its note. Say it on the screen as well, where the difference is, since a reader watches the screen and misses a note at the side.

Put the question being decided first and the situations to try it in last. Two questions, and two to four designs, are about what a reader can keep in mind. Drop a question they already settled and a pick nobody would choose, rather than offering every combination.

### Naming the choices

A reader meets these names with nothing else to go on, so write them by the project's UI copy rules, when it has them, and by these:

- A heading says what kind of thing is under it, in the words of the product: "Layout", "Example order". Never a riddle such as "What happens" or "How it feels".
- A name says what the reader will see: "Side panel", "Asks a question". Never a name coined while designing it, such as "Open fold", or one that needs its note to be understood.
- Names in one list are the same kind of thing, in the same grammar, and differ in the word that matters.
- Most picks need no note. Write one only for what the reader can't see by looking, such as a rule behind the screen or a question that is still open, in one short sentence. "Steps show as they happen" says nothing.
- Read the lists aloud to someone who has seen none of the earlier rounds. Rename whatever they would have to ask about.

The page's kit is the neutral one in `main.html` (`win`, `web`, `phone`, `panel`, `shell`, `navItem`, `group`, `btn`, `field`, `toggle`, `chip`, `grid`, `empty`, `bars`); delete the helpers you don't call. The same rules for the name and the line under it apply. Check it with `node <skill>/check.mjs <page>`, then in your browser tool, and click the things the reader will click.
