"""Tests for powerpoint skill Python scripts."""

import importlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parent.parent / "scripts"
LOOK = ("--fonts", "Georgia", "Verdana", "--text", "23302B", "--background", "FBFAF6", "--accents", "B4532A", "2F6F62")
DARK_LOOK = ("--fonts", "Georgia", "Verdana", "--text", "F4EFE6", "--background", "14231F", "--accents", "E9A23B")


def run(script: str, *args: str, **options) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
        **options,
    )


@pytest.fixture(scope="session")
def sample_pptx(tmp_path_factory) -> Path:
    pytest.importorskip("pptx")
    from pptx import Presentation
    from pptx.util import Inches

    path = tmp_path_factory.mktemp("pptx") / "sample.pptx"
    prs = Presentation()
    layout = prs.slide_layouts[0]
    slide = prs.slides.add_slide(layout)
    slide.shapes.title.text = "Test Presentation"
    slide.placeholders[1].text = "Subtitle text"

    layout2 = prs.slide_layouts[1]
    slide2 = prs.slides.add_slide(layout2)
    slide2.shapes.title.text = "Slide Two"
    slide2.placeholders[1].text = "Content here"

    prs.save(str(path))
    return path


class TestExtractText:
    def test_extracts_slide_text(self, sample_pptx):
        result = run("extract-text.py", str(sample_pptx))
        assert result.returncode == 0
        assert "Test Presentation" in result.stdout
        assert "Slide Two" in result.stdout

    def test_json_output(self, sample_pptx):
        result = run("extract-text.py", str(sample_pptx), "--json")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["slideCount"] == 2
        assert any("Test Presentation" in t for t in data["slides"][0]["texts"])

    def test_reads_groups_and_tables(self, tmp_path):
        result = run("extract-text.py", str(grouped_deck(tmp_path / "grouped.pptx")))
        assert "Draft in a group" in result.stdout
        assert "Draft in a cell" in result.stdout


def grouped_deck(path: Path) -> Path:
    from pptx import Presentation

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    outer = slide.shapes.add_group_shape()
    inner = outer.shapes.add_group_shape()
    inner.shapes.add_textbox(0, 0, 100, 100).text_frame.text = "Draft in a group"
    slide.shapes.add_table(1, 1, 0, 0, 100, 100).table.cell(0, 0).text = "Draft in a cell"
    prs.save(path)
    return path


def deck_with_everything(path: Path) -> Path:
    """Two slides that say Acme in each place a deck can hold text, and once in a layout no slide uses."""
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.opc.constants import RELATIONSHIP_TYPE as RT
    from pptx.opc.package import Part
    from pptx.opc.packuri import PackURI
    from pptx.util import Inches

    prs = Presentation()
    first, second = (prs.slides.add_slide(prs.slide_layouts[i]) for i in (5, 6))
    first.shapes.title.text = "Acme plan"
    first.notes_slide.notes_text_frame.text = "Thank Acme first"
    data = CategoryChartData()
    data.categories = ["Acme East", "Acme West"]
    data.add_series("Acme sales", (1, 2))
    chart = first.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, 0, 0, Inches(4), Inches(3), data).chart
    chart.has_title = True
    chart.chart_title.text_frame.text = "Acme by region"

    a = "http://schemas.openxmlformats.org/drawingml/2006/main"
    for name, kind, reltype in (
        ("data1", "dgm", RT.DIAGRAM_DATA),
        ("drawing1", "dsp", "http://schemas.microsoft.com/office/2007/relationships/diagramDrawing"),
    ):
        xml = f'<{kind}:x xmlns:{kind}="urn:{kind}" xmlns:a="{a}"><a:p><a:r><a:t>Ac</a:t></a:r><a:r><a:t>me step</a:t></a:r></a:p></{kind}:x>'
        second.part.relate_to(Part(PackURI(f"/ppt/diagrams/{name}.xml"), "application/xml", prs.part.package, xml.encode()), reltype)

    def footer(shapes_of, text):
        """A text box in a layout or master, copied from a slide since python-pptx adds none there."""
        box = second.shapes.add_textbox(0, 0, Inches(4), Inches(1))
        box.text_frame.text = text
        shapes_of.shapes._spTree.append(box._element)

    footer(prs.slide_master, "Acme confidential")
    footer(prs.slide_layouts[6], "Acme 2027")
    footer(prs.slide_layouts[0], "Acme cover")
    prs.save(path)
    return path


class TestTextEverywhere:
    def test_extracts_notes_charts_smartart_and_the_text_layouts_show(self, tmp_path):
        source = deck_with_everything(tmp_path / "deck.pptx")

        said = run("extract-text.py", str(source)).stdout

        assert said == (
            "\n--- Slide 1 ---\nAcme plan\n[Chart]\nAcme by region\nAcme sales\nAcme East\nAcme West\n[Notes]\nThank Acme first\n"
            "\n--- Slide 2 ---\n[SmartArt]\nAcme step\n"
            "\n--- From the master, on slides 1-2 ---\nAcme confidential\n"
            "\n--- From the layout, on slide 2 ---\nAcme 2027\n"
        )
        [first, second] = json.loads(run("extract-text.py", str(source), "--json").stdout)["slides"]
        assert first["notes"] == ["Thank Acme first"]
        assert second["smartArt"] == ["Acme step"]

    def test_replaces_text_everywhere_it_shows(self, tmp_path):
        import io
        import zipfile

        source = deck_with_everything(tmp_path / "deck.pptx")
        out = tmp_path / "out.pptx"

        result = run("replace.py", str(source), str(out), "--find", "Acme", "--replace", "Borealis")

        assert result.returncode == 0, result.stderr
        assert (
            "Replaced 12 occurrence(s): 1 in slides, 4 in charts, 3 in chart data, 1 in notes, 1 in SmartArt, "
            "1 in masters on slides 1-2, 1 in layouts on slide 2" in result.stdout
        )
        assert result.stderr == """Left 'Acme' as it was: 1 in the layout "Title Slide", in text no slide shows.\n"""
        said = run("extract-text.py", str(out)).stdout
        assert "Acme" not in said and "Borealis step" in said and "Borealis confidential" in said
        with zipfile.ZipFile(out) as deck:
            assert b"Borealis" in deck.read("ppt/diagrams/drawing1.xml")
            [workbook] = [name for name in deck.namelist() if name.endswith(".xlsx")]
            with zipfile.ZipFile(io.BytesIO(deck.read(workbook))) as book:
                cells = book.read("xl/sharedStrings.xml").decode()
        assert "Borealis sales" in cells and "Acme" not in cells
        assert run("validate.py", str(out), "--original", str(source)).returncode == 0

    def test_says_what_it_left_and_saves_nothing_when_that_is_all(self, tmp_path):
        from pptx import Presentation

        source = tmp_path / "deck.pptx"
        prs = Presentation()
        prs.core_properties.title = "Acme deck"
        box = prs.slides.add_slide(prs.slide_layouts[6]).shapes.add_textbox(0, 0, 100, 100)
        box._element.nvSpPr.cNvPr.set("descr", "The Acme logo")
        prs.save(source)
        out = tmp_path / "out.pptx"

        result = run("replace.py", str(source), str(out), "--find", "Acme", "--replace", "Borealis")

        assert result.returncode == 1
        assert "1 in alt text" in result.stderr and "1 in the file's properties" in result.stderr
        assert not out.exists()

    def test_renames_a_table_heading_with_its_cell_and_names_data_it_cannot_read(self, tmp_path):
        import io
        import zipfile

        from pptx import Presentation

        source = deck_with_everything(tmp_path / "deck.pptx")
        prs = Presentation(source)
        chart = next(shape for shape in prs.slides[0].shapes if shape.has_chart).chart.part
        book = chart.chart_workbook.xlsx_part
        main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        table = io.BytesIO(book.blob)
        with zipfile.ZipFile(table, "a") as packed:
            packed.writestr("xl/tables/table1.xml", f'<table xmlns="{main}"><tableColumns><tableColumn id="1" name="Acme sales"/></tableColumns></table>')
        book._blob = table.getvalue()
        prs.save(source)
        out = tmp_path / "out.pptx"

        assert run("replace.py", str(source), str(out), "--find", "Acme", "--replace", "Borealis").returncode == 0

        prs = Presentation(out)
        book = next(shape for shape in prs.slides[0].shapes if shape.has_chart).chart.part.chart_workbook.xlsx_part
        with zipfile.ZipFile(io.BytesIO(book.blob)) as packed:
            assert b'name="Borealis sales"' in packed.read("xl/tables/table1.xml")
        book._blob = b"an older kind of workbook"
        prs.save(source)
        for script, args in (("extract-text.py", []), ("replace.py", [str(out), "--find", "Borealis", "--replace", "Acme"])):
            assert "the data behind a chart on slide 1, which is not an .xlsx workbook" in run(script, str(source), *args).stderr


