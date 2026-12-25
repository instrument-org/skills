"""Tests for docx skill Python scripts."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from lxml import etree

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
    )


@pytest.fixture(scope="session")
def sample_docx(tmp_path_factory) -> Path:
    pytest.importorskip("docx")
    from docx import Document

    path = tmp_path_factory.mktemp("docx") / "sample.docx"
    doc = Document()
    doc.add_heading("Test Document", level=1)
    doc.add_paragraph("This is the first paragraph.")
    doc.add_paragraph("This is the second paragraph.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Name"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Alice"
    table.cell(1, 1).text = "42"
    doc.save(str(path))
    return path


@pytest.fixture(scope="session")
def template_docx(tmp_path_factory) -> Path:
    pytest.importorskip("docx")
    from docx import Document

    path = tmp_path_factory.mktemp("template") / "template.docx"
    doc = Document()
    doc.add_heading("{{REPORT_TITLE}}", level=1)
    doc.add_paragraph("Dear {{CLIENT_NAME}},")
    doc.add_paragraph("Date: {{DATE}}")
    doc.save(str(path))
    return path


class TestExtractText:
    def test_extracts_plain_text(self, sample_docx):
        result = run("extract-text.py", str(sample_docx))
        assert result.returncode == 0
        assert "Test Document" in result.stdout
        assert "first paragraph" in result.stdout

    def test_extracts_table_text(self, sample_docx):
        result = run("extract-text.py", str(sample_docx))
        assert "Alice" in result.stdout

    def test_json_output(self, sample_docx):
        result = run("extract-text.py", str(sample_docx), "--json")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert "paragraphs" in data
        assert "tables" in data
        assert any(p["text"] == "Test Document" for p in data["paragraphs"])


def scattered_docx(path: Path) -> Path:
    """Text outside plain paragraphs: a table between two of them, a merged cell, a tracked change, a text box, a header, a footer and a footnote."""
    from docx import Document
    from docx.opc.constants import RELATIONSHIP_TYPE
    from docx.opc.packuri import PackURI
    from docx.opc.part import Part
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    doc = Document()
    doc.add_paragraph("Before the table")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).merge(table.cell(0, 1)).text = "Rent"
    table.cell(1, 0).text, table.cell(1, 1).text = "Monthly", "$1,850"
    after = doc.add_paragraph("After the table")._p
    space = nsdecls("w")
    change = 'w:id="{}" w:author="A" w:date="2027-01-01T00:00:00Z"'
    for number, (tag, inner) in enumerate((("del", "<w:delText> sixty</w:delText>"), ("ins", '<w:t xml:space="preserve"> thirty</w:t>'))):
        after.append(parse_xml(f"<w:{tag} {space} {change.format(number)}><w:r>{inner}</w:r></w:{tag}>"))
    after.append(parse_xml(f'<w:r {space}><w:footnoteReference w:id="2"/></w:r>'))
    box = "<w:txbxContent><w:p><w:r><w:t>In a box</w:t></w:r></w:p></w:txbxContent>"
    mc, v = "http://schemas.openxmlformats.org/markup-compatibility/2006", "urn:schemas-microsoft-com:vml"
    after.append(
        parse_xml(
            f'<w:r {space} xmlns:mc="{mc}" xmlns:v="{v}"><mc:AlternateContent><mc:Choice Requires="wps">{box}</mc:Choice>'
            f"<mc:Fallback><w:pict><v:textbox>{box}</v:textbox></w:pict></mc:Fallback></mc:AlternateContent></w:r>"
        )
    )
    doc.sections[0].header.paragraphs[0].text = "Lease 14"
    doc.sections[0].footer.paragraphs[0].text = "Initials"
    footnotes = (
        f'<w:footnotes {space}><w:footnote w:type="separator" w:id="0"><w:p/></w:footnote>'
        '<w:footnote w:id="2"><w:p><w:r><w:t>Counted from delivery.</w:t></w:r></w:p></w:footnote></w:footnotes>'
    )
    kind = "application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"
    doc.part.relate_to(Part(PackURI("/word/footnotes.xml"), kind, footnotes.encode(), doc.part.package), RELATIONSHIP_TYPE.FOOTNOTES)
    doc.save(str(path))
    return path


class TestTextOutsideParagraphs:
    def test_prints_all_of_it_with_the_table_in_place(self, tmp_path):
        result = run("extract-text.py", str(scattered_docx(tmp_path / "lease.docx")))
        assert result.returncode == 0, result.stderr
        assert result.stdout.splitlines() == [
            "Before the table",
            "Rent",
            "Monthly\t$1,850",
            "After the table thirty[^2]",
            "[Text box] In a box",
            "[Header] Lease 14",
            "[Footer] Initials",
            "[^2]: Counted from delivery.",
        ]
        assert "1 added (included above), 1 removed (left out)" in result.stderr

    def test_json_names_each_part(self, tmp_path):
        data = json.loads(run("extract-text.py", str(scattered_docx(tmp_path / "lease.docx")), "--json").stdout)
        assert data["tables"] == [[["Rent"], ["Monthly", "$1,850"]]]
        assert {name: data[name] for name in ("text_boxes", "headers", "footers", "footnotes")} == {
            "text_boxes": ["In a box"],
            "headers": ["Lease 14"],
            "footers": ["Initials"],
            "footnotes": {"2": "Counted from delivery."},
        }


def numbered_docx(path: Path) -> Path:
    """Lists of every kind Word counts: levels, letters, a shared list, a restarted one, and numbers from a style."""
    from docx import Document
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls, qn

    doc = Document()
    root = doc.part.numbering_part.element
    for element in list(root):
        root.remove(element)

    def level(at: int, kind: str, text: str, more: str = "") -> str:
        return (
            f'<w:lvl w:ilvl="{at}"><w:start w:val="1"/><w:numFmt w:val="{kind}"/>{more}'
            f'<w:lvlText w:val="{text}"/><w:lvlJc w:val="left"/></w:lvl>'
        )

    clauses = (
        level(0, "decimal", "%1.")
        + level(1, "decimal", "%1.%2")
        + level(2, "lowerLetter", "(%3)")
        + level(3, "lowerRoman", "(%4)")
    )
    articles = level(0, "upperRoman", "Article %1", '<w:pStyle w:val="Heading1"/>') + level(
        1, "decimal", "%1.%2", '<w:pStyle w:val="Heading2"/><w:isLgl/>'
    )
    bullets = level(0, "bullet", "-")
    for key, levels in enumerate([clauses, articles, bullets]):
        root.append(
            parse_xml(
                f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{key}">'
                f'<w:multiLevelType w:val="multilevel"/>{levels}</w:abstractNum>'
            )
        )
    restart = '<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride>'
    for key, (abstract, more) in enumerate([(0, ""), (0, ""), (0, restart), (1, ""), (2, "")], 1):
        root.append(
            parse_xml(
                f'<w:num {nsdecls("w")} w:numId="{key}"><w:abstractNumId w:val="{abstract}"/>{more}</w:num>'
            )
        )
    for at, name in enumerate(["Heading 1", "Heading 2"]):
        properties = doc.styles[name].element.get_or_add_pPr()
        properties.append(
            parse_xml(f'<w:numPr {nsdecls("w")}><w:ilvl w:val="{at}"/><w:numId w:val="4"/></w:numPr>')
        )

    def add(text: str, number: int, at: int = 0) -> None:
        properties = doc.add_paragraph(text)._p.get_or_add_pPr()
        properties.append(
            parse_xml(
                f'<w:numPr {nsdecls("w")}><w:ilvl w:val="{at}"/><w:numId w:val="{number}"/></w:numPr>'
            )
        )

    add("Services", 1)
    add("Scope", 1, 1)
    add("Weekdays", 1, 2)
    add("Mornings", 1, 3)
    add("Evenings", 1, 3)
    add("Weekends", 1, 2)
    add("Supplies", 1, 1)
    add("Gloves", 1, 2)
    doc.add_paragraph("A paragraph between")
    add("Fees", 2)
    add("", 1)
    add("Late fees", 1, 1)
    add("Schedule", 3)
    add("Next item", 3)
    add("A bullet", 5)
    doc.add_heading("Definitions", 1)
    doc.add_heading("Terms", 2)
    doc.add_heading("Payment", 1)
    doc.add_heading("Dates", 2)
    add("Not numbered", 0)
    assert root.find(qn("w:num")) is not None
    doc.save(str(path))
    return path


class TestNumbers:
    def test_prints_the_number_word_shows(self, tmp_path):
        result = run("extract-text.py", str(numbered_docx(tmp_path / "lists.docx")))
        assert result.returncode == 0, result.stderr
        assert result.stdout.splitlines() == [
            "1. Services",
            "1.1 Scope",
            "(a) Weekdays",
            "(i) Mornings",
            "(ii) Evenings",
            "(b) Weekends",
            "1.2 Supplies",
            "(a) Gloves",
            "A paragraph between",
            "2. Fees",
            "3.1 Late fees",
            "1. Schedule",
            "2. Next item",
            "A bullet",
            "Article I Definitions",
            "1.1 Terms",
            "Article II Payment",
            "2.1 Dates",
            "Not numbered",
        ]

    def test_json_keeps_the_number_beside_the_text(self, tmp_path):
        result = run("extract-text.py", str(numbered_docx(tmp_path / "lists.docx")), "--json")
        paragraphs = json.loads(result.stdout)["paragraphs"]
        assert paragraphs[1] == {"style": "Normal", "text": "Scope", "number": "1.1"}
        assert "number" not in paragraphs[8]


class TestCreate:
    def test_creates_from_markdown(self, tmp_path):
        pytest.importorskip("docx")
        out = tmp_path / "output.docx"
        md = "# Title\n\nParagraph with **bold** and *italic* text.\n\n- Bullet one\n- Bullet two"
        result = run("create.py", "--content", md, "--output", str(out))
        assert result.returncode == 0
        assert out.exists()
        from docx import Document
        doc = Document(str(out))
        texts = [p.text for p in doc.paragraphs]
        assert "Title" in texts
        paragraph = next(p for p in doc.paragraphs if "Paragraph with" in p.text)
        assert any(run.bold for run in paragraph.runs if run.text == "bold")
        assert any(run.italic for run in paragraph.runs if run.text == "italic")

    def test_creates_from_file(self, tmp_path):
        pytest.importorskip("docx")
        md_file = tmp_path / "content.md"
        md_file.write_text("# Report\n\nBody text here.")
        out = tmp_path / "report.docx"
        result = run("create.py", "--input", str(md_file), "--output", str(out))
        assert result.returncode == 0
        assert out.exists()


    def test_counts_each_numbered_list_from_the_number_it_was_given(self, tmp_path):
        from docx import Document

        out = tmp_path / "lists.docx"
        text = "1. a\n\n2. b\n\n# Next\n\n1. c\n2. d\n\nAn aside.\n\n3. e"
        assert run("create.py", "--content", text, "--output", str(out)).returncode == 0
        assert numbers(Document(str(out))) == {"a": 1, "b": 2, "c": 1, "d": 2, "e": 3}
        assert run("validate.py", str(out)).stdout.startswith("OK ")

        blocks = tmp_path / "lists.json"
        items = [("numbered", "a"), ("numbered", "b"), ("paragraph", "x"), ("numbered", "c")]
        blocks.write_text(json.dumps([{"type": kind, "text": item} for kind, item in items]), encoding="utf-8")
        assert run("create.py", "--input", str(blocks), "--output", str(out)).returncode == 0
        assert numbers(Document(str(out))) == {"a": 1, "b": 2, "c": 1}

    def test_takes_a_color_with_or_without_its_hash_and_names_one_it_cannot_read(self, tmp_path):
        from docx import Document

        out = tmp_path / "color.docx"
        assert run("create.py", "--content", "# A", "--accent", "#1f4e79", "--output", str(out)).returncode == 0
        doc = Document(str(out))
        assert str(doc.styles["Heading 1"].font.color.rgb) == "1F4E79"
        assert "#" not in etree.tostring(doc.styles["Report Table"].element.xpath("w:tblStylePr")[0]).decode()
        refused = run("create.py", "--content", "# A", "--accent", "navy", "--output", str(out))
        assert refused.returncode == 1
        assert refused.stderr.strip() == "--accent: 'navy' is not a color here: give six hex digits, such as 1F4E79"


def numbers(doc) -> dict[str, int]:
    """The number Word shows beside each numbered item, by its text."""
    numbering = doc.part.numbering_part.element
    counts: dict[int, int] = {}
    shown = {}
    for paragraph in doc.paragraphs:
        if paragraph.style.name == "List Number":
            num_id = paragraph._p.pPr.numPr.numId.val
            (start,) = numbering.num_having_numId(num_id).xpath("./w:lvlOverride/w:startOverride/@w:val")
            counts[num_id] = shown[paragraph.text] = counts.get(num_id, int(start) - 1) + 1
    return shown


def recipe(contains: str) -> str:
    """The Python recipe in SKILL.md that holds `contains`."""
    text = (SCRIPTS.parent / "SKILL.md").read_text(encoding="utf-8")
    (code,) = [block for block in re.findall(r"```python\n(.*?)```", text, re.S) if contains in block]
    return code


@pytest.fixture(scope="module")
def report(tmp_path_factory) -> Path:
    """What the styled document recipe makes, with its choices filled in."""
    folder = tmp_path_factory.mktemp("recipe")
    code = recipe("new_document(")
    for choice, value in {
        'heading="<typeface>"': 'heading="Verdana"',
        'text="<typeface>"': 'text="Arial"',
        "<RRGGBB>": "7A2E1F",
        "<points>": "10",
        "<spacing>": "1.2",
        "<inches>": "1",
        "<who it is from>": "Operations",
        "<job>": "review",
    }.items():
        assert choice in code
        code = code.replace(choice, value)
    (folder / "review").mkdir()
    (folder / "review" / "build.py").write_text(code, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "review/build.py", str(SCRIPTS)], capture_output=True, text=True, cwd=folder
    )
    assert result.returncode == 0, result.stderr
    return folder / "review" / "quarterly-review.docx"


@pytest.fixture
def new_document():
    """compose.new_document with every choice made, any of them replaced by name."""
    choices = {"heading": "Georgia", "text": "Arial", "accent": "1F4E79", "size": 10, "line": 1.1, "margin": 1}
    return lambda **changed: load_script("compose").new_document(**choices | changed)


class TestStyledDocument:
    def test_is_a_valid_document(self, report):
        assert run("validate.py", str(report)).stdout.startswith("OK ")

    def test_sets_every_style_it_uses_without_theme_fonts_or_colors(self, report):
        from docx import Document
        from docx.oxml.ns import qn

        doc = Document(str(report))
        for name, font in {
            "Normal": "Arial", "Title": "Verdana", "Subtitle": "Arial", "Heading 1": "Verdana",
            "Heading 9": "Verdana", "List Bullet": "Arial", "Footer": "Arial", "Table Figure": "Arial",
        }.items():
            style = doc.styles[name]
            fonts = style.element.rPr.find(qn("w:rFonts"))
            assert dict(fonts.attrib) == {qn("w:ascii"): font, qn("w:hAnsi"): font}, name
            assert "theme" not in etree.tostring(style.element.rPr).decode().split(">", 1)[1], name
        assert str(doc.styles["Heading 1"].font.color.rgb) == "7A2E1F"

    def test_table_repeats_its_header_and_aligns_figures_right_without_a_grid(self, report):
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml.ns import qn

        (table,) = Document(str(report)).tables
        assert table.style.name == "Report Table"
        borders = table.style.element.find(qn("w:tblPr")).find(qn("w:tblBorders"))
        assert [etree.QName(b).localname for b in borders] == ["bottom", "insideH"]
        assert [bool(row._tr.xpath("./w:trPr/w:tblHeader")) for row in table.rows] == [True, False, False, False]
        assert table._tbl.tblPr.xpath("./w:tblLook/@w:lastRow") == ["1"]
        sides = [cell.paragraphs[0].style.paragraph_format.alignment for cell in table.rows[1].cells]
        assert sides == [WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT]

    @pytest.mark.parametrize(("stated", "problem"), [
        ("$108,500", None),
        ("$109,500", 'the total of "Sales" says $109,500, and its rows add up to 108,500'),
    ])
    def test_a_total_that_is_wrong_stops_the_script(self, new_document, stated, problem):
        rows = [("Region", "Sales"), ("East", "$61,000"), ("West", "$47,500"), ("Total", stated)]
        add_table = load_script("compose").add_table
        if problem is None:
            add_table(new_document(), rows, [3, 2], total={1})
        else:
            with pytest.raises(ValueError, match=re.escape(problem)):
                add_table(new_document(), rows, [3, 2], total={1})

    def test_footer_numbers_its_pages(self, report):
        from docx import Document

        footer = Document(str(report)).sections[0].footer.paragraphs[0]
        assert footer._p.xpath("./w:fldSimple/@w:instr") == ["PAGE"]

    def test_says_nothing_of_the_template_it_started_from(self, report):
        import zipfile
        from datetime import datetime, timezone

        from docx import Document

        properties = Document(str(report)).core_properties
        assert (properties.author, properties.comments) == ("Operations", "")
        assert (datetime.now(timezone.utc) - properties.created).days == 0
        # Its page count of 1 is what Instrument's viewer shows for NUMPAGES.
        assert "docProps/app.xml" not in zipfile.ZipFile(report).namelist()

    def test_no_paragraph_style_keeps_a_theme_font_or_color(self, report):
        from docx import Document
        from docx.enum.style import WD_STYLE_TYPE

        doc = Document(str(report))
        styles = [style for style in doc.styles if style.type == WD_STYLE_TYPE.PARAGRAPH]
        themed = [s.name for s in styles if s.element.xpath(".//@*[contains(local-name(), 'heme')]")]
        assert themed == ["Quote"]  # its theme color is the text's black
        assert doc.styles["Intense Quote"].element.xpath("w:pPr/w:pBdr/w:bottom/@w:color") == ["7A2E1F"]

    def test_margin_sets_all_four_sides(self, new_document):
        section = new_document(margin=0.8).sections[0]
        sides = (section.top_margin, section.bottom_margin, section.left_margin, section.right_margin)
        assert [side.inches for side in sides] == [0.8] * 4

    def test_set_style_changes_only_what_it_is_given(self, new_document):
        doc = new_document()
        set_style = load_script("compose").set_style
        font = doc.styles["Heading 1"].font
        set_style(doc, "Heading 1", size=20)
        assert (font.name, font.size.pt, str(font.color.rgb), font.bold) == ("Georgia", 20, "1F4E79", True)
        set_style(doc, "Heading 1", font="Verdana", color="#444444", bold=False)
        assert (font.name, font.size.pt, str(font.color.rgb), font.bold) == ("Verdana", 20, "444444", False)

    def test_set_style_replaces_the_theme_font_and_color_of_someone_elses_document(self):
        from docx import Document

        doc = Document()
        style = load_script("compose").set_style(doc, "Heading 1", font="Verdana", color="444444")
        assert not style.element.xpath("w:rPr/w:rFonts/@w:asciiTheme | w:rPr/w:rFonts/@w:hAnsiTheme | w:rPr/w:color/@w:themeColor")

    def test_table_columns_stand_apart(self, new_document):
        margins = new_document().styles["Report Table"].element.xpath("w:tblPr/w:tblCellMar/*")
        assert [etree.QName(side).localname for side in margins] == ["top", "left", "bottom", "right"]

    def test_add_table_says_what_to_use_in_a_document_it_has_no_styles_for(self):
        from docx import Document

        with pytest.raises(ValueError, match="use doc.add_table with a table style the document has"):
            load_script("compose").add_table(Document(), [("A", "B")], [1, 1])

    def test_refuses_a_table_wider_than_the_text(self):
        compose = load_script("compose")
        doc = compose.new_document(heading="Arial", text="Arial", accent="000000", size=10, line=1, margin=1)
        with pytest.raises(ValueError, match="the columns total 7.00 in and the text is 6.50 in wide"):
            compose.add_table(doc, [("A", "B")], widths=[3.5, 3.5])


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("$108,500", 108500), ("-$500", -500), ("$-20", -20), ("(20)", -20), ("\u2212" + "20", -20),
        ("$1.2M", 1.2e6), ("$900K", 9e5), ("$2.5bn", 2.5e9), ("12%", 12), ("12 min", 12), ("5kg", 5), ("\u2013", None), ("n/a", None),
    ],
)
def test_reads_a_figure_as_people_write_it(text, number):
    assert load_script("compose")._number(text) == (number if number is None else pytest.approx(number))


class TestSaving:
    """What every script that writes a document does with its output path."""

    def commands(self, source: Path, folder: Path) -> dict[str, list[str]]:
        edits = folder / "edits.json"
        edits.write_text(json.dumps([{"find": "CLIENT_NAME", "replace": "Acme"}]), encoding="utf-8")
        return {
            "create.py": ["--content", "Hello"],
            "edit.py": [str(source), "--find", "Dear", "--replace", "Hello"],
            "fill-template.py": [str(source), "--values", '{"DATE": "today"}'],
            "redline.py": [str(source), "--author", "Reviewer", "--edits", str(edits)],
        }

    @pytest.mark.parametrize("script", ["create.py", "edit.py", "fill-template.py", "redline.py"])
    def test_creates_the_output_folder(self, script, template_docx, tmp_path):
        out = tmp_path / "job" / "deeper" / "out.docx"
        args = self.commands(template_docx, tmp_path)[script]
        where = [str(out)] if script == "fill-template.py" else ["--output", str(out)]
        result = run(script, *args[:1], *where, *args[1:]) if script == "fill-template.py" else run(script, *args, *where)
        assert result.returncode == 0, result.stderr
        assert out.exists()

    @pytest.mark.parametrize("script", ["edit.py", "fill-template.py", "redline.py"])
    def test_saves_over_its_input_only_when_told_to(self, script, template_docx, tmp_path):
        source = tmp_path / "original.docx"
        shutil.copy(template_docx, source)
        before = source.read_bytes()
        args = self.commands(source, tmp_path)[script]
        where = [str(source)] if script == "fill-template.py" else ["--output", str(source)]
        command = [*args[:1], *where, *args[1:]] if script == "fill-template.py" else [*args, *where]

        refused = run(script, *command)
        assert refused.returncode == 1
        assert "--output" in refused.stderr and "--overwrite" in refused.stderr
        assert source.read_bytes() == before

        assert run(script, *command, "--overwrite").returncode == 0
        assert source.read_bytes() != before

    def test_saves_again_over_an_earlier_output(self, sample_docx, tmp_path):
        out = tmp_path / "out.docx"
        for text in ("One", "Two"):
            assert run("edit.py", str(sample_docx), "--append", text, "--output", str(out)).returncode == 0


class TestMissingPackages:
    @pytest.mark.parametrize("inside", [True, False])
    @pytest.mark.parametrize(
        ("script", "args", "package"),
        [
            ("compose.py", [], "python-docx"),
            ("create.py", ["--content", "Hi", "--output", "o.docx"], "python-docx"),
            ("edit.py", ["a.docx", "--append", "x", "--output", "o.docx"], "python-docx"),
            ("extract-text.py", ["a.docx"], "python-docx"),
            ("fill-template.py", ["a.docx", "o.docx", "--values", "{}"], "docxtpl"),
            ("preview.py", ["a.docx"], "python-docx"),
            ("redline.py", ["a.docx"], "python-docx"),
            ("validate.py", ["a.docx"], "lxml"),
        ],
    )
    def test_says_what_to_run(self, inside, script, args, package):
        env = {key: value for key, value in os.environ.items() if key != "INSTRUMENT_WORK"}
        if inside:
            env["INSTRUMENT_WORK"] = "work"
        # -S leaves out site-packages, so no package is found.
        result = subprocess.run(
            [sys.executable, "-S", str(SCRIPTS / script), *args], capture_output=True, text=True, env=env
        )
        assert result.returncode == 1
        assert result.stderr.strip() == (
            f"{package} is unavailable. Reload this skill to retry dependency setup."
            if inside
            else f"{package} is not installed here. Run the script in this skill's environment: "
            f'uv run --project "{SCRIPTS.parent}" python "{SCRIPTS / script}" ...'
        )

    @pytest.mark.parametrize(("inside", "says"), [(True, "restart Instrument"), (False, "/darkline/releases")])
    def test_says_how_to_get_darkline(self, inside, says, tmp_path):
        env = {**os.environ, "PATH": str(tmp_path), "INSTRUMENT_WORK": "work"}
        if not inside:
            del env["INSTRUMENT_WORK"]
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "render-pages.py"), "a.pdf"], capture_output=True, text=True, env=env
        )
        assert result.returncode == 1
        assert says in result.stderr


class TestFillTemplate:
    def test_lists_placeholders(self, template_docx):
        result = run("fill-template.py", str(template_docx), "/dev/null", "--list-placeholders")
        assert result.returncode == 0
        assert "REPORT_TITLE" in result.stdout
        assert "CLIENT_NAME" in result.stdout

    def test_reads_values_as_utf8_whatever_the_system_encoding(self, template_docx, tmp_path):
        pytest.importorskip("docxtpl")
        values = tmp_path / "values.json"
        values.write_text(json.dumps({"CLIENT_NAME": "José Núñez"}, ensure_ascii=False), encoding="utf-8")
        out = tmp_path / "filled.docx"
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "fill-template.py"), str(template_docx), str(out),
             "--values-file", str(values)],
            capture_output=True,
            env={**os.environ, "LC_ALL": "C", "PYTHONCOERCECLOCALE": "0", "PYTHONUTF8": "0"},
        )
        assert result.returncode == 0, result.stderr
        from docx import Document
        assert "José Núñez" in "\n".join(p.text for p in Document(str(out)).paragraphs)

    def test_fills_values(self, template_docx, tmp_path):
        pytest.importorskip("docx")
        out = tmp_path / "filled.docx"
        values = json.dumps({"REPORT_TITLE": "Q4 Report", "CLIENT_NAME": "Acme", "DATE": "2024-01-01"})
        result = run("fill-template.py", str(template_docx), str(out), "--values", values)
        assert result.returncode == 0
        assert out.exists()
        from docx import Document
        doc = Document(str(out))
        text = "\n".join(p.text for p in doc.paragraphs)
        assert "Q4 Report" in text
        assert "Acme" in text
        assert "{{" not in text

    def test_names_what_it_had_no_value_for_and_refuses_values_that_match_nothing(self, template_docx, tmp_path):
        out = tmp_path / "out.docx"
        filled = run("fill-template.py", str(template_docx), str(out), "--values", '{"DATE": "today", "extra": 1}')
        assert filled.returncode == 0
        assert filled.stdout.splitlines() == [
            "No value given for: CLIENT_NAME, REPORT_TITLE",
            f"Rendered 1 variable(s) -> {out}",
        ]
        out.unlink()
        refused = run("fill-template.py", str(template_docx), str(out), "--values", '{"client": "Acme"}')
        assert refused.returncode == 1
        assert refused.stderr.strip() == (
            "Nothing was saved: the template uses CLIENT_NAME, DATE, REPORT_TITLE, and the values given are client."
        )
        assert not out.exists()

    def test_fills_a_template_whose_only_variable_is_in_its_properties(self, tmp_path):
        from docx import Document

        template, out = tmp_path / "template.docx", tmp_path / "out.docx"
        doc = Document()
        doc.core_properties.title = "{{ client }}"
        doc.save(str(template))
        result = run("fill-template.py", str(template), str(out), "--values", '{"client": "Acme"}')
        assert result.returncode == 0, result.stderr
        assert Document(str(out)).core_properties.title == "Acme"

    def test_escapes_xml_sensitive_values(self, template_docx, tmp_path):
        from docx import Document

        out = tmp_path / "escaped.docx"
        values = json.dumps(
            {
                "REPORT_TITLE": "R&D <Q4>",
                "CLIENT_NAME": "A > B",
                "DATE": "2024-01-01",
            }
        )

        result = run(
            "fill-template.py",
            str(template_docx),
            str(out),
            "--values",
            values,
        )

        assert result.returncode == 0
        text = "\n".join(paragraph.text for paragraph in Document(out).paragraphs)
        assert "R&D <Q4>" in text
        assert "A > B" in text

    def test_refuses_code_in_a_template(self, tmp_path):
        from docx import Document

        template = tmp_path / "hostile-template.docx"
        marker = tmp_path / "pwned"
        document = Document()
        document.add_paragraph(
            "{{ cycler.__init__.__globals__.os.popen('touch "
            + str(marker)
            + "').read() }}"
        )
        document.save(template)

        result = run(
            "fill-template.py",
            str(template),
            str(tmp_path / "out.docx"),
            "--values",
            '{"cycler": "x"}',
        )

        assert not marker.exists()
        assert result.returncode != 0

    def test_repeats_table_rows_without_blank_rows(self, tmp_path):
        from docx import Document

        template = tmp_path / "rows-template.docx"
        output = tmp_path / "rows-output.docx"
        document = Document()
        table = document.add_table(rows=4, cols=2)
        table.rows[0].cells[0].text = "Item"
        table.rows[0].cells[1].text = "Amount"
        table.rows[1].cells[0].text = "{%tr for item in items %}"
        table.rows[2].cells[0].text = "{{ item.name }}"
        table.rows[2].cells[1].text = "{{ item.amount }}"
        table.rows[3].cells[0].text = "{%tr endfor %}"
        document.save(template)

        result = run(
            "fill-template.py",
            str(template),
            str(output),
            "--values",
            json.dumps(
                {
                    "items": [
                        {"name": "Discovery", "amount": "$2,500"},
                        {"name": "Delivery", "amount": "$4,000"},
                    ]
                }
            ),
        )

        assert result.returncode == 0
        rows = [
            [cell.text for cell in row.cells]
            for row in Document(output).tables[0].rows
        ]
        assert rows == [
            ["Item", "Amount"],
            ["Discovery", "$2,500"],
            ["Delivery", "$4,000"],
        ]


class TestCompare:
    def lease(self, path, clauses, rent="$1,850"):
        from docx import Document

        doc = Document()
        for clause in clauses:
            doc.add_paragraph(clause)
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).text, table.cell(0, 1).text = "Year 2", rent
        doc.save(str(path))
        return str(path)

    def test_marks_changed_words_and_tells_moved_from_new(self, tmp_path):
        parking = "Tenant may park two cars in the yard behind the building."
        heating = "Landlord may replace the heating when it wears out."
        pets = "No pets without written consent."
        same = ["Rent is due on the first.", "Tenant keeps the garden.", "Landlord keeps the roof."]
        ours = self.lease(tmp_path / "ours.docx", [parking, heating, pets, *same])
        theirs = self.lease(
            tmp_path / "theirs.docx",
            ["Landlord shall replace the heating when it wears out.", *same, "Tenant pays for snow removal in winter.", parking],
            rent="$1,950",
        )

        assert run("compare.py", ours, theirs).stdout.splitlines() == [
            "Changed (2)",
            "  Landlord [-may-] {+shall+} replace the heating when it wears out.",
            "  Table 1: Year 2 | [-$1,850-] {+$1,950+}",
            "Moved (1)",
            f"  {parking}",
            "Taken out (1)",
            f"  {pets}",
            "Put in (1)",
            "  Tenant pays for snow removal in winter.",
        ]

    def test_quotes_and_spacing_are_not_wording(self, tmp_path):
        ours = self.lease(tmp_path / "ours.docx", ["The \"Premises\" are the shop's ground floor."])
        theirs = self.lease(tmp_path / "theirs.docx", ["The \u201cPremises\u201d are  the shop\u2019s ground\u00a0floor."])

        assert run("compare.py", ours, theirs).stdout.splitlines() == ["No wording differs.", "1 more differ only in quotes, spacing or hyphens."]

    @pytest.mark.parametrize(("word", "line"), [
        ("Before", "  [-Before-] {+Changed+} the table"),
        ("Monthly", "  Table 1: [-Monthly-] {+Changed+} | $1,850"),
        ("box", "  Text box: In a [-box-] {+Changed+}"),
        ("14", "  Header: Lease [-14-] {+Changed+}"),
        ("delivery.", "  Footnote 1: Counted from [-delivery.-] {+Changed+}"),
    ])
    def test_reads_every_place_text_can_be(self, tmp_path, word, line):
        ours, theirs = str(scattered_docx(tmp_path / "ours.docx")), str(tmp_path / "theirs.docx")
        assert run("edit.py", ours, "--find", word, "--replace", "Changed", "--output", theirs).returncode == 0
        assert run("compare.py", ours, theirs).stdout.splitlines()[:2] == ["Changed (1)", line]


    def test_sees_an_equation_a_ticked_box_and_a_moved_note(self, tmp_path):
        from docx import Document
        from docx.oxml import parse_xml
        from docx.oxml.ns import nsdecls

        math = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
        paths = []
        for name, share, box, noted in (("ours", "0.05", "F0A3", 0), ("theirs", "0.09", "F052", 1)):
            doc = Document()
            doc.add_paragraph("The royalty is ")._p.append(
                parse_xml(f'<m:oMath {math}><m:r><m:t>{share}</m:t></m:r></m:oMath>')
            )
            doc.add_paragraph("Exclusive ")._p.append(
                parse_xml(f'<w:r {nsdecls("w")}><w:sym w:font="Wingdings" w:char="{box}"/></w:r>')
            )
            clauses = [doc.add_paragraph("Rent is due monthly."), doc.add_paragraph("Interest is 4%.")]
            clauses[noted]._p.append(parse_xml(f'<w:r {nsdecls("w")}><w:footnoteReference w:id="{noted + 2}"/></w:r>'))
            paths.append(tmp_path / f"{name}.docx")
            doc.save(paths[-1])
        assert run("compare.py", *paths).stdout.splitlines() == [
            "Changed (2)",
            "  The royalty is [-0.05-] {+0.09+}",
            "  Exclusive [-[Wingdings:F0A3]-] {+[Wingdings:F052]+}",
            "Footnote or endnote mark moved, put in or taken out (2)",
            "  Rent is due monthly.",
            "  Interest is 4%.[^]",
        ]


class TestEdit:
    def test_find_replace_keeps_what_shares_a_run_with_the_text(self, tmp_path):
        from docx import Document
        from docx.enum.text import WD_BREAK
        from PIL import Image

        picture, source, out = tmp_path / "logo.png", tmp_path / "source.docx", tmp_path / "out.docx"
        Image.new("RGB", (4, 4)).save(picture)
        doc = Document()
        for paragraph in (doc.sections[0].header.paragraphs[0], doc.add_paragraph()):
            run_ = paragraph.add_run("Acme\tLtd")
            run_.add_picture(str(picture))
            run_.add_break(WD_BREAK.PAGE)
            run_.add_text(" and Acme")
        doc.save(str(source))
        result = run("edit.py", str(source), "--find", "Acme", "--replace", "Zed\tCo", "--output", str(out))
        assert result.stdout.splitlines()[0] == "Replaced: 4"
        edited = Document(str(out))
        for paragraph in (edited.sections[0].header.paragraphs[0], edited.paragraphs[0]):
            assert paragraph.text == "Zed\tCo\tLtd and Zed\tCo"
            assert [etree.QName(part).localname for part in paragraph.runs[0]._r] == [
                "t", "tab", "t", "tab", "t", "drawing", "br", "t", "tab", "t",
            ]

    def test_reports_no_replacements_when_it_saves_nothing(self, sample_docx):
        result = run("edit.py", str(sample_docx), "--find", "first", "--replace", "1st")
        assert (result.returncode, result.stdout) == (1, "")

    def test_appends_paragraph(self, sample_docx, tmp_path):
        pytest.importorskip("docx")
        out = tmp_path / "edited.docx"
        result = run("edit.py", str(sample_docx), "--append", "Appended text.", "--output", str(out))
        assert result.returncode == 0
        from docx import Document
        doc = Document(str(out))
        assert any(p.text == "Appended text." for p in doc.paragraphs)

    def test_find_replace(self, sample_docx, tmp_path):
        pytest.importorskip("docx")
        out = tmp_path / "replaced.docx"
        result = run("edit.py", str(sample_docx), "--find", "first", "--replace", "1st", "--output", str(out))
        assert result.returncode == 0
        from docx import Document
        doc = Document(str(out))
        text = "\n".join(p.text for p in doc.paragraphs)
        assert "1st" in text

    def test_find_replace_across_runs(self, tmp_path):
        from docx import Document

        source = tmp_path / "split-runs.docx"
        out = tmp_path / "replaced.docx"
        doc = Document()
        paragraph = doc.add_paragraph()
        paragraph.add_run("Draft ").bold = True
        paragraph.add_run("Version").italic = True
        doc.save(source)

        result = run(
            "edit.py",
            str(source),
            "--find",
            "Draft Version",
            "--replace",
            "Final Version",
            "--output",
            str(out),
        )

        assert result.returncode == 0
        replaced = Document(out).paragraphs[0]
        assert replaced.text == "Final Version"
        assert replaced.runs[0].bold

    def test_find_that_matches_nothing_saves_nothing(self, sample_docx, tmp_path):
        out = tmp_path / "job" / "out.docx"
        result = run(
            "edit.py", str(sample_docx), "--find", "no such text", "--replace", "x", "--append", "y", "--output", str(out)
        )
        assert result.returncode == 1
        assert "Nothing was saved: no match for 'no such text'." in result.stderr
        assert not out.parent.exists()

    def test_find_replace_reaches_headers_footers_and_merged_cells_once(self, tmp_path):
        from docx import Document

        source, out = tmp_path / "source.docx", tmp_path / "out.docx"
        doc = Document()
        doc.sections[0].header.paragraphs[0].text = "Acme"
        doc.sections[0].footer.paragraphs[0].text = "Acme"
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).merge(table.cell(0, 1)).text = "Acme"
        doc.save(str(source))
        result = run("edit.py", str(source), "--find", "Acme", "--replace", "Acme Corp", "--output", str(out))
        assert result.stdout.splitlines()[0] == "Replaced: 3"
        edited = Document(str(out))
        assert edited.sections[0].header.paragraphs[0].text == "Acme Corp"
        assert edited.sections[0].footer.paragraphs[0].text == "Acme Corp"
        assert edited.tables[0].cell(0, 0).text == "Acme Corp"

    def test_refuses_to_run_with_nothing_to_do(self, sample_docx, tmp_path):
        result = run("edit.py", str(sample_docx), "--output", str(tmp_path / "out.docx"))
        assert result.returncode == 2
        assert "nothing to do" in result.stderr

    def test_find_replace_requires_a_complete_pair(self, tmp_path):
        result = run("edit.py", str(tmp_path / "missing.docx"), "--find", "Draft")

        assert result.returncode == 2
        assert "must be supplied together" in result.stderr


def acme_docx(path: Path) -> Path:
    """Acme once in each place a document can hold text, and once in the text Word fills from the file's properties."""
    from docx import Document
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    scattered_docx(path)
    doc = Document(str(path))
    space = nsdecls("w", "r")
    change = 'w:author="A" w:date="2027-01-01T00:00:00Z"'
    link = doc.part.relate_to("https://example.com/Acme", RT.HYPERLINK, is_external=True)
    paragraph = doc.paragraphs[0]
    paragraph.runs[0].text = "Acme and "
    for inner in (
        f'<w:hyperlink {space} r:id="{link}"><w:r><w:t>Ac</w:t></w:r><w:r><w:t>me site</w:t></w:r></w:hyperlink>',
        f'<w:ins {space} w:id="70" {change}><w:r><w:t xml:space="preserve"> or Acme West</w:t></w:r></w:ins>',
        f'<w:del {space} w:id="71" {change}><w:r><w:delText xml:space="preserve"> or Acme East</w:delText></w:r></w:del>',
        f'<w:sdt {space}><w:sdtPr><w:id w:val="5"/></w:sdtPr><w:sdtContent><w:r><w:t xml:space="preserve"> for Acme</w:t></w:r></w:sdtContent></w:sdt>',
        f'<w:sdt {space}><w:sdtPr><w:id w:val="6"/><w:dataBinding w:xpath="/x" w:storeItemID="{{0}}"/></w:sdtPr>'
        "<w:sdtContent><w:r><w:t>Acme Ltd</w:t></w:r></w:sdtContent></w:sdt>",
    ):
        paragraph._p.append(parse_xml(inner))
    for box in doc.element.body.iter("{*}txbxContent"):
        next(box.iter("{*}t")).text = "Acme in a box"
    doc.sections[0].header.paragraphs[0].text = "Acme lease"
    notes = next(rel.target_part for rel in doc.part.rels.values() if rel.reltype.endswith("/footnotes"))
    notes._blob = notes.blob.replace(b"Counted from", b"Acme counts from")
    doc.add_comment(paragraph.runs, text="Is Acme right?", author="A", initials="A")
    doc.save(str(path))
    return path


