// Draws a guide's pictures: one or two white cards about its subject, small and
// straight on beige paper with a faint dot grid, the paper the website's own
// link previews have. `pictureSvg` takes what a page's
// <script data-guide-picture> block says and returns the SVG, whose colors
// follow the reader's light or dark theme.
import { DRAWINGS } from "./drawings.mjs";

/** Each color, light then dark. */
const PALETTE = {
  bar: ["#e9e5df", "#403a35"],
  edge: ["#171412", "#ffffff"],
  faint: ["#a8a29e", "#857d76"],
  ink: ["#171412", "#f3efe9"],
  mine: ["#c3dbd2", "#1f4a42"],
  "mine-ink": ["#12352f", "#dcefe8"],
  "paper-bottom": ["#efece6", "#191614"],
  "paper-dot": ["#8a7a62", "#8a7a62"],
  "paper-top": ["#f9f7f4", "#211e1b"],
  quiet: ["#79716b", "#a8a099"],
  ring: ["#cfc9c1", "#5f5750"],
  rule: ["#e7e3dd", "#423c37"],
  sheet: ["#ffffff", "#2a2623"],
  teal: ["#0e6e62", "#5fbcae"],
};
const THEME = Object.entries(PALETTE)
  .map(([name, [light, dark]]) => `--ga-${name}:light-dark(${light},${dark})`)
  .join(";");
/** A color by name, which reads as the light one where the SVG stands alone. */
const color = (name) => `var(--ga-${name},${PALETTE[name][0]})`;

const SERIF = "'Roboto Serif',ui-serif,Georgia,serif";
const SANS = "Inter,ui-sans-serif,system-ui,sans-serif";
/** The space between a card's edge and its words. */
const PAD = 26;

const round = (n) => +n.toFixed(2);
const escapeText = (text) =>
  String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");

// Ids are unique in a page: each picture has a prefix of its own.
let prefix = "gp";
let count = 0;
const nextId = () => `${prefix}-${++count}`;

