"""Where a script saves its result."""

import sys
from pathlib import Path


def output_path(output: str | None, source: str | None = None, overwrite: bool = False) -> str:
    """The path to save to, its folder created. Saving over `source`, the file being read, takes `overwrite`."""
    if output is None:
        if not overwrite:
            sys.exit("Nothing was saved: give --output for the result, or --overwrite to save over the input.")
        output = source
    path = Path(output)
    if source is not None and not overwrite and path.exists() and path.samefile(source):
        sys.exit(f"Nothing was saved: {output} is the input. Give another --output, or --overwrite to save over it.")
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)