LEFT = "1 in text a tracked change deletes; 1 in content controls Word fills from the file's data; 1 in link addresses; 1 in comments"


class TestTextEverywhere:
    def test_edit_replaces_text_wherever_it_stands_and_counts_what_it_left(self, tmp_path):
        source, out = acme_docx(tmp_path / "in.docx"), tmp_path / "out.docx"

        result = run("edit.py", str(source), "--find", "Acme", "--replace", "Borealis", "--output", str(out))

        assert result.returncode == 0, result.stderr
        # The body, the link, the insertion, the content control, the text box, the header and the footnote.
        assert result.stdout.splitlines()[0] == "Replaced: 7"
        said = {part for part in result.stderr.strip().removeprefix("Left 'Acme' as it was: ").rstrip(".").split("; ")}
        assert said == set(LEFT.split("; "))
        lines = run("extract-text.py", str(out)).stdout.splitlines()
        assert lines[0] == "Borealis and Borealis site or Borealis West for BorealisAcme Ltd"
        assert {"[Text box] Borealis in a box", "[Header] Borealis lease", "[^2]: Borealis counts from delivery."} <= set(lines)

    @pytest.mark.parametrize("script", ["edit.py", "redline.py"])
    def test_saves_nothing_when_all_it_found_is_what_it_cannot_change(self, tmp_path, script):
        source, out = acme_docx(tmp_path / "in.docx"), tmp_path / "out.docx"
        edits = tmp_path / "edits.json"
        edits.write_text(json.dumps([{"find": "Acme East", "replace": "Borealis"}]))
        how = ["--find", "Acme East", "--replace", "Borealis"] if script == "edit.py" else ["--author", "R", "--edits", str(edits)]

        result = run(script, str(source), *how, "--output", str(out))

        assert result.returncode == 1
        assert "Left 'Acme East' as it was: 1 in text a tracked change deletes." in result.stderr
        assert not out.exists()

    def test_redline_tracks_changes_wherever_the_text_stands(self, tmp_path):
        source, out = acme_docx(tmp_path / "in.docx"), tmp_path / "out.docx"
        edits = tmp_path / "edits.json"
        edits.write_text(json.dumps([{"find": "Acme", "replace": "Borealis"}]))

        result = run("redline.py", str(source), "--author", "Reviewer", "--edits", str(edits), "--output", str(out))

        assert result.returncode == 0, result.stderr
        assert "edit 1: 7 change(s)" in result.stdout
        assert "edit 1: Left 'Acme' as it was: " in result.stderr
        assert run("redline.py", str(out), "--show", "accept").stdout.splitlines()[0] == (
            "Borealis and Borealis site or Borealis West for BorealisAcme Ltd"
        )
        assert "[^2]: Borealis counts from delivery." in run("extract-text.py", str(out)).stdout
        checked = run("validate.py", str(out), "--original", str(source), "--author", "Reviewer")
        assert checked.returncode == 0, checked.stdout

    def test_an_edit_in_someone_elses_insertion_leaves_it_theirs(self, tmp_path):
        from docx import Document
        from docx.oxml.ns import qn

        redline = load_script("redline")
        doc = Document(str(acme_docx(tmp_path / "in.docx")))
        paragraph = doc.paragraphs[0]
        assert redline.Redline(doc, author="Reviewer").replace(paragraph, "or Acme West", "or Borealis West") == 1

        marks = [
            (el.tag.split("}")[1], el.get(qn("w:author")), "".join(t.text for t in el.iter(qn("w:t"), qn("w:delText"))))
            for el in paragraph._p.iter(qn("w:ins"), qn("w:del"))
        ]
        assert marks == [
            ("ins", "A", " or Acme"),
            ("del", "Reviewer", "Acme"),
            ("ins", "Reviewer", "Borealis"),
            ("ins", "A", " West"),
            ("del", "A", " or Acme East"),
        ]

    def test_deletes_a_paragraph_that_holds_a_link(self, tmp_path):
        from docx import Document

        redline = load_script("redline")
        doc = Document(str(acme_docx(tmp_path / "in.docx")))
        paragraph = doc.paragraphs[0]
        for control in paragraph._p.xpath("./w:sdt"):
            paragraph._p.remove(control)
        original = redline.view_text(doc, "reject")
        redline.Redline(doc, author="Reviewer").delete_paragraph(paragraph)
        assert "Acme" not in redline.view_text(doc, "accept").replace("Acme in a box", "")
        assert redline.view_text(doc, "reject") == original


