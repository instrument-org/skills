// Draws a guide's pictures: one to three cards about its subject on a colored
// ground. `pictureSvg` takes what a page's <script data-guide-picture> block
// says and returns the SVG. The ground follows the reader's light or dark
// theme and the cards stay white in both.
import { COLORS, DRAWINGS } from "./drawings.mjs";

/** The grounds: top and bottom of the fill, light then dark. */
export const GROUNDS = {
  green: [
    ["#b4d6cc", "#7fb5a8"],
    ["#14463e", "#0c2f2a"],
  ],
  blue: [
    ["#c0d8f0", "#8bb2dc"],
    ["#1d3f66", "#122a47"],
  ],
  sand: [
    ["#f8e2b3", "#ecc67c"],
    ["#5c441c", "#3b2b12"],
  ],
  clay: [
    ["#f6cdb4", "#e39f7b"],
    ["#66331f", "#432013"],
  ],
  moss: [
    ["#d3e2b2", "#a6c37d"],
    ["#3a4e22", "#253416"],
  ],
};

const SERIF = "'Roboto Serif',ui-serif,Georgia,serif";
const SANS = "Inter,ui-sans-serif,system-ui,sans-serif";
const INK = "#211f1d";
const QUIET = "#79726b";
const BAR = "#dcd8d2";
const ACCENT = "#0e7869";

const round = (n) => +n.toFixed(1);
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
        ? 0.3
        : /[mwMW@%]/.test(char)
          ? 0.88
          : /[A-Z]/.test(char)
            ? 0.68
            : /[0-9$€£]/.test(char)
              ? 0.62
              : /[fjrt]/.test(char)
                ? 0.4
                : char.codePointAt(0) > 0x2e80
                  ? 1
                  : 0.57),
    0,
  ) *
  size *
  (serif ? 1.06 : 1);

const fitSize = (text, size, max, serif) =>
  Math.min(
    size,
    Math.floor((size * max) / Math.max(1, widthOf(text, size, serif))),
  );

/** One line of words, made smaller where it is wider than `max`. */
const words = (
  x,
  y,
  text,
  { size, max, color = INK, anchor = "middle", weight = 600, serif = false },
) =>
  `<text x="${round(x)}" y="${round(y)}" font-size="${fitSize(text, size, max, serif)}" font-weight="${serif ? 400 : weight}" text-anchor="${anchor}" fill="${color}" style="font-family:${serif ? SERIF : SANS};letter-spacing:-.02em">${escapeText(text)}</text>`;

const roundedPath = (w, h, r = 28) =>
  `M${r} 0H${w - r}Q${w} 0 ${w} ${r}V${h - r}Q${w} ${h} ${w - r} ${h}H${r}Q0 ${h} 0 ${h - r}V${r}Q0 0 ${r} 0Z`;

const checkMark = (x, y, r, on) =>
  on
    ? `<circle cx="${x}" cy="${y}" r="${r}" fill="${ACCENT}"/><path d="M${round(x - r * 0.42)} ${round(y + r * 0.04)}L${round(x - r * 0.1)} ${round(y + r * 0.36)}L${round(x + r * 0.46)} ${round(y - r * 0.32)}" fill="none" stroke="#fff" stroke-width="${round(r * 0.24)}" stroke-linecap="round" stroke-linejoin="round"/>`
    : `<circle cx="${x}" cy="${y}" r="${r - 2}" fill="none" stroke="#c9c4bd" stroke-width="4"/>`;

/** What fills a square photo of 308 inside its white border, clipped to it. */
const framed = (inner) => {
  const id = nextId();
  return `<clipPath id="${id}"><rect x="16" y="16" width="308" height="308" rx="16"/></clipPath><g clip-path="url(#${id})">${inner}</g>`;
};
const captionOf = (caption) =>
  caption ? words(170, 378, caption, { size: 40, max: 292 }) : "";

