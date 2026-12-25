"""Where a Word document keeps its text: what the scripts search, and what they can only count."""

from collections import Counter

from docx.opc.part import XmlPart
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
# What may stand around runs inside a paragraph without hiding them.
WRAPPERS = {qn(f"w:{t}") for t in ("hyperlink", "sdt", "sdtContent", "smartTag", "customXml", "fldSimple", "ins", "moveTo", "dir", "bdo")}


def is_bound(sdt) -> bool:
    """Whether Word fills this content control from data in the file each time it opens it, undoing an edit."""
    return sdt.tag == qn("w:sdt") and sdt.find(f"{qn('w:sdtPr')}/{qn('w:dataBinding')}") is not None


def visible_runs(element, skip=()):
    """A paragraph's runs in order, those in links, content controls and tracked insertions included.

    `skip` holds the w:id of insertions to pass over.
    """
    for child in element:
        if child.tag == qn("w:r"):
            yield child
        elif child.tag in WRAPPERS and not is_bound(child) and child.get(qn("w:id")) not in skip:
            yield from visible_runs(child, skip)


def notes_elements(doc) -> list:
    """The roots of the footnotes and endnotes, whose changes `doc.save` keeps.

    python-docx loads these parts as bytes, so each is put in place as parsed XML.
    """
    roots = []
    for rel in doc.part.rels.values():
        if rel.is_external or not rel.reltype.endswith(("/footnotes", "/endnotes")):
            continue
        part = rel.target_part
        if not isinstance(part, XmlPart):
            loaded = XmlPart(part.partname, part.content_type, parse_xml(part.blob), part.package)
            for its in part.rels.values():
                loaded.load_rel(its.reltype, its.target_ref if its.is_external else its.target_part, its.rId, its.is_external)
            rel._target = part = loaded
        roots.append(part._element)
    return roots


def stories(doc):
    """The root of each part a reader sees, with the object python-docx takes as its paragraphs' parent."""
    yield doc.element.body, doc._body
    seen = set()
    for section in doc.sections:
        for hf in (section.header, section.footer, section.first_page_header, section.first_page_footer,
                   section.even_page_header, section.even_page_footer):
            if hf.is_linked_to_previous or id(hf.part) in seen:
                continue
            seen.add(id(hf.part))
            yield hf._element, hf
    for root in notes_elements(doc):
        yield root, doc._body


def iter_paragraphs(doc):
    """Every paragraph in the body (tables and text boxes included), then in each distinct header and footer, then in the notes."""
    for root, parent in stories(doc):
        for p in root.iter(qn("w:p")):
            if not any(is_bound(sdt) for sdt in p.iterancestors(qn("w:sdt"))):
                yield Paragraph(p, parent)


def is_copy(p) -> bool:
    """Whether a paragraph stands in the copy of a text box kept for older programs."""
    return next(p.iterancestors(FALLBACK), None) is not None


def elsewhere(doc, find: str) -> Counter:
    """How often `find` stands where `iter_paragraphs` and `visible_runs` do not reach, by where that is."""
    found = Counter()
    for root, _ in stories(doc):
        for p in root.iter(qn("w:p")):
            if is_copy(p):
                continue
            for tag, where in (("w:delText", "text a tracked change deletes"), ("w:instrText", "field codes")):
                own = [t.text or "" for t in p.iter(qn(tag)) if next(t.iterancestors(qn("w:p"))) is p]
                found[where] += "".join(own).count(find)
        for sdt in filter(is_bound, root.iter(qn("w:sdt"))):
            if next((s for s in sdt.iterancestors(qn("w:sdt")) if is_bound(s)), None) is None:
                found["content controls Word fills from the file's data"] += _text(sdt).count(find)
        found["alt text"] += sum(e.get("descr", "").count(find) for e in root.iter(qn("wp:docPr")))
    for part in doc.part.package.iter_parts():
        for rel in part.rels.values():
            if rel.is_external and rel.reltype.endswith("/hyperlink"):
                found["link addresses"] += rel.target_ref.count(find)
        name = str(part.partname)
        for start, where in (("/word/comments.xml", "comments"), ("/word/charts/", "charts"), ("/word/diagrams/data", "SmartArt"), ("/docProps/", "the file's properties")):
            if name.startswith(start) and name.endswith(".xml"):
                root = part._element if isinstance(part, XmlPart) else parse_xml(part.blob)
                found[where] += _text(root).count(find)
    return +found


def _text(root) -> str:
    """All the text under an element, a line for each paragraph or element that stands alone."""
    lines, last = [], None
    for e in root.iter():
        if len(e) or not isinstance(e.tag, str) or not e.text:
            continue
        paragraph = next((a for a in e.iterancestors() if a.tag.endswith("}p")), e)
        if paragraph is last:
            lines[-1] += e.text
        else:
            lines.append(e.text)
        last = paragraph
    return "\n".join(lines)


def left_message(find: str, found: Counter) -> str:
    return f"Left {find!r} as it was: " + "; ".join(f"{count} in {where}" for where, count in found.items()) + "."
