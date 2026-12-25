"""Where a deck keeps its text: slides, speaker notes, charts and the workbooks behind them, SmartArt, and the layouts and masters slides show."""

import io
import re
import zipfile
from collections import defaultdict

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
CX = "{http://schemas.microsoft.com/office/drawing/2014/chartex}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

BACKGROUNDS = ("layouts", "masters")
# The parts a slide shows, by the end of their relationship type. SmartArt is
# kept twice: its data, and a drawing of it that PowerPoint shows.
SHOWN_PARTS = {"/chart": "chart", "/chartEx": "chart", "/diagramData": "SmartArt", "/diagramDrawing": "SmartArt drawing"}


def parse(blob):
    from lxml import etree

    return etree.fromstring(blob, etree.XMLParser(resolve_entities=False, no_network=True))


def write(root):
    from lxml import etree

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def inside(element, *tags):
    return next(element.iterancestors(*tags), None) is not None


def paragraphs(root):
    """Each paragraph's text elements, one for each formatting run."""
    for paragraph in root.iter(f"{A}p"):
        runs = [text for run in paragraph.findall(f"{A}r") for text in run.findall(f"{A}t")]
        if runs:
            yield runs


def chart_labels(root):
    """The series and category names a chart keeps a copy of, each a text element in a list of its own."""
    for value in root.iter(f"{C}v"):
        if inside(value, f"{C}strCache", f"{C}multiLvlStrCache") or value.getparent().tag == f"{C}tx":
            yield [value]
    for value in root.iter(f"{CX}pt", f"{CX}v"):
        if inside(value, f"{CX}strDim", f"{CX}txData"):
            yield [value]


def is_copy(text):
    """Whether the text stands in what an older program shows in place of the drawing beside it."""
    return inside(text, FALLBACK)


class Place:
    """One part of the deck that holds text: the slides that show it, what kind it is, and its passages."""

    def __init__(self, part, kind, slides=(), passages=None):
        self.part, self.kind, self.slides = part, kind, list(slides)
        self.root = part._element if hasattr(part, "_element") else parse(part.blob)
        self.passages = list(paragraphs(self.root)) if passages is None else passages(self.root)

    def lines(self):
        texts = ("".join(t.text or "" for t in passage).strip() for passage in self.passages if not is_copy(passage[0]))
        return [text for text in texts if text]

    def save(self):
        if not hasattr(self.part, "_element"):
            self.part._blob = write(self.root)


class Workbook:
    """The workbook PowerPoint opens for a chart's Edit Data: the text of its cells and of its table headings."""

    kind = "chart data"
    TEXT = re.compile(r"xl/(sharedStrings|worksheets/[^/]+|tables/[^/]+)\.xml", re.IGNORECASE)

    def __init__(self, part, slides=()):
        self.part, self.slides = part, list(slides)
        with zipfile.ZipFile(io.BytesIO(part.blob)) as book:
            self.files = [(info, book.read(info)) for info in book.infolist()]
        self.roots = {info.filename: parse(data) for info, data in self.files if self.TEXT.fullmatch(info.filename)}
        if not self.roots:
            raise zipfile.BadZipFile("no cells to read")
        names = next((parse(data) for info, data in self.files if info.filename.lower() == "xl/workbook.xml"), None)
        self.sheets = [] if names is None else [sheet.get("name", "") for sheet in names.iter(f"{S}sheet")]
        self.passages = [
            [t for t in item.iter(f"{S}t") if t.getparent().tag != f"{S}rPh"]
            for root in self.roots.values()
            for item in root.iter(f"{S}si", f"{S}is")
        ]
        self.passages = [passage for passage in self.passages if passage]
        # A table names its columns again, and Excel repairs a workbook where the names differ from the cells.
        self.headings = [column for root in self.roots.values() for column in root.iter(f"{S}tableColumn")]

    lines = Place.lines

    def save(self):
        for passage in self.passages:
            for text in passage:
                if text.text and text.text != text.text.strip():
                    text.set(XML_SPACE, "preserve")
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as book:
            for info, data in self.files:
                root = self.roots.get(info.filename)
                book.writestr(info, data if root is None else write(root))
        self.part._blob = packed.getvalue()


def slide_places(slide, number):
    """The places with a slide's own text, in reading order, and each file that could not be read."""
    places, unread = [Place(slide.part, "slides", [number])], []
    for rel in slide.part.rels.values():
        kind = next((kind for end, kind in SHOWN_PARTS.items() if rel.reltype.endswith(end)), None)
        if kind is None or rel.is_external:
            continue
        chart = rel.target_part
        if kind != "chart":
            places.append(Place(chart, kind, [number]))
            continue
        places.append(Place(chart, "charts", [number], lambda root: [*paragraphs(root), *chart_labels(root)]))
        for data in chart.rels.values():
            if data.reltype.endswith("/chartUserShapes"):
                places.append(Place(data.target_part, "charts", [number]))
            elif data.reltype.endswith(("/package", "/oleObject")):
                if data.is_external:
                    unread.append(f"{data.target_ref}, the file a chart on slide {number} takes its data from")
                    continue
                try:
                    places.append(Workbook(data.target_part, [number]))
                except (zipfile.BadZipFile, KeyError):
                    unread.append(f"{data.target_part.partname}, the data behind a chart on slide {number}, which is not an .xlsx workbook")
    if slide.has_notes_slide:
        places.append(Place(slide.notes_slide.part, "notes", [number]))
    return places, unread


def background_places(prs):
    """The layouts and masters whose own text shows on slides, such as a printed footer.

    A placeholder's text there is a prompt, which no slide shows.
    """

    def hides(element):
        return element.get("showMasterSp") in ("0", "false")

    def shown(root):
        return [p for p in paragraphs(root) if not any(sp.find(f"{P}nvSpPr/{P}nvPr/{P}ph") is not None for sp in p[0].iterancestors(f"{P}sp"))]

    slides = defaultdict(list)
    for number, slide in enumerate(prs.slides, start=1):
        layout = slide.slide_layout
        if hides(slide._element):
            continue
        slides[layout.part].append(number)
        if not hides(layout._element):
            slides[layout.slide_master.part].append(number)
    places = [
        Place(part, BACKGROUNDS[part.partname.startswith("/ppt/slideMasters/")], numbers, shown)
        for part, numbers in slides.items()
    ]
    return [place for place in places if place.passages]


def numbered(slides):
    """Slide numbers in words: slide 2, or slides 1-3, 7."""
    runs = []
    for n in sorted(set(slides)):
        if runs and runs[-1][1] == n - 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    many = len(runs) > 1 or runs[0][0] != runs[0][1]
    return f"slide{'s' if many else ''} " + ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in runs)
