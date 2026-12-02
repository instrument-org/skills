/**
 * Asks a model, with no tools, the questions behind a site guide's lines, to
 * find the lines it already answers from memory. A line it gets right nearly
 * every time adds nothing to a guide.
 *
 *   node scripts/quiz-site-guide.ts <facts.json> [--model claude-haiku-5-5] [--tries 5]
 *
 * The facts file is a list of `{ id, pattern, questions }`: `pattern` is a
 * case-insensitive regular expression a right answer contains (the address,
 * or the menu item's name), and `questions` two or more wordings that ask for
 * it without giving it away. Questions about how a site behaves rather than
 * where something is get answers a pattern scores badly: read those answers,
 * which are written beside the facts file as `<name>.answers.json`.
 *
 * Runs through the Claude Code CLI (`claude` on PATH, or `CLAUDE_PATH`), with
 * no tools, settings or MCP servers, from an empty folder.
 */
import { execFile } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { parseArgs } from "node:util";
import { promisify } from "node:util";

const run = promisify(execFile);

const SYSTEM =
  "You answer questions about websites from memory. You have no tools. Answer in one or two lines; give exact URLs where asked.";

const { positionals, values } = parseArgs({
  allowPositionals: true,
  options: {
    concurrency: { default: "8", type: "string" },
    model: { default: "claude-haiku-5-5", type: "string" },
    tries: { default: "5", type: "string" },
  },
});

const [factsPath] = positionals;
if (factsPath === undefined) {
  console.error(
    "usage: node scripts/quiz-site-guide.ts <facts.json> [--model <model>] [--tries <n>]",
  );
  process.exit(2);
}

type Fact = { id: string; pattern: string; questions: string[] };
const facts = JSON.parse(readFileSync(factsPath, "utf8")) as Fact[];
const tries = Number(values.tries);
const empty = mkdtempSync(path.join(tmpdir(), "quiz-site-guide-"));

const jobs = facts.flatMap((fact) =>
  fact.questions.flatMap((question) =>
    Array.from({ length: tries }, () => ({ id: fact.id, question })),
  ),
);

async function ask(question: string): Promise<string> {
  const { stdout } = await run(
    process.env.CLAUDE_PATH ?? "claude",
    [
      "-p",
      "--model",
      values.model,
      "--tools",
      "",
      "--setting-sources",
      "",
      "--strict-mcp-config",
      "--no-session-persistence",
      "--system-prompt",
      SYSTEM,
      question,
    ],
    { cwd: empty, timeout: 120_000 },
  );
  return stdout.trim();
}

const answers: { answer: string; id: string; question: string }[] = [];
let next = 0;
await Promise.all(
  Array.from({ length: Number(values.concurrency) }, async () => {
    for (let job = jobs[next++]; job !== undefined; job = jobs[next++]) {
      answers.push({ ...job, answer: await ask(job.question) });
    }
  }),
);

const answersPath = factsPath.replace(/\.json$/, "") + ".answers.json";
writeFileSync(answersPath, `${JSON.stringify(answers, null, 1)}\n`);

for (const fact of facts) {
  const pattern = new RegExp(fact.pattern, "i");
  const mine = answers.filter((a) => a.id === fact.id);
  const right = mine.filter((a) => pattern.test(a.answer)).length;
  console.log(`${`${right}/${mine.length}`.padStart(6)}  ${fact.id}`);
}
console.log(`\nAnswers: ${answersPath}`);
