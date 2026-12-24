#!/usr/bin/env python3
"""Fill a .docx Jinja2 template using docxtpl -- supports {{ var }}, {% for %}, {% if %}.

Create a template in Word by typing Jinja2 expressions directly in the document text.
docxtpl handles Word's split-run XML automatically.

Examples:
  python scripts/fill-template.py template.docx output.docx \
    --values '{"client": "Acme Corp", "date": "2024-01-15"}'

  python scripts/fill-template.py template.docx output.docx --values-file values.json

  python scripts/fill-template.py template.docx output.docx --list-placeholders
"""

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _output import output_path
from _setup import missing


def list_placeholders(docx_path: str):
    with zipfile.ZipFile(docx_path) as zf:
        xml = zf.read("word/document.xml").decode("utf-8", errors="ignore")
    names = sorted(set(re.findall(r"\{\{\s*(\w+)\s*\}\}", xml)))
    if names:
        for name in names:
            print(f"{{{{ {name} }}}}")
    else:
        print("No {{ variable }} expressions found in this template.")


def template_variables(tpl, env) -> set[str]:
    """The names the template asks for, in every part of the document docxtpl fills."""
    from jinja2 import meta

    names = tpl.get_undeclared_template_variables(env)  # the body, headers and footers
    doc = tpl.get_docx()
    properties = ("author", "comments", "identifier", "language", "subject", "title")
    sources = [getattr(doc.core_properties, name) for name in properties]
    sources += [
        tpl.patch_xml(part.blob.decode("utf-8"))
        for part in doc.part.package.iter_parts()
        if part.content_type.endswith(".footnotes+xml")
    ]
    return names.union(*(meta.find_undeclared_variables(env.parse(source)) for source in sources))


def main():
    parser = argparse.ArgumentParser(
        description="Fill a .docx Jinja2 template with docxtpl"
    )
    parser.add_argument(
        "input",
        help="Input .docx template (Jinja2: {{ var }} substitution, for/if blocks supported)"
    )
    parser.add_argument("output", nargs="?", help="Output .docx file (omit with --list-placeholders)")
    parser.add_argument("--values", help="JSON object mapping variable names to values")
    parser.add_argument("--values-file", help="Path to a JSON file with variable values")
    parser.add_argument(
        "--list-placeholders",
        action="store_true",
        help="Print all {{ variable }} names found in the template and exit",
    )
    parser.add_argument("--overwrite", action="store_true", help="Allow the output to replace the template")
    args = parser.parse_args()

    if args.list_placeholders:
        list_placeholders(args.input)
        return

    if not args.output:
        sys.exit("output is required unless --list-placeholders is set")

    if args.values_file:
        with open(args.values_file, encoding="utf-8-sig") as f:
            context = json.load(f)
    elif args.values:
        context = json.loads(args.values)
    else:
        sys.exit("Provide --values or --values-file")

    try:
        from docxtpl import DocxTemplate
        from jinja2.sandbox import ImmutableSandboxedEnvironment
    except ImportError:
        sys.exit(missing("docxtpl"))

    tpl = DocxTemplate(args.input)
    env = ImmutableSandboxedEnvironment(autoescape=True)
    names = template_variables(tpl, env)
    if names.isdisjoint(context):
        sys.exit(
            f"Nothing was saved: the template uses {', '.join(sorted(names)) or 'no variables'}, "
            f"and the values given are {', '.join(sorted(context)) or 'none'}."
        )
    absent = sorted(names - context.keys())
    if absent:
        print(f"No value given for: {', '.join(absent)}")
    # A template is untrusted input: the default Jinja environment lets an
    # expression reach Python internals and run commands, so render in the
    # sandbox, which only reads the values passed in.
    tpl.render(
        context,
        jinja_env=env,
        autoescape=True,
    )
    tpl.save(output_path(args.output, args.input, args.overwrite))
    print(f"Rendered {len(names & context.keys())} variable(s) -> {args.output}")


if __name__ == "__main__":
    main()
