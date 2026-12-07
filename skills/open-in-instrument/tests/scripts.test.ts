import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, describe, expect, it } from "vitest";
import {
  buildReply,
  checkoutFolderOf,
  installPaths,
  resolveLinks,
} from "../scripts/open-in-instrument-link.ts";

const SCRIPT = fileURLToPath(
  new URL("../scripts/open-in-instrument-link.ts", import.meta.url),
);

function fakeFs(entries: Record<string, "file" | "folder">) {
  return (absolutePath: string) => entries[absolutePath];
}

const mac = {
  cwd: "/Users/sam/Projects/pricing",
  home: "/Users/sam",
  platform: "darwin",
  tempRoots: ["/tmp", "/private/var/folders"],
} as const;

const windows = {
  cwd: "C:\\Users\\Sam\\Projects",
  home: "C:\\Users\\Sam",
  platform: "win32",
  tempRoots: ["C:\\Users\\Sam\\AppData\\Local\\Temp"],
} as const;

describe("tabs on a side", () => {
  it("puts paths, web pages and app addresses on their side, in both forms", () => {
    const stat = fakeFs({
      "/Users/sam/Projects/pricing/draft.md": "file",
      "/Users/sam/Projects/pricing/sources": "folder",
    });
    const asked = {
      ...mac,
      group: "Pricing check",
      left: ["draft.md"],
      paths: [],
      right: [
        "sources",
        "https://www.zendesk.com/pricing",
        "instrument://chat/c_8f2k",
        "https://www.zendesk.com/pricing",
      ],
      stat,
      title: "Pricing check",
    };
    expect(buildReply({ ...asked, links: "app" }).markdown)
      .toMatchInlineSnapshot(`
        "**Pricing check** · 4 tabs · [Open in Instrument](instrument://files?left=~%2FProjects%2Fpricing%2Fdraft.md&right=~%2FProjects%2Fpricing%2Fsources%2F&right=https%3A%2F%2Fwww.zendesk.com%2Fpricing&right=instrument%3A%2F%2Fchat%2Fc_8f2k&group=Pricing%20check&cwd=~%2FProjects%2Fpricing)

        - \`~/Projects/pricing/draft.md\` · left
        - \`~/Projects/pricing/sources/\` · right
        - \`https://www.zendesk.com/pricing\` · right
        - \`instrument://chat/c_8f2k\` · right"
      `);
    expect(buildReply({ ...asked, links: "web" }).markdown)
      .toMatchInlineSnapshot(`
        "**Pricing check** · 4 tabs · [Open in Instrument](https://instrument.work/open#title=Pricing%20check&group=Pricing%20check&cwd=~%2FProjects%2Fpricing&left=%2FUsers%2Fsam%2FProjects%2Fpricing%2Fdraft.md&right=%2FUsers%2Fsam%2FProjects%2Fpricing%2Fsources%2F&right=https%3A%2F%2Fwww.zendesk.com%2Fpricing&right=instrument%3A%2F%2Fchat%2Fc_8f2k)

        - \`~/Projects/pricing/draft.md\` · left
        - \`~/Projects/pricing/sources/\` · right
        - \`https://www.zendesk.com/pricing\` · right
        - \`instrument://chat/c_8f2k\` · right"
      `);
  });

  it("asks for a title for one web page", () => {
    expect(() =>
      buildReply({ ...mac, paths: ["https://example.com"] }),
    ).toThrow(/--title/);
  });
});

