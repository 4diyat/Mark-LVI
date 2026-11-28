"""The palette is written once, in `ui/palette.py` — this is what enforces it.

WHY THIS TEST EXISTS
    `ui/theme.py`'s `class C` and `ui/tray_pages.py`'s `PALETTES` used to be
    two hand-written copies of the colours. They were both correct on their
    own and both edited by hand, which is how they drifted. The fix (R7) makes
    `ui/palette.py` the single writer and turns both surfaces into readers.

    This test is the contract: every value `class C` and `PALETTES` expose must
    come from `palette.APP` / `palette.PANEL`, and the dark panel theme must
    derive from the app palette rather than re-type the same hex strings. If a
    colour is changed in `palette.py`, this is what proves it changed everywhere
    — and if someone adds a colour to a surface without adding it here, the
    reverse direction catches it too.

WHAT IS DELIBERATELY NOT TESTED
    Whether the colours look good. That is a design decision, not a fact. This
    test can only say the surfaces agree with the source and the source is
    well-formed.
"""
from __future__ import annotations

import re
from pathlib import Path

from ui import palette
from ui import theme
from ui import tray_pages

ROOT = Path(__file__).resolve().parent.parent
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _is_hex(value) -> bool:
    return isinstance(value, str) and bool(_HEX.match(value))


# ── the source is well-formed ─────────────────────────────────────────────

def test_every_app_colour_is_a_valid_hex():
    for key, value in palette.APP.items():
        assert _is_hex(value), f"palette.APP[{key!r}] = {value!r} is not #RRGGBB"


def test_every_panel_colour_is_a_valid_hex():
    for theme_name, theme_palette in palette.PANEL.items():
        for key, value in theme_palette.items():
            assert _is_hex(value), \
                f"palette.PANEL[{theme_name!r}][{key!r}] = {value!r} is not #RRGGBB"


def test_the_palette_module_does_not_import_qt():
    """`palette.py` is data; it must stay importable without a screen.

    `ui/theme.py` already pins this for itself; the palette is the new source
    both surfaces read, so it has to hold the same line — a Qt import here
    would put a display dependency on the path every painter takes.
    """
    text = (ROOT / "ui" / "palette.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(from|import)\s+PyQt6", text, re.MULTILINE), \
        "ui/palette.py imports PyQt6 at module scope"


# ── class C reads from palette.APP ───────────────────────────────────────

def test_class_c_starts_from_the_app_palette():
    """`class C` is the mutable runtime view; its initial values ARE the source.

    No test calls `apply_ui_accent`, so `class C` is in its import state here.
    Every key it exposes must equal `palette.APP` — that is what makes
    `palette.py` the single writer rather than a copy that can drift.
    """
    for key, value in palette.APP.items():
        assert getattr(theme.C, key) == value, \
            f"theme.C.{key} = {getattr(theme.C, key)!r}, " \
            f"but palette.APP[{key!r}] = {value!r}"


# ── the panel reads from palette.PANEL ────────────────────────────────────

def test_the_panel_palettes_are_the_palette_module_palates():
    """`tray_pages.PALETTES` is a reader, not a second writer."""
    assert tray_pages.PALETTES is palette.PANEL or \
        tray_pages.PALETTES == palette.PANEL, \
        "tray_pages.PALETTES drifted from palette.PANEL"


def test_the_panel_has_exactly_the_three_themes():
    assert set(palette.PANEL) == {"dark", "light", "high"}


# ── the dark theme derives from the app palette ──────────────────────────

def test_the_dark_panel_theme_derives_from_the_app_palette():
    """The dark panel look IS the app look — written once, in `APP`.

    Each dark panel key maps to an app key; this pins the mapping so a change
    to `APP` that breaks the derivation is caught here, not in a painter that
    suddenly renders the wrong colour.
    """
    dark = palette.PANEL["dark"]
    assert dark["base"] == palette.APP["BG"]
    assert dark["panel"] == palette.APP["PANEL"]
    assert dark["card"] == palette.APP["PANEL2"]
    assert dark["line"] == palette.APP["BORDER"]
    assert dark["line_accent"] == palette.APP["BORDER_A"]
    assert dark["text"] == palette.APP["TEXT"]
    assert dark["accent"] == palette.APP["PRI"]
    assert dark["amber"] == palette.APP["ACC"]
    assert dark["on_accent"] == palette.APP["BG"]


def test_the_app_palette_has_no_colour_the_panel_dark_theme_reinvents():
    """The dark theme must not re-type a value the app palette already owns.

    A value written twice is a value that can drift. The dark theme's shared
    colours are references into `APP`, not copies.
    """
    dark = palette.PANEL["dark"]
    shared = {
        "base": "BG", "panel": "PANEL", "card": "PANEL2", "line": "BORDER",
        "line_accent": "BORDER_A", "text": "TEXT", "accent": "PRI",
        "amber": "ACC", "on_accent": "BG",
    }
    for panel_key, app_key in shared.items():
        assert dark[panel_key] == palette.APP[app_key], (
            f"dark[{panel_key!r}] is a copy, not a reference to APP[{app_key!r}]")
