"""The parts of an .xlsx package, and what a save took out of one."""

import io
import posixpath
import re
import warnings
import zipfile
from collections import Counter, defaultdict

import openpyxl
from lxml import etree
from openpyxl.utils import get_column_letter

PARSER = etree.XMLParser(resolve_entities=False, huge_tree=True)
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
XM = "{http://schemas.microsoft.com/office/excel/2006/main}"

# Extension blocks on a sheet that `sheet_features` counts by what they hold,
# or that hold nothing a reader would miss.
KNOWN_EXTENSIONS = {
    "{CCE6A557-97BC-4B89-ADB6-D9C93CAAB3DF}",  # data validation
    "{05C60535-1F16-4FD2-B633-F4F36F0B64E0}",  # sparklines
    "{78C0D931-6437-407D-A8EE-F0AAD7539E65}",  # conditional formatting
    "{64002731-A6B0-56B0-2670-7721B7C09600}",  # Mac view settings
    "HTTP://SCHEMAS.MICROSOFT.COM/OFFICE/MAC/EXCEL/2008/MAIN",
}
NAMED_EXTENSIONS = {
    "{A8765BA9-456A-4DAB-B4F3-ACF838C121DE}": "slicers",
    "{3A4CF648-6AED-40F4-86FF-DC5316D8AED3}": "slicers",
    "{7E03D99C-DC04-49D9-9315-930204A7B6E9}": "timelines",
}

# Package parts that openpyxl folds into others, that Excel rebuilds, or that
# belong to something counted on its sheet.
UNREPORTED_PARTS = re.compile(
    r"\[Content_Types\]\.xml|_rels/|.*/_rels/|docProps/|docMetadata/|\[trash\]/|customXml/"
    r"|xl/(workbook|styles|sharedStrings|calcChain|metadata)"
    r"|xl/(worksheets|chartsheets|charts|drawings|diagrams|media|embeddings|activeX|ctrlProps"
    r"|comments|threadedComments|persons|tables|pivotTables|pivotCache|slicers|slicerCaches"
    r"|timelines|timelineCaches|richData|featurePropertyBag|printerSettings|theme"
    r"|externalLinks|queryTables|model)\b"
    r"|xl/(connections|vbaProject|customProperty|comments)",
    re.IGNORECASE,
)

SQUARE_FRAME = "square frame (set chart.roundedCorners = False)"
# The size openpyxl gives every note it saves, in points.
NOTE_SIZE = (108, 59.25)


def parse(data):
    return etree.fromstring(data, PARSER)


def local(element):
    return etree.QName(element).localname if isinstance(element.tag, str) else ""


def relationships(archive, part):
    """The parts `part` points at, as {id: (type, path)}, external targets left out."""
    folder, name = posixpath.split(part)
    rels_part = posixpath.join(folder, "_rels", f"{name}.rels")
    if rels_part not in archive.namelist():
        return {}
    return {
        rel.get("Id"): (
            rel.get("Type", "").rsplit("/", 1)[-1],
            posixpath.normpath(posixpath.join("/", folder, rel.get("Target", ""))).lstrip("/"),
        )
        for rel in parse(archive.read(rels_part))
        if local(rel) == "Relationship" and rel.get("TargetMode") != "External"
    }


def workbook_part(archive):
    for kind, target in relationships(archive, "").values():
        if kind == "officeDocument":
            return target
    raise ValueError("the file has no workbook part")


def sheet_parts(archive):
    """Each sheet's part, by the sheet's name, in the workbook's order."""
    part = workbook_part(archive)
    targets = relationships(archive, part)
    found = {}
    for sheet in parse(archive.read(part)).iter("{*}sheet"):
        rel_id = next((v for k, v in sheet.attrib.items() if k.endswith("}id")), None)
        if rel_id in targets and targets[rel_id][1] in archive.namelist():
            found[sheet.get("name")] = targets[rel_id][1]
    return found


def shown(root):
    """Every element a current Excel reads, so none under an mc:Fallback."""
    skipped = set()
    for element in root.iter():
        if element.getparent() in skipped or element.tag == f"{MC}Fallback":
            skipped.add(element)
        else:
            yield element


def chart_features(root):
    """What openpyxl does not keep of a chart it can read."""
    for element in shown(root):
        name = local(element)
        parent = local(element.getparent()) if element.getparent() is not None else ""
        if name == "tx" and parent == "dLbl":
            yield "custom chart data labels", ""
        elif name == "datalabelsRange":
            yield "custom chart data labels", "labels read from cells"
        elif name == "userShapes":
            yield "drawings inside charts", ""
        elif name == "dTable":
            yield "data tables under charts", ""
        elif name == "roundedCorners" and element.get("val") in ("0", "false"):
            yield "chart settings", SQUARE_FRAME
        elif name == "autoTitleDeleted" and element.get("val", "1") in ("1", "true"):
            yield "chart settings", "no title"
        elif name == "txPr" and parent == "chartSpace":
            if any(node.attrib or len(node) for node in element.iter("{*}defRPr")):
                yield "chart settings", "font"
        elif name == "spPr" and parent == "plotArea":
            yield "chart settings", "plot background"


