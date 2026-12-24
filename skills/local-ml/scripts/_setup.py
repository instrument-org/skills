"""What the scripts share: what one says when a package is missing, and the check on where it writes."""

import os
import sys
from pathlib import Path

SKILL_FOLDER = Path(__file__).resolve().parent.parent


def missing(problem: str, install: str, extra: str) -> str:
    """The message for missing packages: `install` inside Instrument, the skill's `extra` outside it."""
    if os.environ.get("INSTRUMENT_WORK"):
        return f"{problem}. Run: {install}"
    script = Path(sys.argv[0]).resolve()
    return (
        f"{problem}. Run the script in this skill's environment: "
        f'uv run --project "{SKILL_FOLDER}" --extra {extra} python "{script}" ...'
    )


def prepare_output(source: str, output: str) -> None:
    """Makes the folder `output` goes in. Stops when `source` is missing or `output` would replace it."""
    if not os.path.exists(source):
        sys.exit(f"No such file: {source}")
    if os.path.exists(output) and os.path.samefile(source, output):
        sys.exit(f"The output would replace the original, {source}. Pass another --output.")
    os.makedirs(os.path.dirname(os.path.abspath(output)), exist_ok=True)