// Each card returns its size in its own units, its markup, and an outline
// where it is not a plain rounded sheet.
const CARDS = {
  photo: ({ show, draw, caption }) => ({
    w: 340,
    h: caption ? 408 : 340,
    body:
      framed(
        `<g transform="translate(16 16) scale(1.0267)">${draw ? ownDrawing(draw) : DRAWINGS[show]}</g>`,
      ) + captionOf(caption),
  }),
  map: ({ place }) => ({
    w: 340,
    h: place ? 408 : 340,
    body:
      framed(
        `<rect x="16" y="16" width="308" height="308" fill="#e9efdc"/><path d="M0 40C60 60 80 10 150 0H0Z" fill="#bcd6a2"/><path d="M230 330C220 270 260 250 340 230V340H230Z" fill="#bcd6a2"/><path d="M-10 236C70 200 100 260 170 226S270 130 350 150V96C270 84 230 150 160 172S60 160 -10 184Z" fill="#a4cde0"/><path d="M96 0C92 90 150 120 146 200S96 280 104 340M0 110C90 118 200 60 340 60M240 0C250 90 224 160 236 340" fill="none" stroke="#fff" stroke-width="13"/><path d="M30 316C92 290 60 250 104 234S146 200 146 176" fill="none" stroke="${ACCENT}" stroke-width="9" stroke-linecap="round" stroke-dasharray="1 17"/><g transform="translate(148 164) scale(1.3)"><ellipse cx="0" cy="2" rx="16" ry="6" opacity=".18"/><path d="M0 0C-10 -22 -34 -38 -34 -64A34 34 0 1 1 34 -64C34 -38 10 -22 0 0Z" fill="${COLORS.tomato}"/><circle cx="0" cy="-64" r="13" fill="#fff"/></g>`,
      ) + captionOf(place),
  }),
  bill: ({ title, was, amount, plain }) => {
    const [w, h, teeth] = [340, 408, 9];
    const tooth = w / teeth;
    let outline = `M28 0H${w - 28}Q${w} 0 ${w} 28V${h - 14}`;
    for (let at = 0; at < teeth; at += 1) {
      outline += `L${round(w - tooth * (at + 0.5))} ${h}L${round(w - tooth * (at + 1))} ${h - 14}`;
    }
    outline += "V28Q0 0 28 0Z";
    const row = (y, width) =>
      `<rect x="30" y="${y}" width="${width}" height="11" rx="5.5" fill="${BAR}"/><rect x="${w - 78}" y="${y}" width="48" height="11" rx="5.5" fill="${BAR}"/>`;
    const half = was ? widthOf(was, fitSize(was, 50, 260, true), true) / 2 : 0;
    return {
      w,
      h,
      outline,
      body:
        words(30, 66, title, { size: 38, max: w - 56, anchor: "start" }) +
        row(100, 150) +
        row(128, 112) +
        row(156, 134) +
        (was ? "" : row(184, 92)) +
        `<path d="M30 ${was ? 196 : 221}H${w - 30}" stroke="${BAR}" stroke-width="4" stroke-dasharray="1 11" stroke-linecap="round"/>` +
        (was
          ? words(w / 2, 250, was, {
              size: 50,
              max: 260,
              color: QUIET,
              serif: true,
            }) +
            `<path d="M${round(w / 2 - half - 10)} 236L${round(w / 2 + half + 10)} 228" stroke="${QUIET}" stroke-width="5" stroke-linecap="round"/>`
          : "") +
        words(w / 2, was ? 354 : 332, amount, {
          size: was ? 104 : 116,
          max: w - 44,
          color: plain ? INK : ACCENT,
          serif: true,
        }),
    };
  },
  bubble: ({ text, mine }) => {
    const lines = [text].flat();
    // A price or a yes on its own is said large.
    const isShort = lines.length === 1 && lines[0].length <= 6;
    const size = isShort ? 104 : 48;
    const leading = size * 1.22;
    const widest = Math.max(
      ...lines.map((line) => widthOf(line, size, isShort)),
    );
    const w = round(Math.max(230, Math.min(460, widest + 84)));
    const foot = round(lines.length * leading + (isShort ? 44 : 62));
    const h = foot + 30;
    const top = (foot - lines.length * leading) / 2;
    return {
      w,
      h,
      outline: mine
        ? `M40 0H${w - 40}Q${w} 0 ${w} 40V${foot - 40}Q${w} ${foot} ${w - 40} ${foot}H${w - 52}L${w - 34} ${h}L${w - 104} ${foot}H40Q0 ${foot} 0 ${foot - 40}V40Q0 0 40 0Z`
        : `M40 0H${w - 40}Q${w} 0 ${w} 40V${foot - 40}Q${w} ${foot} ${w - 40} ${foot}H104L34 ${h}L52 ${foot}H40Q0 ${foot} 0 ${foot - 40}V40Q0 0 40 0Z`,
      fill: mine ? ACCENT : "#fff",
      body: lines
        .map((line, at) =>
          words(w / 2, top + leading * (at + 0.5) + size * 0.35, line, {
            size,
            max: w - 64,
            color: mine ? "#fff" : isShort ? ACCENT : INK,
            serif: isShort,
          }),
        )
        .join(""),
    };
  },
  day: ({ month, day, note }) => ({
    w: 340,
    h: note ? 408 : 350,
    body:
      `<rect width="340" height="92" fill="${ACCENT}"/><circle cx="92" cy="20" r="8" fill="#fff" opacity=".9"/><circle cx="248" cy="20" r="8" fill="#fff" opacity=".9"/>` +
      words(170, 72, month, { size: 42, max: 280, color: "#fff" }) +
      words(170, 280, day, { size: 190, max: 280, serif: true }) +
      (note
        ? words(170, 368, note, { size: 42, max: 292, color: ACCENT })
        : ""),
  }),
  list: ({ title, items, done = 0 }) => {
    const w = 380;
    const top = title ? 92 : 30;
    const size = Math.min(...items.map((item) => fitSize(item, 40, 262)));
    return {
      w,
      h: top + items.length * 72 + 22,
      body:
        (title
          ? words(32, 66, title, { size: 42, max: w - 64, anchor: "start" })
          : "") +
        items
          .map(
            (item, at) =>
              checkMark(54, top + 36 + at * 72, 21, at < done) +
              words(92, top + 50 + at * 72, item, {
                size,
                max: 262,
                anchor: "start",
                color: at < done ? QUIET : INK,
                weight: 500,
              }),
          )
          .join(""),
    };
  },
  recording: ({ length }) => ({
    w: 380,
    h: 270,
    body:
      `<circle cx="74" cy="76" r="42" fill="${ACCENT}"/><rect x="62" y="50" width="24" height="34" rx="12" fill="#fff"/><path d="M53 74C53 102 95 102 95 74M74 96V106M64 106H84" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round"/>` +
      words(346, 92, length, { size: 48, max: 200, anchor: "end" }) +
      [
        0.24, 0.5, 0.82, 0.46, 1, 0.66, 0.34, 0.74, 0.92, 0.5, 0.28, 0.6, 0.4,
        0.2,
      ]
        .map(
          (level, at) =>
            `<rect x="${34 + at * 23}" y="${round(190 - level * 46)}" width="13" height="${round(level * 92)}" rx="6.5" fill="${at < 8 ? ACCENT : "#a9cfc6"}"/>`,
        )
        .join(""),
  }),
  folder: ({ name, cards = [] }, shadow) => {
    const [w, h, front] = [520, 470, 196];
    // Only the top of each card shows, so a bill leaves its amounts out.
    const inside = cards.map((card) =>
      drawCard(
        card.bill ? { bill: { title: card.bill.title, amount: "" } } : card,
        shadow,
      ),
    );
    const spots = {
      0: [],
      1: [[260, 0]],
      2: [
        [166, -7],
        [354, 6],
      ],
      3: [
        [136, -9],
        [260, 0],
        [384, 9],
      ],
    }[inside.length];
    const order = inside.length === 3 ? [0, 2, 1] : inside.map((_, at) => at);
    return {
      w,
      h,
      fill: ACCENT,
      outline: `M0 ${front - 12}Q0 ${front - 36} 24 ${front - 36}H146Q160 ${front - 36} 170 ${front - 25}L183 ${front - 11}Q193 ${front} 208 ${front}H${w - 24}Q${w} ${front} ${w} ${front + 24}V${h - 30}Q${w} ${h} ${w - 30} ${h}H30Q0 ${h} 0 ${h - 30}Z`,
      under:
        `<path d="M0 ${front - 44}Q0 ${front - 68} 24 ${front - 68}H150Q166 ${front - 68} 176 ${front - 56}L196 ${front - 34}H${w - 24}Q${w} ${front - 34} ${w} ${front - 10}V${h - 40}H0Z" fill="#0a5a4e"/>` +
        order
          .map((at) => {
            const card = inside[at];
            const isSide = inside.length === 3 && at !== 1;
            const scale = (262 / card.w) * (isSide ? 0.92 : 1.02);
            return placed(
              card,
              spots[at][0],
              (isSide ? 34 : 4) + (card.h * scale) / 2,
              scale,
              spots[at][1],
              shadow,
            );
          })
          .join(""),
      body: words(w / 2, front + 160, name, {
        size: 76,
        max: w - 70,
        color: "#fff",
        serif: true,
      }),
    };
  },
};