class TestCreate:
    def test_creates_from_json_string(self, tmp_path):
        pytest.importorskip("pptx")
        out = tmp_path / "deck.pptx"
        slides = json.dumps([
            {"layout": "title", "title": "Hello", "content": "World"},
            {"layout": "content", "title": "Points", "content": "- First\n- Second"},
        ])
        result = run("create.py", "--content", slides, "--output", str(out))
        assert result.returncode == 0
        assert out.exists()
        from pptx import Presentation
        prs = Presentation(str(out))
        assert len(prs.slides) == 2

    def test_creates_from_file(self, tmp_path):
        pytest.importorskip("pptx")
        slides_file = tmp_path / "slides.json"
        slides_file.write_text(json.dumps([
            {"title": "Slide 1", "content": "Body"},
        ]))
        out = tmp_path / "from_file.pptx"
        result = run("create.py", "--input", str(slides_file), "--output", str(out))
        assert result.returncode == 0
        assert out.exists()

    def test_rejects_unsupported_layout(self, tmp_path):
        out = tmp_path / "unsupported-layout.pptx"
        slides = json.dumps([{"layout": "two-col", "title": "Unsupported"}])

        result = run("create.py", "--content", slides, "--output", str(out))

        assert result.returncode != 0
        assert "Unsupported layout" in result.stderr

    def test_dashes_become_bullets_and_other_lines_do_not(self, tmp_path):
        from pptx import Presentation

        out = tmp_path / "deck.pptx"
        slides = json.dumps([{"title": "Points", "content": "Intro\n- First\n• Second"}, {"title": "Alone"}])
        assert run("create.py", "--content", slides, "--output", str(out)).returncode == 0
        first, second = Presentation(out).slides
        paragraphs = first.placeholders[1].text_frame.paragraphs
        assert [(p.text, p.level, p._p.find(".//{*}buNone") is not None) for p in paragraphs] == [
            ("Intro", 0, True), ("First", 0, False), ("Second", 0, False)
        ]
        # No empty body placeholder, which PowerPoint would show as a prompt.
        assert [shape.name for shape in second.placeholders] == ["Title 1"]

    @pytest.mark.parametrize(("text", "background", "reversed_openers"), [("1F2A44", "FFFFFF", True), ("F5F5F5", "111827", False)])
    def test_opens_a_light_deck_on_a_dark_slide(self, tmp_path, text, background, reversed_openers):
        from pptx import Presentation

        out = tmp_path / "start.pptx"
        look = ["--fonts", "Georgia", "Arial", "--text", text, "--background", background, "--accents", "0F766E"]
        result = run("create.py", "--output", str(out), *look)
        assert result.returncode == 0, result.stderr
        assert ("takes BACKGROUND_1" in result.stdout) == reversed_openers
        assert run("validate.py", str(out)).returncode == 0
        for layout in Presentation(out).slide_layouts:
            fill = layout.element.find("{*}cSld/{*}bg/{*}bgPr/{*}solidFill/{*}schemeClr")
            assert (fill is not None) == (reversed_openers and layout.name in {"Title Slide", "Section Header"}), layout.name
            if fill is None:
                continue
            assert fill.get("val") == "tx1"
            slots = [s.element.find(".//{*}lvl1pPr/{*}defRPr/{*}solidFill/{*}schemeClr").get("val") for s in layout.placeholders if s.placeholder_format.idx < 10]
            assert slots == ["bg1", "bg2"]

    def test_fits_every_layout_to_a_wide_slide(self, tmp_path):
        from pptx import Presentation
        from pptx.util import Inches

        out = tmp_path / "made" / "start.pptx"
        result = run("create.py", "--output", str(out), *LOOK)
        assert result.returncode == 0, result.stderr
        assert "Title Only: 0 Title (0.67, 0.50, 12.00, 1.15)" in result.stdout
        prs = Presentation(out)
        assert (prs.slide_width, prs.slide_height) == (12192000, 6858000)
        for layout in prs.slide_layouts:
            boxes = [(s.left, s.left + s.width, s.top + s.height) for s in layout.placeholders]
            assert min(left for left, _, _ in boxes) >= Inches(0.5), layout.name
            assert Inches(12.6) < max(right for _, right, _ in boxes) <= Inches(12.84), layout.name
            assert max(bottom for _, _, bottom in boxes) <= prs.slide_height, layout.name
        # The preview's renderer matches a layout's placeholder to the master's by idx alone, whatever its type.
        footers = {int(ph.get("idx")) for ph in prs.slide_master.element.iter("{*}ph") if ph.get("type") in {"dt", "ftr", "sldNum"}}
        assert len(footers) == 3
        assert not footers & {s.placeholder_format.idx for layout in prs.slide_layouts for s in layout.placeholders}
        assert run("validate.py", str(out)).returncode == 0

    def test_puts_the_look_in_the_theme(self, tmp_path):
        from pptx import Presentation

        def theme(*look):
            out = tmp_path / "start.pptx"
            assert run("create.py", "--output", str(out), *look).returncode == 0
            xml = next(data for name, data in package_parts(out).items() if name.startswith("ppt/theme/")).decode()
            colors = dict(re.findall(r"<a:(dk1|lt1|dk2|lt2|accent\d)><a:srgbClr val=\"(\w+)\"", xml))
            return colors, re.findall(r"<a:latin typeface=\"([^\"]+)\"", xml), xml, Presentation(out)

        colors, fonts, xml, _ = theme(*LOOK)
        assert fonts == ["Georgia", "Verdana"]
        assert (colors["dk1"], colors["lt1"], colors["accent1"], colors["accent2"]) == ("23302B", "FBFAF6", "B4532A", "2F6F62")
        assert len({colors[f"accent{i}"] for i in range(1, 7)}) == 6
        assert "outerShdw" not in xml

        # A dark deck keeps its dark color in the dark slot and swaps the master's mapping.
        colors, _, _, prs = theme(*DARK_LOOK)
        assert (colors["dk1"], colors["lt1"]) == ("14231F", "F4EFE6")
        mapping = prs.slide_master.element.find("{*}clrMap")
        assert (mapping.get("bg1"), mapping.get("tx1")) == ("dk1", "lt1")

    @pytest.mark.parametrize("look", [LOOK, DARK_LOOK, (*LOOK[:7], "--accents", "F2D22E")], ids=["light", "dark", "pale accent"])
    def test_its_layouts_text_can_be_read(self, tmp_path, look):
        """Every placeholder filled on every layout: no faint text, and all of it inside the margins."""
        from pptx import Presentation

        start = tmp_path / "start.pptx"
        assert run("create.py", "--output", str(start), *look).returncode == 0
        prs = Presentation(start)
        names = [layout.name for layout in prs.slide_layouts]
        assert names[-2:] == ["Chart and Takeaway", "Closing"]
        assert prs.slide_master.element.find(".//{*}titleStyle/{*}lvl1pPr/{*}defRPr").get("b") == "1"
        for layout in prs.slide_layouts:
            slide = prs.slides.add_slide(layout)
            for shape in slide.placeholders:
                shape.text_frame.text = "Rides"
        out = tmp_path / "filled.pptx"
        prs.save(out)
        result = run("validate.py", str(out))
        assert result.returncode == 0, result.stdout
        assert not [line for line in result.stdout.splitlines() if " contrast " in line or "edge" in line or "side" in line or " pt; " in line]

    @pytest.mark.parametrize(
        "args, message",
        [((), "an empty deck needs its look"), (LOOK[:5], "the look also needs --background, --accents"),
         ((*LOOK, "--muted", "gray"), "not a six-digit hex color"),
         ((*LOOK, "--muted", "B0B0B0"), "--muted B0B0B0 has a contrast of 2.1:1"),
         ((*LOOK, *["2F6F62"] * 4), "at most five colors")],
    )
    def test_refuses_a_deck_without_a_whole_look(self, tmp_path, args, message):
        out = tmp_path / "start.pptx"
        result = run("create.py", "--output", str(out), *args)
        assert result.returncode != 0
        assert message in result.stderr
        assert not out.exists()


