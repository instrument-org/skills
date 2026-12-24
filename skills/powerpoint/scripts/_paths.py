"""Comparing the paths a script was given."""

import os


def same_file(source, output) -> bool:
    """Whether writing output would replace source, however either is spelled: a disk may ignore letter case."""
    return os.path.exists(source) and os.path.exists(output) and os.path.samefile(source, output)