describe("one output", () => {
  it("encodes each path segment", () => {
    const cases = [
      ["/Users/sam/My Pages/plan.html", "file"],
      ["/Users/sam/Q3 #2 (final)+notes.pdf", "file"],
      ["/Users/sam/Résumé/naïve 日本語.md", "file"],
      ["/Users/sam/50% done & 'quoted'!.png", "file"],
      ["/Users/sam/My Pages", "folder"],
      ["/Users/sam/My Pages/", "folder"],
      ["/", "folder"],
    ] as const;
    const replies = cases.map(([input, kind]) =>
      buildReply({
        ...mac,
        paths: [input],
        stat: fakeFs({ [path.posix.resolve(input)]: kind }),
      }),
    );
    expect(replies.flatMap((reply) => reply.warnings)).toEqual([]);
    expect(replies.map((reply) => reply.markdown)).toMatchInlineSnapshot(`
      [
        "**plan.html** · \`~/My Pages/plan.html\` · [Open in Instrument](https://instrument.work/open#/Users/sam/My%20Pages/plan.html)",
        "**Q3 #2 (final)+notes.pdf** · \`~/Q3 #2 (final)+notes.pdf\` · [Open in Instrument](https://instrument.work/open#/Users/sam/Q3%20%232%20%28final%29%2Bnotes.pdf)",
        "**naïve 日本語.md** · \`~/Résumé/naïve 日本語.md\` · [Open in Instrument](https://instrument.work/open#/Users/sam/R%C3%A9sum%C3%A9/na%C3%AFve%20%E6%97%A5%E6%9C%AC%E8%AA%9E.md)",
        "**50% done & 'quoted'!.png** · \`~/50% done & 'quoted'!.png\` · [Open in Instrument](https://instrument.work/open#/Users/sam/50%25%20done%20%26%20%27quoted%27%21.png)",
        "**My Pages** · \`~/My Pages/\` · [Open in Instrument](https://instrument.work/open#/Users/sam/My%20Pages/)",
        "**My Pages** · \`~/My Pages/\` · [Open in Instrument](https://instrument.work/open#/Users/sam/My%20Pages/)",
        "**/** · \`/\` · [Open in Instrument](https://instrument.work/open#/)",
      ]
    `);
  });

  it("resolves a relative path and ~ against the current folder and home", () => {
    const stat = fakeFs({
      "/Users/sam/Projects/pricing/out/comparison.html": "file",
      "/Users/sam/visual-answers/pricing.html": "file",
    });
    expect(
      [
        buildReply({ ...mac, paths: ["out/comparison.html"], stat }),
        buildReply({ ...mac, paths: ["~/visual-answers/pricing.html"], stat }),
      ].map((reply) => reply.markdown),
    ).toMatchInlineSnapshot(`
      [
        "**comparison.html** · \`~/Projects/pricing/out/comparison.html\` · [Open in Instrument](https://instrument.work/open#/Users/sam/Projects/pricing/out/comparison.html)",
        "**pricing.html** · \`~/visual-answers/pricing.html\` · [Open in Instrument](https://instrument.work/open#/Users/sam/visual-answers/pricing.html)",
      ]
    `);
  });

  it("uses the title, escaped for Markdown, and ignores --from", () => {
    const { markdown } = buildReply({
      ...mac,
      paths: ["plan.html"],
      title: "Pricing *tiers* [draft]",
      from: "Codex",
      stat: fakeFs({ "/Users/sam/Projects/pricing/plan.html": "file" }),
    });
    expect(markdown).toMatchInlineSnapshot(
      `"**Pricing \\*tiers\\* \\[draft\\]** · \`~/Projects/pricing/plan.html\` · [Open in Instrument](https://instrument.work/open#/Users/sam/Projects/pricing/plan.html)"`,
    );
  });

  it("fences a path holding a backtick", () => {
    const { markdown } = buildReply({
      ...mac,
      paths: ["/Users/sam/a`b.md"],
      stat: fakeFs({ "/Users/sam/a`b.md": "file" }),
    });
    expect(markdown).toMatchInlineSnapshot(
      `"**a\\\`b.md** · \`\` ~/a\`b.md \`\` · [Open in Instrument](https://instrument.work/open#/Users/sam/a%60b.md)"`,
    );
  });
});

describe("Windows", () => {
  it("leads with the drive and uses forward slashes", () => {
    const cases = [
      ["C:\\Users\\Sam\\report.pdf", "C:\\Users\\Sam\\report.pdf", "file"],
      [
        "c:/Users/Sam/My Docs/report (v2).pdf",
        "C:\\Users\\Sam\\My Docs\\report (v2).pdf",
        "file",
      ],
      ["Notes\\plan.md", "C:\\Users\\Sam\\Projects\\Notes\\plan.md", "file"],
      ["~\\Desktop\\Pages", "C:\\Users\\Sam\\Desktop\\Pages", "folder"],
      ["/d/Media/clip.mp4", "D:\\Media\\clip.mp4", "file"],
      ["\\\\nas\\share\\deck.pdf", "\\\\nas\\share\\deck.pdf", "file"],
    ] as const;
    const replies = cases.map(([input, absolute, kind]) =>
      buildReply({
        ...windows,
        paths: [input],
        stat: fakeFs({ [absolute]: kind }),
      }),
    );
    expect(replies.flatMap((reply) => reply.warnings)).toEqual([]);
    expect(replies.map((reply) => reply.markdown)).toMatchInlineSnapshot(`
      [
        "**report.pdf** · \`~\\report.pdf\` · [Open in Instrument](https://instrument.work/open#/C:/Users/Sam/report.pdf)",
        "**report (v2).pdf** · \`~\\My Docs\\report (v2).pdf\` · [Open in Instrument](https://instrument.work/open#/C:/Users/Sam/My%20Docs/report%20%28v2%29.pdf)",
        "**plan.md** · \`~\\Projects\\Notes\\plan.md\` · [Open in Instrument](https://instrument.work/open#/C:/Users/Sam/Projects/Notes/plan.md)",
        "**Pages** · \`~\\Desktop\\Pages\\\` · [Open in Instrument](https://instrument.work/open#/C:/Users/Sam/Desktop/Pages/)",
        "**clip.mp4** · \`D:\\Media\\clip.mp4\` · [Open in Instrument](https://instrument.work/open#/D:/Media/clip.mp4)",
        "**deck.pdf** · \`\\\\nas\\share\\deck.pdf\` · [Open in Instrument](https://instrument.work/open#//nas/share/deck.pdf)",
      ]
    `);
  });

  it("warns for a path in the temporary folder, whatever its case", () => {
    const absolute = "C:\\users\\sam\\appdata\\local\\temp\\x\\page.html";
    const { warnings } = buildReply({
      ...windows,
      paths: ["c:\\users\\sam\\appdata\\local\\temp\\x\\page.html"],
      stat: fakeFs({ [absolute]: "file" }),
    });
    expect(warnings).toMatchInlineSnapshot(`
      [
        "C:\\users\\sam\\appdata\\local\\temp\\x\\page.html is in a temporary folder, which gets cleaned up, and its link stops working then. Write an output the person will want later into their project or a folder they named, and link that copy.",
      ]
    `);
  });
});