def skill_recipe() -> str:
    """The Python block of SKILL.md, a build script."""
    (block,) = re.findall(r"```python\n(.*?)```", (SCRIPTS.parent / "SKILL.md").read_text(encoding="utf-8"), re.S)
    return block


COLORS = {
    "light": {"text": "1B2A41", "background": "FFFFFF", "accents": ["0B6E6E"]},
    "dark": {"text": "EDEFF2", "background": "14181F", "accents": ["58C4A3"]},
}


class TestCompose:
    @pytest.mark.parametrize("look", COLORS.values(), ids=COLORS)
    def test_the_skills_own_recipe_builds_a_deck(self, tmp_path, look):
        from pptx import Presentation
        from pptx.enum.dml import MSO_THEME_COLOR

        recipe = skill_recipe().replace("<typeface>", "Verdana").replace("<job>", "job")
        for color in (look["text"], look["background"], *look["accents"]):
            recipe = recipe.replace("<RRGGBB>", color, 1)
        (tmp_path / "build.py").write_text(recipe, encoding="utf-8")
        built = subprocess.run([sys.executable, "build.py", str(SCRIPTS)], cwd=tmp_path, capture_output=True, text=True)
        assert built.returncode == 0, built.stderr

        deck = tmp_path / "job" / "deck.pptx"
        checked = run("validate.py", str(deck))
        assert checked.returncode == 0, checked.stdout
        # The recipe passes the look checks it is held to.
        assert checked.stdout.splitlines() == [f"{deck}: valid"]
        prs = Presentation(deck)
        first, results, sales, costs, points, closing = prs.slides
        # The titles say nothing of their own look, so the master's holds.
        assert all(slide.shapes.title.element.find(".//{*}rPr") is None for slide in prs.slides)
        for shape in (shape for slide in prs.slides for shape in slide.shapes):
            assert shape.left >= 0 and shape.left + shape.width <= prs.slide_width
            assert shape.top >= 0 and shape.top + shape.height <= prs.slide_height
        numbered = [any(shape.name.startswith("Slide Number") for shape in slide.shapes) for slide in prs.slides]
        assert numbered == [False, True, True, True, True, False]
        assert sales.has_notes_slide

        cards = [shape for shape in results.shapes if shape.name.startswith("Figure: ")]
        assert [card.fill.fore_color.theme_color for card in cards] == [
            MSO_THEME_COLOR.TEXT_1, MSO_THEME_COLOR.BACKGROUND_2, MSO_THEME_COLOR.BACKGROUND_2
        ]
        chart = next(shape.chart for shape in sales.shapes if shape.has_chart)
        assert chart.chart_title.text_frame.text == "Sales by quarter"
        assert chart.plots[0].has_data_labels
        series = chart.plots[0].series[0]
        assert series.format.fill.fore_color.theme_color == MSO_THEME_COLOR.ACCENT_6
        assert series.points[3].format.fill.fore_color.theme_color == MSO_THEME_COLOR.ACCENT_1
        mapping = chart._chartSpace.find("{*}clrMapOvr")
        assert dict(mapping.attrib) == dict(prs.slide_master.element.find("{*}clrMap").attrib)
        table = next(shape.table for shape in costs.shapes if shape.has_table)
        assert sum(column.width for column in table.columns) <= prs.slide_width
        assert [table.cell(2, 0).text_frame.paragraphs[0].runs[0].font.color.theme_color, table.cell(1, 0).text_frame.paragraphs[0].runs[0].font.color.theme_color] == [
            MSO_THEME_COLOR.ACCENT_1, MSO_THEME_COLOR.TEXT_1
        ]
        assert [p.level for p in closing.placeholders[14].text_frame.paragraphs] == [0, 1, 0, 1, 0, 1]

    @pytest.fixture
    def compose(self, monkeypatch):
        monkeypatch.syspath_prepend(str(SCRIPTS))
        return importlib.import_module("compose")

    @pytest.mark.parametrize(("figures", "size"), [
        ([("4", "stations"), ("12,280", "rides")], 54),
        ([("$2.59", "at Harlan School"), ("$1.57 to $1.67", "at the others"), ("1,605", "rides")], 26),
    ], ids=["short", "a range"])
    def test_figures_share_a_size_the_longest_fits_on_one_line(self, compose, figures, size):
        deck = compose.new_deck(heading="Verdana", body="Verdana", **COLORS["light"])
        slide = compose.add_slide(deck, "Title Only", "Harlan School costs the most per ride")
        compose.add_figures(slide, figures, "Its upkeep is close to the Library's.\nIt had fewer rides.")
        *cards, meaning = [shape for shape in slide.shapes if shape != slide.shapes.title and not shape.is_placeholder]
        assert {card.text_frame.paragraphs[0].runs[0].font.size.pt for card in cards} == {size}
        assert [paragraph.text for paragraph in meaning.text_frame.paragraphs] == ["Its upkeep is close to the Library's.", "It had fewer rides."]

    @pytest.mark.parametrize("count", [2, 4, 6])
    def test_points_fill_the_slide_between_title_and_number(self, compose, count):
        deck = compose.new_deck(heading="Arial", body="Arial", **COLORS["light"])
        slide = compose.add_slide(deck, "Title Only", "What to pack")
        table = compose.add_points(slide, [("For the shop", "Up to $10")] * count)
        bottom = 1.75 + sum(row.height for row in table.rows) / 914400
        assert 4.7 <= bottom <= 6.6
        lead, detail = table.rows[0].cells
        assert [cell.text_frame.paragraphs[0].runs[0].font.bold for cell in (lead, detail)] == [True, False]
        with pytest.raises(ValueError, match="two to six points"):
            compose.add_points(slide, [("For the shop", "Up to $10")] * 7)
        with pytest.raises(ValueError, match="'The other three: .* is too long to lead a point"):
            compose.add_points(slide, [("Harlan School", "$2.59 per ride"), ("The other three: $1.57 to $1.67 per ride", "Depot Plaza, River Park and Library")])

    def test_labels_a_line_only_where_it_runs_clear(self, compose):
        from pptx.enum.chart import XL_CHART_TYPE

        deck = compose.new_deck(heading="Arial", body="Arial", **COLORS["light"])
        slide = compose.add_slide(deck, "Chart and Takeaway", "Rides peaked in July")
        chart = compose.add_bars(slide, "Rides", ["May", "June", "July", "August"], (1640, 2215, 2680, 1975), highlight="July",
                                 kind=XL_CHART_TYPE.LINE_MARKERS, number_format='#,##0" rides"')
        labels = chart._chartSpace.findall(".//{*}dLbl")
        assert [[label.find(f"{{*}}{tag}").get("val") for tag in ("idx", "dLblPos", "showVal")] for label in labels] == [
            ["0", "b", "1"], ["2", "t", "1"], ["3", "b", "1"]
        ]
        assert {label.find("{*}numFmt").get("formatCode") for label in labels} == {'#,##0" rides"'}

    def test_draws_a_loss_below_zero(self, compose):
        deck = compose.new_deck(heading="Arial", body="Arial", **COLORS["light"])
        slide = compose.add_slide(deck, "Chart and Takeaway", "Profit came back in Q3", {14: "Two quarters lost money"})
        chart = compose.add_bars(slide, "Profit", ["Q1", "Q2", "Q3"], [-0.6, -0.2, 0.3], number_format="0.0")
        assert chart.value_axis.minimum_scale is None
        assert chart.plots[0].series[0].invert_if_negative is False
        ids = [shape.shape_id for shape in slide.shapes]
        assert len(ids) == len(set(ids))

    @pytest.mark.parametrize("kind", ["COLUMN_CLUSTERED", "PIE"])
    def test_gives_a_chart_of_your_own_the_deck_s_colors(self, compose, kind):
        from pptx.chart.data import ChartData
        from pptx.enum.chart import XL_CHART_TYPE
        from pptx.enum.dml import MSO_THEME_COLOR

        deck = compose.new_deck(heading="Arial", body="Arial", **COLORS["dark"])
        slide = compose.add_slide(deck, "Title Only", "East grew")
        data = ChartData()
        data.categories = ["Q1", "Q2"]
        data.add_series("East", (3, 4))
        chart = slide.shapes.add_chart(XL_CHART_TYPE[kind], 0, 0, 5000000, 4000000, data).chart
        chart.has_legend = True
        compose.match_deck(slide, chart)
        assert chart.font.color.theme_color == chart.legend.font.color.theme_color == MSO_THEME_COLOR.TEXT_2
        assert len(chart._chartSpace.xpath("c:clrMapOvr")) == 1

    def test_fits_a_picture_undistorted_with_alt_text(self, compose, tmp_path):
        from PIL import Image

        photo = tmp_path / "a photo.png"
        Image.new("RGB", (400, 300), "teal").save(photo)
        deck = compose.new_deck(heading="Arial", body="Arial", **COLORS["light"])
        slide = compose.add_slide(deck, "Title Only", "The pilot store opened in May")
        picture = compose.add_picture(slide, photo, "Customers at the counter", 0.67, 1.75, 7.9, 4.95)
        assert abs(picture.width / picture.height - 4 / 3) < 0.01
        assert picture._element.nvPicPr.cNvPr.get("descr") == "Customers at the counter"

    def test_takes_off_placeholders_left_empty(self, compose, tmp_path):
        from pptx import Presentation

        deck = compose.new_deck(heading="Arial", body="Arial", **COLORS["light"])
        compose.add_slide(deck, "Two Content", "Two points", {1: "One"})
        compose.save_deck(deck, tmp_path / "new" / "deck.pptx")
        (slide,) = Presentation(tmp_path / "new" / "deck.pptx").slides
        assert [holder.text_frame.text for holder in slide.placeholders] == ["Two points", "One", "‹#›"]

    @pytest.mark.parametrize(("rows", "total", "problem"), [
        ([("", "Loans"), ("March", "1,204"), ("April", "790"), ("Total", "1,994")], {1}, None),
        ([("", "Loans"), ("March", "1,204"), ("April", "790"), ("Total", "2,994")], {1}, 'the total of "Loans" says 2,994, and its rows add up to 1,994'),
        ([("", "Net"), ("Sales", "$1.5M"), ("Refunds", "($0.2M)"), ("Total", "$1.3M")], {1}, None),
        ([("", "Rides", "Per ride"), ("A", "2", "$3"), ("B", "4", "$1"), ("All", "6", "$1.67")], {1}, None),
        ([("", "Rides"), ("A", "none yet"), ("Total", "0")], {1}, '"Rides" has a cell that is not a number, so it has no total'),
    ], ids=["adds up", "does not", "negative", "a rate left out", "words"])
    def test_a_total_that_is_wrong_stops_the_script(self, compose, rows, total, problem):
        deck = compose.new_deck(heading="Arial", body="Arial", **COLORS["light"])
        slide = compose.add_slide(deck, "Title Only", "Loans")
        widths = [1] * len(rows[0])
        if problem is None:
            compose.add_table(slide, rows, widths, total=total)
        else:
            with pytest.raises(ValueError, match=re.escape(problem)):
                compose.add_table(slide, rows, widths, total=total)

    def test_says_what_it_cannot_place(self, compose):
        deck = compose.new_deck(heading="Arial", body="Arial", **COLORS["light"])
        with pytest.raises(ValueError, match='no layout "Chart"; the deck has Title Slide'):
            compose.add_slide(deck, "Chart", "Sales")
        slide = compose.add_slide(deck, "Title Only", "Sales")
        with pytest.raises(ValueError, match="no figure '9' to highlight"):
            compose.add_figures(slide, [("1", "one"), ("2", "two")], "One and two", highlight="9")
        with pytest.raises(ValueError, match="contrast of"):
            compose.new_deck(heading="Arial", body="Arial", text="BBBBBB", background="FFFFFF", accents=["0B6E6E"])


