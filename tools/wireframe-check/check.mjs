// Drives the wireframe skill's enlarged view in headless Chromium through
// fixture pages, and prints one FAIL line per broken promise: no script
// errors; bands that keep one height from frame to frame; a title block
// and strip that follow the open frame; a frame that fits as wide with
// callouts as without; a spotlight that fades, held by A, which also draws
// the callouts as tags over the frame, all hidden by Cmd+.; and frames drawn from a snapshot,
// edited by name, with the callouts their edits ask for and a missed target
// that names what came close. Each fixture is a page new.mjs
// writes, so the check runs the main.html an agent would get.
//
// A development tool, like page-check: nothing under skills/ imports it.
//
//   node tools/wireframe-check/check.mjs [--keep <dir>]
//
// Exit 0 pass, 1 FAIL, 3 Chromium could not run.

import { execFileSync } from "node:child_process";
import {
  mkdirSync,
  mkdtempSync,
  readFileSync,
  realpathSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { ChromeError, launch } from "../page-check/chrome.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const newPage = resolve(here, "../../skills/wireframe/new.mjs");
const addSnapshot = resolve(here, "../../skills/wireframe/add-snapshot.mjs");

// A snapshot as snapshot.js writes one, small enough to read: a pricing page
// with two plans.
const PRICING = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="wireframe-snapshot" content="1280x800" data-url="https://example.com/pricing"><title>Pricing</title>
<style>body{margin:0;padding:48px;font:16px/1.5 system-ui,sans-serif;color:#18181b}.card{display:inline-block;width:320px;margin-right:24px;padding:24px;border:1px solid #e4e4e7;border-radius:12px;vertical-align:top}.btn{display:inline-block;padding:8px 16px;border-radius:8px;background:#064e3b;color:#fff;text-decoration:none}</style>
</head><body><h1>Pricing</h1><div class="card"><h2>Basic</h2><p><b>$10</b> / month</p><a class="btn" href="#">Choose Basic</a></div><div class="card"><h2>Pro</h2><p><b>$40</b> / month</p><a class="btn" href="#">Choose Pro</a></div></body></html>`;
const SNAP_EDITS = `($) => {
  $({ role: "heading", text: "Pricing" }).text("Plans").fresh();
  $({ contains: "/ month", nth: 2 }).after("<p>or $384 a year</p>");
  $("or $384 a year").note("billed once");
  $("Choose Pro").note("starts a trial");
}`;
// A page that runs on past its frame, with a pane that scrolls by itself
// under the middle of the screen.
const LONG_PAGE = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="wireframe-snapshot" content="1280x800" data-url="https://example.com/long"><title>Long</title>
<style>body{margin:0;font:16px/1.5 system-ui,sans-serif}</style>
</head><body><h1 style="margin:0">Long</h1><div id="pane" style="margin-top:200px;height:300px;overflow-y:auto"><div style="height:500px">Pane</div></div><p style="margin-top:1500px">Foot</p></body></html>`;
const SNAP_WORDS = ["New", "billed once", "starts a trial"];

// A frame: a box at its size with a title in it. `leak` puts an element in
// it that sets its own visibility, which once showed through a second
// frame laid over the stage. `extra` adds fields, such as pick. `marked`
// adds callouts: a note, a NEW and a bare click, written with the page's
// own helpers.
// Notes alternate between one line and two in the caption, since a band
// that fits its note changes height between them.
let notes = 0;
const SHORT = "We check this frame.";
const LONG =
  "We check this frame with a note long enough to run onto a second line of the caption under the frame, the way most notes do in practice.";
const MARKED =
  '${noted(`<p class="w-64 p-2">Saved an hour ago</p>`, "Says when, not what")}${fresh(`<p class="w-40 p-2">Undo</p>`)}${noted(`<p class="ml-auto w-24 p-2">Send</p>`, "click")}';
const frame = (
  title,
  w,
  h,
  { leak = false, marked = false, extra = "" } = {},
) =>
  `{ title: ${JSON.stringify(title)},${extra ? ` ${extra},` : ""} note: ${JSON.stringify(notes++ % 2 ? LONG : SHORT)}, w: ${w}, h: ${h}, body: \`<div class="h-full bg-card p-8"><p class="text-2xl font-semibold">${title}</p>${leak ? '<div style="visibility: visible">kept visible</div>' : ""}${marked ? MARKED : ""}</div>\` }`;
const withGroup = (g, f) => f.replace("{ title:", `{ group: "${g}", title:`);

// The frame with today's drawing beside it, as sideBySide() returns one.
const pair = (f) =>
  f.replace(/^\{ /, `{ beside: '<p class="p-8 text-2xl">Today</p>', `);

export const FIXTURES = {
  plain: {
    groups: "{}",
    states: [
      frame("Window", 1280, 800, { leak: true }),
      frame("Phone", 390, 844),
      frame("Panel", 640, 360, { extra: "dark: true" }),
      frame("Window again", 1280, 800),
    ],
  },
  grouped: {
    groups: `{ now: { mark: "Now", tone: "gray", note: "As it ships." }, A: { mark: "A", name: "First option", note: "One way." }, B: { mark: "B", name: "Second option", note: "Another way." } }`,
    states: [
      withGroup("now", frame("Home", 1280, 800)),
      withGroup("now", frame("Settings", 1280, 800)),
      withGroup("A", frame("Home", 1280, 800, { leak: true })),
      withGroup("A", frame("Settings", 1280, 800)),
      withGroup("A", frame("Done", 1280, 800, { extra: "pick: true" })),
      withGroup("B", frame("Home", 1280, 800, { extra: 'verdict: "skip"' })),
      withGroup("B", frame("Settings", 1280, 800, { extra: "pick: true" })),
      withGroup("B", frame("Export", 1280, 800, { extra: 'verdict: "later"' })),
    ],
  },
  // Two drawings to a frame: ungrouped and grouped, light and dark, with a
  // callout in each half.
  pairs: {
    groups: `{ A: { mark: "A", name: "A change", note: "One fix." } }`,
    states: [
      pair(frame("Loose", 640, 360)),
      pair(withGroup("A", frame("Menu", 640, 360, { marked: true }))),
      pair(
        withGroup("A", frame("Menu, dark", 640, 360, { extra: "dark: true" })),
      ),
      withGroup("A", frame("Window", 1280, 800)),
    ],
  },
  "now in a set": {
    groups: `{ A: { mark: "A", name: "First change", note: "One fix." }, B: { mark: "B", name: "Second change", note: "Another fix." } }`,
    states: [
      withGroup("A", frame("Home", 1280, 800, { extra: "now: true" })),
      withGroup("A", frame("Home", 1280, 800, { extra: "pick: true" })),
      withGroup("B", frame("Row", 640, 360, { extra: "now: true" })),
      withGroup("B", frame("Menu", 640, 360, { extra: "now: true" })),
      withGroup("B", frame("Row", 640, 360)),
    ],
  },
  "lead-in": {
    groups: `{ E: { mark: "E", name: "A folder", note: "Saved in a folder." }, F: { mark: "F", name: "Ask", note: "Asked each time." } }`,
    states: [
      frame("Hosted page", 1280, 800),
      withGroup("E", frame("Workspace", 1280, 800)),
      withGroup("E", frame("Saved", 1280, 800)),
      withGroup("F", frame("Sheet", 640, 360)),
    ],
  },
  "one group": {
    groups: `{ A: { mark: "A", name: "Only option", note: "One way." } }`,
    states: [
      withGroup("A", frame("One", 1280, 800)),
      withGroup("A", frame("Two", 1280, 800)),
    ],
  },
  tall: {
    groups: `{ A: { mark: "A", name: "Long page", note: "Tall." }, B: { mark: "B", name: "Other page", note: "Tall too." } }`,
    states: [
      withGroup("A", frame("Home", 1280, 3200)),
      withGroup("A", frame("Pricing", 1280, 1800)),
      withGroup("B", frame("Home", 1280, 3000)),
      withGroup("B", frame("Pricing", 1280, 1600)),
    ],
  },
  snapshots: {
    groups: "{}",
    snapshots: { pricing: PRICING, long: LONG_PAGE },
    states: [
      `{ title: "Pricing", note: ${JSON.stringify(SHORT)}, ...snap.size("pricing"), body: snap("pricing") }`,
      `{ title: "Plans", note: ${JSON.stringify(LONG)}, ...snap.size("pricing"), body: snap("pricing", ${SNAP_EDITS}) }`,
      frame("Drawn", 1280, 800),
      `{ title: "Long", note: ${JSON.stringify(SHORT)}, ...snap.size("long"), body: snap("long", ($) => $("Foot").note("the end")) }`,
    ],
  },
  callouts: {
    groups: "{}",
    states: [
      frame("Draft", 1280, 800, { marked: true }),
      frame("Sent", 1280, 800, { marked: true }),
      frame("Empty", 1280, 800),
      frame("Phone", 390, 844, { marked: true }),
    ],
  },
  // More frames than a phone's strip has room for, every third one marked,
  // and a tall first frame whose body is a pane that scrolls by itself.
  many: {
    groups: `{ ${[..."ABCDEFGHIJKLMNO"].map((k) => `${k}: { mark: "${k}", name: "Option ${k}${k === "B" ? " that holds the item while they are paying" : ""}", note: "One way." }`).join(", ")} }`,
    states: [..."ABCDEFGHIJKLMNO"].flatMap((k, g) =>
      [0, 1, 2, 3].map((i) =>
        g + i === 0
          ? `{ group: "A", title: "Pane", note: ${JSON.stringify(SHORT)}, w: 390, h: 1640, body: \`<div class="h-full overflow-y-auto bg-card"><div style="height: 4000px">Pane</div></div>\` }`
          : withGroup(
              k,
              frame(
                `${k}${i + 1}${k === "B" ? " when the last one sells to someone else" : ""}`,
                390,
                844,
                {
                  extra: ["pick: true", "", "", 'verdict: "later"'][i],
                },
              ),
            ),
      ),
    ),
  },
  // Frames that are all one link, and a button that counts its presses.
  links: {
    groups: "{}",
    states: ["One", "Two"].map(
      (title) =>
        `{ title: "${title}", note: ${JSON.stringify(SHORT)}, w: 1280, h: 800, body: \`<a href="#followed" class="block h-[600px] bg-card p-8">${title}</a><button class="block h-[200px] w-full" onclick="window.presses = (window.presses ?? 0) + 1">Press</button>\` }`,
    ),
  },
  // A page that declares its own W and H, which once redeclared the
  // viewer's and blanked the page; a frame with no size takes the page's.
  // It also raises the kind of error event a ResizeObserver loop does, with
  // the page's own address and no thrown value, which must draw no notice.
  "own-size": {
    prelude:
      'const W = 1280, H = 300; dispatchEvent(new ErrorEvent("error", { message: "ResizeObserver loop completed with undelivered notifications.", filename: location.href }));',
    groups: "{}",
    states: [
      frame("Strip", "W", "H"),
      `{ title: "Unsized", note: ${JSON.stringify(SHORT)}, body: \`<div class="h-full bg-card p-8">Unsized</div>\` }`,
    ],
  },
};

const build = (dir, name, { prelude = "", groups, states, snapshots = {} }) => {
  const path = join(dir, `${name.replace(/\W+/g, "-")}.html`);
  execFileSync("node", [newPage, path, `Check: ${name}`], {
    cwd: dir,
    stdio: "ignore",
  });
  const page = readFileSync(path, "utf8");
  const a = page.indexOf("        // ---- the frames");
  const b = page.indexOf("        // ---- render");
  const frames = `        // ---- the frames\n${prelude ? `        ${prelude}\n` : ""}        const groups = ${groups};\n        const states = [\n${states.map((s) => `          ${s},`).join("\n")}\n        ];\n\n`;
  writeFileSync(path, page.slice(0, a) + frames + page.slice(b));
  const files = Object.entries(snapshots).map(([snap, html]) => {
    const file = join(dir, `${snap}.html`);
    writeFileSync(file, html);
    return file;
  });
  if (files.length)
    execFileSync("node", [addSnapshot, path, ...files], { stdio: "ignore" });
  return path;
};

// What the viewer shows right now, read in the page.
const READ = `JSON.stringify((() => {
  const viewer = document.querySelector("#viewer");
  const strip = document.querySelector("#viewer-strip");
  const shown = (b) => b.offsetWidth > 0;
  const current = [...strip.querySelectorAll("[aria-current]")].map((b) => Number(b.dataset.go));
  const name = strip.querySelector(".name");
  const sr = strip.getBoundingClientRect();
  const nr = name?.getBoundingClientRect();
  return {
    open: viewer.open,
    counter: document.querySelector("#viewer-counter").textContent,
    title: document.querySelector("#viewer-title").textContent,
    top: document.querySelector("#viewer-top").offsetHeight,
    band: document.querySelector("#viewer-bottom").offsetHeight,
    stripShown: !strip.hidden,
    nameInside: !nr || (nr.left >= sr.left - 1 && nr.right <= sr.right + 1),
    current,
    barsShown: [...strip.querySelectorAll("[data-go]")].filter(shown).map((b) => Number(b.dataset.go)),
    pickBars: [...strip.querySelectorAll(".pick")].map((b) => Number(b.dataset.go)),
    skipBars: [...strip.querySelectorAll(".v-skip")].map((b) => Number(b.dataset.go)),
    laterBars: [...strip.querySelectorAll(".v-later")].map((b) => Number(b.dataset.go)),
    slots: [...strip.querySelectorAll("[data-go]")].map((b) => Math.round(b.getBoundingClientRect().left)).join(),
    stageFrames: document.querySelectorAll("#stage .frame").length,
    scheme: getComputedStyle(document.querySelector("#stage .half") ?? document.querySelector("#stage .frame") ?? document.body).colorScheme,
    alerts: document.querySelectorAll("body > [role=alert]").length,
    frameParam: new URLSearchParams(location.search).get("frame"),
  };
})())`;

// The callouts over the open frame and the spotlight on it: where the
// frame sits, the tags' words, outlines and leaders the reader can see, the
// spotlight's opacity and its holes.
const CALLOUTS = `JSON.stringify((() => {
  const f = document.querySelector("#stage .frame").getBoundingClientRect();
  const spot = document.querySelector("#spot");
  const seen = (el) => getComputedStyle(el).visibility !== "hidden" && el.getBoundingClientRect().width > 0;
  const count = (sel) => [...document.querySelectorAll(sel)].filter(seen).length;
  return {
    box: [f.left, f.top, f.width, f.height].map(Math.round).join(),
    words: [...document.querySelectorAll("#tags .tg")].filter(seen).map((w) => [...w.querySelectorAll("[data-chrome-text]")].map((t) => t.dataset.chromeText).join(" ")),
    outlines: count("#tags .tg-box"),
    leads: count("#tags .tg-lead"),
    spot: seen(spot) ? Number(getComputedStyle(spot).opacity) * Number(spot.querySelector(".spot-body")?.getAttribute("opacity") ?? 0) : 0,
    holes: spot.querySelectorAll(".spot-holes")[0]?.children.length ?? 0,
  };
})())`;
// A bare NEW reads New, and a bare click draws its outline with no tag.
const WORDS = ["Says when, not what", "New"];

export async function run({ keep } = {}) {
  const dir = keep
    ? resolve(keep)
    : mkdtempSync(join(tmpdir(), "wireframe-check-"));
  mkdirSync(dir, { recursive: true });
  const fails = [];
  const chrome = await launch();
  const P = chrome.page;
  const errors = [];
  await P.send("Runtime.enable");
  P.on("Runtime.exceptionThrown", (e) =>
    errors.push(
      e.exceptionDetails.exception?.description?.split("\n")[0] ??
        e.exceptionDetails.text,
    ),
  );
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const read = async () => JSON.parse(await P.evaluate(READ));
  const callouts = async () => JSON.parse(await P.evaluate(CALLOUTS));
  const hideChrome = async () => {
    await P.evaluate(
      `document.dispatchEvent(new KeyboardEvent("keydown", { key: ".", metaKey: true, bubbles: true }))`,
    );
    await wait(120);
  };
  const key = async (k) => {
    await P.evaluate(
      `document.dispatchEvent(new KeyboardEvent("keydown", { key: ${JSON.stringify(k)}, bubbles: true }))`,
    );
    await wait(120);
  };
  const go = async (i) => {
    await P.evaluate(
      `(() => { const b = document.querySelector('#viewer-strip [data-go="${i}"]'); if (b) b.click(); else document.querySelectorAll("#rack .frame")[${i}].click(); })()`,
    );
    await wait(150);
  };

  try {
    for (const [name, fixture] of Object.entries(FIXTURES)) {
      const fail = (msg) => fails.push(`FAIL ${name}: ${msg}`);
      const n = fixture.states.length;
      const grouped = !/^\{\s*\}$/.test(fixture.groups);
      const picks = fixture.states.flatMap((s, i) =>
        /pick: true/.test(s) ? [i] : [],
      );
      const skips = fixture.states.flatMap((s, i) =>
        /verdict: "skip"/.test(s) ? [i] : [],
      );
      const laters = fixture.states.flatMap((s, i) =>
        /verdict: "later"/.test(s) ? [i] : [],
      );
      const path = build(dir, name, fixture);
      errors.length = 0;
      await P.viewport(1440, 900);
      await P.navigate(pathToFileURL(path).href);
      // A snapshot frame lays out in its own document after the page.
      await wait(fixture.snapshots ? 1200 : 400);
      // Dark, so the frames' own scheme shows: light unless they ask.
      await P.evaluate(`document.documentElement.dataset.theme = "dark"`);
      // One per row, the setting under which a copied tile is widest.
      await P.evaluate(
        `(() => { const r = document.querySelector("#per-row"); r.value = 1; r.dispatchEvent(new Event("input")); document.querySelector("#rack .frame").click(); })()`,
      );
      await wait(200);

      // One frame at a time, all the way round.
      const tops = new Set();
      const bands = new Set();
      const slots = new Set();
      for (let i = 0; i < n; i++) {
        const v = await read();
        tops.add(v.top);
        bands.add(v.band);
        slots.add(v.slots);
        if (v.counter !== `${i + 1}/${n}`)
          fail(`frame ${i + 1} shows the counter "${v.counter}"`);
        if (v.stageFrames !== 1)
          fail(`frame ${i + 1} has ${v.stageFrames} frames on the stage`);
        if (!v.stripShown) fail(`frame ${i + 1} hides the strip`);
        if (v.current.length !== 1 || v.current[0] !== i)
          fail(`frame ${i + 1} lights strip bars [${v.current}]`);
        if (!v.nameInside)
          fail(`frame ${i + 1} runs the group's name out of the strip`);
        if (grouped && v.pickBars.join() !== picks.join())
          fail(
            `frame ${i + 1} stars strip bars [${v.pickBars}], not [${picks}]`,
          );
        if (
          v.skipBars.join() !== skips.join() ||
          v.laterBars.join() !== laters.join()
        )
          fail(
            `frame ${i + 1} marks skips [${v.skipBars}] and later [${v.laterBars}], not [${skips}] and [${laters}]`,
          );
        if (v.frameParam !== String(i + 1))
          fail(`frame ${i + 1} leaves ?frame=${v.frameParam}`);
        const dark = /dark: true/.test(fixture.states[i]);
        if (v.scheme !== (dark ? "dark" : "light"))
          fail(`frame ${i + 1} draws in the ${v.scheme} scheme on a dark page`);
        await key("ArrowRight");
      }
      if (slots.size !== 1)
        fail(`the strip's bars move while arrowing: ${[...slots].join(" | ")}`);
      if (tops.size !== 1)
        fail(`the title block changes height: ${[...tops].join(", ")}px`);
      if (bands.size !== 1)
        fail(`the bottom band changes height: ${[...bands].join(", ")}px`);
      if ((await read()).alerts)
        fail("the page lists a problem above the frames");

      if (name === "pairs") {
        // The two halves as they stand on the stage, and whether a pair's
        // tile holds twice the drawing a single frame's does.
        const halves = async () =>
          JSON.parse(
            await P.evaluate(
              `JSON.stringify([...document.querySelectorAll("#stage .half")].map((h) => { const r = h.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); }))`,
            ),
          );
        const names = await P.evaluate(
          `(() => { document.querySelectorAll("#rack .frame")[1].click(); return [...document.querySelectorAll("#stage .half-name")].map((n) => n.textContent).join(); })()`,
        );
        if (names !== "Now,Proposed") fail(`a pair is named ${names}`);
        await wait(200);
        const [now, next] = await halves();
        if (next[0] <= now[2] || next[1] !== now[1])
          fail(`a pair's halves sit at ${now} and ${next}, not side by side`);
        await P.viewport(390, 844);
        await P.navigate(pathToFileURL(path).href + "?frame=2");
        await wait(400);
        const [top, under] = await halves();
        if (under[1] <= top[3] || under[0] !== top[0] || under[2] > 390)
          fail(
            `on a phone a wide pair's halves sit at ${top} and ${under}, not one above the other`,
          );
        await P.viewport(1440, 900);
      }

      if (name === "own-size") {
        const sizes = await P.evaluate(
          `[...document.querySelectorAll("#rack .frame")].map((f) => f.dataset.w + "x" + f.dataset.h).join()`,
        );
        if (sizes !== "1280x300,1280x300")
          fail(`frames take sizes ${sizes}, not the page's own W and H`);
      }

      if (name === "tall") {
        // A frame far taller than the screen opens at its true width, from
        // its top, between the bands, and scrolls; zooming out reaches the
        // whole of it, and 0 brings it back to its width.
        const at = async () =>
          JSON.parse(
            await P.evaluate(`JSON.stringify((() => {
              const v = document.querySelector("#viewer");
              const f = document.querySelector("#stage .frame").getBoundingClientRect();
              return {
                w: Math.round(f.width), h: Math.round(f.height), top: Math.round(f.top), bottom: Math.round(f.bottom),
                bandTop: document.querySelector("#viewer-top").offsetHeight,
                bandBottom: innerHeight - document.querySelector("#viewer-bottom").offsetHeight,
                scrolls: v.hasAttribute("data-scrolls"), zoomed: v.hasAttribute("data-zoomed"),
                map: !document.querySelector("#viewer-map").hidden,
              };
            })())`),
          );
        const settle = () => wait(400);
        await go(0);
        await settle();
        let t = await at();
        if (t.w !== 1280 || t.top !== t.bandTop)
          fail(
            `a tall frame opens ${t.w}px wide at y=${t.top}, not 1280px at the top band (${t.bandTop})`,
          );
        if (!t.scrolls || t.zoomed || !t.map)
          fail(
            `a tall frame at fit reads scrolls=${t.scrolls} zoomed=${t.zoomed} map=${t.map}`,
          );
        await P.evaluate(
          `document.querySelector("#stage").dispatchEvent(new WheelEvent("wheel", { deltaY: 500, bubbles: true, cancelable: true }))`,
        );
        await settle();
        const wheeled = await at();
        if (wheeled.top !== t.top - 500)
          fail(
            `a wheel of 500 moves a tall frame from y=${t.top} to y=${wheeled.top}`,
          );
        await key("End");
        await settle();
        t = await at();
        if (Math.abs(t.bottom - t.bandBottom) > 1)
          fail(
            `End leaves a tall frame's foot at y=${t.bottom}, not the bottom band (${t.bandBottom})`,
          );
        await key("Home");
        await settle();
        t = await at();
        if (t.top !== t.bandTop) fail(`Home leaves a tall frame at y=${t.top}`);
        for (let k = 0; k < 12; k++) await key("-");
        await settle();
        t = await at();
        if (t.h > t.bandBottom - t.bandTop || !t.zoomed)
          fail(
            `zoomed all the way out, a tall frame is ${t.h}px tall in ${t.bandBottom - t.bandTop}px (zoomed=${t.zoomed})`,
          );
        await key("0");
        await settle();
        t = await at();
        if (t.w !== 1280 || t.zoomed || !t.scrolls)
          fail(`0 brings a tall frame back ${t.w}px wide, zoomed=${t.zoomed}`);
        await go(1);
        await settle();
        t = await at();
        if (t.top !== t.bandTop)
          fail(
            `the next tall frame of another size opens at y=${t.top}, not its top`,
          );
      }

      if (name === "snapshots") {
        // The edits' callouts as tags, measured inside the frame's own
        // document, and none on the unedited frame.
        await go(1);
        await wait(600);
        await key("a");
        await wait(300);
        const edited = await callouts();
        await key("a");
        if (edited.words.sort().join("|") !== [...SNAP_WORDS].sort().join("|"))
          fail(`the edited snapshot's tags read [${edited.words.join(" | ")}]`);
        if (edited.holes !== 3)
          fail(
            `the edited snapshot's spotlight has ${edited.holes} holes, not 3`,
          );
        await go(0);
        await wait(300);
        await key("a");
        await wait(300);
        if ((await callouts()).outlines)
          fail("the unedited snapshot has callouts");
        await key("a");
        const drawn = await P.evaluate(
          `[...document.querySelectorAll("#rack .snap > iframe")].map((f) => f.contentDocument?.querySelector("h1")?.textContent ?? "").join()`,
        );
        if (drawn !== "Pricing,Plans")
          fail(`the grid's snapshot frames read [${drawn}]`);
        // A page that runs on past its frame scrolls inside it: the pane under
        // the pointer first, then the page, with a bar showing where, and a
        // callout further down shows once it is on screen.
        await go(3);
        await wait(600);
        const inside = async () =>
          JSON.parse(
            await P.evaluate(`JSON.stringify((() => {
              const d = document.querySelector("#stage .snap > iframe").contentDocument;
              const s = d.scrollingElement;
              return {
                page: Math.round(s.scrollTop),
                end: Math.round(s.scrollHeight - s.clientHeight),
                pane: Math.round(d.querySelector("#pane").scrollTop),
                bar: parseFloat(document.querySelector("#stage [data-snap-rail]")?.style.top ?? "-1"),
                notes: document.querySelectorAll("#stage .marks .mark-note").length,
              };
            })())`),
          );
        const wheel = (deltaY) =>
          P.send("Input.dispatchMouseEvent", {
            type: "mouseWheel",
            x: 720,
            y: 430,
            deltaX: 0,
            deltaY,
          });
        const start = await inside();
        await wheel(150);
        await wait(200);
        const paned = await inside();
        if (start.page || paned.page || !paned.pane)
          fail(
            `a wheel over a pane in a snapshot moves the pane ${paned.pane}px and the page ${paned.page}px`,
          );
        await wheel(400);
        await wheel(400);
        await wait(200);
        const paged = await inside();
        if (!paged.page || paged.bar <= start.bar || start.bar < 0)
          fail(
            `a wheel moves a long snapshot ${paged.page}px and its bar from ${start.bar} to ${paged.bar}`,
          );
        await key("End");
        await wait(1000);
        const ended = await inside();
        if (Math.abs(ended.page - ended.end) > 1)
          fail(
            `End leaves a long snapshot at ${ended.page}px, not ${ended.end}px`,
          );
        if (start.notes !== 0 || ended.notes !== 1)
          fail(
            `the callout at a long snapshot's foot shows ${start.notes} times at the top and ${ended.notes} at the foot`,
          );
        await key("Home");
        await wait(1000);
        if ((await inside()).page) fail("Home leaves a long snapshot scrolled");
        await P.send("Emulation.setTouchEmulationEnabled", {
          enabled: true,
          maxTouchPoints: 2,
        });
        const swipe = (type, y) =>
          P.send("Input.dispatchTouchEvent", {
            type,
            touchPoints: y === undefined ? [] : [{ x: 720, y, id: 0 }],
          });
        await swipe("touchStart", 750);
        for (let i = 1; i <= 10; i++) {
          await swipe("touchMove", 750 - i * 40);
          await wait(16);
        }
        await swipe("touchEnd");
        await wait(300);
        const dragged = await inside();
        if (dragged.page < 300)
          fail(`a 400px drag moves a long snapshot ${dragged.page}px`);
        await P.send("Emulation.setTouchEmulationEnabled", { enabled: false });
        await go(0);
        if (
          await P.evaluate(
            `!!document.querySelector("#stage [data-snap-rail]")`,
          )
        )
          fail("a snapshot that fits its frame has a scroll bar");
        // A missed target draws its frame as the error and throws once the
        // page has drawn, so a person sees why and a check still fails.
        const missedBy = (edit) =>
          P.evaluate(`new Promise((done) => {
            let html = "";
            const on = (e) => {
              removeEventListener("error", on);
              e.preventDefault();
              done({ thrown: e.message, shown: html.includes("data-snap-broken") ? html.replace(/<[^>]+>/g, " ") : "" });
            };
            addEventListener("error", on);
            html = snap("pricing", ${edit});
            setTimeout(() => done({ thrown: "no error", shown: "" }), 1000);
          })`);
        const missed = await missedBy(`($) => $("Choose Plus")`);
        if (!/nothing matches.*Close: .*Choose Pro/.test(missed.thrown))
          fail(`a missed target throws "${missed.thrown}"`);
        if (!/can't be drawn.*nothing matches/.test(missed.shown))
          fail(`a missed target's frame reads "${missed.shown.slice(0, 120)}"`);
        // The Share button publishes the page as the shell's last script
        // kept it, so the snapshots and their script must be in that copy.
        const shared = await P.evaluate(
          `["wireframe-snapshots", "wireframe-snapshot-frames"].filter((id) => !(window.__instrumentSource ?? "").includes(\`id="\${id}"\`))`,
        );
        if (shared.length)
          fail(
            `the copy the Share button publishes lacks ${shared.join(" and ")}`,
          );
        const several = await missedBy(`($) => $({ contains: "/ month" })`);
        if (!/matches 2 elements.*nth/.test(several.thrown))
          fail(`a target matching two throws "${several.thrown}"`);
        // A frame's document shares the page's origin, so a script in it
        // could scroll the page: an edit can't add one, and frames run none.
        const scripted = await missedBy(
          `($) => $.root.append("<script>scrollTo(0, 0)</script>")`,
        );
        if (!/runs no scripts.*scrollTo/.test(scripted.thrown))
          fail(`an edit that adds a script throws "${scripted.thrown}"`);
        const unsandboxed = await P.evaluate(
          `[...document.querySelectorAll(".snap > iframe")].filter((f) => f.getAttribute("sandbox") !== "allow-same-origin").length`,
        );
        if (unsandboxed) fail(`${unsandboxed} snapshot frames may run scripts`);
      }

      if (name === "callouts") {
        // At rest the spotlight alone, no words; and a frame that sits
        // where a frame of its size without callouts does.
        await go(0);
        const first = await callouts();
        if (first.words.length || first.outlines || first.leads)
          fail(
            `with A off a frame shows ${first.words.length} tags, ${first.outlines} outlines and ${first.leads} leaders`,
          );
        // The spotlight waits until the reader rests on the frame.
        if (first.spot > 0.05)
          fail(
            `a frame arrives with the spotlight already at ${first.spot.toFixed(2)}`,
          );
        await wait(400);
        const rested = await callouts();
        if (rested.spot < 0.9 || rested.holes !== 3)
          fail(
            `a frame rested on shows the spotlight at ${rested.spot.toFixed(2)} and ${rested.holes} holes`,
          );
        for (const i of [1, 2]) {
          await go(i);
          const next = await callouts();
          if (next.box !== first.box)
            fail(`frame ${i + 1} sits at ${next.box}, frame 1 at ${first.box}`);
        }
        // The spotlight fades once the reader stops.
        await go(0);
        await wait(2400);
        const faded = await callouts();
        if (faded.spot > 0.05)
          fail(`the spotlight is still at ${faded.spot.toFixed(2)} after 2.4s`);
        // Cmd+. takes the tags and the spotlight with the controls, with
        // A off and on.
        const bare = async (when) => {
          await hideChrome();
          const c = await callouts();
          if (c.words.length || c.outlines || c.leads || c.spot)
            fail(
              `Cmd+. ${when} leaves ${c.words.length} tags, ${c.outlines} outlines, ${c.leads} leaders and the spotlight at ${c.spot.toFixed(2)}`,
            );
          await hideChrome();
        };
        await bare("with A off");
        // A holds the spotlight and draws the tags and an outline round
        // every named element.
        await key("a");
        await wait(300);
        const held = await callouts();
        if (held.words.sort().join("|") !== [...WORDS].sort().join("|"))
          fail(`A's tags read [${held.words.join(" | ")}]`);
        if (held.spot < 0.9 || held.outlines !== 3)
          fail(
            `A shows the spotlight at ${held.spot.toFixed(2)} and ${held.outlines} outlines`,
          );
        await bare("with A on");
        await go(3);
        if ((await callouts()).words.length !== WORDS.length)
          fail("a frame of another size loses its tags");
        await key("a");
      }

      if (name === "many") {
        // On a phone the strip keeps to one row inside its own box, with the
        // open bar in view and no mark over its neighbor's slot. Every seventh
        // frame lands on each kind of mark and both ends of a group.
        await P.viewport(390, 760);
        await wait(300);
        for (let i = 0; i < n; i += 7) {
          await go(i);
          const s = JSON.parse(
            await P.evaluate(`JSON.stringify((() => {
              const strip = document.querySelector("#viewer-strip");
              const box = strip.getBoundingClientRect();
              const bars = [...strip.querySelectorAll("[data-go]")];
              const open = strip.querySelector("[aria-current]").getBoundingClientRect();
              const name = strip.querySelector(".name").getBoundingClientRect();
              return {
                rows: new Set(bars.map((b) => Math.round(b.getBoundingClientRect().top))).size,
                openIn: open.left >= box.left - 1 && open.right <= box.right + 1,
                nameIn: name.left >= box.left - 1 && name.right <= box.right + 1,
                nameBelow: name.top >= open.bottom,
                wide: bars.filter((b) => !b.hasAttribute("aria-current") && parseFloat(getComputedStyle(b, "::after").width) > b.offsetWidth).length,
              };
            })())`),
          );
          if (s.rows !== 1 || !s.openIn || !s.nameIn || !s.nameBelow || s.wide)
            fail(
              `on a phone, frame ${i + 1}'s strip has ${s.rows} rows, open bar in view=${s.openIn}, name in view=${s.nameIn} and below the bars=${s.nameBelow}, ${s.wide} marks wider than their slots`,
            );
        }
        // A tap on a title cut short opens the whole of it, and folds it.
        await go(7);
        const title = () =>
          P.evaluate(
            `(() => { const t = document.querySelector("#viewer-title"); return t.scrollWidth > t.clientWidth + 1; })()`,
          );
        const tapTitle = () =>
          P.evaluate(`document.querySelector("#viewer-title").click()`);
        const folded = await title();
        await tapTitle();
        const opened = await title();
        await tapTitle();
        if (!folded || opened || !(await title()))
          fail(
            `a long title is cut short=${folded}, and after a tap=${opened}`,
          );
        // A finger dragged up a pane that scrolls inside a frame moves the
        // frame, and the viewer declines the browser's own pan of it.
        await go(0);
        await P.send("Emulation.setTouchEmulationEnabled", {
          enabled: true,
          maxTouchPoints: 2,
        });
        await P.evaluate(
          `(() => { window.canceled = 0; window.panned = 0; addEventListener("pointercancel", () => canceled++, true); addEventListener("touchmove", (e) => (panned += e.defaultPrevented ? 0 : 1)); })()`,
        );
        const top = `Math.round(document.querySelector("#stage .frame").getBoundingClientRect().top)`;
        const from = await P.evaluate(top);
        const finger = (type, y) =>
          P.send("Input.dispatchTouchEvent", {
            type,
            touchPoints: y === undefined ? [] : [{ x: 180, y, id: 0 }],
          });
        await finger("touchStart", 550);
        for (let i = 1; i <= 10; i++) {
          await finger("touchMove", 550 - i * 25);
          await wait(16);
        }
        await finger("touchEnd");
        await wait(300);
        const hides = await P.evaluate(
          `getComputedStyle(document.querySelector("[data-hide-controls]")).display`,
        );
        if (hides !== "none")
          fail("a touch screen offers to hide the controls for good");
        const moved = from - (await P.evaluate(top));
        const { canceled, panned } = JSON.parse(
          await P.evaluate(`JSON.stringify({ canceled, panned })`),
        );
        if (moved < 200 || canceled || panned)
          fail(
            `a 250px drag up a pane in a frame moves the frame ${moved}px, with ${canceled} canceled and ${panned} moves left to the browser`,
          );
        await P.send("Emulation.setTouchEmulationEnabled", { enabled: false });
        // In a narrow window under a mouse, the strip ends before the keys.
        await P.viewport(700, 800);
        await wait(300);
        const gap = await P.evaluate(
          `document.querySelector("#viewer-bottom .keys").getBoundingClientRect().left - document.querySelector("#viewer-strip").getBoundingClientRect().right`,
        );
        if (gap < 0) fail(`the strip runs ${-gap}px under the arrow keys`);
        await P.viewport(1440, 900);
        await wait(300);
      }

      if (name === "links") {
        // Real input, since a scripted click skips the pointer events that
        // decide where a click lands.
        const mouse = (type, x, y, buttons) =>
          P.send("Input.dispatchMouseEvent", {
            type,
            x,
            y,
            button: type === "mouseMoved" && !buttons ? "none" : "left",
            buttons,
            clickCount: type === "mouseMoved" ? 0 : 1,
          });
        const touch = (type, ...points) =>
          P.send("Input.dispatchTouchEvent", {
            type,
            touchPoints: points.map(([x, y], id) => ({ x, y, id })),
          });
        const state = async () =>
          JSON.parse(
            await P.evaluate(`JSON.stringify((() => {
              const f = document.querySelector("#stage .frame").getBoundingClientRect();
              const viewer = document.querySelector("#viewer");
              return {
                followed: location.hash === "#followed",
                presses: window.presses ?? 0,
                x: Math.round(f.left), y: Math.round(f.top), w: Math.round(f.width),
                title: document.querySelector("#viewer-title").textContent,
                controls: viewer.dataset.controls ?? "",
              };
            })())`),
          );
        const forget = () =>
          P.evaluate(
            `history.replaceState(null, "", location.pathname + location.search)`,
          );
        const drag = async (x, y, dx, dy) => {
          await mouse("mousePressed", x, y, 1);
          for (let i = 1; i <= 5; i++)
            await mouse("mouseMoved", x + (dx * i) / 5, y + (dy * i) / 5, 1);
          await mouse("mouseReleased", x + dx, y + dy, 0);
          await wait(700);
        };
        await go(0);
        await wait(300);
        const at = await state();
        const [x, y] = [at.x + at.w / 2, at.y + at.w * 0.2];
        const low = at.y + at.w * 0.55;

        await mouse("mousePressed", x, y, 1);
        await mouse("mouseReleased", x, y, 0);
        await wait(150);
        if (!(await state()).followed) fail("a click on a link does nothing");
        await forget();
        await mouse("mousePressed", x, low, 1);
        await mouse("mouseReleased", x, low, 0);
        await wait(150);
        if ((await state()).presses !== 1)
          fail("a click on a button does nothing");

        await P.send("Emulation.setTouchEmulationEnabled", {
          enabled: true,
          maxTouchPoints: 2,
        });
        await touch("touchStart", [x, y]);
        await touch("touchEnd");
        await wait(500);
        const tap = await state();
        if (!tap.followed) fail("a tap on a link does nothing");
        if (tap.controls !== at.controls)
          fail("a tap on a link also changes the controls");
        await forget();

        // A drag that starts on a link swipes to the next frame, and the
        // link under its end is not followed.
        await drag(x, y, -200, 0);
        const swiped = await state();
        if (!swiped.title.includes("Two"))
          fail(`a swipe from a link lands on "${swiped.title}"`);
        if (swiped.followed) fail("a swipe follows the link under it");

        await touch("touchStart", [x - 50, y]);
        await touch("touchStart", [x - 50, y], [x + 50, y]);
        for (let i = 1; i <= 5; i++)
          await touch("touchMove", [x - 50 - i * 20, y], [x + 50 + i * 20, y]);
        await touch("touchEnd");
        await wait(500);
        const pinched = await state();
        if (pinched.w < swiped.w * 2)
          fail(`a pinch takes the frame from ${swiped.w} to ${pinched.w} wide`);
        if (pinched.followed) fail("a pinch follows the link under it");

        await drag(x, y, 60, 40);
        const panned = await state();
        if (panned.x <= pinched.x || panned.y <= pinched.y)
          fail("a drag from a link does not move a zoomed frame");
        if (panned.followed) fail("a drag follows the link under it");

        // A press that leaves the stage before it is a drag and is let go
        // there: the frame stays put as the pointer comes back.
        await mouse("mousePressed", x, y, 1);
        await P.evaluate(
          `document.querySelector("#stage").style.pointerEvents = "none"`,
        );
        await mouse("mouseReleased", x, y, 0);
        await P.evaluate(
          `document.querySelector("#stage").style.pointerEvents = ""`,
        );
        for (let i = 1; i <= 5; i++)
          await mouse("mouseMoved", x + i * 20, y, 0);
        await wait(100);
        if ((await state()).x !== panned.x)
          fail("the frame follows a pointer whose button is up");
        await P.send("Emulation.setTouchEmulationEnabled", { enabled: false });
        await forget();
        await key("0");
        await wait(400);
      }

      await P.evaluate(`document.querySelector("#viewer").close()`);
      await wait(100);
      const v = await read();
      if (v.open || v.stageFrames !== 0 || v.frameParam !== null)
        fail("closing leaves the viewer or ?frame= behind");

      if (name === "callouts") {
        // In the grid, A draws the same tags over the tiles without moving
        // one: words where a tile is wide enough, outlines everywhere.
        const tiles = `JSON.stringify([...document.querySelectorAll("#rack .frame")].map((f) => Object.values(f.getBoundingClientRect().toJSON()).map(Math.round).join()))`;
        const before = await P.evaluate(tiles);
        await key("a");
        await wait(300);
        const grid = JSON.parse(
          await P.evaluate(
            `JSON.stringify({ tags: document.querySelectorAll("#rack > .tags .tg").length, outlines: document.querySelectorAll("#rack > .tags .tg-box").length })`,
          ),
        );
        if (grid.outlines !== 9 || grid.tags < 2)
          fail(
            `A in the grid draws ${grid.tags} tags and ${grid.outlines} outlines`,
          );
        if ((await P.evaluate(tiles)) !== before)
          fail("A in the grid moves the tiles");
        await key("a");
      }

      for (const e of new Set(errors)) fail(`script error: ${e}`);
    }

    // A page that redeclares a kit helper fails to parse, and says so in a
    // chip over the empty grid rather than showing a quiet page.
    const broken = build(dir, "broken", {
      prelude: "const win = 1;",
      groups: "{}",
      states: [frame("Window", 1280, 800)],
    });
    await P.navigate(pathToFileURL(broken).href);
    await wait(400);
    const notice = await P.evaluate(
      `document.querySelector("body > [role=alert]")?.textContent ?? ""`,
    );
    if (
      !/line \d+: SyntaxError: .*'win' has already been declared/.test(notice)
    )
      fails.push(
        `FAIL broken: a page that fails to parse shows "${notice}", not the error and its line`,
      );

    // A prototype with options: a button each, the pick open first, clicks
    // and arrow keys that open one, and a row that fits a phone.
    {
      const fail = (msg) => fails.push(`FAIL prototype: ${msg}`);
      const path = join(dir, "prototype.html");
      execFileSync("node", [newPage, path, "Check: prototype", "--prototype"], {
        cwd: dir,
        stdio: "ignore",
      });
      const page = readFileSync(path, "utf8")
        .replace(
          "const options = {};",
          () =>
            `const bar = () => "", mark = "", url = ""; const options = { now: { mark: "Now", tone: "gray", note: "As it ships." }, A: { mark: "A", name: "Arrow", note: "An arrow." }, B: { mark: "B", name: "Steady line", note: "A line.", pick: true } };`,
        )
        .replace(">The screen<", () => ">${option}<");
      writeFileSync(path, page);
      errors.length = 0;
      const url = pathToFileURL(path).href;
      const state = async () =>
        JSON.parse(
          await P.evaluate(`JSON.stringify({
            drawn: document.querySelector("#screen").textContent.trim(),
            open: [...document.querySelectorAll('#options [aria-pressed="true"]')].map((b) => b.dataset.option).join(),
            stars: [...document.querySelectorAll("#options button:has(svg)")].map((b) => b.dataset.option).join(),
            note: document.querySelector("#note").textContent,
            param: new URLSearchParams(location.search).get("option"),
          })`),
        );
      const expect = async (when, key, note) => {
        const s = await state();
        if (
          s.drawn !== key ||
          s.open !== key ||
          s.note !== note ||
          s.stars !== "B"
        )
          fail(`${when} reads ${JSON.stringify(s)}, not option ${key}`);
        return s;
      };
      await P.viewport(1440, 900);
      await P.navigate(url);
      await wait(400);
      await expect("opened", "B", "A line.");
      await key("ArrowRight");
      const stepped = await expect("ArrowRight", "now", "As it ships.");
      if (stepped.param !== "now") fail(`leaves ?option=${stepped.param}`);
      await P.evaluate(
        `document.querySelector('#options [data-option="A"]').click()`,
      );
      await expect("a click", "A", "An arrow.");
      await P.navigate(`${url}?option=A`);
      await wait(400);
      await expect("?option=A", "A", "An arrow.");
      await P.viewport(390, 760);
      await wait(300);
      const wide = await P.evaluate(
        `Math.max(...[...document.querySelectorAll("#options button")].map((b) => b.getBoundingClientRect().right))`,
      );
      if (wide > 390) fail(`the options run to ${wide}px on a phone`);

      // One with choices: a titled list each, picked by a click or the
      // address, and a screen with the whole height beside them.
      writeFileSync(
        path,
        page
          .replace(
            /const options = \{.*\};/,
            () =>
              `const choices = { size: { name: "Size", options: { s: { mark: "A", name: "Small", pick: true }, l: { mark: "B", name: "Large", note: "Large one." } } }, tone: { name: "Tone", options: { warm: { name: "Warm" }, cool: { name: "Cool" } } } }; const chosen = { size: "s", tone: "warm" };`,
          )
          .replace(/let option = .*;/, "")
          .replace(">${option}<", () => ">${chosen.size}-${chosen.tone}<")
          .replace(
            "const SCREEN = {",
            `const SCREEN = { off: (ask) => ask === "tone" && chosen.size === "l" ? "No tone here." : "",`,
          ),
      );
      const picks = async () =>
        JSON.parse(
          await P.evaluate(`JSON.stringify({
            drawn: document.querySelector("#screen").textContent.trim(),
            on: [...document.querySelectorAll('#panel [aria-pressed="true"]')].map((b) => b.dataset.pick).join(),
            stars: [...document.querySelectorAll("#panel button:has(svg)")].map((b) => b.textContent).join(),
            notes: [...document.querySelectorAll("#panel .note")].map((n) => n.textContent).join("|"),
            search: location.search,
          })`),
        );
      const picked = async (when, want) => {
        const s = JSON.stringify(await picks());
        if (s !== JSON.stringify(want))
          fail(`choices ${when} read ${s}, not ${JSON.stringify(want)}`);
      };
      await P.viewport(1440, 900);
      await P.navigate(`${url}?tone=cool`);
      await wait(400);
      await picked("opened at ?tone=cool", {
        drawn: "s-cool",
        on: "s,cool",
        stars: "ASmall",
        notes: "|",
        search: "?tone=cool",
      });
      await P.evaluate(`document.querySelector('[data-pick="l"]').click()`);
      await picked("after a click", {
        drawn: "l-cool",
        on: "l,cool",
        stars: "ASmall",
        notes: "Large one.|No tone here.",
        search: "?tone=cool&size=l",
      });
      const gap = JSON.parse(
        await P.evaluate(`JSON.stringify((() => {
          const s = document.querySelector("#screen").getBoundingClientRect();
          const p = document.querySelector("#panel").getBoundingClientRect();
          return { left: s.left - p.right, right: innerWidth - s.right };
        })())`),
      );
      if (gap.left < 0 || gap.left > 40 || gap.right > 40)
        fail(`the screen beside the choices leaves ${JSON.stringify(gap)}`);
      for (const e of new Set(errors)) fail(`script error: ${e}`);
    }
  } finally {
    chrome.close?.();
  }
  return { fails, dir };
}

if (
  process.argv[1] &&
  realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  const k = process.argv.indexOf("--keep");
  let result;
  try {
    result = await run({ keep: k > 0 ? process.argv[k + 1] : undefined });
  } catch (e) {
    console.log(
      `FAIL chromium: ${e instanceof ChromeError ? "" : "unexpected error: "}${e.message}`,
    );
    process.exit(3);
  }
  for (const line of result.fails) console.log(line);
  console.log(
    result.fails.length
      ? `${result.fails.length} FAIL. Pages are in ${result.dir}.`
      : `wireframe-check: ${Object.keys(FIXTURES).length} pages pass.`,
  );
  process.exit(result.fails.length ? 1 : 0);
}