describe("several outputs", () => {
  const stat = fakeFs({
    "/Users/sam/Projects/emails/welcome.html": "file",
    "/Users/sam/Projects/emails/day 3 (follow-up).md": "file",
    "/Users/sam/Projects/emails/images": "folder",
  });

  it("prints one bundle link, keeping order and dropping repeats", () => {
    const { markdown } = buildReply({
      ...mac,
      cwd: "/Users/sam/Projects/emails",
      paths: [
        "welcome.html",
        "day 3 (follow-up).md",
        "images",
        "./welcome.html",
      ],
      title: "Onboarding emails & more",
      from: "Claude Code",
      stat,
    });
    expect(markdown).toMatchInlineSnapshot(`
      "**Onboarding emails & more** · 3 files · [Open in Instrument](https://instrument.work/open#title=Onboarding%20emails%20%26%20more&from=Claude%20Code&cwd=~%2FProjects%2Femails&f=%2FUsers%2Fsam%2FProjects%2Femails%2Fwelcome.html&f=%2FUsers%2Fsam%2FProjects%2Femails%2Fday%203%20%28follow-up%29.md&f=%2FUsers%2Fsam%2FProjects%2Femails%2Fimages%2F)

      - \`~/Projects/emails/welcome.html\`
      - \`~/Projects/emails/day 3 (follow-up).md\`
      - \`~/Projects/emails/images/\`"
    `);
  });

  it("leaves out from when it is not given, and encodes Windows paths whole", () => {
    const { markdown } = buildReply({
      ...windows,
      paths: ["C:\\Users\\Sam\\a b.pdf", "D:\\c+d.png"],
      title: "Q3 review",
      stat: fakeFs({
        "C:\\Users\\Sam\\a b.pdf": "file",
        "D:\\c+d.png": "file",
      }),
    });
    expect(markdown).toMatchInlineSnapshot(`
      "**Q3 review** · 2 files · [Open in Instrument](https://instrument.work/open#title=Q3%20review&cwd=~%2FProjects&f=%2FC%3A%2FUsers%2FSam%2Fa%20b.pdf&f=%2FD%3A%2Fc%2Bd.png)

      - \`~\\a b.pdf\`
      - \`D:\\c+d.png\`"
    `);
  });

  it("refuses several outputs without a title", () => {
    expect(() =>
      buildReply({ ...mac, paths: ["a.html", "b.html"], stat }),
    ).toThrowErrorMatchingInlineSnapshot(
      `[Error: Several outputs, a side or a web page need --title, naming the piece of work they belong to.]`,
    );
  });
});

describe("warnings", () => {
  it("warns for missing paths and temporary folders, and still prints the line", () => {
    const { markdown, warnings } = buildReply({
      ...mac,
      paths: ["/Users/sam/gone.html", "/tmp/scratch/page.html"],
      title: "Drafts",
      stat: fakeFs({ "/tmp/scratch/page.html": "file" }),
    });
    expect(warnings).toMatchInlineSnapshot(`
      [
        "/Users/sam/gone.html does not exist, so its link opens nothing. Check the path, or link the output once it is written.",
        "/tmp/scratch/page.html is in a temporary folder, which gets cleaned up, and its link stops working then. Write an output the person will want later into their project or a folder they named, and link that copy.",
      ]
    `);
    expect(markdown).toMatchInlineSnapshot(`
      "**Drafts** · 2 files · [Open in Instrument](https://instrument.work/open#title=Drafts&cwd=~%2FProjects%2Fpricing&f=%2FUsers%2Fsam%2Fgone.html&f=%2Ftmp%2Fscratch%2Fpage.html)

      - \`~/gone.html\`
      - \`/tmp/scratch/page.html\`"
    `);
  });
});

describe("inside Instrument", () => {
  it("prints each absolute path on its own line, with no title or link", () => {
    const stat = fakeFs({
      "/Users/sam/Projects/pricing/out/comparison.html": "file",
      "/Users/sam/Projects/pricing/out": "folder",
    });
    expect(
      [
        buildReply({
          ...mac,
          paths: ["out/comparison.html"],
          title: "Pricing",
          stat,
          insideInstrument: true,
        }),
        buildReply({
          ...mac,
          paths: ["out/comparison.html", "out", "out/comparison.html"],
          stat,
          insideInstrument: true,
        }),
      ].map((reply) => reply.markdown),
    ).toMatchInlineSnapshot(`
      [
        "/Users/sam/Projects/pricing/out/comparison.html",
        "/Users/sam/Projects/pricing/out/comparison.html
      /Users/sam/Projects/pricing/out/",
      ]
    `);
  });
});

