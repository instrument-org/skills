---
name: document-to-markdown
description: "Convert PDF, Word, PowerPoint, Excel, and data files to Markdown for reading, search, or summarizing, not for final formatted output."
---

# Document to Markdown

Convert local files into Markdown that preserves useful semantic structure for an agent to read and reuse. This is a closed conversion task, so prefer the bundled script unless the output needs custom processing.

## Dependencies

The app installs the locked `markitdown` dependency when this skill is loaded. Run Python with `python`; do not repeat installation.

## Choose an approach

| Need                                        | Approach                                                    |
| ------------------------------------------- | ----------------------------------------------------------- |
| Convert a PDF                               | `darkline export --to md`, below                            |
| Convert one supported local file safely     | Use `convert.py`                                            |
| Transform or combine the Markdown in memory | Use the MarkItDown API below                                |
| Edit or create the source format            | Use the PDF, DOCX, spreadsheet, or PowerPoint skill         |
| Preserve visual layout                      | Work in the source format; Markdown is semantic, not visual |

Run `convert.py` with the Markdown file to write as `--output`, not a folder; the script makes the folder:

```bash
python <document-to-markdown-skill-path>/scripts/convert.py "$INSTRUMENT_ATTACHMENTS/report.docx" --output report/report.md
```

## PDFs

A PDF goes through `darkline`, a shell command downloaded the first time it runs. It keeps headings, lists, footnotes and tables as GFM tables, where MarkItDown flattens a table into lines of numbers, and it is many times faster on a long report:

```bash
mkdir -p report
darkline export "$INSTRUMENT_ATTACHMENTS/report.pdf" --to md -o report/report.md
```

Add `--ocr auto` for a scan or a PDF of photographed pages, `-p 3-9` for part of it, and `--page-markers` to keep where each page starts. A folder named in `-o` must exist first. If `darkline` cannot be downloaded, `convert.py` converts a PDF too, with plainer tables.

## Custom conversion pipeline

Use the library directly when conversion is one step in a larger Python task:

```python
import os
from pathlib import Path

from markitdown import MarkItDown

source = Path(os.environ["INSTRUMENT_ATTACHMENTS"], "input.docx")
result = MarkItDown(enable_plugins=False).convert_local(str(source))
markdown = result.text_content

# Perform task-specific cleanup or combine it with other content here.
output = Path("input.md")
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(markdown, encoding="utf-8")
```

Keep plugins disabled. Use only local files, not URLs or cloud conversion services. If a format's semantics are missing, inspect it with its dedicated skill instead of guessing from incomplete Markdown.

## Quality gate

Before using or delivering the Markdown:

1. Read the output and confirm the expected sections are present.
2. Compare representative tables, links, lists, and slide or sheet boundaries against the source.
3. Report any content that the converter could not represent cleanly.

## Script reference

Use the script for the standard local-file conversion. Full options are in [`reference.md`](reference.md).

- `convert.py`: Convert a local document to Markdown for analysis or reuse.
