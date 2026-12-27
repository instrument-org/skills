"""What a script says when a package it needs is missing, or a file needs the Numbers bridge or its formulas calculated."""

import os
import sys
from pathlib import Path

SKILL_FOLDER = Path(__file__).resolve().parent.parent


def missing(name: str) -> str:
    """The message for a missing Python package. Instrument sets INSTRUMENT_WORK."""
    if os.environ.get("INSTRUMENT_WORK"):
        if name == "pyarrow":
            return (
                "pyarrow is unavailable, so this run cannot handle Parquet. Reload this skill "
                "to retry dependency setup; Windows on ARM has no pyarrow build."
            )
        return f"{name} is unavailable. Reload this skill to retry dependency setup."
    script = Path(sys.argv[0]).resolve()
    return (
        f"{name} is not installed here. Run the script in this skill's environment: "
        f'uv run --project "{SKILL_FOLDER}" python "{script}" ...'
    )


def recalculation() -> str:
    """How to have a workbook's formulas calculated and their results saved in it."""
    if os.environ.get("INSTRUMENT_WORK"):
        return (
            "run `office recalc` on the workbook, which writes the results in and leaves the rest "
            "as it is, sparklines, dropdowns and charts included"
        )
    return "have LibreOffice calculate them: soffice --headless --convert-to xlsx --outdir <a new folder> <the workbook>"


def numbers_bridge() -> str:
    """The command that converts a .numbers or .xls file."""
    bridge = SKILL_FOLDER / "scripts" / "numbers-bridge.ts"
    message = (
        "Apple Numbers and legacy .xls files need the TypeScript compatibility bridge: "
        f'node "{bridge.as_posix()}" <input> --output <output>'
    )
    if not (SKILL_FOLDER / "node_modules").is_dir() and not os.environ.get("INSTRUMENT_WORK"):
        message += (
            "\nInstall its packages once first: "
            f'npm install --omit=dev --allow-remote=all --prefix "{SKILL_FOLDER.as_posix()}"'
        )
    return message