class TestPreview:
    def test_writes_a_page_holding_the_document_at_its_page_size(self, tmp_path):
        pytest.importorskip("docx")
        from docx import Document

        source = tmp_path / "report.docx"
        doc = Document()
        doc.add_paragraph("Hello")
        doc.save(str(source))
        result = run("preview.py", str(source))
        assert result.returncode == 0, result.stderr
        out = tmp_path / "report.preview.html"
        # python-docx's default section is US Letter, 816 x 1056 px.
        assert json.loads(result.stdout) == {"preview": str(out), "pageSize": [816, 1056]}
        page = out.read_text()
        assert "@page { size: 816px 1056px; margin: 0; }" in page
        assert "@extend-ai/react-docx@0.15.5" in page


def darkline_pdf(path: Path, pages: int, texts: list[tuple[int, str, str, str]] = ()) -> None:
    """A PDF of blank letter pages, each (page, at, text, size) set on it, made with darkline."""
    program = shutil.which("darkline")
    if not program:
        pytest.skip("darkline is not installed")
    subprocess.run([program, "create", "--pages", str(pages), "-o", str(path), "-q"], check=True)
    for page, at, text, size in texts:
        subprocess.run(
            [program, "add-text", str(path), "--in-place", "-q", "-p", str(page), "--at", at, "--text", text, "--size", size],
            check=True,
        )