describe("app links", () => {
  it("links straight into the app, one output or a bundle, on both systems", () => {
    const stat = fakeFs({
      "/Users/sam/My Pages/plan (v2).html": "file",
      "/Users/sam/My Pages": "folder",
      "C:\\Users\\Sam\\My Docs\\report (v2).pdf": "file",
      "\\\\nas\\share\\deck.pdf": "file",
      "D:\\c+d.png": "file",
    });
    const cases = [
      [mac, ["/Users/sam/My Pages/plan (v2).html"], undefined],
      [mac, ["/Users/sam/My Pages"], undefined],
      [windows, ["C:\\Users\\Sam\\My Docs\\report (v2).pdf"], undefined],
      [windows, ["\\\\nas\\share\\deck.pdf"], undefined],
      [
        mac,
        ["/Users/sam/My Pages/plan (v2).html", "/Users/sam/My Pages"],
        "Pages & plan",
      ],
      [
        windows,
        ["C:\\Users\\Sam\\My Docs\\report (v2).pdf", "D:\\c+d.png"],
        "Q3 review",
      ],
    ] as const;
    expect(
      cases.map(
        ([system, paths, title]) =>
          buildReply({
            ...system,
            paths,
            title,
            from: "Codex",
            links: "app",
            stat,
          }).markdown,
      ),
    ).toMatchInlineSnapshot(`
      [
        "**plan (v2).html** · \`~/My Pages/plan (v2).html\` · [Open in Instrument](instrument://file/~/My%20Pages/plan%20%28v2%29.html)",
        "**My Pages** · \`~/My Pages/\` · [Open in Instrument](instrument://file/~/My%20Pages/)",
        "**report (v2).pdf** · \`~\\My Docs\\report (v2).pdf\` · [Open in Instrument](instrument://file/~/My%20Docs/report%20%28v2%29.pdf)",
        "**deck.pdf** · \`\\\\nas\\share\\deck.pdf\` · [Open in Instrument](instrument://file//nas/share/deck.pdf)",
        "**Pages & plan** · 2 files · [Open in Instrument](instrument://files?path=~%2FMy%20Pages%2Fplan%20%28v2%29.html&path=~%2FMy%20Pages%2F&cwd=~%2FProjects%2Fpricing)

      - \`~/My Pages/plan (v2).html\`
      - \`~/My Pages/\`",
        "**Q3 review** · 2 files · [Open in Instrument](instrument://files?path=~%2FMy%20Docs%2Freport%20%28v2%29.pdf&path=%2FD%3A%2Fc%2Bd.png&cwd=~%2FProjects)

      - \`~\\My Docs\\report (v2).pdf\`
      - \`D:\\c+d.png\`",
      ]
    `);
  });
});

describe("a place in a page", () => {
  it("carries a query or fragment on an app link, and only to an existing page", () => {
    const stat = fakeFs({
      "/Users/sam/wireframes/board.html": "file",
      "/Users/sam/wireframes/notes.md": "file",
      "/Users/sam/wireframes/odd?name.html": "file",
    });
    const cases = [
      [["~/wireframes/board.html?frame=3"], undefined],
      [["~/wireframes/board.html#a (b)"], undefined],
      [["~/wireframes/board.html?frame=3"], "Board"],
      [["~/wireframes/board.html?frame=3", "~/wireframes/notes.md"], "Board"],
      [["~/wireframes/odd?name.html"], undefined],
      [["~/wireframes/notes.md?x=1"], undefined],
    ] as const;
    expect(
      cases.map(
        ([paths, group]) =>
          buildReply({ ...mac, group, links: "app", paths, stat, title: group })
            .markdown,
      ),
    ).toMatchInlineSnapshot(`
      [
        "**board.html** · \`~/wireframes/board.html?frame=3\` · [Open in Instrument](instrument://file/~/wireframes/board.html?frame=3)",
        "**board.html** · \`~/wireframes/board.html#a (b)\` · [Open in Instrument](instrument://file/~/wireframes/board.html#a%20%28b%29)",
        "**Board** · \`~/wireframes/board.html?frame=3\` · [Open in Instrument](instrument://files?path=instrument%3A%2F%2Ffile%2F~%2Fwireframes%2Fboard.html%3Fframe%3D3&group=Board&cwd=~%2FProjects%2Fpricing)",
        "**Board** · 2 files · [Open in Instrument](instrument://files?path=instrument%3A%2F%2Ffile%2F~%2Fwireframes%2Fboard.html%3Fframe%3D3&path=~%2Fwireframes%2Fnotes.md&group=Board&cwd=~%2FProjects%2Fpricing)

      - \`~/wireframes/board.html?frame=3\`
      - \`~/wireframes/notes.md\`",
        "**odd?name.html** · \`~/wireframes/odd?name.html\` · [Open in Instrument](instrument://file/~/wireframes/odd%3Fname.html)",
        "**notes.md?x=1** · \`~/wireframes/notes.md?x=1\` · [Open in Instrument](instrument://file/~/wireframes/notes.md%3Fx%3D1)",
      ]
    `);
  });

  it("carries the place on a website link as the app address the website hands over", () => {
    const stat = fakeFs({ "/Users/sam/wireframes/board.html": "file" });
    expect(
      [undefined, "Board"].map(
        (group) =>
          buildReply({
            ...mac,
            group,
            links: "web",
            paths: ["~/wireframes/board.html?frame=3"],
            stat,
          }).markdown,
      ),
    ).toMatchInlineSnapshot(`
      [
        "**board.html** · \`~/wireframes/board.html?frame=3\` · [Open in Instrument](https://instrument.work/open#f=instrument%3A%2F%2Ffile%2FUsers%2Fsam%2Fwireframes%2Fboard.html%3Fframe%3D3)",
        "**board.html** · \`~/wireframes/board.html?frame=3\` · [Open in Instrument](https://instrument.work/open#group=Board&cwd=~%2FProjects%2Fpricing&f=instrument%3A%2F%2Ffile%2FUsers%2Fsam%2Fwireframes%2Fboard.html%3Fframe%3D3)",
      ]
    `);
  });
});

