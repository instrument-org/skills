// Headless Chromium over the DevTools protocol, with no npm dependency (Node
// 22 has fetch and WebSocket built in). Every wait has a deadline, and every
// failure throws a ChromeError whose message says what happened, so a caller
// can never mistake "Chromium did not run" for "the page is fine".
//
// A development and eval tool only: nothing under skills/ imports it.

import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readdirSync, rmSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join } from "node:path";

export class ChromeError extends Error {}

// Downloaded browsers only. A browser the user installed in /Applications (or
// Program Files, or /usr/bin) is never launched: on macOS, starting the user's
// real Chrome from another app raises an App Management permission prompt
// attributed to that app, and an updater-managed browser is not a fixed thing
// to measure against anyway.
const CACHES = {
  darwin: (home) => [
    join(home, ".agent-browser", "browsers"),
    join(home, "Library", "Caches", "ms-playwright"),
    join(home, ".cache", "puppeteer"),
  ],
  win32: (home, env) => [
    join(home, ".agent-browser", "browsers"),
    join(env.LOCALAPPDATA || join(home, "AppData", "Local"), "ms-playwright"),
    join(home, ".cache", "puppeteer"),
  ],
  linux: (home) => [
    join(home, ".agent-browser", "browsers"),
    join(home, ".cache", "ms-playwright"),
    join(home, ".cache", "puppeteer"),
  ],
};
// The headless shell first: a plain binary with no app bundle and no updater.
const BINARIES = [
  /^chrome-headless-shell(\.exe)?$/,
  /^headless_shell(\.exe)?$/,
  /^Google Chrome for Testing$/,
  /^Chromium$/,
  /^chrome(\.exe)?$/,
];

// Every file under dir, a few levels down, as [path, name]. Browser caches are
// <cache>/<browser>-<version>/<platform>/<binary>, or that inside an .app bundle.
function walk(dir, depth, exists = existsSync, read = readdirSync) {
  if (depth < 0 || !exists(dir)) return [];
  let entries;
  try {
    entries = read(dir, { withFileTypes: true });
  } catch {
    return [];
  }
  return entries.flatMap((e) =>
    e.isDirectory()
      ? walk(join(dir, e.name), depth - 1, exists, read)
      : [[join(dir, e.name), e.name]],
  );
}

// Returns { bin } for the browser to run, or { error } saying how to get one.
// PAGE_CHECK_CHROME overrides the search; when it is set and wrong, that is
// the error, rather than a quiet fall back to another browser.
/**
 * @param {{
 *   env?: Record<string, string | undefined>,
 *   platform?: string,
 *   home?: string,
 *   exists?: (path: string) => boolean,
 *   read?: (dir: string, options: { withFileTypes: true }) => { name: string, isDirectory(): boolean }[],
 * }} [options]
 * @returns {{ bin: string, error?: undefined } | { bin?: undefined, error: string }}
 */
