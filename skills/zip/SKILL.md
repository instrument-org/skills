---
name: zip
description: "Create, extract, and list zip archives (.zip)."
compatibility: "Outside Instrument: Node 22.18 or newer, and `npm install --omit=dev` in this skill's folder before its scripts run. The `7z` command needs 7-Zip."
---

# Zip

Use the bundled scripts for ordinary archive creation, listing, and extraction. For selective or format-aware work, write a small Python program with the standard-library `zipfile` module and adapt the recipes below.

## Choose an approach

| Need                                           | Approach                                                |
| ---------------------------------------------- | ------------------------------------------------------- |
| Create, list, or fully extract a normal ZIP    | Use the matching bundled script                         |
| Control each member's path inside the archive  | Write a Python `zipfile` recipe                         |
| Read or extract selected members               | Write a Python `zipfile` recipe                         |
| Add, replace, or remove members                | Rebuild to a new archive                                |
| Inspect `.numbers` or another ZIP-based format | Read members without mutating it                        |
| A `.7z`, `.rar`, or password-protected archive | `7z x <archive> -o<folder>`, `-p<password>` when locked |

## Recipe: create an archive with exact member paths

Save this as `<job>/pack.py`, then run `python <job>/pack.py <job>/package.zip "<path to report.csv>" "<path to readme.txt>"`. The recipes below take the archive's path the same way.

```python
import sys
from zipfile import ZIP_DEFLATED, ZipFile

output, report, readme = sys.argv[1:]
members = {report: "data/report.csv", readme: "README.txt"}

with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
    for source, archive_name in members.items():
        archive.write(source, arcname=archive_name)
```

Mode `"x"` refuses to overwrite an existing deliverable. Use a new output path while iterating.

## Recipe: inspect or read members without extracting

```python
import sys
from zipfile import ZipFile

with ZipFile(sys.argv[1]) as archive:
    for member in archive.infolist():
        print(member.filename, member.file_size, member.compress_size)

    manifest = archive.read("manifest.json").decode("utf-8")
    print(manifest)
```

This is the safest starting point for ZIP-based document bundles. Their internal files usually have format-specific relationships, so do not rewrite the bundle unless the requested format is understood.

## Recipe: selectively extract safe members

Archive member names are untrusted paths. Validate them before extraction, including backslashes that become separators on Windows.

```python
import sys
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

# "<path to archive.zip>" <job>/extracted
destination = Path(sys.argv[2]).resolve()
destination.mkdir(parents=True, exist_ok=False)
wanted = {"data/report.csv", "manifest.json"}

with ZipFile(sys.argv[1]) as archive:
    for member in archive.infolist():
        name = member.filename.replace("\\", "/")
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"Unsafe archive member: {member.filename}")
        if path.parts and path.parts[0].endswith(":"):
            raise ValueError(f"Unsafe archive member: {member.filename}")
        if name not in wanted:
            continue

        target = (destination / name).resolve()
        if target != destination and destination not in target.parents:
            raise ValueError(f"Unsafe archive member: {member.filename}")
        archive.extract(member, destination)
```

## Recipe: modify by rebuilding

ZIP archives do not support reliable in-place deletion or replacement. Read the source and write a distinct archive, copying only members that should remain and then adding replacements. Verify the new member list and contents before delivering it.

## Script safety

The create and extract scripts refuse to overwrite by default. Pass `--overwrite` only when replacing the destination is intentional. Extract to a new directory when inspecting an unfamiliar archive.

## Script index

Read [`reference.md`](reference.md) for complete arguments.

- `create-zip.ts`: Create a ZIP archive from files or directories
- `extract-zip.ts`: Extract all files from a ZIP archive
- `list-zip.ts`: List entries in a ZIP archive with sizes