describe("what the app refuses", () => {
  it("warns past twenty tabs and for a group name longer than 80 characters", () => {
    const paths = Array.from(
      { length: 21 },
      (_, i) => `/Users/sam/shots/${i}.png`,
    );
    const { warnings } = buildReply({
      ...mac,
      paths,
      title: "Shots",
      group: "a".repeat(81),
      stat: fakeFs(Object.fromEntries(paths.map((p) => [p, "file"]))),
    });
    expect(warnings).toMatchInlineSnapshot(`
      [
        "This link names 21 tabs, and Instrument opens the first 20 of a link. Link fewer, or link the folder that holds them.",
        "The group name is 81 characters, and Instrument takes no group name longer than 80, so the link opens its tabs in no group. Name the work in two to four words.",
      ]
    `);
  });
});

describe("group", () => {
  const stat = fakeFs({
    "/Users/sam/wireframes/checkout-3.html": "file",
    "/Users/sam/wireframes/checkout-3b.html": "file",
  });

  it("names the tab group on a lone output and a bundle, in the app and on the website", () => {
    const one = ["/Users/sam/wireframes/checkout-3.html"];
    const two = [...one, "/Users/sam/wireframes/checkout-3b.html"];
    expect(
      (["app", "web"] as const).flatMap((links) =>
        [one, two].map(
          (paths) =>
            buildReply({
              ...mac,
              paths,
              title: paths.length > 1 ? "Checkout round 3" : undefined,
              group: " Checkout redesign ",
              links,
              stat,
            }).markdown.split("\n")[0],
        ),
      ),
    ).toMatchInlineSnapshot(`
      [
        "**checkout-3.html** · \`~/wireframes/checkout-3.html\` · [Open in Instrument](instrument://files?path=~%2Fwireframes%2Fcheckout-3.html&group=Checkout%20redesign&cwd=~%2FProjects%2Fpricing)",
        "**Checkout round 3** · 2 files · [Open in Instrument](instrument://files?path=~%2Fwireframes%2Fcheckout-3.html&path=~%2Fwireframes%2Fcheckout-3b.html&group=Checkout%20redesign&cwd=~%2FProjects%2Fpricing)",
        "**checkout-3.html** · \`~/wireframes/checkout-3.html\` · [Open in Instrument](https://instrument.work/open#group=Checkout%20redesign&cwd=~%2FProjects%2Fpricing&f=%2FUsers%2Fsam%2Fwireframes%2Fcheckout-3.html)",
        "**Checkout round 3** · 2 files · [Open in Instrument](https://instrument.work/open#title=Checkout%20round%203&group=Checkout%20redesign&cwd=~%2FProjects%2Fpricing&f=%2FUsers%2Fsam%2Fwireframes%2Fcheckout-3.html&f=%2FUsers%2Fsam%2Fwireframes%2Fcheckout-3b.html)",
      ]
    `);
  });

  it("names the project a lone output's tab group is in, with no group name", () => {
    expect(
      (["app", "web"] as const).map(
        (links) =>
          buildReply({
            ...mac,
            paths: ["/Users/sam/wireframes/checkout-3.html"],
            project: " Shop ",
            links,
            stat,
          }).markdown,
      ),
    ).toMatchInlineSnapshot(`
      [
        "**checkout-3.html** · \`~/wireframes/checkout-3.html\` · [Open in Instrument](instrument://files?path=~%2Fwireframes%2Fcheckout-3.html&project=Shop&cwd=~%2FProjects%2Fpricing)",
        "**checkout-3.html** · \`~/wireframes/checkout-3.html\` · [Open in Instrument](https://instrument.work/open#project=Shop&cwd=~%2FProjects%2Fpricing&f=%2FUsers%2Fsam%2Fwireframes%2Fcheckout-3.html)",
      ]
    `);
  });
});