def drawing_features(archive, part):
    targets = relationships(archive, part)
    for element in shown(parse(archive.read(part))):
        name = local(element)
        if name in ("sp", "cxnSp"):
            text = "".join(element.itertext("{*}t")).strip()
            title = next((e.get("name", "") for e in element.iter("{*}cNvPr")), "")
            yield "text boxes and shapes", f'"{text[:40]}"' if text else title
        elif name == "pic":
            yield "pictures", ""
        elif name == "srcRect" and element.attrib:
            yield "picture crops", ""
        elif name == "graphicData":
            uri = element.get("uri", "")
            if uri.endswith("/chart"):
                yield "charts", ""
                frame = next(element.iterancestors("{*}graphicFrame"))
                described = frame.find("{*}nvGraphicFramePr/{*}cNvPr").get("descr")
                if described:
                    yield "chart alt text", f'"{described[:40]}"'
                ids = [v for e in element for k, v in e.attrib.items() if k.endswith("}id")]
                for rel_id in ids:
                    target = targets.get(rel_id, ("", ""))[1]
                    if target in archive.namelist():
                        yield from chart_features(parse(archive.read(target)))
            elif uri.endswith("/chartex"):
                yield "waterfall, treemap, funnel or other newer charts", ""
            elif uri.endswith("/diagram"):
                yield "SmartArt", ""


def enlarged_notes(data):
    """The cells of notes made larger than openpyxl saves them."""
    # Excel writes this part as HTML-like markup that need not be well formed.
    root = etree.fromstring(data, etree.XMLParser(recover=True, resolve_entities=False, huge_tree=True))
    for note in root.iterfind(".//{*}ClientData[@ObjectType='Note']") if root is not None else ():
        style = note.getparent().get("style", "")
        size = [
            float(found[1]) * (0.75 if found[2] == "px" else 1)
            for side in ("width", "height")
            if (found := re.search(rf"(?:^|;)\s*{side}:([\d.]+)(pt|px)", style))
        ]
        if len(size) == 2 and any(a > b + 1 for a, b in zip(size, NOTE_SIZE)):
            row, column = (int(note.findtext(f"{{*}}{name}", "0")) for name in ("Row", "Column"))
            yield f"{get_column_letter(column + 1)}{row + 1}"


def sheet_features(archive, part):
    """What openpyxl may not keep of a sheet, as (kind, detail) pairs."""
    root = parse(archive.read(part))

    def each(path):
        return root.iterfind(path)

    for rule in each(".//{*}extLst//{*}dataValidation"):
        source = "".join(rule.itertext(f"{XM}f"))
        yield "dropdowns and input rules", f"{rule.findtext(f'{XM}sqref')} from {source}"
    for line in each(".//{*}extLst//{*}sparkline"):
        yield "sparklines", line.findtext(f"{XM}sqref")
    for formatting in each(".//{*}extLst//{*}conditionalFormatting"):
        for rule in formatting.iterfind("{*}cfRule"):
            yield (
                "conditional formatting settings added in Excel 2010",
                f"{rule.get('type')} on {formatting.findtext(f'{XM}sqref')}",
            )
    for cell in each("{*}sheetData/{*}row/{*}c[@cm]"):
        yield "spilling formulas (left as fixed ranges)", cell.get("r")
    for cell in each("{*}sheetData/{*}row/{*}c[@vm]"):
        yield "pictures in cells and linked data types", cell.get("r")
    for _ in each("{*}sheetData/{*}row/{*}c/{*}f"):
        yield "formulas", ""
    for run in each("{*}sheetData/{*}row/{*}c/{*}is"):
        if run.find("{*}r/{*}rPr") is not None:
            yield "cells whose text is partly formatted (load with rich_text=True)", ""
    for path, kind in [
        ("{*}protectedRanges/{*}protectedRange", "ranges left editable on a protected sheet"),
        ("{*}picture", "sheet background pictures"),
        ("{*}legacyDrawingHF", "header and footer pictures"),
    ]:
        for _ in each(path):
            yield kind, ""
    for element in each(".//{*}control"):
        yield "form controls", element.get("name", "")
    # Excel writes each embedded file twice, once under an mc:Fallback.
    for shape in {(e.get("shapeId"), e.get("progId", "")) for e in each(".//{*}oleObject")}:
        yield "embedded files", shape[1]
    for extension in each("{*}extLst/{*}ext"):
        uri = extension.get("uri", "").upper()
        if uri not in KNOWN_EXTENSIONS:
            yield NAMED_EXTENSIONS.get(uri, f"Excel extension {uri}"), ""

    for kind, target in relationships(archive, part).values():
        if target not in archive.namelist():
            continue
        if kind == "drawing":
            yield from drawing_features(archive, target)
        elif kind == "pivotTable":
            yield "pivot tables", ""
        elif kind == "table":
            yield "tables", ""
        elif kind == "comments":
            for _ in parse(archive.read(target)).iter("{*}comment"):
                yield "notes", ""
        elif kind == "vmlDrawing":
            for address in enlarged_notes(archive.read(target)):
                yield "larger note boxes (set the note's width and height)", address
        elif kind == "threadedComment":
            for _ in parse(archive.read(target)).iter("{*}threadedComment"):
                yield "threaded comments (left as notes)", ""