class TestInventory:
    def test_writes_into_a_new_folder(self, sample_pptx, tmp_path):
        out = tmp_path / "new" / "inventory.json"
        assert run("inventory.py", str(sample_pptx), "--output", str(out)).returncode == 0
        assert "slide-0" in json.loads(out.read_text())

    def test_outputs_shape_map(self, sample_pptx):
        result = run("inventory.py", str(sample_pptx))
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert "slide-0" in data
        assert any(
            any("Test Presentation" in p["text"] for p in shapes.get("paragraphs", []))
            for shapes in data["slide-0"].values()
        )

    def test_keeps_duplicate_shape_names_addressable(self, tmp_path):
        from pptx import Presentation
        from pptx.util import Inches

        source = tmp_path / "duplicate-shapes.pptx"
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        for index, text in enumerate(("First", "Second")):
            shape = slide.shapes.add_textbox(Inches(index), Inches(1), Inches(1), Inches(1))
            shape.name = "Duplicate shape"
            shape.text = text
        prs.save(source)

        result = run("inventory.py", str(source))

        assert result.returncode == 0
        shapes = json.loads(result.stdout)["slide-0"]
        duplicates = [
            (key, value)
            for key, value in shapes.items()
            if value["name"] == "Duplicate shape"
        ]
        assert [key for key, _ in duplicates] == ["shape-0", "shape-1"]
        assert [value["paragraphs"][0]["text"] for _, value in duplicates] == ["First", "Second"]


