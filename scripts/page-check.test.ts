import { execFile, spawn } from "node:child_process";
import {
  mkdtempSync,
  type PathLike,
  readFileSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { promisify } from "node:util";
import { describe, expect, it, vi } from "vitest";
import { findChrome, launch } from "../tools/page-check/chrome.mjs";

// A fake disk holding exactly these files, for findChrome's exists and read.
function disk(...files: string[]) {
  const dirs = new Set(
    files.flatMap((f) =>
      f
        .split("/")
        .slice(1, -1)
        .map((_, i, parts) => "/" + parts.slice(0, i + 1).join("/")),
    ),
  );
  const exists = (p: PathLike) =>
    dirs.has(String(p)) || files.includes(String(p));
  const read = (dir: string) => {
    const names = new Set(
      [...dirs, ...files]
        .filter((p) => p.startsWith(dir + "/"))
        .map((p) => p.slice(dir.length + 1).split("/")[0] ?? ""),
    );
    return [...names].map((name) => ({
      name,
      isDirectory: () => dirs.has(`${dir}/${name}`),
    }));
  };
  return { exists, read };
}

describe("findChrome", () => {
  it.each<[string, NodeJS.ProcessEnv, string[], { bin: string }]>([
    [
      "an override that exists wins",
      { PAGE_CHECK_CHROME: "/opt/x/chrome" },
      ["/opt/x/chrome"],
      { bin: "/opt/x/chrome" },
    ],
    [
      "the newest headless shell in Playwright's cache comes first",
      {},
      [
        "/Users/a/Library/Caches/ms-playwright/chromium_headless_shell-1190/chrome-headless-shell-mac-arm64/chrome-headless-shell",
        "/Users/a/Library/Caches/ms-playwright/chromium_headless_shell-1200/chrome-headless-shell-mac-arm64/chrome-headless-shell",
        "/Users/a/Library/Caches/ms-playwright/chromium-1200/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
      ],
      {
        bin: "/Users/a/Library/Caches/ms-playwright/chromium_headless_shell-1200/chrome-headless-shell-mac-arm64/chrome-headless-shell",
      },
    ],
    [
      "agent-browser's download is found",
      {},
      [
        "/Users/a/.agent-browser/browsers/chrome-140/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
      ],
      {
        bin: "/Users/a/.agent-browser/browsers/chrome-140/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
      },
    ],
  ])("%s", (_name, env, files, expected) => {
    expect(
      findChrome({
        env,
        platform: "darwin",
        home: "/Users/a",
        ...disk(...files),
      }),
    ).toEqual(expected);
  });

  // The user's own browser is never launched, even when it is all there is.
  it("never falls back to an installed browser", () => {
    expect(
      findChrome({
        env: {},
        platform: "darwin",
        home: "/Users/a",
        ...disk(
          "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
          "/Users/a/Applications/Chromium.app/Contents/MacOS/Chromium",
        ),
      }).error,
    ).toMatchInlineSnapshot(
      `"no downloaded Chromium found in /Users/a/.agent-browser/browsers, /Users/a/Library/Caches/ms-playwright, /Users/a/.cache/puppeteer. Set PAGE_CHECK_CHROME=/path/to/chromium, or download one with \`npx playwright install chromium-headless-shell\`. A browser installed in Applications is never used."`,
    );
  });

  it("fails loudly on an override that does not exist", () => {
    expect(
      findChrome({
        env: { PAGE_CHECK_CHROME: "/nope/chrome" },
        platform: "linux",
        home: "/h",
        ...disk("/h/.cache/ms-playwright/chromium-1200/chrome-linux/chrome"),
      }),
    ).toEqual({
      error: "PAGE_CHECK_CHROME is set to /nope/chrome, which does not exist",
    });
  });
});

// Skipped, like every suite below that needs it, where no Chromium is
// downloaded, as on CI.
const browser = findChrome();

describe.skipIf(!browser.bin)("a script that never closes Chrome", () => {
  const CHROME = pathToFileURL(
    join(import.meta.dirname, "../tools/page-check/chrome.mjs"),
  ).href;
  const alive = (pid: number) => {
    try {
      process.kill(pid, 0);
      return true;
    } catch {
      return false;
    }
  };

  it.each([
    ["throws", 'throw new Error("stopped early");', undefined],
    ["is killed", "setInterval(() => {}, 1000);", "SIGKILL" as const],
  ])(
    "leaves none running when it %s",
    async (_name, ending, signal) => {
      const script = spawn(
        process.execPath,
        [
          "--input-type=module",
          "--eval",
          `import { launch } from ${JSON.stringify(CHROME)};
const { pid } = await launch();
console.log(pid);
${ending}`,
        ],
        { stdio: ["ignore", "pipe", "ignore"] },
      );
      const pid = await new Promise<number>((resolve) =>
        script.stdout.once("data", (d) => resolve(Number(d))),
      );
      expect(pid).toBeGreaterThan(0);
      if (signal) script.kill(signal);
      await vi.waitFor(() => expect(alive(pid)).toBe(false), {
        timeout: 10000,
      });
    },
    30000,
  );
});

// The skill's in-page probe, run through the dev tool.
describe.skipIf(!browser.bin)("lib/probe.js in Chromium", () => {
  const CHECK = join(import.meta.dirname, "../tools/page-check/check.mjs");
  const page = (extra: string) => `<!doctype html>
<!-- direction: reader="parents" point="the late bus costs less" layout=column feel=minimal hero="two bars" -->
<html lang="en" data-layout="column" data-feel="minimal">
<head><title>The late bus costs less</title><meta name="description" content="The 4:10 bus is $12 cheaper per child than the 3:30 bus."></head>
<body><header><hgroup><p>For class parents</p><h1>The late bus costs less</h1></hgroup></header>
<section class="hero"><svg viewBox="0 0 400 120" width="400" height="120" role="img" aria-label="Two bars"><rect x="0" y="10" width="300" height="40" data-c="1"></rect><rect x="0" y="70" width="220" height="40" data-c="2"></rect></svg></section>
${extra}
<footer><p>Made from the October quote.</p></footer></body></html>`;
  const probe = async (html: string) => {
    const dir = mkdtempSync(join(tmpdir(), "page-check-"));
    writeFileSync(join(dir, "page.html"), html);
    const result = await promisify(execFile)(
      "node",
      [CHECK, "page.html", "--out", join(dir, "shots")],
      { cwd: dir, timeout: 120000 },
    ).catch((e: { stdout: string }) => e);
    return result.stdout
      .split("\n")
      .filter((l) => /^ {2}(FAIL|NOTE|pass|\d+ FAIL)/.test(l))
      .map((l) => l.trim().replace(/ -> .*/, ""));
  };

  it("passes a clean page", { timeout: 120000 }, async () => {
    expect(await probe(page(""))).toEqual(["pass"]);
  });

  it(
    "reports a table squeezed into the column",
    { timeout: 120000 },
    async () => {
      const cell =
        "The parser keeps only the keys it knows, the writer emits only those keys again, and anything another client added is gone at the next save";
      const row = (n: number) =>
        `<tr>${Array.from({ length: n }, () => `<td>${cell}</td>`).join("")}</tr>`;
      const table = (n: number) =>
        `<section><h2>What each file keeps</h2><table>${row(n)}${row(n)}</table></section>`;
      expect(await probe(page(table(3) + table(4)))).toMatchInlineSnapshot(`
        [
          "FAIL cramped: section > table "The parser keeps only the keys it knows, the wri": 6 of 6 cells wrap at under 5 words a line in a 672px box, with 1216px free for it at 1280",
          "1 FAIL. Fix each by fixing what it names, rebuild with page.mjs, reopen the page and run this again.",
        ]
      `);
    },
  );

  it("reports a planted overlap", { timeout: 120000 }, async () => {
    expect(
      await probe(
        page(
          `<section><div style="position:relative;height:60px"><p style="position:absolute;left:0;top:0;margin:0">Pickup at the north gate</p><p style="position:absolute;left:20px;top:4px;margin:0">Drop off at the library</p></div></section>`,
        ),
      ),
    ).toMatchInlineSnapshot(`
      [
        "FAIL overlap: section > div > p "Pickup at the north gate": overlaps "Drop off at the library" (section > div > p) by 161x10px at 1280 and 390",
        "1 FAIL. Fix each by fixing what it names, rebuild with page.mjs, reopen the page and run this again.",
      ]
    `);
  });

  it(
    "measures contrast against a panel behind the words far down a long page",
    { timeout: 120000 },
    async () => {
      const words = (color: string) =>
        `<section><h2>Pickup</h2><div style="position:relative;height:90px"><div style="position:absolute;inset:0;background:#111"></div><p style="position:absolute;left:20px;top:20px;margin:0;color:${color}">North gate at 4:10</p></div></section><div style="height:1600px"></div>`;
      expect(await probe(page(words("#fff") + words("#fff")))).toEqual([
        "pass",
      ]);
      expect(
        (await probe(page(words("#fff") + words("#222")))).map((l) =>
          l.replace(/ .*/, ""),
        ),
      ).toEqual(["FAIL", "1"]);
    },
  );

  it(
    "draws lines marked with a fill class and reports one with no stroke",
    { timeout: 120000 },
    async () => {
      expect(
        await probe(
          page(
            `<section><h2>Who it reaches</h2><svg viewBox="0 0 400 60" width="400" height="60" role="img" aria-label="Arrows"><line x1="0" y1="10" x2="380" y2="10" class="ink" stroke-width="2"></line><line x1="0" y1="30" x2="380" y2="30" data-tone="bad" stroke-width="2"></line><line x1="0" y1="50" x2="380" y2="50" class="paper" stroke-width="2"></line></svg></section>`,
          ),
        ),
      ).toMatchInlineSnapshot(`
        [
          "FAIL unseen: section > svg > line.paper "paper": line has no stroke, so it draws nothing at 1280 and 390",
          "1 FAIL. Fix each by fixing what it names, rebuild with page.mjs, reopen the page and run this again.",
        ]
      `);
    },
  );
});

// The share widget publishes window.__instrumentSource, the page as its file
// had it before any of its scripts ran.
describe.skipIf(!browser.bin)("the share copy in Chromium", () => {
  const PAGE = join(import.meta.dirname, "../skills/instrument-page/page.mjs");

  it(
    "is the built file, with scripts inside sections and beside what they draw",
    { timeout: 120000 },
    async () => {
      const dir = mkdtempSync(join(tmpdir(), "page-snap-"));
      writeFileSync(
        join(dir, "page.html"),
        `<!doctype html>
<html lang="en"><head><title>Every section survives sharing</title></head>
<body><header><h1>Every section survives sharing</h1></header>
<section class="hero"><div id="demo"><p id="first">As written.</p><script>document.getElementById("first").textContent = "Changed.";</script><p>After the script.</p></div><p>After its box.</p></section>
<section><h2>Chart</h2><svg id="chart"></svg></section>
<script>document.getElementById("chart").innerHTML = "<rect width='10' height='10'></rect>";</script>
<section><h2>Code</h2><pre>npm test</pre></section>
</body></html>`,
      );
      await promisify(execFile)("node", [PAGE, "page.html"], {
        cwd: dir,
      }).catch(() => {});
      const chrome = await launch();
      try {
        await chrome.page.navigate(pathToFileURL(join(dir, "page.html")).href);
        const built = readFileSync(join(dir, "page.html"), "utf8");
        // Both parsed the same way, so only what the scripts changed can differ.
        const copy = await chrome.page.evaluate(`(() => {
          const parse = (s) => {
            const d = new DOMParser().parseFromString(s, "text/html");
            d.documentElement.removeAttribute("data-theme");
            return d.documentElement.outerHTML;
          };
          return parse(window.__instrumentSource) === parse(${JSON.stringify(built)}) || window.__instrumentSource;
        })()`);
        expect(copy).toBe(true);
      } finally {
        chrome.close();
      }
    },
  );
});

describe.skipIf(!browser.bin)("card tables in Chromium", () => {
  const PAGE = join(import.meta.dirname, "../skills/instrument-page/page.mjs");

  it(
    "labels each cell with its column's header",
    { timeout: 120000 },
    async () => {
      const dir = mkdtempSync(join(tmpdir(), "page-cards-"));
      writeFileSync(
        join(dir, "page.html"),
        `<!doctype html>
<html lang="en"><head><title>Desks compared</title></head>
<body><header><h1>Desks compared</h1></header>
<table class="cards hero">
<thead><tr><th scope="col">Desk</th><th scope="col">Height range</th><th scope="col" data-label="Wobble">Wobble at full height</th><th scope="col">Price</th></tr></thead>
<tbody>
<tr><th scope="row">Uplift V2</th><td>25.3 to 50.8 in</td><td>Low</td><td data-label="Sale price">$599</td></tr>
<tr><th scope="row">IKEA Bekant</th><td colspan="2">Not published</td><td>$449</td></tr>
</tbody></table>
</body></html>`,
      );
      await promisify(execFile)("node", [PAGE, "page.html"], {
        cwd: dir,
      }).catch(() => {});
      const chrome = await launch();
      try {
        await chrome.page.navigate(pathToFileURL(join(dir, "page.html")).href);
        const labels = await chrome.page.evaluate(
          `[...document.querySelectorAll("tbody tr")].map((tr) => [...tr.cells].map((c) => (c.dataset.label ?? "-") + ": " + c.textContent))`,
        );
        expect(labels).toMatchInlineSnapshot(`
          [
            [
              "-: Uplift V2",
              "Height range: 25.3 to 50.8 in",
              "Wobble: Low",
              "Sale price: $599",
            ],
            [
              "-: IKEA Bekant",
              "Height range: Not published",
              "Price: $449",
            ],
          ]
        `);
      } finally {
        chrome.close();
      }
    },
  );
});
