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
// on one line, a dot is on its line, and nothing leaves the page. Skipped where
// no Chromium is downloaded, as on CI.
const LONG =
  "A label long enough that it has to wrap somewhere, with a note about what was counted";
const PARTS = `<header><hgroup><h1>Parts hold</h1></hgroup></header>
<section class="hero"><ul class="bars">
<li data-level><span>Short</span><span class="bar" style="--v:40%"></span><span>12</span></li>
<li><span>${LONG}</span><span class="bar" style="--v:90%"></span><span>1,204 minutes</span></li></ul>
<ul class="lanes"><li data-level><span>Install</span><span class="lane"><i style="--w:22%"></i></span><span>46 s</span></li></ul>
<ul class="legend"><li data-level data-c="1"><b>Ana</b><span>lead</span></li></ul></section>
<section><h2>Timeline</h2><ol class="timeline">
<li data-dated><time>14:02</time> Words with <code>code</code> in them.</li>
<li data-dated class="open"><time>1982</time><div>A div</div></li>
<li data-dated data-tone="bad"><time>October 14, 2026</time><p>A paragraph.</p></li>
<li data-dated><time>Winter 1982</time><b>Bold.</b> ${LONG}</li>
<li>No date</li></ol></section>
<section><h2>A page's own row</h2><style>.own{list-style:none;padding:0}.own>li{display:grid;grid-template-columns:4rem 1fr}</style>
<ul class="own"><li data-level><time>1982</time><div>A div</div></li><li data-level><b>1989</b><span>A span</span></li><li data-level><span>2004</span><p>A paragraph</p></li></ul></section>
<section><h2>Records</h2><style>.mine td{padding:0.7rem 0.8rem 0.7rem 0}.mine td:nth-child(2){width:30%}</style>
<table class="cards mine"><thead><tr><th>Where</th><th>How they used it</th><th class="n">Count</th></tr></thead><tbody>
<tr><td>Wikipedia</td><td data-value>${LONG}</td><td data-value class="n">3</td></tr>
<tr data-tone="good"><td>Toned</td><td data-value><p>A paragraph</p></td><td data-value class="n">1</td></tr>
<tr><th scope="row">Row header</th><td data-value>${LONG}</td><td data-value class="n">2</td></tr>
<tr data-tone="good"><th scope="row">Toned header</th><td data-value>Short</td><td data-value class="n">4</td></tr>
<tr><td>Last</td><td data-value>Short</td><td data-value class="n">5</td></tr></tbody></table>
<p><span class="tag">${LONG}</span></p></section>`;

// Runs in the page: one line per problem at the current width.
function measure() {
  const problems: string[] = [];
  const phone = innerWidth < 600;
  // The first line of an element's own text.
  const line = (el: Element | Text) => {
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (
      let n = el instanceof Text ? el : walk.nextNode();
      n;
      n = walk.nextNode()
    ) {
      if (!n.textContent?.trim()) continue;
      const range = document.createRange();
      range.selectNodeContents(n);
      const r = range.getClientRects()[0];
      if (r) return { mid: (r.top + r.bottom) / 2, left: r.left };
    }
    return null;
  };
  const name = (el: Element) => (el.textContent ?? "").trim().slice(0, 24);
  for (const row of document.querySelectorAll("[data-level]")) {
    const mids = [...row.children].flatMap((c) => line(c)?.mid ?? []);
    if (Math.max(...mids) - Math.min(...mids) > 1.5)
      problems.push(`${name(row)}: its words are not level`);
  }
  for (const li of document.querySelectorAll<HTMLElement>("[data-dated]")) {
    const time = li.querySelector("time");
    const next = time?.nextSibling;
    const date = time && line(time);
    const words =
      (next instanceof Text || next instanceof Element) && line(next);
    if (!date || !words) {
      problems.push(`${name(li)}: no date or words`);
      continue;
    }
    if (!phone && Math.abs(date.mid - words.mid) > 1.5)
      problems.push(`${name(li)}: date and words are not level`);
    if (
      phone &&
      (date.mid >= words.mid || Math.abs(date.left - words.left) > 1)
    )
      problems.push(`${name(li)}: date is not above its words`);
    const box = li.getBoundingClientRect();
    const dot = getComputedStyle(li, "::before");
    const rail = getComputedStyle(li, "::after");
    const px = (v: string) => Number.parseFloat(v);
    const center = px(dot.left) + px(dot.width) / 2;
    if (Math.abs(center - (px(rail.left) + px(rail.borderLeftWidth) / 2)) > 0.6)
      problems.push(`${name(li)}: the dot is off its line`);
    if (Math.abs(box.top + px(dot.top) + px(dot.height) / 2 - date.mid) > 1.5)
      problems.push(`${name(li)}: the dot is off its date`);
  }
  const values = [...document.querySelectorAll("[data-value]")];
  if (
    phone &&
    new Set(values.map((v) => Math.round(line(v)?.left ?? 0))).size > 1
  )
    problems.push("card values start at different edges");
  if (phone)
    for (const head of document.querySelectorAll("table.cards tbody th")) {
      const { borderRightWidth, borderBottomWidth } = getComputedStyle(head);
      if (borderRightWidth !== "0px" || borderBottomWidth !== "0px")
        problems.push(`${name(head)}: a card's name has cell lines`);
      const value = head.nextElementSibling;
      if (
        value &&
        Math.abs((line(head)?.left ?? 0) - value.getBoundingClientRect().left) >
          1
      )
        problems.push(`${name(head)}: a card's name is off its edge`);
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