class TestReplace:
    def test_find_replace(self, sample_pptx, tmp_path):
        pytest.importorskip("pptx")
        out = tmp_path / "replaced.pptx"
        result = run("replace.py", str(sample_pptx), str(out), "--find", "Slide Two", "--replace", "Slide 2")
        assert result.returncode == 0
        assert out.exists()
        from pptx import Presentation
        prs = Presentation(str(out))
        all_text = " ".join(
            "".join(r.text for r in para.runs)
            for slide in prs.slides
            for shape in slide.shapes
            if shape.has_text_frame
            for para in shape.text_frame.paragraphs
        )
        assert "Slide 2" in all_text

    def test_find_replace_across_runs(self, tmp_path):
        from pptx import Presentation

        source = tmp_path / "split-runs.pptx"
        out = tmp_path / "replaced.pptx"
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        text_frame = slide.shapes.add_textbox(0, 0, 100, 100).text_frame
        paragraph = text_frame.paragraphs[0]
        paragraph.add_run().text = "Draft "
        paragraph.add_run().text = "Version"
        prs.save(source)

        result = run(
            "replace.py",
            str(source),
            str(out),
            "--find",
            "Draft Version",
            "--replace",
            "Final Version",
        )

        assert result.returncode == 0
        assert "Replaced 1 occurrence" in result.stdout
        replaced = Presentation(out)
        assert replaced.slides[0].shapes[0].text == "Final Version"

    def test_find_replace_in_table_cells(self, tmp_path):
        from pptx import Presentation

        source = tmp_path / "table.pptx"
        out = tmp_path / "replaced.pptx"
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        table = slide.shapes.add_table(1, 1, 0, 0, 100, 100).table
        table.cell(0, 0).text = "Draft table"
        presentation.save(source)

        result = run(
            "replace.py",
            str(source),
            str(out),
            "--find",
            "Draft",
            "--replace",
            "Final",
        )

        assert result.returncode == 0
        assert "Replaced 1 occurrence" in result.stdout
        replaced = Presentation(out)
        assert replaced.slides[0].shapes[0].table.cell(0, 0).text == "Final table"

    def test_inventory_replace_removes_omitted_paragraphs(self, sample_pptx, tmp_path):
        from pptx import Presentation

        inventory = json.loads(run("inventory.py", str(sample_pptx)).stdout)
        shape_key, _ = next(
            (key, value)
            for key, value in inventory["slide-1"].items()
            if any(paragraph["text"] == "Slide Two" for paragraph in value["paragraphs"])
        )
        replacements = {"slide-1": {shape_key: {"paragraphs": [{"text": "Updated", "level": 0}]}}}
        replacements_path = tmp_path / "replacements.json"
        replacements_path.write_text(json.dumps(replacements))
        out = tmp_path / "replaced-inventory.pptx"

        result = run("replace.py", str(sample_pptx), str(replacements_path), str(out))

        assert result.returncode == 0
        all_text = "\n".join(
            shape.text
            for shape in Presentation(out).slides[1].shapes
            if shape.has_text_frame
        )
        assert "Updated" in all_text
        assert "Slide Two" not in all_text

    def test_finds_text_in_groups_and_writes_into_a_new_folder(self, tmp_path):
        source = grouped_deck(tmp_path / "grouped.pptx")
        out = tmp_path / "new" / "replaced.pptx"
        result = run("replace.py", str(source), str(out), "--find", "Draft", "--replace", "Final")
        assert result.returncode == 0, result.stderr
        assert "Replaced 2 occurrence(s)" in result.stdout
        assert "Final in a group" in run("extract-text.py", str(out)).stdout

    def test_saves_nothing_when_no_text_matches(self, sample_pptx, tmp_path):
        out = tmp_path / "replaced.pptx"
        result = run("replace.py", str(sample_pptx), str(out), "--find", "zebra", "--replace", "lion")
        assert result.returncode == 1
        assert "'zebra'" in result.stderr
        assert not out.exists()

    def test_saves_nothing_when_no_listed_shape_is_there(self, sample_pptx, tmp_path):
        listed = tmp_path / "listed.json"
        listed.write_text(json.dumps({"slide-9": {"shape-0": {"paragraphs": [{"text": "Lost"}]}}}))
        out = tmp_path / "replaced.pptx"
        result = run("replace.py", str(sample_pptx), str(listed), str(out))
        assert result.returncode == 1
        assert "slide-9/shape-0" in result.stderr
        assert not out.exists()

    def test_replaces_its_input_only_when_told_to(self, sample_pptx, tmp_path):
        deck = tmp_path / "deck.pptx"
        deck.write_bytes(sample_pptx.read_bytes())
        change = ("--find", "Slide Two", "--replace", "Slide 2")
        for args in ((str(deck), str(deck)), (str(deck),)):
            result = run("replace.py", *args, *change)
            assert result.returncode == 1
            assert "--overwrite" in result.stderr
            assert deck.read_bytes() == sample_pptx.read_bytes()
        # A link stands in for a disk that ignores letter case: another spelling of the same file.
        os.link(deck, tmp_path / "DECK2.pptx")
        assert run("replace.py", str(deck), str(tmp_path / "DECK2.pptx"), *change).returncode == 1
        assert deck.read_bytes() == sample_pptx.read_bytes()
        assert run("replace.py", str(deck), "--overwrite", *change).returncode == 0
        assert "Slide 2" in run("extract-text.py", str(deck)).stdout


class TestPreview:
    def test_writes_a_page_holding_the_deck_at_its_slide_size(self, sample_pptx, tmp_path):
        out = tmp_path / "deck.preview.html"
        result = run("preview.py", str(sample_pptx), "--output", str(out))
        assert result.returncode == 0, result.stderr
        summary = json.loads(result.stdout)
        # python-pptx's default deck is 10 x 7.5 in, 960 x 720 px.
        assert summary == {"preview": str(out), "slides": 2, "slideSize": [960, 720]}
        page = out.read_text()
        assert "@page { size: 960px 720px; margin: 0; }" in page
        assert "@extend-ai/react-pptx@0.7.0" in page
        import base64

        assert base64.b64encode(sample_pptx.read_bytes()).decode() in page

    def test_writes_beside_the_deck_by_default(self, sample_pptx, tmp_path):
        deck = tmp_path / "pitch.pptx"
        deck.write_bytes(sample_pptx.read_bytes())
        assert run("preview.py", str(deck)).returncode == 0
        assert (tmp_path / "pitch.preview.html").exists()


