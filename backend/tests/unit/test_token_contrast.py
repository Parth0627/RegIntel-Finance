"""WCAG AA contrast guard for the design tokens in frontend/src/index.css (both themes).

Text pairs need 4.5:1; non-text graphics (focus ring, chart series lines and bars) need 3:1.
Reads the CSS variables directly so it checks exactly what the app renders.
"""

import re
from pathlib import Path

import pytest

CSS = next(p for p in (Path("frontend/src/index.css"), Path("../frontend/src/index.css")) if p.exists())


def _block(selector_pattern: str) -> dict[str, str]:
    text = CSS.read_text(encoding="utf-8")
    m = re.search(selector_pattern + r"\s*\{(.*?)\}", text, re.S)
    assert m, f"theme block not found: {selector_pattern}"
    return dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})\s*;", m.group(1)))


THEMES = {
    "dark": _block(r':root,\s*html\[data-theme="dark"\]'),
    "light": _block(r'html\[data-theme="light"\]'),
}


def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))

    def f(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


BACKGROUNDS = ["bg", "surface", "surface-raised"]
TEXT_PAIRS = [(fg, bg) for fg in ["text", "text-muted", "text-subtle", "accent-text", "success", "warning", "danger", "info"] for bg in BACKGROUNDS]
TEXT_PAIRS += [
    ("on-primary", "primary"),
    ("on-primary", "primary-hover"),
    ("text", "primary-soft"),
    ("on-highlight", "highlight"),
    ("success", "success-soft"),
    ("warning", "warning-soft"),
    ("danger", "danger-soft"),
    ("info", "info-soft"),
]
GRAPHIC_PAIRS = [("focus-ring", bg) for bg in BACKGROUNDS] + [
    (f"chart-{i}", "surface") for i in (1, 2, 3, 5, 6)
]


@pytest.mark.parametrize("theme", sorted(THEMES))
def test_all_tokens_defined(theme):
    needed = {fg for fg, _ in TEXT_PAIRS + GRAPHIC_PAIRS} | {bg for _, bg in TEXT_PAIRS + GRAPHIC_PAIRS} | {"canvas", "border"}
    missing = needed - set(THEMES[theme])
    assert not missing, f"{theme}: missing tokens {sorted(missing)}"


@pytest.mark.parametrize("theme", sorted(THEMES))
@pytest.mark.parametrize("fg,bg", TEXT_PAIRS)
def test_text_contrast_meets_aa(theme, fg, bg):
    t = THEMES[theme]
    ratio = contrast(t[fg], t[bg])
    assert ratio >= 4.5, f"{theme}: {fg} {t[fg]} on {bg} {t[bg]} is {ratio:.2f}:1 (needs 4.5:1)"


@pytest.mark.parametrize("theme", sorted(THEMES))
@pytest.mark.parametrize("fg,bg", GRAPHIC_PAIRS)
def test_graphic_contrast_meets_aa(theme, fg, bg):
    t = THEMES[theme]
    ratio = contrast(t[fg], t[bg])
    assert ratio >= 3.0, f"{theme}: {fg} {t[fg]} against {bg} {t[bg]} is {ratio:.2f}:1 (needs 3:1)"