const drawCard = (card, shadow) => {
  const kind = Object.keys(card)[0];
  return CARDS[kind](card[kind], shadow);
};

/** A card on the picture: its middle, its scale and its turn. */
const placed = (card, x, y, scale, turn, shadow) => {
  const id = nextId();
  const outline = card.outline ?? roundedPath(card.w, card.h);
  return `<g transform="translate(${round(x)} ${round(y)}) rotate(${turn}) scale(${scale.toFixed(4)}) translate(${round(-card.w / 2)} ${round(-card.h / 2)})">${card.under ?? ""}<path d="${outline}" fill="${card.fill ?? "#fff"}" filter="url(#${shadow})"/><clipPath id="${id}"><path d="${outline}"/></clipPath><g clip-path="url(#${id})">${card.body}</g></g>`;
};

/**
 * The cards from left to right, sized to the picture. In the main picture one
 * card is the large one: the last of two, the middle of three.
 */
const laidOut = (list, height, isMain, shadow) => {
  const width = 960;
  const cards = list.map((card) => drawCard(card, shadow));
  const total = cards.length;
  const large = total === 3 ? 1 : total - 1;
  const tall = isMain ? 492 : 344;
  const isPicture = ["photo", "map"].includes(Object.keys(list[0])[0]);
  const overlap = isMain ? (total === 3 || isPicture ? 18 : -4) : -34;
  let scales = cards.map((card, at) => {
    const isLarge = !isMain || at === large;
    const most =
      total === 1
        ? 620
        : !isMain
          ? 400
          : isLarge
            ? 470
            : total === 3
              ? 292
              : 390;
    return Math.min((isLarge ? tall : tall * 0.8) / card.h, most / card.w);
  });
  if (!isMain) {
    const least = Math.min(...scales);
    scales = scales.map((scale) => Math.min(scale, least * 1.15));
  }
  const across = () =>
    cards.reduce((sum, card, at) => sum + card.w * scales[at], 0);
  const room = width - 76 + overlap * (total - 1);
  if (across() > room) {
    const shrink = room / across();
    scales = scales.map((scale) => scale * shrink);
  }
  let left = (width - across() + overlap * (total - 1)) / 2;
  const middles = cards.map((card, at) => {
    const own = card.w * scales[at];
    const middle = left + own / 2;
    left += own - overlap;
    return middle;
  });
  const [turns, drops] = isMain
    ? {
        1: [[0], [0]],
        2: [
          [-5, 2.5],
          [18, 0],
        ],
        3: [
          [-6, 0, 6],
          [22, 0, 22],
        ],
      }[total]
    : {
        1: [[-2], [0]],
        2: [
          [-3, 3],
          [-6, 6],
        ],
      }[total];
  return cards
    .map((_, at) => at)
    .sort((a, b) => (isMain ? (a === large) - (b === large) : a - b))
    .map((at) =>
      placed(
        cards[at],
        middles[at],
        height / 2 + drops[at],
        scales[at],
        turns[at],
        shadow,
      ),
    )
    .join("");
};