def darkline_pdf(path: Path, pages: int, text: str | None = None) -> str:
    """A PDF of blank 960x540 pages, the first carrying text if given, made with darkline; returns darkline's folder."""
    program = shutil.which("darkline")
    if not program:
        pytest.skip("darkline is not installed")
    subprocess.run([program, "create", "--pages", str(pages), "--size", "960x540", "-o", str(path), "-q"], check=True)
    if text:
        subprocess.run([program, "add-text", str(path), "--in-place", "-q", "-p", "1", "--at", "48,80", "--text", text], check=True)
    return str(Path(program).parent)


class TestThumbnailFromPrintedPdf:
    def test_grids_a_printed_preview_without_libreoffice(self, tmp_path):
        pytest.importorskip("PIL")
        pdf = tmp_path / "deck.preview.pdf"
        darkline_dir = darkline_pdf(pdf, 3)
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "thumbnail.py"), str(pdf), "thumbs", "--width", "200"],
            capture_output=True,
            text=True,
            cwd=tmp_path,
            env={"PATH": darkline_dir},
        )
        assert result.returncode == 0, result.stderr
        assert "Found 3 slide(s)" in result.stdout
        assert (tmp_path / "thumbs.jpg").exists()

    def test_refuses_a_preview_printed_before_its_slides_were_drawn(self, tmp_path):
        pdf = tmp_path / "early.pdf"
        darkline_pdf(pdf, 1, "This preview was printed before its slides were drawn.")
        result = run("thumbnail.py", str(pdf), str(tmp_path / "thumbs"))
        assert result.returncode == 1
        assert "printed before its slides were drawn" in result.stderr
        assert not (tmp_path / "thumbs.jpg").exists()


def build_template(path: Path, image: Path) -> Path:
    """Four slides: a title linking to slide 4, a picture with notes, a chart, and a plain slide."""
    from PIL import Image
    from pptx import Presentation
    from pptx.chart.data import ChartData
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.util import Inches

    Image.new("RGB", (40, 20), "red").save(image)
    prs = Presentation()
    for number in range(1, 5):
        prs.slides.add_slide(prs.slide_layouts[5]).shapes.title.text = f"Slide {number}"
    first, second, third, fourth = prs.slides
    first.shapes.title.click_action.target_slide = fourth
    second.shapes.add_picture(str(image), Inches(1), Inches(2))
    second.notes_slide.notes_text_frame.text = "Notes for the picture"
    data = ChartData()
    data.categories = ["Q1", "Q2"]
    data.add_series("Revenue", (1, 2))
    third.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(2), Inches(4), Inches(3), data)
    prs.save(path)
    return path


def package_parts(path: Path) -> dict:
    import zipfile

    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def rewrite_part(source: Path, target: Path, name: str, change):
    import zipfile

    parts = package_parts(source)
    parts[name] = change(parts[name].decode()).encode()
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for part, data in parts.items():
            archive.writestr(part, data)
    return target


class TestSlides:
    def test_duplicates_deletes_and_reorders(self, tmp_path):
        from pptx import Presentation

        source = build_template(tmp_path / "template.pptx", tmp_path / "red.png")
        out = tmp_path / "deck.pptx"
        result = run("slides.py", str(source), str(out), "--order", "2,1,2,3,3")
        assert result.returncode == 0, result.stderr
        assert "5 slide(s), 2 duplicated, 1 deleted" in result.stdout

        deck = Presentation(out)
        assert [s.shapes.title.text for s in deck.slides] == ["Slide 2", "Slide 1", "Slide 2", "Slide 3", "Slide 3"]
        original, copy = deck.slides[0], deck.slides[2]
        assert [s.shape_type for s in copy.shapes] == [s.shape_type for s in original.shapes]
        assert copy.notes_slide.notes_text_frame.text == "Notes for the picture"
        assert copy.notes_slide.part is not original.notes_slide.part
        from pptx.opc.constants import RELATIONSHIP_TYPE as RT

        assert copy.notes_slide.part.part_related_by(RT.SLIDE) is copy.part
        copy.notes_slide.notes_text_frame.text = "Changed"
        assert original.notes_slide.notes_text_frame.text == "Notes for the picture"
        charts = [next(s for s in slide.shapes if s.has_chart).chart.part for slide in list(deck.slides)[3:]]
        assert charts[0] is not charts[1]
        # The link on slide 1 pointed at the deleted slide 4.
        assert deck.slides[1].shapes.title.click_action.target_slide is None

        parts = package_parts(out)
        assert len([n for n in parts if n.startswith("ppt/media/")]) == 1
        assert len([n for n in parts if n.startswith("ppt/notesSlides/notesSlide")]) == 2
        assert len([n for n in parts if n.startswith("ppt/embeddings/")]) == 2
        assert b"<Slides>5</Slides>" in parts["docProps/app.xml"]

        checked = run("validate.py", str(out), "--json")
        assert checked.returncode == 0, checked.stdout
        assert json.loads(checked.stdout)["status"] == "valid"

    def test_prunes_layouts_no_slide_uses(self, tmp_path):
        from pptx import Presentation

        source = build_template(tmp_path / "template.pptx", tmp_path / "red.png")
        out = tmp_path / "pruned.pptx"
        result = run("slides.py", str(source), str(out), "--order", "3,1", "--prune-layouts")
        assert result.returncode == 0, result.stderr
        deck = Presentation(out)
        assert [layout.name for layout in deck.slide_layouts] == ["Title Only"]
        assert not [n for n in package_parts(out) if n.startswith("ppt/slideLayouts/slideLayout1")]
        assert run("validate.py", str(out)).returncode == 0

    def test_sections_follow_their_slides(self, tmp_path):
        source = build_template(tmp_path / "template.pptx", tmp_path / "red.png")
        sections = (
            '<p:extLst><p:ext uri="{521415D9-36F7-43E2-AB2F-B90AF26B5E84}">'
            '<p14:sectionLst xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main">'
            '<p14:section name="Intro" id="{11111111-1111-1111-1111-111111111111}"><p14:sldIdLst><p14:sldId id="256"/><p14:sldId id="257"/></p14:sldIdLst></p14:section>'
            '<p14:section name="Data" id="{22222222-2222-2222-2222-222222222222}"><p14:sldIdLst><p14:sldId id="258"/><p14:sldId id="259"/></p14:sldIdLst></p14:section>'
            "</p14:sectionLst></p:ext></p:extLst></p:presentation>"
        )
        sectioned = rewrite_part(source, tmp_path / "sectioned.pptx", "ppt/presentation.xml",
                                 lambda xml: xml.replace("</p:presentation>", sections))
        out = tmp_path / "deck.pptx"
        assert run("slides.py", str(sectioned), str(out), "--order", "3,1,3").returncode == 0

        from lxml import etree

        root = etree.fromstring(package_parts(out)["ppt/presentation.xml"])
        ns = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
              "p14": "http://schemas.microsoft.com/office/powerpoint/2010/main"}
        order = root.xpath("p:sldIdLst/p:sldId/@id", namespaces=ns)
        found = [(s.get("name"), s.xpath("p14:sldIdLst/p14:sldId/@id", namespaces=ns))
                 for s in root.xpath("//p14:section", namespaces=ns)]
        assert found == [("Data", [order[0]]), ("Intro", [order[1]]), ("Data", [order[2]])]
        ids = root.xpath("//p14:section/@id", namespaces=ns)
        assert len(set(ids)) == 3

    @pytest.mark.parametrize("order, message", [("1,9", "names 9"), ("x", "slide numbers"), ("", "at least one")])
    def test_refuses_a_bad_order(self, tmp_path, order, message):
        source = build_template(tmp_path / "template.pptx", tmp_path / "red.png")
        result = run("slides.py", str(source), str(tmp_path / "out.pptx"), "--order", order)
        assert result.returncode != 0
        assert message in result.stderr

    def test_refuses_to_overwrite_its_input(self, tmp_path):
        source = build_template(tmp_path / "template.pptx", tmp_path / "red.png")
        result = run("slides.py", str(source), str(source), "--order", "1")
        assert result.returncode != 0
        assert "must not replace the input" in result.stderr


