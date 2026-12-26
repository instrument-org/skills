"""What a script says when a package or program it needs is missing, inside Instrument and outside it."""

import os
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
DARKLINE_RELEASES = "https://github.com/anomalyco/darkline/releases"


def missing(name: str) -> str:
    """The message for a missing Python package, or for `darkline`."""
    inside = "INSTRUMENT_WORK" in os.environ
    if name == "darkline":
        if inside:
            return "darkline is missing. It comes with Instrument, which puts it on PATH as it starts: restart Instrument, then run this again."
        return f"darkline is not installed. Download it from {DARKLINE_RELEASES}, put it on PATH, then run this again."
    if inside:
        return f"{name} is unavailable. Reload this skill to retry dependency setup."
    script = Path(sys.argv[0]).resolve()
    return f'{name} is not installed here. Run the script in this skill\'s environment: uv run --project "{SKILL}" python "{script}" ...'
