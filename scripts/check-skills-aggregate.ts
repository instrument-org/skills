#!/usr/bin/env tsx

// Cross-skill (aggregate) checks that can't be done per-skill:
//   1. Duplicate `name:` frontmatter values across skills.
//   2. Per-skill validation for skills WITHOUT a package.json (which can't
//      participate in the per-package `check:skill` turbo task).
//   3. Site guides in `sites/`: each a valid skill naming the hosts it covers
//      in `metadata.hosts`, and no host covered by two.
//
// The per-skill validator lives in scripts/check-skill.ts and is the source
// of truth for "is this individual skill valid".

import { existsSync, readFileSync, readdirSync } from "fs";
import { dirname, join, resolve } from "path";
import { fileURLToPath } from "node:url";
import { checkSkill, parseFrontmatter } from "./check-skill.ts";

const REPO_ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const SKILLS_DIR = join(REPO_ROOT, "skills");
const SITES_DIR = join(REPO_ROOT, "sites");
/** A bare lowercase host name: `amazon.com`, never a scheme, path or port. */
const HOST_RE = /^[a-z0-9-]+(\.[a-z0-9-]+)+$/;

/**
 * The hosts a site guide's frontmatter names in `metadata.hosts`, a string of
 * host names separated by spaces (the Agent Skills spec's `metadata` maps
 * strings to strings).
 */
function siteGuideHosts(content: string): string[] | undefined {
  const end = content.indexOf("\n---", 3);
  if (!content.startsWith("---") || end === -1) return undefined;
  const lines = content.slice(4, end).split("\n");
  const start = lines.findIndex((line) => /^metadata:\s*$/.test(line));
  if (start === -1) return undefined;
  for (const line of lines.slice(start + 1)) {
    if (!/^\s/.test(line)) break;
    const match = /^\s+hosts:\s*(.*)$/.exec(line);
    if (match) {
      return (match[1] ?? "")
        .replace(/^["']|["']$/g, "")
        .split(/\s+/)
        .filter(Boolean);
    }
  }
  return undefined;
}

async function checkSites(failures: SkillFailure[]): Promise<number> {
  if (!existsSync(SITES_DIR)) return 0;
  const folders = readdirSync(SITES_DIR, { withFileTypes: true })
    .filter((d) => d.isDirectory())
    .map((d) => d.name)
    .sort();
  const hostsSeen = new Map<string, string>();
  for (const folder of folders) {
    const errors = await checkSkill({
      folderName: folder,
      parent: "sites",
      repoRoot: REPO_ROOT,
    });
    let content = "";
    try {
      content = readFileSync(join(SITES_DIR, folder, "SKILL.md"), "utf-8");
    } catch {
      // checkSkill has said so.
    }
    const hosts = siteGuideHosts(content);
    if (hosts === undefined || hosts.length === 0) {
      errors.push('Missing "metadata.hosts" naming the hosts the guide covers');
    }
    for (const host of hosts ?? []) {
      if (!HOST_RE.test(host)) {
        errors.push(`"${host}" in metadata.hosts is not a bare host name`);
        continue;
      }
      const other = hostsSeen.get(host);
      if (other) {
        errors.push(`Host "${host}" is also covered by "${other}"`);
      } else {
        hostsSeen.set(host, folder);
      }
    }
    if (errors.length > 0) {
      failures.push({ skill: `sites/${folder}`, errors });
    }
  }
  return folders.length;
}

interface SkillFailure {
  skill: string;
  errors: string[];
}

async function main() {
  const skillFolders = readdirSync(SKILLS_DIR, { withFileTypes: true })
    .filter((d) => d.isDirectory())
    .map((d) => d.name)
    .sort();

  const failures: SkillFailure[] = [];

  for (const folder of skillFolders) {
    const hasPackage = existsSync(join(SKILLS_DIR, folder, "package.json"));
    if (hasPackage) continue;
    const errors = await checkSkill({
      folderName: folder,
      repoRoot: REPO_ROOT,
    });
    if (errors.length > 0) {
      failures.push({ skill: folder, errors });
    }
  }

  const namesSeen = new Map<string, string>();
  for (const folder of skillFolders) {
    const skillMdPath = join(SKILLS_DIR, folder, "SKILL.md");
    let content: string;
    try {
      content = readFileSync(skillMdPath, "utf-8");
    } catch {
      continue;
    }

    const fm = parseFrontmatter(content);
    if (!fm?.name) continue;

    const existing = namesSeen.get(fm.name);
    if (existing) {
      failures.push({
        skill: folder,
        errors: [
          `Duplicate skill name "${fm.name}" (also used by "${existing}")`,
        ],
      });
    } else {
      namesSeen.set(fm.name, folder);
    }
  }

  const siteCount = await checkSites(failures);

  if (failures.length === 0) {
    console.log(
      `Aggregate checks passed (${skillFolders.length} skills, ${siteCount} site guides)`,
    );
    return;
  }

  for (const { skill, errors } of failures) {
    console.log(`❌ ${skill}`);
    for (const error of errors) {
      console.log(`   • ${error}`);
    }
  }
  process.exit(1);
}

main().catch((error) => {
  console.error(
    error instanceof Error ? (error.stack ?? error.message) : error,
  );
  process.exit(1);
});
