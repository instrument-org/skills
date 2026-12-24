#!/usr/bin/env tsx

import { execFile } from "node:child_process";
import { existsSync } from "node:fs";
import { readdir, readFile, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { promisify } from "node:util";
import { format } from "oxfmt";
import ts from "typescript";

import oxfmtrc from "../.oxfmtrc.json" with { type: "json" };

const execFileAsync = promisify(execFile);

// oxfmt's JS API does not read .oxfmtrc.json the way its CLI does, so pass the
// repo's formatting options through explicitly. Without this, generated files
// come out formatted differently than `check:format` demands.
const { $schema, ignorePatterns, ...formatConfig } = oxfmtrc;

async function formatGenerated(filePath: string, source: string) {
  const { code, errors } = await format(filePath, source, formatConfig);
  if (errors.length > 0) {
    throw new Error(
      `${filePath}: ${errors.map((error) => error.message).join("; ")}`,
    );
  }
  return code;
}

const SKILLS_DIR = join(process.cwd(), "skills");
const SCRIPT_DOCS_PLACEHOLDER = "{{GENERATED_SCRIPT_DOCS}}";
const SCRIPT_INDEX_PLACEHOLDER = "{{GENERATED_SCRIPT_INDEX}}";

function parseArgs() {
  const args = process.argv.slice(2);
  const checkOnly = args.includes("--check");
  const skillIndex = args.indexOf("--skill");
  const skillName =
    skillIndex >= 0 && skillIndex + 1 < args.length
      ? args[skillIndex + 1]
      : undefined;
  return { checkOnly, skillName };
}

interface FileJsDoc {
  description: string | undefined;
  notes: string[];
}

interface ScriptDocumentation {
  description: string | undefined;
  exportedSignatures: string[] | undefined;
  helpOutput: string;
  notes: string[];
  scriptName: string;
}

// A skill with a pyproject.toml runs through its own locked environment, so
// a script's --help reads the same whether or not its .venv exists, on the
// Python CI checks with.
function getPythonCommand(skillPath: string): [string, ...string[]] {
  if (existsSync(join(skillPath, "pyproject.toml"))) {
    return [
      "uv",
      "run",
      "--quiet",
      "--locked",
      "--isolated",
      "--python",
      "3.12",
      "--project",
      skillPath,
      "python",
    ];
  }

  return ["uv", "run", "--python", "3.12", "--no-project", "python"];
}

function getFileJsDoc(scriptPath: string): FileJsDoc {
  const sourceText = ts.sys.readFile(scriptPath) ?? "";
  const sourceFile = ts.createSourceFile(
    scriptPath,
    sourceText,
    ts.ScriptTarget.ES2022,
    true,
  );

  for (const statement of sourceFile.statements) {
    const jsDocNodes = (statement as ts.Node & { jsDoc?: ts.JSDoc[] }).jsDoc;
    if (!jsDocNodes || jsDocNodes.length === 0) continue;

    const jsDoc = jsDocNodes[0];
    if (!jsDoc) continue;
    const description =
      typeof jsDoc.comment === "string"
        ? jsDoc.comment.trim() || undefined
        : jsDoc.comment
            ?.map((p) => ("text" in p ? p.text : ""))
            .join("")
            .trim() || undefined;

    const notes: string[] = [];
    for (const tag of jsDoc.tags ?? []) {
      if (tag.tagName.text === "note") {
        const noteText =
          typeof tag.comment === "string"
            ? tag.comment.trim()
            : (tag.comment
                ?.map((p) => ("text" in p ? p.text : ""))
                .join("")
                .trim() ?? "");
        if (noteText) notes.push(noteText);
      }
    }

    if (description || notes.length > 0) {
      return { description, notes };
    }
  }

  return { description: undefined, notes: [] };
}

function getExportedFunctionSignatures(scriptPath: string) {
  const program = ts.createProgram([scriptPath], {
    allowImportingTsExtensions: true,
    module: ts.ModuleKind.ESNext,
    moduleResolution: ts.ModuleResolutionKind.Bundler,
    noEmit: true,
    skipLibCheck: true,
    strict: true,
    target: ts.ScriptTarget.ES2022,
  });
  const checker = program.getTypeChecker();
  const sourceFile = program.getSourceFile(scriptPath);
  if (!sourceFile) {
    return [];
  }

  const moduleSymbol = checker.getSymbolAtLocation(sourceFile);
  if (!moduleSymbol) {
    return [];
  }

  const exports = checker
    .getExportsOfModule(moduleSymbol)
    .sort((a, b) => a.getName().localeCompare(b.getName()));
  const signatures: string[] = [];

  for (const exportSymbol of exports) {
    const declaration =
      exportSymbol.valueDeclaration ?? exportSymbol.declarations?.[0];
    if (!declaration) {
      continue;
    }

    const symbolType = checker.getTypeOfSymbolAtLocation(
      exportSymbol,
      declaration,
    );
    const callSignatures = symbolType.getCallSignatures();
    if (callSignatures.length === 0) {
      continue;
    }

    for (const callSignature of callSignatures) {
      const signatureText = checker.signatureToString(
        callSignature,
        declaration,
        ts.TypeFormatFlags.NoTruncation,
      );
      // Remove absolute path imports
      const simplified = signatureText.replace(
        /import\("[^"]*"\)\.(\w+)/g,
        "$1",
      );
      signatures.push(`${exportSymbol.getName()}${simplified}`);
    }
  }

  return signatures;
}

async function getPythonDocstring(
  scriptPath: string,
): Promise<string | undefined> {
  const pyCode =
    'import ast,sys;t=ast.parse(open(sys.argv[1],encoding="utf-8").read());doc=ast.get_docstring(t);print(doc.splitlines()[0] if doc else "")';
  const [command, ...commandArgs] = getPythonCommand(
    dirname(dirname(scriptPath)),
  );
  const result = await execFileAsync(
    command,
    [...commandArgs, "-c", pyCode, scriptPath],
    { encoding: "utf-8" },
  ).catch(() => ({ stdout: "" }));
  const text = ((result as { stdout: string }).stdout ?? "").trim();
  return text || undefined;
}

async function buildHelpFromRuntime({
  relativeScriptPath,
  skillPath,
  isPython = false,
}: {
  relativeScriptPath: string;
  skillPath: string;
  isPython?: boolean;
}) {
  const [cmd, ...cmdArgs] = isPython
    ? [...getPythonCommand(skillPath), relativeScriptPath, "--help"]
    : [process.execPath, relativeScriptPath, "--help"];

  const result = await execFileAsync(cmd, cmdArgs, {
    cwd: skillPath,
    encoding: "utf-8",
  }).catch((err: { stderr: string; stdout: string; code: number }) => err);

  const stdout = (result.stdout ?? "").trim();
  const stderr = (result.stderr ?? "").trim();
  const output = [stdout, stderr].filter(Boolean).join("\n").trim();

  if (
    output.length > 0 &&
    (output.includes("Usage:") ||
      output.includes("usage:") ||
      output.includes("Options:") ||
      output.includes("options:") ||
      output.includes("positional arguments:"))
  ) {
    return output;
  }
  const execName = isPython ? "python" : "node";
  return ["Usage:", `  ${execName} ${relativeScriptPath} --help`].join("\n");
}

function formatScriptDocBlock(
  {
    description,
    exportedSignatures,
    helpOutput,
    notes,
    scriptName,
  }: ScriptDocumentation,
  headingLevel: 2 | 3 = 3,
) {
  const headingMarker = "#".repeat(headingLevel);
  const heading = description
    ? `${headingMarker} \`${scriptName}\` ${description}`
    : `${headingMarker} \`${scriptName}\``;

  const noteBlock =
    notes.length > 0
      ? "\n\n> [!NOTE]\n" + notes.map((n) => `> ${n}`).join("\n")
      : "";

  if (exportedSignatures === undefined) {
    return [heading, "", "```text", helpOutput, "```"].join("\n") + noteBlock;
  }

  const exportsLine =
    exportedSignatures.length > 0 ? "Exports:" : "Exports: (none)";
  const exportLines = exportedSignatures.map((sig) => `- \`${sig}\``);

  return (
    [
      heading,
      "",
      exportsLine,
      ...exportLines,
      "",
      "```text",
      helpOutput,
      "```",
    ].join("\n") + noteBlock
  );
}

async function getScriptDocumentation(skillPath: string) {
  const scriptsDir = join(skillPath, "scripts");
  if (!existsSync(scriptsDir)) {
    return [];
  }

  const entries = await readdir(scriptsDir, { withFileTypes: true });
  const scriptFiles = entries
    .filter(
      (entry) =>
        entry.isFile() &&
        // A module the scripts share, not one an agent runs.
        !entry.name.startsWith("_") &&
        (entry.name.endsWith(".ts") || entry.name.endsWith(".py")),
    )
    .map((entry) => entry.name)
    .sort();

  return Promise.all(
    scriptFiles.map(async (scriptName) => {
      const scriptPath = join(scriptsDir, scriptName);
      const relativeScriptPath = join("scripts", scriptName);

      if (scriptName.endsWith(".py")) {
        const [description, helpOutput] = await Promise.all([
          getPythonDocstring(scriptPath),
          buildHelpFromRuntime({
            relativeScriptPath,
            skillPath,
            isPython: true,
          }),
        ]);
        return {
          description,
          exportedSignatures: undefined,
          helpOutput,
          notes: [],
          scriptName,
        } satisfies ScriptDocumentation;
      }

      const [exportedSignatures, helpOutput] = await Promise.all([
        Promise.resolve(getExportedFunctionSignatures(scriptPath)),
        buildHelpFromRuntime({ relativeScriptPath, skillPath }),
      ]);
      const { description, notes } = getFileJsDoc(scriptPath);
      return {
        description,
        exportedSignatures,
        helpOutput,
        notes,
        scriptName,
      } satisfies ScriptDocumentation;
    }),
  );
}

function generateScriptDocsSection(
  scripts: ScriptDocumentation[],
  headingLevel: 2 | 3 = 3,
) {
  return scripts
    .map((script) => formatScriptDocBlock(script, headingLevel))
    .join("\n\n");
}

function generateScriptIndexSection(scripts: ScriptDocumentation[]) {
  return scripts
    .map(
      ({ description, scriptName }) =>
        `- \`${scriptName}\`: ${description ?? "See the script reference for usage."}`,
    )
    .join("\n");
}

function countOccurrences(content: string, value: string) {
  return content.split(value).length - 1;
}

async function generateSkillMarkdown({
  checkOnly,
  skillName,
}: {
  checkOnly: boolean;
  skillName: string;
}) {
  const skillPath = join(SKILLS_DIR, skillName);
  const templatePath = join(skillPath, "SKILL.template.md");
  const skillMdPath = join(skillPath, "SKILL.md");
  const referencePath = join(skillPath, "reference.md");
  const template = await readFile(templatePath, "utf-8");
  const scriptDocsMarkers = countOccurrences(template, SCRIPT_DOCS_PLACEHOLDER);
  const scriptIndexMarkers = countOccurrences(
    template,
    SCRIPT_INDEX_PLACEHOLDER,
  );
  if (scriptDocsMarkers + scriptIndexMarkers !== 1) {
    throw new Error(
      `${skillName}: template must contain exactly one generated script marker`,
    );
  }

  const scripts = await getScriptDocumentation(skillPath);
  const generatedScriptDocs = generateScriptDocsSection(scripts);
  const generatedReferenceDocs = generateScriptDocsSection(scripts, 2);
  const progressive = scriptIndexMarkers === 1;
  const raw = template.replace(
    progressive ? SCRIPT_INDEX_PLACEHOLDER : SCRIPT_DOCS_PLACEHOLDER,
    progressive ? generateScriptIndexSection(scripts) : generatedScriptDocs,
  );
  const generated = await formatGenerated(skillMdPath, raw);
  const generatedReference = progressive
    ? await formatGenerated(
        referencePath,
        [
          "# Script reference",
          "",
          "Complete command-line usage for the scripts indexed in `SKILL.md`.",
          "",
          generatedReferenceDocs,
        ].join("\n"),
      )
    : undefined;

  if (checkOnly) {
    const existingSkillMd = await readFile(skillMdPath, "utf-8").catch(
      () => "",
    );
    if (generated !== existingSkillMd) {
      throw new Error(`${skillName}: SKILL.md is out of date`);
    }
    if (generatedReference !== undefined) {
      const existingReference = await readFile(referencePath, "utf-8").catch(
        () => "",
      );
      if (generatedReference !== existingReference) {
        throw new Error(`${skillName}: reference.md is out of date`);
      }
    }
    return;
  }

  await writeFile(skillMdPath, generated, "utf-8");
  if (generatedReference !== undefined) {
    await writeFile(referencePath, generatedReference, "utf-8");
  }
}

async function main() {
  const { checkOnly, skillName } = parseArgs();
  const skillEntries = await readdir(SKILLS_DIR, { withFileTypes: true });
  const allSkillNames = skillEntries
    .filter((entry) => entry.isDirectory())
    .map((entry) => entry.name)
    .sort();
  const targetSkills = skillName ? [skillName] : allSkillNames;
  const templatedSkills = targetSkills.filter((name) =>
    existsSync(join(SKILLS_DIR, name, "SKILL.template.md")),
  );

  await Promise.all(
    templatedSkills.map(async (name) => {
      await generateSkillMarkdown({ checkOnly, skillName: name });
      console.log(`${checkOnly ? "Checked" : "Generated"} ${name}/SKILL.md`);
    }),
  );
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
});
