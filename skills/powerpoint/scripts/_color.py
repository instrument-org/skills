"""Mixing and WCAG contrast of six-digit hex colors, shared by the scripts that set a deck's colors and check them."""

READABLE = 4.5  # WCAG's ratio for text
READABLE_LARGE = 3.0  # for text of 18 pt, or 14 pt bold, and up


def channels(color: str) -> list[int]:
    return [int(color[i:i + 2], 16) for i in (0, 2, 4)]


def mix(color: str, into: str, share: float) -> str:
    """`share` of color, the rest of into."""
    return "".join(f"{round(a * share + b * (1 - share)):02X}" for a, b in zip(channels(color), channels(into)))


def luminance(color: str) -> float:
    parts = [part / 255 for part in channels(color)]
    red, green, blue = (part / 12.92 if part <= 0.03928 else ((part + 0.055) / 1.055) ** 2.4 for part in parts)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: str, other: str) -> float:
    lighter, darker = sorted((luminance(one), luminance(other)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)
