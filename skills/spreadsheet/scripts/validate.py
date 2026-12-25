#!/usr/bin/env python3
"""Validate an Excel workbook's XML before delivering it.

Checks every worksheet part against the ECMA-376 spreadsheet schema and checks
the sheet views for pane/selection combinations Excel rejects. Excel reports
either class as unreadable content and offers to repair the file.

It also warns about what leaves the workbook valid: formulas with no saved
result, cells whose font has no name, a number typed among formulas, a label that spells out an input's value,
and a sheet that prints cut into strips or spills a few rows onto another page.
With --original it leaves out the warnings that file gives too.

--openpyxl-loss tells, before any edit, what loading a workbook with openpyxl
and saving it would lose. --original tells what an edited file no longer has.

Examples:
  python scripts/validate.py report.xlsx
  python scripts/validate.py report.xlsx --fix
  python scripts/validate.py edited.xlsx --original upload.xlsx
  python scripts/validate.py upload.xlsx --openpyxl-loss
"""

import argparse
import json
import shutil
import sys
import tempfile
import warnings
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _setup import missing, recalculation

SCHEMA = Path(__file__).resolve().parent.parent / "schemas" / "sml.xsd"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
PANE_DEFAULT = "topLeft"


def panes_present(pane):
    """The panes a <pane> element actually creates. Selections may name only these."""
    if pane is None:
        return {PANE_DEFAULT}
    x = float(pane.get("xSplit") or 0)
    y = float(pane.get("ySplit") or 0)
    if x and y:
        return {"topLeft", "topRight", "bottomLeft", "bottomRight"}
    if y:
        return {"topLeft", "bottomLeft"}
    if x:
        return {"topLeft", "topRight"}
    return {PANE_DEFAULT}


def check_sheet_views(root, part):
    """Report selections Excel cannot reconcile with the sheet's panes.

    openpyxl's freeze_panes setter appends to whatever selections the loaded file
    already had instead of replacing them, so re-freezing a workbook that was
    saved with frozen panes leaves duplicates and references to panes that the
    new split does not create. The schema allows at most four selections, so a
    third freeze also overruns that limit.
    """
    problems = []
    for view_index, view in enumerate(root.iter(f"{NS}sheetView")):
        selections = view.findall(f"{NS}selection")
        keys = [s.get("pane") or PANE_DEFAULT for s in selections]
        live = panes_present(view.find(f"{NS}pane"))
        where = f"{part} sheetView[{view_index}]"

        if len(selections) > 4:
            problems.append(
                f"{where}: {len(selections)} <selection> elements; the schema allows at most 4"
            )
        for key in sorted({k for k in keys if keys.count(k) > 1}):
            problems.append(f'{where}: {keys.count(key)} selections for pane "{key}"')
        for key in sorted({k for k in keys if k not in live}):
            problems.append(
                f'{where}: selection for pane "{key}", which this sheet\'s split does not create'
            )
    return problems


def repair_sheet_views(root):
    """Keep the first selection for each pane that exists; drop the rest."""
    repaired = 0
    for view in root.iter(f"{NS}sheetView"):
        live = panes_present(view.find(f"{NS}pane"))
        kept = set()
        for selection in view.findall(f"{NS}selection"):
            key = selection.get("pane") or PANE_DEFAULT
            if key in live and key not in kept:
                kept.add(key)
                continue
            view.remove(selection)
            repaired += 1
    return repaired


def drop_ignorable(root):
    """Leave out what the sheet itself tells an older reader to ignore, as current Excel writes."""
    from lxml import etree

    # Excel writes xml:space itself, which the schema leaves out.
    ignored = {MC, "http://www.w3.org/XML/1998/namespace"} | {
        root.nsmap.get(prefix) for prefix in (root.get(f"{{{MC}}}Ignorable") or "").split()
    }
    for element in [e for e in root.iter() if isinstance(e.tag, str)]:
        for name in element.attrib:
            if etree.QName(name).namespace in ignored:
                del element.attrib[name]
        if element is not root and etree.QName(element).namespace in ignored:
            if element.getparent() is not None:
                element.getparent().remove(element)


def unnamed_font_styles(archive):
    """The cell styles whose font has no name, as openpyxl's Font(bold=True) writes them."""
    from lxml import etree

    if "xl/styles.xml" not in archive.namelist():
        return set()
    styles = etree.fromstring(archive.read("xl/styles.xml"))
    fonts = styles.findall(f"{NS}fonts/{NS}font")
    unnamed = {i for i, font in enumerate(fonts) if font.find(f"{NS}name") is None}
    formats = styles.findall(f"{NS}cellXfs/{NS}xf")
    return {str(i) for i, xf in enumerate(formats) if int(xf.get("fontId") or 0) in unnamed}


def cells_in_styles(root, styles):
    """The filled cells that use one of these styles, by address."""
    return [
        cell.get("r") for cell in root.iter(f"{NS}c") if cell.get("s", "0") in styles and len(cell)
    ]


def formulas_without_results(root):
    """The formula cells that hold no result, by address, as openpyxl writes every one. A formula that gives no text is saved as an empty string."""
    return [
        cell.get("r")
        for cell in root.iter(f"{NS}c")
        if cell.find(f"{NS}f") is not None and cell.get("t") != "str" and not cell.findtext(f"{NS}v")
    ]


def advice_for(path):
    try:
        import openpyxl
        from _advice import advice
    except ImportError as error:
        sys.exit(missing(error.name))
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            workbook = openpyxl.load_workbook(path)
    except Exception as error:
        return [f"openpyxl cannot open the workbook, so its formulas, labels and printing were not checked: {error}"]
    return advice(workbook)