describe("the folder a link names as where its agent worked", () => {
  it.each([
    ["a worktree, as its checkout", "worktree/sub", "checkout/sub"],
    ["a checkout, as itself", "checkout/sub", "checkout/sub"],
    ["a folder in no repository, as itself", "loose", "loose"],
  ])("reads %s", (_, from, expected) => {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), "work-folder-"));
    try {
      fs.mkdirSync(path.join(root, "checkout/.git/worktrees/w"), {
        recursive: true,
      });
      fs.mkdirSync(path.join(root, "checkout/sub"));
      fs.mkdirSync(path.join(root, "worktree/sub"), { recursive: true });
      fs.mkdirSync(path.join(root, "loose"));
      fs.writeFileSync(
        path.join(root, "worktree/.git"),
        `gitdir: ${path.join(root, "checkout/.git/worktrees/w")}\n`,
      );
      expect(checkoutFolderOf(path.join(root, from))).toBe(
        path.join(root, expected),
      );
    } finally {
      fs.rmSync(root, { force: true, recursive: true });
    }
  });
});

describe("the home folder shows as ~", () => {
  it("shortens what is shown and keeps the link absolute", () => {
    const stat = fakeFs({
      "/Users/sam/Projects/plan.html": "file",
      "/home/sam/Projects/plan.html": "file",
      "C:\\Users\\Sam\\Projects\\plan.html": "file",
      "C:\\users\\sam\\Projects\\plan.html": "file",
      "/Users/sam": "folder",
      "/Users/samantha/plan.html": "file",
      "/opt/pages/plan.html": "file",
    });
    const linux = { ...mac, home: "/home/sam", cwd: "/home/sam" };
    const cases = [
      [mac, "/Users/sam/Projects/plan.html"],
      [linux, "/home/sam/Projects/plan.html"],
      [windows, "C:\\Users\\Sam\\Projects\\plan.html"],
      [windows, "c:\\users\\sam\\Projects\\plan.html"],
      [mac, "/Users/sam"],
      [mac, "/Users/samantha/plan.html"],
      [mac, "/opt/pages/plan.html"],
    ] as const;
    expect(
      cases.flatMap(([system, input]) =>
        (["web", "app"] as const).map(
          (links) =>
            buildReply({ ...system, paths: [input], stat, links }).markdown,
        ),
      ),
    ).toMatchInlineSnapshot(`
      [
        "**plan.html** · \`~/Projects/plan.html\` · [Open in Instrument](https://instrument.work/open#/Users/sam/Projects/plan.html)",
        "**plan.html** · \`~/Projects/plan.html\` · [Open in Instrument](instrument://file/~/Projects/plan.html)",
        "**plan.html** · \`~/Projects/plan.html\` · [Open in Instrument](https://instrument.work/open#/home/sam/Projects/plan.html)",
        "**plan.html** · \`~/Projects/plan.html\` · [Open in Instrument](instrument://file/~/Projects/plan.html)",
        "**plan.html** · \`~\\Projects\\plan.html\` · [Open in Instrument](https://instrument.work/open#/C:/Users/Sam/Projects/plan.html)",
        "**plan.html** · \`~\\Projects\\plan.html\` · [Open in Instrument](instrument://file/~/Projects/plan.html)",
        "**plan.html** · \`~\\Projects\\plan.html\` · [Open in Instrument](https://instrument.work/open#/C:/users/sam/Projects/plan.html)",
        "**plan.html** · \`~\\Projects\\plan.html\` · [Open in Instrument](instrument://file/~/Projects/plan.html)",
        "**sam** · \`~/\` · [Open in Instrument](https://instrument.work/open#/Users/sam/)",
        "**sam** · \`~/\` · [Open in Instrument](instrument://file/~/)",
        "**plan.html** · \`/Users/samantha/plan.html\` · [Open in Instrument](https://instrument.work/open#/Users/samantha/plan.html)",
        "**plan.html** · \`/Users/samantha/plan.html\` · [Open in Instrument](instrument://file/Users/samantha/plan.html)",
        "**plan.html** · \`/opt/pages/plan.html\` · [Open in Instrument](https://instrument.work/open#/opt/pages/plan.html)",
        "**plan.html** · \`/opt/pages/plan.html\` · [Open in Instrument](instrument://file/opt/pages/plan.html)",
      ]
    `);
  });
});