class TestRenderPages:
    def test_renders_each_printed_page(self, tmp_path):
        pdf = tmp_path / "report.preview.pdf"
        darkline_pdf(pdf, 2)
        result = run("render-pages.py", str(pdf), "--output", str(tmp_path / "pages"))
        assert result.returncode == 0, result.stderr
        assert sorted(p.name for p in (tmp_path / "pages").iterdir()) == ["page-001.png", "page-002.png"]

    def test_refuses_a_preview_printed_before_its_pages_were_laid_out(self, tmp_path):
        pdf = tmp_path / "early.pdf"
        darkline_pdf(pdf, 1, [(1, "48,80", "This preview was printed before its pages were laid out.", "12")])
        result = run("render-pages.py", str(pdf), "--output", str(tmp_path / "pages"))
        assert result.returncode == 1
        assert "printed before its pages were laid out" in result.stderr
        assert not (tmp_path / "pages").exists()

    def test_fails_on_a_page_whose_text_runs_past_its_bottom_margin(self, tmp_path):
        pdf = tmp_path / "overflow.pdf"
        message = "FAIL overflow: page 2: body text runs 0.98 in past the bottom margin, and Word moves it to the next page"
        darkline_pdf(pdf, 2, [(2, "8,770", message, "8")])
        result = run("render-pages.py", str(pdf), "--output", str(tmp_path / "pages"))
        assert result.returncode == 1
        assert sorted(p.name for p in (tmp_path / "pages").iterdir()) == ["page-001.png", "page-002.png"]
        assert result.stdout.splitlines()[-1].startswith(message + " -> ")


