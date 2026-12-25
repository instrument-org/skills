"""Tests for color skill Python scripts."""

import json
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPTS = Path(__file__).parent.parent / "scripts"


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
    )


class TestContrast:
    def test_reports_black_on_white(self):
        result = run("check-contrast.py", "#000", "#fff", "--json")

        assert result.returncode == 0
        assert json.loads(result.stdout) == {
            "foreground": "#000",
            "effectiveForeground": "#000000",
            "background": "#FFFFFF",
            "target": "normal",
            "requiredRatio": 4.5,
            "ratio": 21.0,
            "passes": True,
        }

    def test_composites_alpha_before_checking(self):
        result = run("check-contrast.py", "#00000080", "#FFFFFF", "--json")

        assert result.returncode == 1
        output = json.loads(result.stdout)
        assert output["effectiveForeground"] == "#7F7F7F"
        assert output["ratio"] == 4.0

    @pytest.mark.parametrize("target", ["normal", "aaa"])
    def test_uses_selected_target(self, target):
        result = run(
            "check-contrast.py", "#777777", "#FFFFFF", "--target", target, "--json"
        )

        assert result.returncode == 1
        assert json.loads(result.stdout)["target"] == target

    def test_rejects_translucent_background(self):
        result = run("check-contrast.py", "#000", "#FFFFFF80")

        assert result.returncode != 0
        assert "Background must be opaque" in result.stderr


class TestPalette:
    def test_preserves_source_as_shade_500(self):
        result = run("generate-palette.py", "#2563EB", "--json")

        assert result.returncode == 0
        output = json.loads(result.stdout)
        shades = {row["shade"]: row for row in output["palette"]}
        assert output["source"] == "#2563EB"
        assert shades[500]["hex"] == "#2563EB"

    def test_generates_monotonic_lightness(self):
        result = run("generate-palette.py", "#D946EF", "--json")

        palette = json.loads(result.stdout)["palette"]
        lightness = [row["oklch"]["l"] for row in palette]
        assert lightness == sorted(lightness, reverse=True)
        assert len({row["hex"] for row in palette}) == len(palette)

    def test_handles_achromatic_color(self):
        color = "#808080"
        result = run("generate-palette.py", color, "--json")

        assert result.returncode == 0
        assert len(json.loads(result.stdout)["palette"]) == 11

    @pytest.mark.parametrize("color", ["#000000", "#FFFFFF"])
    def test_rejects_anchor_without_room_for_both_directions(self, color):
        result = run("generate-palette.py", color)

        assert result.returncode != 0
        assert "too close to black or white" in result.stderr

    def test_rejects_alpha(self):
        result = run("generate-palette.py", "#2563EB80")

        assert result.returncode != 0
        assert "Invalid opaque hex color" in result.stderr


class TestChartPalette:
    def test_names_the_pair_a_color_blind_reader_cannot_tell_apart(self):
        result = run("chart-palette.py", "#D62728", "#2CA02C", "--json")

        assert result.returncode == 1
        problems = json.loads(result.stdout)["problems"]
        assert problems == [
            "#D62728 and #2CA02C: deutan difference is 3.9, needs 7"
        ]

    def test_names_neighbors_that_merge_in_grayscale(self):
        colors = ["#0072B2", "#D55E00", "#009E73"]
        in_order = run("chart-palette.py", *colors, "--json")
        reordered = run(
            "chart-palette.py", colors[0], colors[2], colors[1], "--json"
        )

        assert "#0072B2 and #D55E00: gray difference is 7.1, needs 8" in (
            json.loads(in_order.stdout)["problems"]
        )
        assert "#0072B2 and #D55E00" not in reordered.stdout

    def test_names_a_color_too_close_to_the_background(self):
        on_white = run("chart-palette.py", "#F0E442")
        on_black = run("chart-palette.py", "#F0E442", "--background", "#111827")

        assert on_white.returncode == 1
        assert "contrast with the background is 1.3:1, needs 3:1" in on_white.stdout
        assert on_black.returncode == 0

    def test_says_when_no_color_works_on_every_background(self):
        result = run("chart-palette.py", "--count", "4", "--background", "#FFFFFF", "--background", "#1F4E79")

        assert result.returncode == 1
        assert "pick a set for each one" in result.stderr

    def test_picks_colors_that_work_on_two_backgrounds(self):
        backgrounds = ("--background", "#FFFFFF", "--background", "#16202B")
        picked = run("chart-palette.py", "--count", "6", *backgrounds, "--json")
        colors = json.loads(picked.stdout)["colors"]

        assert len(set(colors)) == 6
        for background in ("#FFFFFF", "#16202B"):
            assert run(
                "chart-palette.py", *colors, "--background", background
            ).stdout.endswith("PASS\n")

    def test_asks_for_colors_or_a_count(self):
        result = run("chart-palette.py")

        assert result.returncode == 2
        assert "give the series colors, or --count" in result.stderr

    @pytest.mark.parametrize("background", ["#FFFFFF", "#111827"])
    @pytest.mark.parametrize("color", ["#2563EB", "#C8102E", "#0F766E"])
    def test_adds_colors_that_pass(self, color, background):
        result = run(
            "chart-palette.py",
            *(color, "--count", "7", "--background", background, "--json"),
        )

        output = json.loads(result.stdout)
        assert output["problems"] == []
        assert result.returncode == 0
        assert output["colors"][0] == color
        assert len(set(output["colors"])) == 7

        again = run(
            "chart-palette.py", *output["colors"], "--background", background
        )
        assert again.returncode == 0
        assert again.stdout.endswith("PASS\n")