/** About how wide words come out, near enough to fit them to a card. */
const widthOf = (text, size, serif) =>
  [...String(text)].reduce(
    (total, char) =>
      total +
      (/[il.,'’|!:; ]/.test(char)
        ? 0.28
        : /[mwMW@%]/.test(char)
          ? 0.86
          : /[A-Z]/.test(char)
            ? 0.66
            : /[0-9$€£]/.test(char)
              ? 0.6
              : /[fjrt]/.test(char)
                ? 0.37
                : char.codePointAt(0) > 0x2e80
                  ? 1
                  : 0.55),
    0,
  ) *
  size *
  (serif ? 1.04 : 1);

/** One line of words, made smaller where it is wider than `max`. */
const words = (
  x,
  y,
  text,
  {
    anchor = "start",
    crossed = false,
    fill = color("ink"),
    max,
    serif = false,
    size,
    weight = 500,
  },
) => {
  const fitted = Math.min(
    size,
    Math.floor((size * max * 10) / Math.max(1, widthOf(text, size, serif))) /
      10,
  );
  return `<text x="${round(x)}" y="${round(y)}" font-size="${fitted}" font-weight="${serif ? 400 : weight}" text-anchor="${anchor}"${crossed ? ' text-decoration="line-through"' : ""} fill="${fill}" style="font-family:${serif ? SERIF : SANS};letter-spacing:${serif ? "-.028em" : "-.012em"};font-variant-numeric:tabular-nums">${escapeText(text)}</text>`;
};

const rule = (from, to, y) =>
  `<path d="M${from} ${round(y)}H${to}" stroke="${color("rule")}" stroke-width="1.5"/>`;

const roundedPath = (w, h, r = 12) =>
  `M${r} 0H${w - r}Q${w} 0 ${w} ${r}V${h - r}Q${w} ${h} ${w - r} ${h}H${r}Q0 ${h} 0 ${h - r}V${r}Q0 0 ${r} 0Z`;

const lineDrawing = (name, x, y, size, stroke, line) =>
  `<g transform="translate(${x} ${y}) scale(${round(size / 24)})" fill="none" stroke="${line}" stroke-width="${round((stroke * 24) / size)}" stroke-linecap="round" stroke-linejoin="round">${DRAWINGS[name]}</g>`;

const checkMark = (x, y, r, on) =>
  on
    ? `<circle cx="${x}" cy="${y}" r="${r}" fill="${color("teal")}"/><path d="M${round(x - r * 0.4)} ${round(y + r * 0.04)}l${round(r * 0.3)} ${round(r * 0.3)}l${round(r * 0.54)} ${round(-r * 0.62)}" fill="none" stroke="${color("sheet")}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>`
    : `<circle cx="${x}" cy="${y}" r="${r - 0.75}" fill="none" stroke="${color("ring")}" stroke-width="1.5"/>`;

const captionOf = (text, w, y) =>
  text
    ? rule(0, w, y) +
      words(w / 2, y + 33, text, { anchor: "middle", max: w - 36, size: 20 })
    : "";

/** A paper in a folder, where only its top shows: its title and some lines. */
const paper = (title, side) => {
  const w = 300;
  const end = w - PAD;
  const line = (x, y, width) =>
    `<rect x="${round(x)}" y="${y}" width="${width}" height="5" rx="2.5" fill="${color("bar")}"/>`;
  return {
    w,
    h: 200,
    body:
      words(side === "right" ? end : PAD, 46, title, {
        anchor: side === "right" ? "end" : "start",
        max: side ? 138 : end - PAD,
        size: 23,
      }) +
      rule(PAD, end, 62) +
      [
        [154, 50],
        [109, 40],
        [134, 50],
      ]
        .map(
          ([left, right], at) =>
            line(PAD, 83 + at * 25, left) +
            line(end - right, 83 + at * 25, right),
        )
        .join(""),
  };
};

// Each card returns its size in its own units, its markup, and an outline
// where it is not a plain sheet.
const CARDS = {
  photo: ({ show, caption }) => ({
    w: 200,
    h: caption ? 222 : 200,
    body:
      lineDrawing(show, 58, caption ? 44 : 58, 84, 2, color("ink")) +
      (caption
        ? words(100, 190, caption, { anchor: "middle", max: 172, size: 20 })
        : ""),
  }),
  map: ({ place }) => ({
    w: 300,
    h: place ? 300 : 246,
    body:
      `<g fill="none" stroke="${color("rule")}" stroke-width="1.5"><path d="M0 62H300M0 128C90 120 200 150 300 132M0 200H300M58 0V246M138 0C132 90 150 150 142 246M222 0V246M0 30L300 226"/></g><path d="M58 246V200H142C148 168 145 148 142 131C170 134 200 138 222 137V76" fill="none" stroke="${color("teal")}" stroke-width="2.5" stroke-linejoin="round"/><circle cx="222" cy="72" r="8" fill="${color("teal")}"/><circle cx="222" cy="72" r="3" fill="${color("sheet")}"/>` +
      captionOf(place, 300, 246),
  }),
  bill: ({ title, rows = [], was, amount }) => {
    const w = 300;
    const end = w - PAD;
    const foot = 83 + rows.length * 31;
    const quiet = { fill: color("quiet"), size: 17, weight: 400 };
    return {
      w,
      h: amount ? foot + (was ? 104 : 92) : foot,
      body:
        words(PAD, 46, title, { max: end - PAD, size: 20 }) +
        rule(PAD, end, 62) +
        rows
          .map(
            ([left, right = ""], at) =>
              words(PAD, 92 + at * 31, left, { ...quiet, max: 180 }) +
              words(end, 92 + at * 31, right, {
                ...quiet,
                anchor: "end",
                max: 160,
              }),
          )
          .join("") +
        (amount
          ? rule(PAD, end, foot) +
            (was
              ? words(PAD, foot + 62, was, {
                  crossed: true,
                  fill: color("faint"),
                  max: 70,
                  serif: true,
                  size: 24,
                })
              : words(PAD, foot + 58, "Total", { ...quiet, max: 60 })) +
            words(end, foot + 66, amount, {
              anchor: "end",
              fill: color(was ? "teal" : "ink"),
              max: was ? 170 : 190,
              serif: true,
              size: was ? 60 : 48,
            })
          : ""),
    };
  },
  list: ({ title, items, done = 0, marks }) => {
    const w = 310;
    const end = w - PAD;
    const top = title ? 76 : 22;
    return {
      w,
      h: top + items.length * 42 + 18,
      body:
        (title
          ? words(PAD, 46, title, { max: end - PAD, size: 20 }) +
            rule(PAD, end, 62)
          : "") +
        items
          .map((item, at) => {
            const [name, value] = [item].flat();
            const y = top + at * 42;
            const style = {
              fill: color(at < done ? "quiet" : "ink"),
              size: 19,
              weight: 400,
            };
            return (
              (marks === "folder"
                ? lineDrawing("folder", PAD, y + 10, 20, 1.6, color("teal"))
                : checkMark(PAD + 10, y + 20, 10, at < done)) +
              words(PAD + 34, y + 26.5, name, {
                ...style,
                max: value === undefined ? 222 : 160,
              }) +
              (value === undefined
                ? ""
                : words(end, y + 26.5, value, {
                    ...style,
                    anchor: "end",
                    max: 110,
                  }))
            );
          })
          .join(""),
    };
  },
  change: ({ title, from, to }) => {
    const w = 300;
    const end = w - PAD;
    const falls = numberIn(to) < numberIn(from);
    return {
      w,
      h: 208,
      body:
        words(PAD, 46, title, { max: end - PAD, size: 20 }) +
        `<g fill="${color("teal")}"${falls ? ' transform="matrix(1 0 0 -1 0 200)"' : ""}><path d="M${PAD} 128C70 126 92 118 120 112S180 104 206 88S250 78 ${end} 72" fill="none" stroke="${color("teal")}" stroke-width="2"/><circle cx="${end}" cy="72" r="4.5"/></g>` +
        words(PAD, 178, from, {
          fill: color("faint"),
          max: 90,
          serif: true,
          size: 24,
        }) +
        words(end, 182, to, { anchor: "end", max: 150, serif: true, size: 44 }),
    };
  },
  bubble: ({ text, mine }) => {
    const lines = [text].flat();
    const w = round(Math.max(...lines.map((line) => widthOf(line, 26))) + 56);
    const h = lines.length * 36 + 36;
    return {
      w,
      h,
      outline: mine
        ? `M18 0H${w - 18}Q${w} 0 ${w} 18V${h - 5}Q${w} ${h} ${w - 5} ${h}H18Q0 ${h} 0 ${h - 18}V18Q0 0 18 0Z`
        : `M18 0H${w - 18}Q${w} 0 ${w} 18V${h - 18}Q${w} ${h} ${w - 18} ${h}H5Q0 ${h} 0 ${h - 5}V18Q0 0 18 0Z`,
      fill: color(mine ? "mine" : "sheet"),
      body: lines
        .map((line, at) =>
          words(28, 45 + at * 36, line, {
            fill: color(mine ? "mine-ink" : "ink"),
            max: w - 50,
            size: 26,
          }),
        )
        .join(""),
    };
  },
  day: ({ month, day, note }) => ({
    w: 236,
    h: note ? 276 : 236,
    body:
      words(118, 48, month, {
        anchor: "middle",
        fill: color("teal"),
        max: 190,
        size: 20,
      }) +
      words(118, 178, day, {
        anchor: "middle",
        max: 190,
        serif: true,
        size: 120,
      }) +
      captionOf(note, 236, 222),
  }),
  recording: ({ length, title = "Voice note" }) => {
    const [w, bars] = [340, 49];
    const quiet = { fill: color("quiet"), max: 150, size: 17, weight: 400 };
    return {
      w,
      h: 132,
      body:
        Array.from({ length: bars }, (_, at) => {
          const swell = Math.sin((Math.PI * (at + 1)) / (bars + 1)) ** 0.6;
          const level =
            swell *
            Math.abs(
              Math.sin(at * 1.7) * 0.55 + Math.sin(at * 0.61 + 1) * 0.45,
            );
          const tall = Math.max(0.08, level) * 54 + 3;
          const x = PAD + (at * (w - PAD * 2 - 2.5)) / (bars - 1);
          return `<rect x="${round(x)}" y="${round(50 - tall / 2)}" width="2.5" height="${round(tall)}" rx="1.25" fill="${color(at < 30 ? "teal" : "ring")}"/>`;
        }).join("") +
        words(PAD, 110, title, quiet) +
        words(w - PAD, 110, length, { ...quiet, anchor: "end" }),
    };
  },
  folder: ({ name, cards = [] }, ids) => {
    const w = 340;
    const total = cards.length;
    const front = total > 0 ? 104 : 30;
    const h = front + 190;
    const middles = { 0: [], 1: [170], 2: [108, 232], 3: [88, 170, 252] }[
      total
    ];
    const isFront = (at) => total === 1 || (total === 3 && at === 1);
    // The side papers go in first, so the middle one stands over them.
    const order = total === 3 ? [0, 2, 1] : cards.map((_, at) => at);
    const inside = order.map((at) => {
      const side =
        isFront(at) || (total === 2 && at === 1) ? "" : at ? "right" : "left";
      const card = cards[at].bill
        ? paper(cards[at].bill.title, side)
        : drawCard(cards[at], ids);
      const scale = (total === 3 ? 148 : 176) / card.w;
      // A paper goes on down behind the folder's front.
      const tall = Math.max(card.h, (front + 24) / scale);
      const top = isFront(at) ? 0 : 20;
      return placed(
        { ...card, h: tall },
        middles[at],
        top + (tall * scale) / 2,
        scale,
        ids,
      );
    });
    return {
      w,
      h,
      fill: `url(#${ids.folder})`,
      edge: "#0b5a51",
      outline: `M12 ${front}H${w - 12}Q${w} ${front} ${w} ${front + 12}V${h - 12}Q${w} ${h} ${w - 12} ${h}H12Q0 ${h} 0 ${h - 12}V${front + 12}Q0 ${front} 12 ${front}Z`,
      under:
        `<path d="M0 ${front + 30}V${front - 18}Q0 ${front - 30} 12 ${front - 30}H94Q102 ${front - 30} 107 ${front - 25}L114 ${front - 18}Q119 ${front - 13} 127 ${front - 13}H${w - 12}Q${w} ${front - 13} ${w} ${front - 1}V${front + 30}Z" fill="#0a4f48"/>` +
        inside.join(""),
      body:
        `<path d="M12 ${front + 1}H${w - 12}" stroke="#fff" stroke-opacity=".2" stroke-width="1.5"/>` +
        words(w / 2, front + 105, name, {
          anchor: "middle",
          fill: "#f6f4f0",
          max: w - 60,
          serif: true,
          size: 30,
        }),
    };
  },
};

const kindOf = (card) => Object.keys(card)[0];
const drawCard = (card, ids) => CARDS[kindOf(card)](card[kindOf(card)], ids);

/** A card on the picture: its middle and its scale. */
const placed = (card, x, y, scale, ids) => {
  const id = nextId();
  const outline = card.outline ?? roundedPath(card.w, card.h);
  return `<g transform="translate(${round(x - (card.w * scale) / 2)} ${round(y - (card.h * scale) / 2)}) scale(${scale.toFixed(4)})">${card.under ?? ""}<path d="${outline}" fill="${card.fill ?? color("sheet")}" filter="url(#${ids.shadow})"/><clipPath id="${id}"><path d="${outline}"/></clipPath><g clip-path="url(#${id})">${card.body}</g><path d="${outline}" fill="none" stroke="${card.edge ?? color("edge")}" stroke-opacity="${card.edge ? 0.8 : 0.09}"/></g>`;
};

/** The cards from left to right on the picture, and where the last one stands. */
const laidOut = (list, height, isMain, ids) => {
  const width = 960;
  const cards = list.map((card) => drawCard(card, ids));
  const total = cards.length;
  const isTalk = total === 2 && list.every((card) => card.bubble);
  const gap = isTalk ? 6 : 34;
  const isObject = list.some((card) => card.folder || card.photo);
  const largest = isMain
    ? [1.34, 1.24][total - 1]
    : isObject
      ? 0.96
      : [1.5, 1.4][total - 1];
  const across = cards.reduce((sum, card) => sum + card.w, 0);
  const scale = Math.min(
    largest,
    (height - (isMain ? 92 : 60)) / Math.max(...cards.map((card) => card.h)),
    (820 - gap * (total - 1)) / across,
  );
  let left = (width - across * scale - gap * (total - 1)) / 2;
  const spots = cards.map((card, at) => {
    const x = left + (card.w * scale) / 2;
    left += card.w * scale + gap;
    // Two messages stand one below the other, as they do in a chat.
    const drop = isTalk ? (at ? 1 : -1) * card.h * scale * 0.42 : 0;
    return { x, y: height / 2 + drop };
  });
  const drawn = cards.map((card, at) =>
    placed(card, spots[at].x, spots[at].y, scale, ids),
  );
  const last = cards.at(-1);
  const { x, y } = spots.at(-1);
  const [w, h] = [last.w * scale, last.h * scale];
  return {
    aside: drawn.slice(0, -1).join(""),
    box: [x - w / 2, y - h / 2, w, h].map((n) => Math.round(n)),
    last: drawn.at(-1),
  };
};

// What is wrong with one card, as a sentence each, or nothing.
const FIELDS = {
  bill: { title: 1, rows: 1, amount: 0, was: 0 },
  list: { items: 1, title: 0, done: 0, marks: 0 },
  change: { title: 1, from: 1, to: 1 },
  bubble: { text: 1, mine: 0 },
  day: { month: 1, day: 1, note: 0 },
  recording: { length: 1, title: 0 },
  map: { place: 0 },
  folder: { name: 1, cards: 0 },
  photo: { show: 1, caption: 0 },
};
/** The longest words a card shows at a size that still reads on a phone. */
const LONGEST = {
  amount: 8,
  caption: 16,
  day: 2,
  from: 8,
  length: 7,
  month: 10,
  name: 16,
  note: 18,
  place: 18,
  title: 18,
  to: 8,
  was: 6,
};
/** The cards a main picture can end on: the link's preview shows that one alone. */
const MAIN_CARDS = ["bill", "list", "change", "day", "folder"];

const numberIn = (text) =>
  Number.parseFloat(String(text).replaceAll(/[^\d.-]/g, ""));
/** An amount of money, or NaN for any other words. */
const moneyIn = (text) =>
  /^-?[$€£]\d[\d,]*(\.\d+)?$/.test(String(text)) ? numberIn(text) : Number.NaN;

const problemsWithBill = ({ amount, rows, was }) => {
  if (rows === undefined) return [];
  if (
    !Array.isArray(rows) ||
    rows.length < 1 ||
    rows.length > 5 ||
    rows.some(
      (row) =>
        !Array.isArray(row) ||
        row.length > 2 ||
        row.join("").length > 26 ||
        row.some((side) => String(side).length > 18),
    )
  ) {
    return [
      'bill "rows" is one to five of ["left", "right"], 18 characters or fewer a side and 26 together',
    ];
  }
  const total = was ?? amount;
  const sum = rows.reduce((all, row) => all + moneyIn(row[1]), 0);
  return total !== undefined && Math.abs(sum - moneyIn(total)) > 0.005
    ? [`bill "rows" add up to ${round(sum)}, not ${total}`]
    : [];
};

const problemsWithCard = (card, isInFolder = false) => {
  const kinds = Object.keys(card ?? {});
  const [kind] = kinds;
  if (kinds.length !== 1 || !(kind in FIELDS)) {
    return [
      `a card is one of ${Object.keys(FIELDS).join(", ")}, not ${JSON.stringify(card)}`,
    ];
  }
  const given = card[kind] ?? {};
  const problems = [];
  for (const [field, required] of Object.entries(FIELDS[kind])) {
    // A folder covers all of a paper but its title.
    if (isInFolder && field === "rows") continue;
    if (required && (given[field] === undefined || given[field] === "")) {
      problems.push(`${kind} needs "${field}"`);
    }
  }
  for (const [field, value] of Object.entries(given)) {
    if (!(field in FIELDS[kind])) {
      problems.push(
        `${kind} has no "${field}"; it takes ${Object.keys(FIELDS[kind]).join(", ")}`,
      );
    } else if (field in LONGEST && String(value).length > LONGEST[field]) {
      problems.push(
        `${kind} "${field}" is ${String(value).length} characters, "${value}"; use ${LONGEST[field]} or fewer`,
      );
    }
  }
  if (isInFolder && !["bill", "change"].includes(kind)) {
    problems.push(`a folder has bill and change cards in it, not ${kind}`);
  }
  if (kind === "bill" && !isInFolder) problems.push(...problemsWithBill(given));
  if (
    kind === "photo" &&
    given.show !== undefined &&
    !Object.hasOwn(DRAWINGS, given.show)
  ) {
    problems.push(
      `there is no drawing named "${given.show}"; say it in words with a bill or a list, or show one of ${Object.keys(DRAWINGS).join(", ")}`,
    );
  }
  if (kind === "bubble") {
    const lines = [given.text ?? ""].flat();
    if (lines.length > 2 || lines.some((line) => String(line).length > 20)) {
      problems.push("bubble has one or two lines of 20 characters or fewer");
    }
  }
  if (kind === "list") {
    const items = Array.isArray(given.items) ? given.items : [];
    if (
      items.length < 1 ||
      items.length > 4 ||
      items.some((item) => {
        const sides = [item].flat();
        return (
          sides.length > 2 ||
          sides.join("").length > 23 ||
          sides.some((side) => String(side).length > 20)
        );
      })
    ) {
      problems.push(
        'list has one to four items of 20 characters or fewer, or ["words", "value"] of 23 together',
      );
    }
    if (given.marks !== undefined && given.marks !== "folder") {
      problems.push('list "marks" is "folder" or left out');
    }
  }
  if (kind === "folder" && !isInFolder) {
    if (!Array.isArray(given.cards ?? []) || given.cards?.length > 3) {
      problems.push("folder has up to three cards");
    } else {
      problems.push(
        ...(given.cards ?? []).flatMap((each) => problemsWithCard(each, true)),
      );
    }
  }
  return problems;
};

/** What is wrong with a picture, a sentence each; empty when it can be drawn. */
export const problemsWith = (picture, isMain) => {
  const cards = picture?.cards;
  if (!Array.isArray(cards)) {
    return ['a picture is { "cards": [ … ], "alt": "…" }'];
  }
  const problems = [];
  if (cards.length < 1 || cards.length > 2) {
    problems.push("a picture has one or two cards");
  }
  if (new Set(cards.map((card) => JSON.stringify(card))).size < cards.length) {
    problems.push("the same card is there twice");
  }
  if (typeof picture.alt !== "string" || picture.alt.trim() === "") {
    problems.push('"alt" says what the picture shows, in a sentence');
  }
  const last = kindOf(cards.at(-1) ?? {});
  if (isMain && last in FIELDS && !MAIN_CARDS.includes(last)) {
    problems.push(
      `the main picture's last card, which the link's preview shows alone, is one of ${MAIN_CARDS.join(", ")}, not ${last}`,
    );
  }
  return [...problems, ...cards.flatMap((card) => problemsWithCard(card))];
};

/**
 * A picture as SVG. `id` starts the ids inside it and is its own in a page.
 * A link's preview takes the picture marked data-guide-art="main" from the page
 * and shows its last card beside the guide's title, on a ground of its own:
 * data-guide-card is where that card stands, as x, y, width and height, and the
 * preview leaves out what is marked data-guide-aside. Both marks come before the
 * alt text, which may have a < or > in it once a browser has written the page out.
 */
export const pictureSvg = ({ alt, cards }, { id, isMain }) => {
  prefix = id;
  count = 0;
  const height = isMain ? 480 : 320;
  const ids = {
    dots: nextId(),
    fade: nextId(),
    folder: nextId(),
    shadow: nextId(),
  };
  const { aside, box, last } = laidOut(cards, height, isMain, ids);
  const stop = (name, offset) =>
    `<stop offset="${offset}" stop-color="${color(name)}"/>`;
  const ground = (fill) =>
    `<rect width="960" height="${height}" fill="url(#${fill})"/>`;
  return `<svg viewBox="0 0 960 ${height}" data-guide-art="${isMain ? "main" : "step"}"${isMain ? ` data-guide-card="${box.join(" ")}"` : ""} role="img" aria-label="${escapeText(alt)}" style="${THEME}"><defs><linearGradient id="${ids.fade}" x1="0" y1="0" x2="0" y2="1">${stop("paper-top", 0)}${stop("paper-bottom", 1)}</linearGradient><linearGradient id="${ids.folder}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#157a6e"/><stop offset="1" stop-color="#0b5c52"/></linearGradient><pattern id="${ids.dots}" width="30" height="30" patternUnits="userSpaceOnUse"><circle cx="15" cy="15" r="1.6" fill="${color("paper-dot")}" fill-opacity=".35"/></pattern><filter id="${ids.shadow}" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="10" stdDeviation="12" flood-color="#2a2016" flood-opacity=".09"/><feDropShadow dx="0" dy="1" stdDeviation="1" flood-color="#2a2016" flood-opacity=".06"/></filter></defs><g data-guide-aside="">${ground(ids.fade)}${ground(ids.dots)}${aside}</g>${last}</svg>`;
};
