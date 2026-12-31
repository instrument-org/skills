#!/usr/bin/env node
// Fills a guide page with guide.css, kit.js and its pictures.
//
//   node fill.mjs <guide.html>
//
// Writes guide.css into <style data-guide-css>, kit.js into
// <script data-guide-kit>, and beside each <script data-guide-picture> the
// picture it describes. Run it again after any change to the page: it replaces
// what it filled before. Prints a FAIL line for each picture that can't be
// drawn, writes nothing then, and exits 1.
import fs from "node:fs";
import { fileURLToPath } from "node:url";
import { pictureSvg, problemsWith } from "./lib/pictures.mjs";

const PICTURE =
  /(<script\b[^>]*\bdata-guide-picture(?:="(main|step)?")?[^>]*>)([\s\S]*?)(<\/script>)(\s*<svg\b[\s\S]*?<\/svg>)?/g;

const [page] = process.argv.slice(2);
if (!page || page === "--help" || page === "-h") {
  console.log(
    "Usage: node fill.mjs <guide.html>\n\nFills a guide page with guide.css, kit.js and the pictures its <script data-guide-picture> blocks describe.",
  );
  process.exit(page ? 0 : 1);
}

const read = (name) =>
  fs.readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");
const html = fs.readFileSync(page, "utf8");
const failures = [];

const pictures = [...html.matchAll(PICTURE)].map(([, , kind, json], at) => {
  const isMain = kind === "main";
  const name = `picture ${at + 1}${isMain ? " (main)" : ""}`;
  let picture;
  try {
    picture = JSON.parse(json);
  } catch (error) {
    failures.push(`${name}: not JSON: ${error.message}`);
    return { isMain };
  }
  failures.push(
    ...problemsWith(picture, isMain).map((problem) => `${name}: ${problem}`),
  );
  return { isMain, picture };
});
const mains = pictures.filter(({ isMain }) => isMain);
if (pictures.length > 0 && mains.length !== 1) {
  failures.push(
    `a guide with pictures has one main picture, data-guide-picture="main", and this page has ${mains.length}`,
  );
}
for (const attribute of ["style data-guide-css", "script data-guide-kit"]) {
  if (!html.includes(`<${attribute}>`)) {
    failures.push(
      `the page has no <${attribute}></${attribute.split(" ")[0]}>`,
    );
  }
}
if (failures.length > 0) {
  for (const failure of failures) console.log(`FAIL ${failure}`);
  process.exit(1);
}

const color = mains[0]?.picture.color;
let at = 0;
const filled = html
  .replace(PICTURE, (_, open, _kind, json, close) => {
    const { isMain, picture } = pictures[at++];
    return `${open}${json}${close}${pictureSvg(picture, { color, id: `gp${at}`, isMain })}`;
  })
  .replace(
    /<style data-guide-css>[\s\S]*?<\/style>/,
    () => `<style data-guide-css>\n${read("guide.css")}</style>`,
  )
  .replace(
    /<script data-guide-kit>[\s\S]*?<\/script>/,
    () => `<script data-guide-kit>\n${read("kit.js")}</script>`,
  );
fs.writeFileSync(page, filled);
console.log(
  `filled ${page}${pictures.length > 0 ? `, ${pictures.length} picture${pictures.length === 1 ? "" : "s"}` : ""}`,
);