def workbook_features(archive):
    names = [name for name in archive.namelist() if not name.endswith("/")]
    for name in names:
        lowered = name.lower()
        if lowered == "xl/vbaproject.bin":
            yield "macros (load with keep_vba=True)", ""
        elif lowered.startswith(("xl/querytables/", "xl/model/")) or lowered == "xl/connections.xml":
            yield "data connections and queries", ""
        elif lowered.startswith("customxml/item") and b"DataMashup" in archive.read(name)[:4000]:
            yield "data connections and queries", "Power Query"
        elif not UNREPORTED_PARTS.match(name):
            yield f"package part {'/'.join(name.split('/')[:2])}", ""

    kinds = {kind: target for kind, target in relationships(archive, workbook_part(archive)).values()}
    if kinds.get("styles") in names:
        for _ in parse(archive.read(kinds["styles"])).iterfind("{*}cellXfs/{*}xf//{*}xfComplement"):
            yield "checkboxes in cells", ""
    if kinds.get("sharedStrings") in names:
        for text in parse(archive.read(kinds["sharedStrings"])).iterfind("{*}si"):
            if text.find("{*}r/{*}rPr") is not None:
                yield "cells whose text is partly formatted (load with rich_text=True)", ""


def features(source):
    """Everything counted in a workbook, as {kind: {sheet or "": [detail, ...]}}."""
    found = defaultdict(lambda: defaultdict(list))
    with zipfile.ZipFile(source) as archive:
        for sheet, part in sheet_parts(archive).items():
            for kind, detail in sheet_features(archive, part):
                found[kind][sheet].append(detail or "")
        for kind, detail in workbook_features(archive):
            found[kind][""].append(detail or "")
    return found


def sheet_names(source):
    with zipfile.ZipFile(source) as archive:
        return list(sheet_parts(archive))


def lost(original, saved):
    """One line for each kind of thing `original` has more of than `saved`."""
    before, after = features(original), features(saved)
    names, names_after = sheet_names(original), sheet_names(saved)
    lines = []
    if len(names) > len(names_after):
        missing = ", ".join(f'"{name}"' for name in names if name not in names_after)
        lines.append(f"sheets: {len(names) - len(names_after)} ({missing})")
    for kind, places in before.items():
        gone = sum(map(len, places.values())) - sum(map(len, after[kind].values()))
        # An edit may well drop some formulas; none left on a sheet is a loss, unless the
        # sheet has another name and the workbook has as many as before.
        if kind == "formulas":
            places = {
                sheet: details
                for sheet, details in places.items()
                if not after[kind][sheet] and (sheet in names_after or gone > 0)
            }
            gone = sum(map(len, places.values()))
        if gone <= 0:
            continue
        where = []
        for sheet, details in places.items():
            fewer = Counter(details) - Counter(after[kind][sheet])
            if not fewer:
                continue
            named = [detail for detail in fewer if detail]
            text = f'"{sheet}"' if sheet else ""
            if named:
                more = f", and {len(named) - 6} more" if len(named) > 6 else ""
                text = f"{text}{': ' if text else ''}{', '.join(named[:6])}{more}"
            if text:
                where.append(text)
        lines.append(f"{kind}: {gone}{' (' + '; '.join(where) + ')' if where else ''}")
    return lines


def lost_by_openpyxl(source, keep_vba=False, load=openpyxl.load_workbook):
    """What loading `source` with openpyxl and saving it leaves out, found by doing it in memory."""
    saved = io.BytesIO()
    with warnings.catch_warnings():
        # openpyxl warns about some of what it drops; the comparison finds those too.
        warnings.simplefilter("ignore")
        load(source, keep_vba=keep_vba).save(saved)
    return lost(source, saved)