export function findChrome({
  env = process.env,
  platform = process.platform,
  home = homedir(),
  exists = existsSync,
  read = readdirSync,
} = {}) {
  const override = env.PAGE_CHECK_CHROME;
  if (override)
    return exists(override)
      ? { bin: override }
      : {
          error: `PAGE_CHECK_CHROME is set to ${override}, which does not exist`,
        };
  const roots = (CACHES[platform] ?? CACHES.linux)(home, env);
  const found = roots.flatMap((root) => walk(root, 6, exists, read));
  for (const re of BINARIES) {
    const hits = found
      .filter(([, name]) => re.test(name))
      .map(([path]) => path)
      // The newest download first: cache folders end in a version or a revision.
      .sort((a, b) => b.localeCompare(a, "en", { numeric: true }));
    if (hits.length) return { bin: hits[0] };
  }
  return {
    error: `no downloaded Chromium found in ${roots.join(", ")}. Set PAGE_CHECK_CHROME=/path/to/chromium, or download one with \`npx playwright install chromium-headless-shell\`. A browser installed in Applications is never used.`,
  };
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function withDeadline(promise, ms, what) {
  let t;
  return Promise.race([
    promise,
    new Promise(
      (_, rej) =>
        (t = setTimeout(
          () =>
            rej(
              new ChromeError(
                `${what} took longer than ${Math.round(ms / 1000)}s`,
              ),
            ),
          ms,
        )),
    ),
  ]).finally(() => clearTimeout(t));
}

// Starts Chrome and returns { page, close, pid }. page has send(method, params),
// navigate(url), evaluate(expr), screenshot(opts) and on(event, fn).
export async function launch({ timeoutMs = 15000 } = {}) {
  const { bin, error } = findChrome();
  if (!bin) throw new ChromeError(error);
  const profile = mkdtempSync(
    join(process.env.TMPDIR || tmpdir(), "page-check-chrome-"),
  );
  const args = [
    "--headless=new",
    "--remote-debugging-port=0",
    // Chrome quits when this pipe closes, however this process ended.
    "--remote-debugging-pipe",
    `--user-data-dir=${profile}`,
    "--no-first-run",
    "--no-default-browser-check",
    "--hide-scrollbars",
    "--mute-audio",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--disable-extensions",
    // Chrome refuses to start its sandbox as root, which is how containers run.
    ...(process.getuid?.() === 0 ? ["--no-sandbox"] : []),
    "about:blank",
  ];
  let proc;
  try {
    proc = spawn(bin, args, {
      stdio: ["ignore", "ignore", "pipe", "pipe", "pipe"],
    });
  } catch (e) {
    rmSync(profile, { recursive: true, force: true });
    throw new ChromeError(`could not start ${bin}: ${e.message}`);
  }
  let stderr = "";
  let exited = null;
  proc.on("exit", (code, signal) => (exited = { code, signal }));
  proc.on("error", (e) => (exited = { code: -1, signal: e.message }));
  const close = () => {
    process.off("exit", close);
    try {
      proc.kill("SIGKILL");
    } catch {
      // Chrome is already gone; nothing to stop.
    }
    try {
      rmSync(profile, { recursive: true, force: true });
    } catch {
      // A profile file still locked on Windows; the temp dir is cleaned by the OS.
    }
  };
  // A script that throws or exits early never calls close itself.
  process.once("exit", close);
  const wsUrl = await withDeadline(
    new Promise((resolve, reject) => {
      proc.stderr.on("data", (d) => {
        stderr += d;
        const m = stderr.match(/DevTools listening on (ws:\/\/\S+)/);
        if (m) resolve(m[1]);
      });
      proc.on("exit", () =>
        reject(
          new ChromeError(
            `Chrome exited before it was ready (${JSON.stringify(exited)}): ${stderr.trim().slice(-400) || "no output"}`,
          ),
        ),
      );
      proc.on("error", (e) =>
        reject(new ChromeError(`Chrome failed to start: ${e.message}`)),
      );
    }),
    timeoutMs,
    "starting Chrome",
  ).catch((e) => {
    close();
    throw e;
  });

  const port = new URL(wsUrl).port;
  let target;
  try {
    const list = await withDeadline(
      fetch(`http://127.0.0.1:${port}/json/list`).then((r) => r.json()),
      5000,
      "listing Chrome tabs",
    );
    target = list.find((t) => t.type === "page");
    if (!target) throw new ChromeError("Chrome started with no page tab");
  } catch (e) {
    close();
    throw e instanceof ChromeError
      ? e
      : new ChromeError(`could not reach Chrome on port ${port}: ${e.message}`);
  }

  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await withDeadline(
    new Promise((r, j) => {
      ws.onopen = r;
      ws.onerror = () => j(new ChromeError("DevTools socket failed to open"));
    }),
    5000,
    "opening the DevTools socket",
  ).catch((e) => {
    close();
    throw e;
  });
  let id = 0;
  const waiting = new Map();
  const listeners = new Map();
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && waiting.has(m.id)) {
      const { resolve, reject } = waiting.get(m.id);
      waiting.delete(m.id);
      if (m.error)
        reject(new ChromeError(`${m.error.message} (${m.error.code})`));
      else resolve(m.result);
    } else if (m.method) {
      if (m.method === "Page.javascriptDialogOpening")
        send("Page.handleJavaScriptDialog", { accept: true }).catch(() => {});
      for (const fn of listeners.get(m.method) ?? []) fn(m.params);
    }
  };
  ws.onclose = () => {
    for (const { reject } of waiting.values())
      reject(
        new ChromeError(
          "Chrome closed the DevTools connection (it crashed or was killed)",
        ),
      );
    waiting.clear();
  };
  const send = (method, params = {}, ms = 20000) =>
    withDeadline(
      new Promise((resolve, reject) => {
        const i = ++id;
        waiting.set(i, { resolve, reject });
        ws.send(JSON.stringify({ id: i, method, params }));
      }),
      ms,
      `Chrome ${method}`,
    );
  const on = (method, fn) => {
    if (!listeners.has(method)) listeners.set(method, []);
    listeners.get(method).push(fn);
    return () =>
      listeners.set(
        method,
        listeners.get(method).filter((f) => f !== fn),
      );
  };
  const once = (method, ms) => {
    let off;
    return withDeadline(
      new Promise(
        (r) =>
          (off = on(method, (p) => {
            off();
            r(p);
          })),
      ),
      ms,
      `waiting for ${method}`,
    ).finally(() => off?.());
  };

  await send("Page.enable");
  await send("Runtime.enable");

  const evaluate = async (expression, ms = 20000) => {
    const r = await send(
      "Runtime.evaluate",
      { expression, returnByValue: true, awaitPromise: true },
      ms,
    );
    if (r.exceptionDetails)
      throw new ChromeError(
        `script in page failed: ${r.exceptionDetails.exception?.description?.split("\n")[0] ?? r.exceptionDetails.text}`,
      );
    return r.result.value;
  };

  // Sets the viewport (CSS px). mobile=true gives a real phone layout at
  // widths headless Chrome's window will not go down to.
  const viewport = (width, height, { mobile = false, dark = false } = {}) =>
    Promise.all([
      send("Emulation.setDeviceMetricsOverride", {
        width,
        height,
        deviceScaleFactor: 1,
        mobile,
        screenWidth: width,
        screenHeight: height,
      }),
      send("Emulation.setEmulatedMedia", {
        features: [
          { name: "prefers-color-scheme", value: dark ? "dark" : "light" },
        ],
      }),
    ]);

  const navigate = async (url, { loadMs = 10000 } = {}) => {
    const loaded = once("Page.loadEventFired", loadMs);
    const r = await send("Page.navigate", { url });
    if (r.errorText)
      throw new ChromeError(`Chrome could not open ${url}: ${r.errorText}`);
    try {
      await loaded;
    } catch {
      // A slow font or CDN script held the load event; measure what has rendered.
      loaded.catch(() => {});
    }
    await evaluate(
      `Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 2500))]).then(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))))`,
      8000,
    );
    await sleep(250);
  };

  const screenshot = async ({ width, height, clipHeight }) => {
    const h = Math.min(clipHeight ?? height, 12000);
    const r = await send(
      "Page.captureScreenshot",
      {
        format: "png",
        captureBeyondViewport: h > height,
        clip: { x: 0, y: 0, width, height: h, scale: 1 },
      },
      30000,
    );
    return Buffer.from(r.data, "base64");
  };

  return {
    page: {
      send,
      on,
      evaluate,
      viewport,
      navigate,
      screenshot,
      alive: () => !exited,
    },
    close: () => {
      try {
        ws.close();
      } catch {
        // Socket already closed.
      }
      close();
    },
    bin,
    pid: proc.pid,
  };
}
