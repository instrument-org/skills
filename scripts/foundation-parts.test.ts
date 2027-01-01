import { execFile } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { promisify } from "node:util";
import { describe, expect, it } from "vitest";
import { findChrome, launch } from "../tools/page-check/chrome.mjs";

// The stylesheet's own parts, filled with awkward content and measured in a
// downloaded Chromium on a desk and on phones: what sits side by side starts
// on one line, and nothing leaves the page. Skipped where no Chromium is
// downloaded, as on CI.
const LONG =
  "A label long enough that it has to wrap somewhere, with a note about what was counted";
const PARTS = `<header><hgroup><h1>Parts hold</h1></hgroup></header>
<section class="hero"><ul class="bars">
<li data-level><span>Short</span><span class="bar" style="--v:40%"></span><span>12</span></li>
<li><span>${LONG}</span><span class="bar" style="--v:90%"></span><span>1,204 minutes</span></li></ul>
<ul class="lanes"><li data-level><span>Install</span><span class="lane"><i style="--w:22%"></i></span><span>46 s</span></li></ul>
<ul class="legend"><li data-level data-c="1"><b>Ana</b><span>lead</span></li></ul></section>
<section><h2>A page's own row</h2><style>.own{list-style:none;padding:0}.own>li{display:grid;grid-template-columns:4rem 1fr}</style>
<ul class="own"><li data-level><time>1982</time><div>A div</div></li><li data-level><b>1989</b><span>A span</span></li><li data-level><span>2004</span><p>A paragraph</p></li></ul></section>
<section><h2>A long tag</h2><p><span class="tag">${LONG}</span></p></section>`;

// Runs in the page: one line per problem at the current width.
function measure() {
  const problems: string[] = [];
  // The first line of an element's own text.
  const line = (el: Element) => {
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      if (!n.textContent?.trim()) continue;
      const range = document.createRange();
      range.selectNodeContents(n);
      const r = range.getClientRects()[0];
      if (r) return (r.top + r.bottom) / 2;
    }
    return null;
  };
  const name = (el: Element) => (el.textContent ?? "").trim().slice(0, 24);
  for (const row of document.querySelectorAll("[data-level]")) {
    const mids = [...row.children].flatMap((c) => line(c) ?? []);
    if (Math.max(...mids) - Math.min(...mids) > 1.5)
      problems.push(`${name(row)}: its words are not level`);
  }
  const wide = document.documentElement.clientWidth;
  for (const el of document.querySelectorAll("section *"))
    if (el.getBoundingClientRect().right > wide + 1)
      problems.push(`${el.className || el.tagName}: leaves the page`);
  return problems;
}

describe.skipIf(!findChrome().bin)("the stylesheet's parts in Chromium", () => {
  it("line up under awkward content", { timeout: 120000 }, async () => {
    const dir = mkdtempSync(join(tmpdir(), "foundation-parts-"));
    writeFileSync(
      join(dir, "page.html"),
      `<!doctype html>
<!-- direction: reader="a developer" point="parts hold" -->
<html lang="en" data-layout="wide" data-feel="minimal">
<head><title>Parts hold</title><meta name="description" content="Parts under awkward content."></head>
<body>${PARTS}</body></html>`,
    );
    await promisify(execFile)(
      "node",
      [
        join(import.meta.dirname, "../skills/instrument-page/page.mjs"),
        "page.html",
      ],
      { cwd: dir },
    ).catch(() => {});
    const { page, close } = await launch();
    const found: Record<number, string[]> = {};
    try {
      await page.navigate(pathToFileURL(join(dir, "page.html")).href);
      for (const width of [1280, 768, 430, 390, 320]) {
        await page.viewport(width, 900, { mobile: width < 600 });
        found[width] = await page.evaluate(
          `new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))).then(() => (${measure})())`,
        );
      }
    } finally {
      close();
    }
    expect(found).toEqual({ 1280: [], 768: [], 430: [], 390: [], 320: [] });
  });
});