class TestValidate:
    def test_passes_a_python_pptx_deck(self, tmp_path):
        source = build_template(tmp_path / "template.pptx", tmp_path / "red.png")
        result = run("validate.py", str(source))
        assert result.returncode == 0, result.stdout

    @pytest.mark.parametrize(
        "part, change, expected",
        [
            ("[Content_Types].xml",
             lambda xml: xml.replace('<Override PartName="/ppt/slides/slide2.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>', ""),
             "ppt/slides/slide2.xml: <sld> part needs an <Override"),
            ("ppt/slides/_rels/slide2.xml.rels", lambda xml: xml.replace("../media/image1.png", "../media/missing.png"),
             "points at ../media/missing.png"),
            ("ppt/slides/slide2.xml", lambda xml: xml.replace('r:embed="rId', 'r:embed="rIdX', 1),
             "names relationship rIdX"),
            ("ppt/presentation.xml", lambda xml: xml.replace('id="257"', 'id="256"'), "slide id 256 is used twice"),
            ("ppt/slides/slide2.xml", lambda xml: xml.replace("<p:cSld>", "<p:cSld><p:bogus/>"), "Schema: ppt/slides/slide2.xml"),
            ("ppt/slides/slide2.xml", lambda xml: xml.replace("</p:sld>", ""), "XML: ppt/slides/slide2.xml"),
        ],
    )
    def test_reports_package_faults(self, tmp_path, part, change, expected):
        source = build_template(tmp_path / "template.pptx", tmp_path / "red.png")
        broken = rewrite_part(source, tmp_path / "broken.pptx", part, change)
        result = run("validate.py", str(broken))
        assert result.returncode == 1
        assert expected in result.stdout

    @pytest.mark.parametrize(
        "chart_type, position, problem",
        [
            ("COLUMN_CLUSTERED", "OUTSIDE_END", None),
            ("PIE", "OUTSIDE_END", None),
            ("COLUMN_STACKED", "OUTSIDE_END", "stacked barChart has label position outEnd; it takes inEnd, inBase, ctr"),
            ("LINE_MARKERS", "OUTSIDE_END", "lineChart has label position outEnd; it takes l, r, t, b, ctr"),
            ("DOUGHNUT", "CENTER", "doughnutChart has label position ctr; it takes none"),
        ],
    )
    def test_reports_a_label_position_the_chart_type_does_not_take(self, tmp_path, chart_type, position, problem):
        from pptx import Presentation
        from pptx.chart.data import ChartData
        from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
        from pptx.util import Inches

        prs = Presentation()
        data = ChartData()
        data.categories = ["Q1", "Q2"]
        data.add_series("Revenue", (2, 3))
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        frame = slide.shapes.add_chart(XL_CHART_TYPE[chart_type], 0, 0, Inches(5), Inches(4), data)
        # Office accepts any position on the whole plot's labels, and only some on a series'.
        frame.chart.plots[0].has_data_labels = True
        frame.chart.plots[0].data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
        deck = tmp_path / "deck.pptx"
        prs.save(deck)
        assert run("validate.py", str(deck)).returncode == 0
        frame.chart.plots[0].series[0].data_labels.position = XL_LABEL_POSITION[position]
        prs.save(deck)
        result = run("validate.py", str(deck))
        assert result.returncode == (1 if problem else 0), result.stdout
        assert (problem or "valid") in result.stdout

    @pytest.fixture
    def spoiled(self, tmp_path):
        """Builds a deck on the theme from a function that spoils it, and gives what validate.py says of its look."""
        from pptx import Presentation

        def check(spoil):
            start, out = tmp_path / "start.pptx", tmp_path / "deck.pptx"
            assert run("create.py", "--output", str(start), *LOOK).returncode == 0
            prs = Presentation(start)
            spoil(prs, {layout.name: layout for layout in prs.slide_layouts})
            prs.save(out)
            result = run("validate.py", str(out), "--json")
            assert result.returncode == 0, result.stdout
            return json.loads(result.stdout)["look"]

        return check

    def test_lists_what_a_reader_would_see(self, spoiled):
        from pptx.chart.data import ChartData
        from pptx.dml.color import RGBColor
        from pptx.enum.chart import XL_CHART_TYPE
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.util import Inches, Pt

        def spoil(prs, layouts):
            faint = prs.slides.add_slide(layouts["Title Only"])
            faint.shapes.title.text = "A title"
            box = faint.shapes.add_textbox(Inches(0.67), Inches(7), Inches(6), Inches(0.3))
            box.text_frame.text = "A pale last line"
            run_font = box.text_frame.paragraphs[0].runs[0].font
            run_font.size, run_font.color.rgb = Pt(10), RGBColor(0xBB, 0xBB, 0xBB)

            drawn = prs.slides.add_slide(layouts["Title Only"])
            drawn.shapes.title.text = ""
            for row, length in enumerate((9, 6, 3)):
                drawn.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1), Inches(2 + 1.5 * row), Inches(length), Inches(1))

            bare = prs.slides.add_slide(layouts["Title and Content"])
            bare.shapes.title.text = "Two points"
            bare.placeholders[1].text = "One\nTwo"
            bare.placeholders[1].text_frame.paragraphs[0].font.size = Pt(20)

            charted = prs.slides.add_slide(layouts["Chart and Takeaway"])
            charted.shapes.title.text = "July was the busiest month"
            data = ChartData()
            data.categories = ["June", "July", "August"]
            data.add_series("Rides", (2, 4, 3))
            charted.placeholders[13].insert_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, data)
            for index in (15, 16):
                holder = charted.placeholders[index].element
                holder.getparent().remove(holder)

        assert spoiled(spoil) == [
            'slide 1: "A pale last line" runs to the bottom edge; keep 0.5 in clear',
            'slide 1: "A pale last line" is 10 pt; text takes 14 or more',
            'slide 1: "A pale last line" has a contrast of 1.8:1 with what is behind it; it needs 4.5:1',
            "slide 1: content ends at 1.1 in of 7.5; make it larger, add the evidence as a chart or picture, or join it to another slide",
            "slide 2: its title is empty",
            "slide 2: bars are drawn as shapes; make them a native chart, which can be edited",
            "slide 3: content ends at 2.5 in of 7.5; make it larger, add the evidence as a chart or picture, or join it to another slide",
            "slide 3: size or color is set on paragraph.font; set it on every run's font, as add_text does",
            "slide 4: the title names July, and no bar stands out; give the one it is about ACCENT_1 and the others ACCENT_6",
            "slide 4: Text Placeholder 3 is empty; delete it, or PowerPoint shows its prompt",
        ]

    def test_reads_the_color_behind_text(self, spoiled):
        from pptx.enum.dml import MSO_THEME_COLOR
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.util import Inches, Pt

        def spoil(prs, layouts):
            slide = prs.slides.add_slide(layouts["Title Only"])
            slide.shapes.title.text = "Cards"
            for column, (fill, color) in enumerate((("BACKGROUND_2", "TEXT_1"), ("BACKGROUND_2", "BACKGROUND_1"), ("TEXT_1", "BACKGROUND_1"))):
                card = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.67 + 4 * column), Inches(2), Inches(3.5), Inches(4))
                card.fill.solid()
                card.fill.fore_color.theme_color = MSO_THEME_COLOR[fill]
                box = slide.shapes.add_textbox(card.left, card.top, card.width, Inches(1))
                box.text_frame.text = f"{color} on {fill}"
                font = box.text_frame.paragraphs[0].runs[0].font
                font.size, font.color.theme_color = Pt(16), MSO_THEME_COLOR[color]

        found = spoiled(spoil)
        assert len(found) == 1 and "BACKGROUND_1 on BACKGROUND_2" in found[0], found

    def test_original_hides_how_the_template_looks(self, tmp_path):
        source = build_template(tmp_path / "template.pptx", tmp_path / "red.png")
        assert "What a reader would see" in run("validate.py", str(source)).stdout
        assert "What a reader would see" not in run("validate.py", str(source), "--original", str(source)).stdout

    def test_original_hides_the_templates_own_schema_errors(self, tmp_path):
        source = build_template(tmp_path / "template.pptx", tmp_path / "red.png")
        template = rewrite_part(source, tmp_path / "flawed.pptx", "ppt/slides/slide2.xml",
                                lambda xml: xml.replace("<p:cSld>", "<p:cSld><p:bogus/>"))
        out = tmp_path / "deck.pptx"
        assert run("slides.py", str(template), str(out), "--order", "1,2,2").returncode == 0

        assert run("validate.py", str(out)).returncode == 1
        result = run("validate.py", str(out), "--original", str(template))
        assert result.returncode == 0, result.stdout

        worse = rewrite_part(out, tmp_path / "worse.pptx", "ppt/slides/slide1.xml",
                             lambda xml: xml.replace("<p:cSld>", "<p:cSld><p:other/>"))
        result = run("validate.py", str(worse), "--original", str(template))
        assert result.returncode == 1
        assert "other" in result.stdout


