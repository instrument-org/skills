import type { KnipConfig } from "knip";

const config: KnipConfig = {
  workspaces: {
    "skills/*": {
      entry: ["scripts/**/*.ts"],
    },
    // The command a guide's writer runs, which nothing here imports.
    "skills/guide-page": {
      entry: ["fill.mjs"],
    },
  },
  ignore: [
    // Scripts instrument-page and wireframe ship for an agent to run, or import
    // from a script of its own, in the consuming project: the page builder and
    // its internals, the kits' drawing libraries, and the share scripts.
    // Nothing in this repo imports most of them, which is the point of them,
    // and neither skill carries a package.json for the workspace entry
    // patterns above to hang off.
    "skills/instrument-page/**/*.mjs",
    // The stylesheet and behaviors page.mjs reads as files and writes into a
    // page, and the layout probe an agent's browser tool evaluates.
    "skills/instrument-page/lib/foundation.*",
    "skills/instrument-page/lib/probe.js",
    "skills/wireframe/*.mjs",
    // The capture an agent's browser tool evaluates, and the frames' script
    // add-snapshot.mjs reads as a file and writes into a page.
    "skills/wireframe/snapshot.js",
    "skills/wireframe/snapshot-frames.js",
    // What a part's scripts call and the pieces they draw with, which
    // frames.mjs reads as files and writes into a page.
    "skills/wireframe/runtime.js",
    "skills/wireframe/pieces.js",
    // The look and behavior guide-page fills into a guide, read as files.
    "skills/guide-page/guide.css",
    "skills/guide-page/kit.js",
    // The page lab's panel, which its HTML pages load by a script tag.
    "tools/page-lab/lab.js",
  ],
  ignoreBinaries: [
    "actionlint", // Used by scripts/check-actions.ts
    "uv",
    "uvx",
    "python3",
    "powershell.exe",
  ],
  // knip 6 reports exports consumed only within their defining file (e.g. the
  // idea types beside the reader that uses them). knip 5 did not; keep that
  // scope.
  ignoreExportsUsedInFile: true,
  ignoreDependencies: [
    "@instrument-org/agent-hooks", // Used in .codex/hooks.json and .claude/settings.json hook commands
    "jscodeshift",
  ],
  compilers: {
    css: (text: string) =>
      [...text.matchAll(/(?<=@)(import|plugin)[^;]+/g)]
        .join("\n")
        .replace("plugin", "import"),
  },
  treatConfigHintsAsErrors: false,
};

export default config;