describe("where links go", () => {
  const none = {
    env: {},
    exists: () => false,
    listDir: () => [],
    readFile: () => "",
  };
  const found = (paths: readonly string[]) => (file: string) =>
    paths.includes(file);

  it("checks where each system's installer puts the app", () => {
    const cases = [
      ["darwin", "/Users/sam", {}],
      ["linux", "/home/sam", {}],
      [
        "win32",
        "C:\\Users\\Sam",
        {
          LOCALAPPDATA: "C:\\Users\\Sam\\AppData\\Local",
          ProgramFiles: "C:\\Program Files",
        },
      ],
      ["win32", "C:\\Users\\Sam", {}],
    ] as const;
    expect(
      cases.map(([platform, home, env]) =>
        installPaths({ platform, home, env }),
      ),
    ).toMatchInlineSnapshot(`
      [
        [
          "/Applications/Instrument.app",
          "/Users/sam/Applications/Instrument.app",
        ],
        [
          "/opt/Instrument/instrument",
          "/usr/share/applications/instrument.desktop",
        ],
        [
          "C:\\Users\\Sam\\AppData\\Local\\Programs\\Instrument\\Instrument.exe",
          "C:\\Program Files\\Instrument\\Instrument.exe",
        ],
        [
          "C:\\Users\\Sam\\AppData\\Local\\Programs\\Instrument\\Instrument.exe",
          "C:\\Program Files\\Instrument\\Instrument.exe",
        ],
      ]
    `);
  });

  it.each([
    ["darwin", "/Users/sam", "/Applications/Instrument.app"],
    ["darwin", "/Users/sam", "/Users/sam/Applications/Instrument.app"],
    ["linux", "/home/sam", "/opt/Instrument/instrument"],
    ["linux", "/home/sam", "/usr/share/applications/instrument.desktop"],
    [
      "win32",
      "C:\\Users\\Sam",
      "C:\\Users\\Sam\\AppData\\Local\\Programs\\Instrument\\Instrument.exe",
    ],
    [
      "win32",
      "C:\\Users\\Sam",
      "C:\\Program Files\\Instrument\\Instrument.exe",
    ],
  ] as const)(
    "links into the app on %s when %s exists",
    (platform, home, file) => {
      expect(
        resolveLinks({ ...none, platform, home, exists: found([file]) }),
      ).toEqual({ links: "app" });
    },
  );

  it.each([
    ["darwin", "/Users/sam"],
    ["linux", "/home/sam"],
    ["win32", "C:\\Users\\Sam"],
  ] as const)(
    "links through the website on %s when nothing is found",
    (platform, home) => {
      expect(resolveLinks({ ...none, platform, home })).toEqual({
        links: "web",
      });
    },
  );

  it("finds an AppImage by the desktop entry that claims the scheme, and not a preview's", () => {
    const dir = "/home/sam/.local/share/applications";
    const entries: Record<string, string> = {
      [`${dir}/appimagekit_1a2b-Instrument.desktop`]:
        "[Desktop Entry]\nName=Instrument\nExec=/home/sam/Apps/Instrument.AppImage %U\nMimeType=x-scheme-handler/instrument;\n",
      [`${dir}/appimagekit_3c4d-Instrument_Preview.desktop`]:
        "[Desktop Entry]\nName=Instrument Preview (night)\nMimeType=x-scheme-handler/instrument-preview-night;\n",
      [`${dir}/notes.txt`]: "x-scheme-handler/instrument",
    };
    const read = (file: string) => {
      const content = entries[file];
      if (content === undefined) throw new Error(`ENOENT: ${file}`);
      return content;
    };
    const names =
      (...keys: string[]) =>
      () =>
        keys.map((key) => path.posix.basename(key));
    const linux = { ...none, platform: "linux", home: "/home/sam" } as const;
    expect([
      resolveLinks({
        ...linux,
        listDir: names(...Object.keys(entries)),
        readFile: read,
      }),
      resolveLinks({
        ...linux,
        listDir: names(
          `${dir}/appimagekit_3c4d-Instrument_Preview.desktop`,
          `${dir}/notes.txt`,
        ),
        readFile: read,
      }),
      resolveLinks({
        ...linux,
        listDir: () => {
          throw new Error("ENOENT");
        },
        readFile: read,
      }),
    ]).toEqual([{ links: "app" }, { links: "web" }, { links: "web" }]);
  });

  it.each([
    ["web", true, "web"],
    ["app", false, "app"],
    [" APP ", false, "app"],
    [" ", true, "app"],
    [undefined, true, "app"],
  ] as const)(
    "--links %s overrides detection (installed: %s)",
    (flag, installed, links) => {
      expect(
        resolveLinks({
          ...none,
          flag,
          platform: "darwin",
          home: "/Users/sam",
          exists: () => installed,
        }),
      ).toEqual({ links });
    },
  );

  it("falls back to the website and warns on a --links value it does not know", () => {
    expect(
      resolveLinks({
        ...none,
        flag: "desktop",
        platform: "darwin",
        home: "/Users/sam",
        exists: () => true,
      }),
    ).toMatchInlineSnapshot(`
      {
        "links": "web",
        "warning": "--links says "desktop", which is neither app nor web, so links go through the website.",
      }
    `);
  });
});

