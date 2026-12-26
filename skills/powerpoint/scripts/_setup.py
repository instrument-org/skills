"""What a script says when a package or program it needs is missing."""

import os
import sys
from pathlib import Path

SKILL_FOLDER = Path(__file__).resolve().parent.parent


def missing(name: str) -> str:
    """How to get what is missing, in the words that work where the script runs: Instrument sets INSTRUMENT_WORK."""
    in_app = bool(os.environ.get("INSTRUMENT_WORK"))
    if name == "darkline":
        if in_app:
            return "darkline is missing. It comes with Instrument, which puts it on PATH as it starts: restart Instrument, then run this again."
        return "darkline is not installed. Download it from https://github.com/anomalyco/darkline/releases, put it on PATH, then run this again."
    if name == "soffice":
        if in_app:
            return "LibreOffice (soffice) is not installed yet. Run `soffice --version` in the shell once to install it (about 300 MB), then run this again."
        return "LibreOffice (soffice) is not installed. Install it from https://www.libreoffice.org/download/, put its soffice program on PATH, then run this again."
    if in_app:
        return f"{name} is unavailable. Reload this skill to retry dependency setup."
    script = Path(sys.argv[0]).resolve()
    return f'{name} is unavailable. Run this script in the skill\'s own environment: uv run --project "{SKILL_FOLDER}" python "{script}" ...'
