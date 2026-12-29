# wireframe-check

Drives the wireframe skill's enlarged view in headless Chromium and prints one FAIL line per broken promise. Run it after any change to `skills/wireframe/main.html` or the snapshot scripts beside it.

```sh
pnpm wireframe-check [--keep <dir>]
```

It writes a handful of fixture pages with the skill's own `new.mjs` (no groups, groups with a current design, a current design inside each set, drawings side by side, stars, a skip and a later, a page declaring its own frame size, an ungrouped lead-in, a single group, a frame still carrying a `compare` field, tall frames at one per row, frames with callouts, frames that are all link and button, sixty frames in fifteen groups, and frames drawn from a snapshot with `add-snapshot.mjs`), opens each at 1440x900, and walks it:

- no script errors
- the title block and the bottom band keep one height across every frame, with notes of one line and of two
- on a page turned dark, every frame draws in the light scheme except one with `dark: true`
- the counter, the strip's lit bar, the group's name inside the strip, and `?frame=` follow the open frame
- the strip stars every pick and marks every skip and later, and no bar or mark moves while the reader arrows
- a frame with a `compare` field, from a page written for an older viewer, lists no problem, and C does nothing
- on frames with callouts, the margin shows each callout's words and a tick, and a frame of one size sits in the same place on every frame, callouts or none
- the spotlight is up as a frame arrives and gone 2s later; `A` holds it, draws leaders in place of the ticks and keeps the rings off
- Cmd+. hides the margin's words, ticks and leaders and the spotlight, with `A` off and on
- a frame with a drawing beside it shows two halves named Now and Proposed, side by side, and one above the other on a phone when they are wide
- frames from a snapshot draw in the grid, an edited one shows its edits' callouts in the margin and the spotlight, an unedited one shows none, and a target that matches nothing throws an error naming the close matches
- a frame far taller than the screen opens at its true width from its top, with the thumbnail; a wheel, End and Home scroll it; zooming out reaches the whole frame, 0 brings back its width, and the next frame of another size opens at its top
- a snapshot of a page that runs on past its frame scrolls inside it by wheel, finger, End and Home, the pane under the pointer first, with a bar showing where and its callouts following; one that fits its frame has no bar
- a click or a tap on a link or button drawn in a frame reaches it, and a tap there leaves the controls alone; a drag or pinch that starts on a link moves the frame and follows nothing; a press let go off the stage leaves nothing held
- on a phone, a strip with more frames than fit stays one row with the open bar in view, the name under it and no mark wider than its slot; a finger dragged up a pane that scrolls inside a frame moves the frame, and no touch is left for the browser to pan; a tap on a title cut short opens the whole of it; and the menu offers no way to hide the controls, which only a key brings back
- in a narrow window under a mouse, the strip ends before the arrow keys
- closing leaves nothing behind
- a prototype with options opens at its pick, stars it alone, and opens another by a click, an arrow key or `?option=`, with its note under the title; on a phone the options stay inside the page
- a page that declares its own `W` and `H` loads, and its frames take that size
- a page whose script fails to parse names the error and its line in a chip at the bottom left, and a browser notice with no thrown value, such as a ResizeObserver loop, draws none

`--keep <dir>` writes the fixture pages there to open by hand. Exit 0 pass, 1 FAIL, 3 Chromium could not run. It finds Chromium the way `tools/page-check` does, and `scripts/wireframe-check.test.ts` runs it in the suite wherever one is downloaded.