describe("command", () => {
  const tempDirs: string[] = [];
  afterEach(() => {
    for (const dir of tempDirs)
      fs.rmSync(dir, { recursive: true, force: true });
    tempDirs.length = 0;
  });

  function run(args: string[], cwd: string, work?: string) {
    const { INSTRUMENT_WORK: _, ...env } = process.env;
    const result = spawnSync(process.execPath, [SCRIPT, ...args], {
      cwd,
      encoding: "utf-8",
      env: work === undefined ? env : { ...env, INSTRUMENT_WORK: work },
    });
    return {
      status: result.status,
      stdout: result.stdout
        .replaceAll(cwd, "<cwd>")
        .replaceAll(encodeURIComponent(cwd), "<cwd>"),
      stderr: result.stderr.replaceAll(cwd, "<cwd>"),
    };
  }

  it("prints the line on stdout and warnings on stderr", () => {
    const dir = fs.realpathSync(
      fs.mkdtempSync(path.join(os.tmpdir(), "open-in-instrument-")),
    );
    tempDirs.push(dir);
    fs.writeFileSync(path.join(dir, "plan.html"), "<p>plan</p>");
    expect(
      run(
        [
          "plan.html",
          "missing.md",
          "--title",
          "Plan",
          "--from",
          "Codex",
          "--links",
          "web",
        ],
        dir,
      ),
    ).toMatchInlineSnapshot(`
      {
        "status": 0,
        "stderr": "warning: <cwd>/plan.html is in a temporary folder, which gets cleaned up, and its link stops working then. Write an output the person will want later into their project or a folder they named, and link that copy.
      warning: <cwd>/missing.md does not exist, so its link opens nothing. Check the path, or link the output once it is written.
      ",
        "stdout": "**Plan** · 2 files · [Open in Instrument](https://instrument.work/open#title=Plan&from=Codex&cwd=<cwd>&f=<cwd>%2Fplan.html&f=<cwd>%2Fmissing.md)

      - \`<cwd>/plan.html\`
      - \`<cwd>/missing.md\`
      ",
      }
    `);
  });

  it("runs through a symlinked skill folder, as agents reach it", () => {
    const dir = fs.realpathSync(
      fs.mkdtempSync(path.join(os.tmpdir(), "open-in-instrument-")),
    );
    tempDirs.push(dir);
    const link = path.join(dir, "linked-script.ts");
    fs.symlinkSync(SCRIPT, link);
    const result = spawnSync(
      process.execPath,
      [link, "/Users/sam/plan.html", "--title", "Plan"],
      {
        cwd: dir,
        encoding: "utf-8",
        env: { ...process.env, INSTRUMENT_WORK: "" },
      },
    );
    expect(result.status).toBe(0);
    expect(result.stdout).toContain("[Open in Instrument](");
  });

  it("decides by itself whether this machine has the app, and takes --links over that", () => {
    const dir = os.tmpdir();
    const decided = run(["/Users/sam/plan.html"], dir);
    expect(decided.status).toBe(0);
    expect(decided.stdout).toMatch(
      /\[Open in Instrument\]\((instrument:\/\/file|https:\/\/instrument\.work\/open#)\/Users\/sam\/plan\.html\)/,
    );
    const app = run(["/Users/sam/plan.html", "--links", "app"], dir);
    const web = run(["/Users/sam/plan.html", "--links", "web"], dir);
    const odd = run(["/Users/sam/plan.html", "--links", "both"], dir);
    expect([app.stdout, web.stdout, odd.stdout, odd.stderr])
      .toMatchInlineSnapshot(`
      [
        "**plan.html** · \`/Users/sam/plan.html\` · [Open in Instrument](instrument://file/Users/sam/plan.html)
      ",
        "**plan.html** · \`/Users/sam/plan.html\` · [Open in Instrument](https://instrument.work/open#/Users/sam/plan.html)
      ",
        "**plan.html** · \`/Users/sam/plan.html\` · [Open in Instrument](https://instrument.work/open#/Users/sam/plan.html)
      ",
        "warning: --links says "both", which is neither app nor web, so links go through the website.
      warning: /Users/sam/plan.html does not exist, so its link opens nothing. Check the path, or link the output once it is written.
      ",
      ]
    `);
  });

  it("prints only the paths inside Instrument, whatever --links says", () => {
    expect(
      run(
        [
          "/Users/sam/plan.html",
          "/Users/sam/notes.md",
          "--title",
          "Plan",
          "--links",
          "app",
        ],
        os.tmpdir(),
        "/Users/sam/.instrument/work/sam/chat",
      ),
    ).toMatchInlineSnapshot(`
      {
        "status": 0,
        "stderr": "warning: /Users/sam/plan.html does not exist, so its link opens nothing. Check the path, or link the output once it is written.
      warning: /Users/sam/notes.md does not exist, so its link opens nothing. Check the path, or link the output once it is written.
      ",
        "stdout": "/Users/sam/plan.html
      /Users/sam/notes.md
      ",
      }
    `);
  });

  it("exits 1 with usage when given no path", () => {
    const result = run([], os.tmpdir());
    expect(result.status).toBe(1);
    expect(result.stderr).toContain("Usage:");
  });
});