def worksheet_parts(archive):
    return sorted(n for n in archive.namelist() if n.startswith("xl/worksheets/sheet"))


def validate(path, fix=False):
    try:
        from lxml import etree
    except ImportError:
        sys.exit(missing("lxml"))

    if not SCHEMA.is_file():
        sys.exit(f"Schema not found at {SCHEMA}")

    schema = etree.XMLSchema(etree.parse(str(SCHEMA)))
    schema_errors, view_errors, found, repairs = [], [], [], 0
    uncalculated = []
    repaired_parts = {}

    with zipfile.ZipFile(path) as archive:
        parts = worksheet_parts(archive)
        unnamed = unnamed_font_styles(archive)
        for part in parts:
            root = etree.fromstring(archive.read(part))

            if fix:
                count = repair_sheet_views(root)
                if count:
                    repairs += count
                    repaired_parts[part] = etree.tostring(
                        root, xml_declaration=True, encoding="UTF-8", standalone=True
                    )

            view_errors += check_sheet_views(root, part)
            uncalculated += [f"{part} {address}" for address in formulas_without_results(root)]
            cells = cells_in_styles(root, unnamed)
            if cells:
                shown = ", ".join(cells[:5]) + (", ..." if len(cells) > 5 else "")
                found.append(
                    f"{part}: {len(cells)} cell{'' if len(cells) == 1 else 's'} ({shown}) in a font"
                    " with no name, which each app draws in a face of its own; give Font() a name and size"
                )
            drop_ignorable(root)
            if not schema.validate(root):
                schema_errors += [f"{part}: {e.message}" for e in schema.error_log]

    if uncalculated:
        count = len(uncalculated)
        shown = ", ".join(uncalculated[:3]) + (", ..." if count > 3 else "")
        found.insert(0, (
            f"{count} formula{'' if count == 1 else 's'} ({shown}) with no saved result, which a preview"
            f" shows as empty; {recalculation()}"
        ))

    if repaired_parts:
        rewrite(path, repaired_parts)
        # Re-read so the reported result describes the file as it now stands.
        return validate(path, fix=False) | {"repaired_selections": repairs}

    return {
        "status": "valid" if not (schema_errors or view_errors) else "invalid",
        "worksheets": len(parts),
        "schema_errors": schema_errors,
        "sheet_view_errors": view_errors,
        "warnings": found + advice_for(path),
        "repaired_selections": repairs,
    }


def rewrite(path, replacements):
    """Replace parts in place, leaving every other entry byte-identical."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as tmp:
        staged = Path(tmp.name)
    try:
        with zipfile.ZipFile(path) as src, zipfile.ZipFile(
            staged, "w", zipfile.ZIP_DEFLATED
        ) as dst:
            for item in src.infolist():
                dst.writestr(item, replacements.get(item.filename, src.read(item.filename)))
        shutil.move(str(staged), str(path))
    finally:
        staged.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Validate an Excel workbook's XML")
    parser.add_argument("input", help="Input .xlsx or .xlsm file")
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Repair inconsistent sheet view selections in place",
    )
    parser.add_argument(
        "--original",
        metavar="FILE",
        help="The workbook INPUT was made from: list what INPUT no longer has, and exit 1 if anything",
    )
    parser.add_argument(
        "--openpyxl-loss",
        action="store_true",
        help="List what an openpyxl load and save of INPUT would lose, writing nothing",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    args = parser.parse_args()

    for path in filter(None, [args.input, args.original]):
        if not Path(path).is_file():
            sys.exit(f"Not a file: {path}")
        if not zipfile.is_zipfile(path):
            sys.exit(f"{path} is not a readable .xlsx archive")

    if args.openpyxl_loss:
        try:
            from _workbook import lost_by_openpyxl
        except ImportError as error:
            sys.exit(missing(error.name))
        try:
            gone = lost_by_openpyxl(args.input, keep_vba=args.input.lower().endswith(".xlsm"))
        except Exception as error:
            sys.exit(f"openpyxl cannot open and save {args.input}: {error}")
        if args.json:
            print(json.dumps({"lost": gone}, indent=2, ensure_ascii=False))
        elif gone:
            print(f"Saving {args.input} through openpyxl would lose:")
            print("\n".join(f"  {line}" for line in gone))
        else:
            print(f"Saving {args.input} through openpyxl would lose nothing this checks for.")
        return

    result = validate(args.input, fix=args.fix)
    gone = []
    if args.original:
        from _workbook import lost

        gone = result["lost"] = lost(args.original, args.input)
        known = validate(args.original)["warnings"]
        result["warnings"] = [message for message in result["warnings"] if message not in known]

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        count = result["worksheets"]
        print(f"{args.input}: {result['status']} ({count} worksheet{'' if count == 1 else 's'})")
        if result["repaired_selections"]:
            print(f"Repaired {result['repaired_selections']} sheet view selection(s)")
        for label, key in [
            ("Sheet view", "sheet_view_errors"),
            ("Schema", "schema_errors"),
            ("Warning", "warnings"),
        ]:
            for message in result[key]:
                print(f"  {label}: {message}")
        if result["status"] == "invalid" and not args.fix:
            print("Re-run with --fix to repair sheet view selections.")
        if gone:
            print(f"Lost since {args.original}:")
            print("\n".join(f"  {line}" for line in gone))

    sys.exit(0 if result["status"] == "valid" and not gone else 1)


if __name__ == "__main__":
    main()