const SHAPES = [
  "circle",
  "ellipse",
  "g",
  "line",
  "path",
  "polygon",
  "polyline",
  "rect",
];

/** A drawing the page's writer made: plain shapes, colored by name. */
const ownDrawing = (draw) =>
  draw.replaceAll(
    /\b(fill|stroke)=(["'])([a-z]+)\2/g,
    (whole, name, quote, color) =>
      color in COLORS ? `${name}="${COLORS[color]}"` : whole,
  );

// What is wrong with one card, as a sentence each, or nothing.
const FIELDS = {
  photo: { show: 0, draw: 0, caption: 0 },
  bill: { title: 1, amount: 1, was: 0, plain: 0 },
  bubble: { text: 1, mine: 0 },
  day: { month: 1, day: 1, note: 0 },
  list: { items: 1, title: 0, done: 0 },
  recording: { length: 1 },
  map: { place: 0 },
  folder: { name: 1, cards: 0 },
};
/** The longest words a card shows at a size that still reads on a phone. */
const LONGEST = {
  amount: 8,
  caption: 18,
  day: 2,
  length: 7,
  month: 10,
  name: 16,
  note: 16,
  place: 18,
  title: 18,
  was: 8,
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
    // A folder covers a bill's amount.
    if (isInFolder && field === "amount") continue;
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
  if (kind === "photo") {
    if ((given.show === undefined) === (given.draw === undefined)) {
      problems.push('photo takes "show" or "draw", one of the two');
    } else if (given.draw === undefined && !(given.show in DRAWINGS)) {
      problems.push(
        `there is no drawing named "${given.show}"; draw it yourself with "draw", or show one of ${Object.keys(DRAWINGS).join(", ")}`,
      );
    } else if (given.draw !== undefined) {
      const tags = [...String(given.draw).matchAll(/<\/?([a-z]\w*)/gi)].map(
        ([, tag]) => tag,
      );
      const other = tags.find((tag) => !SHAPES.includes(tag));
      if (tags.length === 0 || other) {
        problems.push(
          `"draw" is SVG shapes only: ${SHAPES.join(", ")}${other ? `, not <${other}>` : ""}`,
        );
      }
      if (/\son\w+\s*=|\bhref\b|url\(|\sstyle\s*=/i.test(given.draw)) {
        problems.push('"draw" has no links, styles or scripts');
      }
    }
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
      items.some((item) => String(item).length > 20)
    ) {
      problems.push("list has one to four items of 20 characters or fewer");
    }
  }
  if (kind === "folder") {
    if (isInFolder) {
      problems.push("a folder can't go inside a folder");
    } else if (!Array.isArray(given.cards ?? []) || given.cards?.length > 3) {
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
  const cards = picture?.cards ?? [];
  const problems = [];
  if (!Array.isArray(picture?.cards)) {
    return ['a picture is { "cards": [ … ], "alt": "…" }'];
  }
  const most = isMain ? 3 : 2;
  if (cards.length < 1 || cards.length > most) {
    problems.push(
      `${isMain ? "the main picture" : "a step's picture"} has one to ${isMain ? "three" : "two"} cards`,
    );
  }
  if (new Set(cards.map((card) => JSON.stringify(card))).size < cards.length) {
    problems.push("the same card is there twice");
  }
  if (typeof picture?.alt !== "string" || picture.alt.trim() === "") {
    problems.push('"alt" says what the picture shows, in a sentence');
  }
  if (isMain && !(picture?.color in GROUNDS)) {
    problems.push(`"color" is one of ${Object.keys(GROUNDS).join(", ")}`);
  }
  return [...problems, ...cards.flatMap((card) => problemsWithCard(card))];
};

/**
 * A picture as SVG. `id` starts the ids inside it and is its own in a page.
 * The link's preview takes the picture marked data-guide-art="main" from the
 * page and shows it across the whole card, so its ground goes on past its
 * edges.
 */
export const pictureSvg = ({ alt, cards }, { color, id, isMain }) => {
  prefix = id;
  count = 0;
  const height = isMain ? 600 : 420;
  const [light, dark] = GROUNDS[color];
  const [fill, shadow] = [nextId(), nextId()];
  const stop = (at, offset) =>
    `<stop offset="${offset}" stop-color="${light[at]}" style="stop-color:light-dark(${light[at]},${dark[at]})"/>`;
  return `<svg viewBox="0 0 960 ${height}" role="img" aria-label="${escapeText(alt)}" data-guide-art="${isMain ? "main" : "step"}"><defs><linearGradient id="${fill}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="${height}">${stop(0, 0)}${stop(1, 1)}</linearGradient><filter id="${shadow}" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="16" stdDeviation="16" flood-color="#1b1208" flood-opacity=".2"/><feDropShadow dx="0" dy="2" stdDeviation="2" flood-color="#1b1208" flood-opacity=".12"/></filter></defs><rect x="-480" y="-200" width="1920" height="${height + 400}" fill="url(#${fill})"/>${laidOut(cards, height, isMain, shadow)}</svg>`;
};