def load_script(name: str):
    import importlib.util

    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(SCRIPTS))
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def contract_docx(tmp_path) -> Path:
    pytest.importorskip("docx")
    from docx import Document

    path = tmp_path / "contract.docx"
    doc = Document()
    p = doc.add_paragraph()
    p.add_run("Payment is due within ")
    p.add_run("thirty (30)").bold = True
    p.add_run(" days, Net 30.")
    doc.add_paragraph("The term is one year.")
    doc.add_paragraph("Fees are capped at 1,000 USD in total.")
    doc.add_paragraph("Governing law is Delaware.")
    doc.save(str(path))
    return path


class TestRedline:
    def test_no_file_names_an_author_for_the_agent(self):
        files = [*SCRIPTS.glob("*.py"), SCRIPTS.parent / "SKILL.md", SCRIPTS.parent / "reference.md"]
        assert [f.name for f in files if "Claude" in f.read_text(encoding="utf-8")] == []

    def test_accepted_and_rejected_views_read_right_after_reopening(self, contract_docx, tmp_path):
        from docx import Document

        redline = load_script("redline")
        doc = Document(str(contract_docx))
        rl = redline.Redline(doc, author="Reviewer")
        paragraphs = doc.paragraphs
        assert rl.replace(paragraphs[0], "thirty (30) days", "forty-five (45) days") == 1
        assert rl.replace(paragraphs[0], "Net 30.", "Net 30, in USD.") == 1
        rl.delete_paragraph(paragraphs[1])
        assert rl.replace(paragraphs[2], " in total", "") == 1
        rl.insert_paragraph_after(paragraphs[3], "Disputes go to arbitration.")
        out = tmp_path / "redlined.docx"
        doc.save(str(out))

        reopened = Document(str(out))
        assert redline.view_text(reopened, "accept") == (
            "Payment is due within forty-five (45) days, Net 30, in USD.\n"
            "Fees are capped at 1,000 USD.\n"
            "Governing law is Delaware.\n"
            "Disputes go to arbitration."
        )
        assert redline.view_text(reopened, "reject") == (
            "Payment is due within thirty (30) days, Net 30.\n"
            "The term is one year.\n"
            "Fees are capped at 1,000 USD in total.\n"
            "Governing law is Delaware."
        )

    def test_marks_only_the_changed_words_with_revision_markup_word_reads(self, contract_docx, tmp_path):
        from docx import Document
        from docx.oxml.ns import qn

        redline = load_script("redline")
        doc = Document(str(contract_docx))
        rl = redline.Redline(doc, author="Reviewer")
        rl.replace(doc.paragraphs[2], "1,000 USD", "5,000 USD")
        rl.delete_paragraph(doc.paragraphs[1])
        body = doc.element.body
        deleted = [t.text for d in body.iter(qn("w:del")) for t in d.iter(qn("w:delText"))]
        inserted = [t.text for i in body.iter(qn("w:ins")) for t in i.iter(qn("w:t"))]
        assert deleted == ["The term is one year.", "1,000"]
        assert inserted == ["5,000"]
        assert not [t for d in body.iter(qn("w:del")) for t in d.iter(qn("w:t"))]
        revisions = [el for el in body.iter() if el.tag in redline.REVISION_TAGS]
        assert all(el.get(qn("w:author")) == "Reviewer" and el.get(qn("w:date")) for el in revisions)
        assert len({el.get(qn("w:id")) for el in revisions}) == len(revisions)
        mark = doc.paragraphs[1]._p.pPr.find(qn("w:rPr"))
        assert mark[0].tag == qn("w:del")

    def test_cli_saves_nothing_when_an_edit_matches_nothing(self, contract_docx, tmp_path):
        edits = tmp_path / "edits.json"
        edits.write_text(json.dumps([{"find": "one year", "replace": "two years"}, {"find": "no such clause", "replace": "x"}]))
        out = tmp_path / "out.docx"
        result = run("redline.py", str(contract_docx), "--author", "Reviewer", "--edits", str(edits), "--output", str(out))
        assert result.returncode == 1
        assert 'FAIL edit 2: no match for {"find": "no such clause", "replace": "x"}' in result.stdout
        assert not out.exists()

    def test_comment_anchors_to_exactly_the_isolated_phrase(self, contract_docx, tmp_path):
        from docx import Document
        from docx.oxml.ns import qn

        redline = load_script("redline")
        doc = Document(str(contract_docx))
        runs = redline.Redline(doc, author="Reviewer").isolate(doc.paragraphs[2], "1,000 USD")
        doc.add_comment(runs, text="This cap is too low.", author="Reviewer", initials="RV")
        out = tmp_path / "commented.docx"
        doc.save(str(out))

        reopened = Document(str(out))
        (comment,) = list(reopened.comments)
        assert (comment.author, comment.initials, comment.text) == ("Reviewer", "RV", "This cap is too low.")
        p = reopened.paragraphs[2]._p
        start = p.find(qn("w:commentRangeStart"))
        end = p.find(qn("w:commentRangeEnd"))
        inside = p[p.index(start) + 1 : p.index(end)]
        assert "".join(t.text for r in inside for t in r.iter(qn("w:t"))) == "1,000 USD"
        assert reopened.paragraphs[2].text == "Fees are capped at 1,000 USD in total."


    @pytest.mark.parametrize("insert_first", [False, True])
    def test_inserts_beside_a_paragraph_deleted_before_a_table(self, tmp_path, insert_first):
        from docx import Document

        redline = load_script("redline")
        source, out = tmp_path / "in.docx", tmp_path / "out.docx"
        doc = Document()
        kept, dropped = doc.add_paragraph("Kept."), doc.add_paragraph("Dropped.")
        doc.add_table(rows=1, cols=1).cell(0, 0).text = "Cell"
        doc.save(str(source))
        rl = redline.Redline(doc, author="Reviewer")
        steps = [lambda: rl.delete_paragraph(dropped), lambda: rl.insert_paragraph_after(kept, "New.")]
        for step in reversed(steps) if insert_first else steps:
            step()
        doc.save(str(out))

        assert redline.view_text(doc, "accept").splitlines() == ["Kept.", "New.", "Cell"]
        assert redline.view_text(doc, "reject").splitlines() == ["Kept.", "Dropped.", "Cell"]
        checked = run("validate.py", str(out), "--original", str(source), "--author", "Reviewer")
        assert checked.returncode == 0, checked.stdout

    @pytest.mark.parametrize("order", [(1, 2), (2, 1)])
    def test_deletes_every_paragraph_it_is_given_before_a_table(self, tmp_path, order):
        from docx import Document

        redline = load_script("redline")
        source, out = tmp_path / "in.docx", tmp_path / "out.docx"
        doc = Document()
        paragraphs = [doc.add_paragraph(text) for text in ("Kept.", "One.", "Two.")]
        doc.add_table(rows=1, cols=1).cell(0, 0).text = "Cell"
        doc.save(str(source))
        rl = redline.Redline(doc, author="Reviewer")
        for i in order:
            rl.delete_paragraph(paragraphs[i])
        doc.save(str(out))

        assert redline.view_text(doc, "accept").splitlines() == ["Kept.", "Cell"]
        assert redline.view_text(doc, "reject").splitlines() == ["Kept.", "One.", "Two.", "Cell"]
        assert run("validate.py", str(out), "--original", str(source), "--author", "Reviewer").returncode == 0


