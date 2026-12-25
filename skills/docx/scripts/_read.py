"""Read every text a Word document shows: the body in order, tables in place, text boxes, headers, footers and notes."""

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MATH_TEXT = "{http://schemas.openxmlformats.org/officeDocument/2006/math}t"
FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
BREAKS = {f"{W}tab": "\t", f"{W}br": "\n", f"{W}cr": "\n", f"{W}noBreakHyphen": "-"}
# A text box is read on its own, and an older copy of a drawing repeats it.
APART = {f"{W}del", f"{W}moveFrom", f"{W}pPr", f"{W}txbxContent", FALLBACK}


def paragraph_text(paragraph):
    parts = []

    def walk(element):
        for child in element:
            if child.tag in APART:
                continue
            if child.tag in (f"{W}t", MATH_TEXT):
                parts.append(child.text or "")
            elif child.tag == f"{W}sym":
                # A symbol is a place in a font, such as a ticked box in Wingdings.
                parts.append(f"[{child.get(f'{W}font')}:{child.get(f'{W}char')}]")
            elif child.tag in BREAKS:
                parts.append(BREAKS[child.tag])
            elif child.tag in (f"{W}footnoteReference", f"{W}endnoteReference"):
                mark = "e" if child.tag == f"{W}endnoteReference" else ""
                parts.append(f"[^{mark}{child.get(f'{W}id')}]")
            else:
                walk(child)

    walk(paragraph)
    return "".join(parts)


def blocks(container):
    """The paragraphs and tables of a body, cell or header in order, whatever wraps them."""
    for child in container:
        if child.tag in (f"{W}p", f"{W}tbl"):
            yield child
        elif child.tag in (f"{W}sdt", f"{W}sdtContent", f"{W}ins", f"{W}moveTo", f"{W}customXml"):
            yield from blocks(child)


def lines_of(container, numbers):
    out = []
    for block in blocks(container):
        if block.tag == f"{W}tbl":
            out += ["\t".join(row) for row in table_rows(block, numbers)]
            continue
        text = paragraph_text(block)
        if text.strip():
            out.append(f"{numbers[block]} {text}" if block in numbers else text)
    return out


def table_rows(table, numbers):
    """Each row's cells, a merged cell once."""
    rows = []
    for row in table.iter(f"{W}tr"):
        if next(row.iterancestors(f"{W}tbl")) is not table:
            continue
        cells = [cell for cell in row.iter(f"{W}tc") if next(cell.iterancestors(f"{W}tr")) is row]
        rows.append([" ".join(lines_of(cell, numbers)) for cell in cells])
    return rows


def text_boxes(root, numbers):
    boxes = [box for box in root.iter(f"{W}txbxContent") if next(box.iterancestors(FALLBACK), None) is None]
    return [text for box in boxes if (text := "\n".join(lines_of(box, numbers)))]


def notes(doc, kind):
    """{number: text} of the document's footnotes or endnotes."""
    from lxml import etree

    for relation in doc.part.rels.values():
        if relation.reltype.endswith(f"/{kind}s") and not relation.is_external:
            root = etree.fromstring(relation.target_part.blob)
            found = {note.get(f"{W}id"): " ".join(lines_of(note, {})).strip() for note in root if note.get(f"{W}type") is None}
            return {number: text for number, text in found.items() if text}
    return {}


def headers_and_footers(doc):
    """The text of every header and footer a section has of its own, without repeats."""
    found = {"headers": [], "footers": []}
    for section in doc.sections:
        for name in ("header", "first_page_header", "even_page_header", "footer", "first_page_footer", "even_page_footer"):
            part = getattr(section, name)
            shown = found["headers" if name.endswith("header") else "footers"]
            if part.is_linked_to_previous:
                continue
            for text in ["\n".join(lines_of(part._element, {})), *text_boxes(part._element, {})]:
                if text and text not in shown:
                    shown.append(text)
    return found


def outside_the_body(doc, numbers):
    """The texts that stand apart from the body, by where they are."""
    return {
        "text_boxes": text_boxes(doc.element.body, numbers),
        **headers_and_footers(doc),
        "footnotes": notes(doc, "footnote"),
        "endnotes": notes(doc, "endnote"),
    }