FAKE_SOFFICE = """import json, pathlib, shutil, sys, zipfile
args = sys.argv[1:]
outdir = pathlib.Path(args[args.index("--outdir") + 1])
deck = pathlib.Path(args[-1])
with zipfile.ZipFile(deck) as package:
    rels = {{n: package.read(n).decode() for n in package.namelist() if n.endswith(".rels")}}
pathlib.Path({log!r}).write_text(json.dumps({{"args": args, "rels": rels}}))
outdir.mkdir(parents=True, exist_ok=True)
shutil.copy({pdf!r}, outdir / (deck.stem + ".pdf"))
"""


class TestSoffice:
    @pytest.fixture
    def fake_soffice(self, tmp_path):
        pdf = tmp_path / "rendered.pdf"
        darkline_pdf(pdf, 2)
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        log = tmp_path / "soffice-call.json"
        body = tmp_path / "fake_soffice.py"
        body.write_text(FAKE_SOFFICE.format(log=str(log), pdf=str(pdf)))
        # A shell wrapper, since a shebang cannot name an interpreter whose path has a space.
        script = bin_dir / "soffice"
        script.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(body))} "$@"\n')
        script.chmod(0o755)
        return bin_dir, log

    def linked_deck(self, tmp_path) -> Path:
        from pptx import Presentation

        deck = tmp_path / "linked.pptx"
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        box = slide.shapes.add_textbox(0, 0, 100, 100)
        box.text = "Links"
        box.text_frame.paragraphs[0].runs[0].hyperlink.address = "https://example.com/"
        slide.part.relate_to("file:///etc/passwd", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image", is_external=True)
        slide.part.relate_to("https://example.com/tracker.png", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image", is_external=True)
        prs.save(deck)
        return deck

    def test_renders_a_copy_with_outside_links_blanked_and_a_fresh_profile(self, tmp_path, fake_soffice):
        bin_dir, log = fake_soffice
        deck = self.linked_deck(tmp_path)
        before = deck.read_bytes()
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "thumbnail.py"), str(deck), "thumbs"],
            capture_output=True, text=True, cwd=tmp_path,
            env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"},
        )
        assert result.returncode == 0, result.stderr
        assert "Found 2 slide(s)" in result.stdout
        assert deck.read_bytes() == before

        call = json.loads(log.read_text())
        assert call["args"][0].startswith("-env:UserInstallation=file://")
        assert Path(call["args"][-1]).parent != deck.parent
        slide_rels = call["rels"]["ppt/slides/_rels/slide1.xml.rels"]
        assert "file:///etc/passwd" not in slide_rels
        assert "tracker.png" not in slide_rels
        assert 'Target="https://example.com/"' in slide_rels

    def test_converts_with_the_cli(self, tmp_path, fake_soffice):
        import os

        bin_dir, _ = fake_soffice
        deck = self.linked_deck(tmp_path)
        out = tmp_path / "pdf"
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "soffice.py"), str(deck), "--outdir", str(out)],
            capture_output=True, text=True,
            env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"},
        )
        assert result.returncode == 0, result.stderr
        assert (out / "linked.pdf").exists()

    def test_says_how_to_get_libreoffice(self, tmp_path):
        deck = self.linked_deck(tmp_path)
        in_app = run("soffice.py", str(deck), env={"PATH": "", "INSTRUMENT_WORK": str(tmp_path)})
        assert in_app.returncode == 1
        assert "Run `soffice --version` in the shell once" in in_app.stderr
        elsewhere = run("soffice.py", str(deck), env={"PATH": ""})
        assert elsewhere.returncode == 1
        assert "https://www.libreoffice.org/download/" in elsewhere.stderr


class TestMissingPackages:
    @pytest.mark.parametrize(
        "script, args, package",
        [("create.py", ("--output", "x.pptx", "--content", "[]"), "python-pptx"), ("extract-text.py", ("x",), "python-pptx"),
         ("inventory.py", ("x",), "python-pptx"), ("preview.py", ("x",), "python-pptx"),
         ("replace.py", ("x", "y", "--find", "a", "--replace", "b"), "python-pptx"),
         ("slides.py", (__file__, "x", "--order", "1"), "lxml"), ("validate.py", (__file__,), "lxml")],
    )
    def test_says_what_to_run(self, tmp_path, script, args, package):
        # -S leaves out the environment's packages.
        command = [sys.executable, "-S", str(SCRIPTS / script), *args]
        env = {name: value for name, value in os.environ.items() if name != "INSTRUMENT_WORK"}
        in_app = subprocess.run(command, capture_output=True, text=True, cwd=tmp_path, env={**env, "INSTRUMENT_WORK": "/work"})
        assert in_app.stderr == f"{package} is unavailable. Reload this skill to retry dependency setup.\n"
        elsewhere = subprocess.run(command, capture_output=True, text=True, cwd=tmp_path, env=env)
        assert f'uv run --project "{SCRIPTS.parent.resolve()}" python "{(SCRIPTS / script).resolve()}"' in elsewhere.stderr