class TestValidate:
    @staticmethod
    def table_document(path, columns_too):
        from docx import Document
        from docx.shared import Inches

        doc = Document()
        table = doc.add_table(rows=2, cols=3)
        table.autofit = False
        widths = [Inches(4), Inches(1), Inches(1)]
        for row in table.rows:
            for cell, width in zip(row.cells, widths):
                cell.width = width
        if columns_too:
            for column, width in zip(table.columns, widths):
                column.width = width
        table.cell(0, 0).merge(table.cell(0, 1)).text = "Cost"
        doc.save(str(path))
        return doc

    def test_rejects_cells_wider_than_their_columns(self, tmp_path):
        out = tmp_path / "table.docx"
        self.table_document(out, columns_too=False)

        result = run("validate.py", str(out))

        assert result.returncode == 1
        assert "the table starting 'Cost' has cells 5.00, 1.00 in wide in columns 4.00, 2.00 in wide" in result.stdout

    def test_accepts_cells_that_match_their_columns(self, tmp_path):
        out = tmp_path / "table.docx"
        self.table_document(out, columns_too=True)

        assert run("validate.py", str(out)).returncode == 0

    def test_leaves_table_widths_the_original_had(self, tmp_path):
        original, edited = tmp_path / "original.docx", tmp_path / "edited.docx"
        doc = self.table_document(original, columns_too=False)
        doc.tables[0].cell(0, 0).text = "Price"
        doc.save(str(edited))

        assert run("validate.py", str(edited), "--original", str(original)).returncode == 0

    def test_passes_a_new_redlined_and_commented_document(self, contract_docx, tmp_path):
        from docx import Document

        redline = load_script("redline")
        doc = Document(str(contract_docx))
        rl = redline.Redline(doc, author="Reviewer")
        rl.replace(doc.paragraphs[0], "thirty (30)", "sixty (60)")
        rl.delete_paragraph(doc.paragraphs[1])
        rl.insert_paragraph_after(doc.paragraphs[3], "New clause.")
        doc.add_comment(rl.isolate(doc.paragraphs[2], "Fees"), text="Why?", author="Reviewer", initials="RV")
        out = tmp_path / "redlined.docx"
        doc.save(str(out))
        assert run("validate.py", str(contract_docx)).returncode == 0
        result = run("validate.py", str(out), "--original", str(contract_docx), "--author", "Reviewer")
        assert result.returncode == 0, result.stdout
        assert result.stdout.startswith("OK ")

    def test_flags_an_edit_made_without_tracking(self, contract_docx, tmp_path):
        from docx import Document

        redline = load_script("redline")
        doc = Document(str(contract_docx))
        redline.Redline(doc, author="Reviewer").replace(doc.paragraphs[0], "thirty (30)", "sixty (60)")
        doc.paragraphs[3].runs[0].text = "Governing law is New York."
        out = tmp_path / "sneaky.docx"
        doc.save(str(out))
        result = run("validate.py", str(out), "--original", str(contract_docx), "--author", "Reviewer")
        assert result.returncode == 1
        assert result.stdout.splitlines() == [
            "FAIL word/document.xml: text differs from the original once this edit's tracked changes are rejected:",
            "  -Governing law is Delaware.",
            "  +Governing law is New York.",
        ]

    def test_flags_bad_markup_but_not_errors_the_original_already_had(self, contract_docx, tmp_path):
        import zipfile

        def rewrite(src, dst, change):
            with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
                for item in zin.infolist():
                    data = zin.read(item.filename)
                    if item.filename == "word/document.xml":
                        data = change(data.decode()).encode()
                    zout.writestr(item, data)

        original = tmp_path / "original.docx"
        rewrite(contract_docx, original, lambda x: x.replace("<w:body>", "<w:body><w:bogus/>", 1))
        edited = tmp_path / "edited.docx"
        rewrite(
            original,
            edited,
            lambda x: x.replace(
                "<w:r><w:t>The term is one year.</w:t></w:r>",
                '<w:del w:id="9" w:author="A" w:date="2026-01-01T00:00:00Z"><w:r><w:t>The term is one year.</w:t></w:r></w:del>',
            ),
        )
        alone = run("validate.py", str(original))
        assert alone.returncode == 1 and "bogus" in alone.stdout
        result = run("validate.py", str(edited), "--original", str(original))
        assert result.returncode == 1
        assert "bogus" not in result.stdout
        assert "<w:t> inside <w:del>; deleted text must be <w:delText>: 'The term is one year.'" in result.stdout
