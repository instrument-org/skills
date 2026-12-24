"""The clause and list numbers Word shows, which it generates and never stores in the text."""

import re

from docx.oxml.ns import qn

DEFAULT_FORMAT = "decimal"


def _roman(value: int) -> str:
    text = ""
    for size, letters in (
        (1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"),
        (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"),
    ):
        text += letters * (value // size)
        value %= size
    return text


def _letters(value: int) -> str:
    """a to z, then aa to zz, as Word counts."""
    return chr(ord("a") + (value - 1) % 26) * ((value - 1) // 26 + 1)


FORMATS = {
    "decimal": str,
    "decimalZero": lambda value: f"{value:02d}",
    "lowerLetter": _letters,
    "upperLetter": lambda value: _letters(value).upper(),
    "lowerRoman": _roman,
    "upperRoman": lambda value: _roman(value).upper(),
}


def _val(parent, tag: str) -> str | None:
    child = parent.find(qn(tag)) if parent is not None else None
    return None if child is None else child.get(qn("w:val"))


def _by_id(root, tag: str, attribute: str) -> dict:
    return {element.get(qn(attribute)): element for element in root.iterchildren(qn(tag))}


class Numbering:
    """Counts a document's numbered paragraphs in order, as Word does."""

    def __init__(self, doc):
        self.styles = _by_id(doc.styles.element, "w:style", "w:styleId")
        self.default_style = next(
            (
                key
                for key, style in self.styles.items()
                if style.get(qn("w:type")) == "paragraph" and style.get(qn("w:default")) in ("1", "true")
            ),
            None,
        )
        part = next(
            (rel.target_part for rel in doc.part.rels.values() if rel.reltype.endswith("/numbering")), None
        )
        root = part.element if part is not None else None
        self.lists = _by_id(root, "w:num", "w:numId") if root is not None else {}
        self.abstracts = _by_id(root, "w:abstractNum", "w:abstractNumId") if root is not None else {}
        self.counts: dict[str, dict[int, int]] = {}
        self.restarted: set[tuple[str, int]] = set()

    def _abstract(self, number_id: str, seen: frozenset = frozenset()) -> tuple[str, object] | None:
        """The list definition a list uses, through the numbering style it may name."""
        entry = self.lists.get(number_id)
        key = _val(entry, "w:abstractNumId")
        abstract = self.abstracts.get(key)
        if abstract is None or number_id in seen:
            return None
        style = self.styles.get(_val(abstract, "w:numStyleLink"))
        if style is None:
            return key, abstract
        linked = _val(style.find(f"{qn('w:pPr')}/{qn('w:numPr')}"), "w:numId")
        return self._abstract(linked, seen | {number_id})

    def _place(self, paragraph) -> tuple[str, int] | None:
        """A paragraph's list and level, its own or its style's."""
        properties = paragraph.find(qn("w:pPr"))
        own = properties.find(qn("w:numPr")) if properties is not None else None
        number_id, level = _val(own, "w:numId"), _val(own, "w:ilvl")
        style_id = _val(properties, "w:pStyle") or self.default_style
        seen = set()
        while number_id is None and style_id in self.styles and style_id not in seen:
            seen.add(style_id)
            style = self.styles[style_id]
            inherited = style.find(f"{qn('w:pPr')}/{qn('w:numPr')}")
            number_id = _val(inherited, "w:numId")
            if number_id is not None and level is None:
                level = _val(inherited, "w:ilvl") or self._level_of_style(number_id, style_id)
            style_id = _val(style, "w:basedOn")
        if number_id in (None, "0"):
            return None
        return number_id, int(level or 0)

    def _level_of_style(self, number_id: str, style_id: str) -> str | None:
        found = self._abstract(number_id)
        levels = found[1].iterchildren(qn("w:lvl")) if found else ()
        return next((lvl.get(qn("w:ilvl")) for lvl in levels if _val(lvl, "w:pStyle") == style_id), None)

    def label(self, paragraph) -> str:
        """The number shown before a paragraph, such as `4.2` or `(b)`, or nothing for one without a number."""
        place = self._place(paragraph)
        found = self._abstract(place[0]) if place else None
        if not found:
            return ""
        number_id, level = place
        key, abstract = found
        levels = {int(lvl.get(qn("w:ilvl"))): lvl for lvl in abstract.iterchildren(qn("w:lvl"))}
        starts = {}
        for override in self.lists[number_id].iterchildren(qn("w:lvlOverride")):
            at = int(override.get(qn("w:ilvl")))
            replaced = override.find(qn("w:lvl"))
            if replaced is not None:
                levels[at] = replaced
            if _val(override, "w:startOverride") is not None:
                starts[at] = int(_val(override, "w:startOverride"))
        if level not in levels:
            return ""

        def start(at: int) -> int:
            return starts.get(at, int(_val(levels.get(at), "w:start") or 1))

        counts = self.counts.setdefault(key, {})
        for at in starts:
            if (number_id, at) not in self.restarted and at <= level:
                self.restarted.add((number_id, at))
                counts.pop(at, None)
        counts[level] = counts[level] + 1 if level in counts else start(level)
        for deeper in [at for at in counts if at > level]:
            restart = _val(levels.get(deeper), "w:lvlRestart")
            if restart is None or level < int(restart):
                del counts[deeper]

        pattern = _val(levels[level], "w:lvlText") or ""
        if _val(levels[level], "w:numFmt") == "bullet":
            return ""
        legal = levels[level].find(qn("w:isLgl"))
        all_decimal = legal is not None and legal.get(qn("w:val")) not in ("0", "false")
        shown = [int(digit) - 1 for digit in re.findall(r"%([1-9])", pattern)]
        formats = {
            at: DEFAULT_FORMAT if all_decimal else _val(levels.get(at), "w:numFmt") or DEFAULT_FORMAT
            for at in shown
        }
        # A format not counted here gives no number, never a wrong one.
        if any(name not in FORMATS and name != "none" for name in formats.values()):
            return ""
        return re.sub(
            r"%([1-9])",
            lambda match: ""
            if formats[at := int(match[1]) - 1] == "none"
            else FORMATS[formats[at]](counts.get(at, start(at))),
            pattern,
        ).strip()


def paragraph_numbers(doc) -> dict:
    """The number Word shows before each numbered paragraph of the body, by paragraph element."""
    numbering = Numbering(doc)
    labels = {}
    for paragraph in doc.element.body.iter(qn("w:p")):
        if next(paragraph.iterancestors(qn("w:txbxContent")), None) is None:
            label = numbering.label(paragraph)
            if label:
                labels[paragraph] = label
    return labels
