"""ui/palette.py — the colours, written once.

WHY THIS MODULE EXISTS
    The palette used to be written in two places: `ui/theme.py`'s `class C`
    (the app-wide, accent-shiftable palette every widget reads) and
    `ui/tray_pages.py`'s `PALETTES` (the tray panel's dark/light/high tables).
    Both were correct on their own, and both were edited by hand. The moment a
    colour changed, it had to change in two files — and the dark panel palette
    was a near-copy of the app palette with different keys, which is how the two
    drifted apart without anyone noticing.

    This module is the ONE writer. `APP` below holds every app-wide colour;
    `PANEL` holds the tray panel's three themes. Nothing below imports Qt and
    nothing below is mutable at runtime:

      * `ui/theme.py`'s `class C` initialises from `APP`. `class C` is still
        MUTABLE — `apply_ui_accent` hue-shifts the hue-linked keys at runtime —
        but it shifts FROM these defaults. The source of the defaults is here,
        and it does not move when the user picks an accent.
      * `ui/tray_pages.py`'s `PALETTES` reads `PANEL` directly. The panel does
        not accent-shift; it resolves one of three named themes per paint.

    A colour changed here is changed everywhere. A colour added here and not
    read anywhere is a mistake a test will catch (see `tests/test_palette.py`).

WHAT IS DELIBERATELY NOT HERE
    Typography and geometry. Those are `ui/tokens.py` — sizes and spacing are
    a different kind of fact from colour, and mixing them is how a palette
    module becomes the place nobody wants to look. Colour only.
"""
from __future__ import annotations

# ── app-wide palette (ui/theme.C) ─────────────────────────────────────────
# The deep blue-black ambient with a bright blue accent that the agreed
# mockups (`design/new-ui-proposal/`) render. These are the DEFAULTS:
# `class C` starts here and `apply_ui_accent` re-derives the hue-linked keys
# from them when the user picks a different accent. The status colours
# (ACC, GREEN, RED, …) are NOT hue-linked and stay fixed.
APP = {
    "BG":            "#070d18",
    "PANEL":         "#0b1526",
    "PANEL2":        "#101d33",
    "BORDER":        "#1a2b47",
    "BORDER_B":      "#263d63",
    "BORDER_A":      "#243c66",
    "PRI":           "#3486fe",
    "PRI_DIM":       "#1c79e1",
    "PRI_GHO":       "#0a2a55",
    "ACC":           "#ff9a40",
    "ACC2":          "#ffcc00",
    "GREEN":         "#1fe393",
    "GREEN_D":       "#15a872",
    "RED":           "#f44a42",
    "MUTED_C":       "#e73f39",
    "TEXT":          "#ffffff",
    "TEXT_DIM":      "#70829c",
    "TEXT_MED":      "#93a5bd",
    "WHITE":         "#ffffff",
    "DARK":          "#070d18",
    "BAR_BG":        "#0b1526",
    # Neutral desktop chrome is independent of the customizable HUD accent.
    "DESKTOP_PANEL":     "#0e1a30",
    "DESKTOP_SIDEBAR":   "#13223b",
    "DESKTOP_BAR":       "#081124",
    "DESKTOP_BORDER":    "#24364f",
    "DESKTOP_TEXT":      "#eaf2fb",
    "DESKTOP_MUTED":     "#8fa3bd",
    "DESKTOP_DOCK":      "#16283f",
    "DOCK_BLUE":      "#268ce3",
    "DOCK_TEAL":      "#287eac",
    "DOCK_PURPLE":    "#646e9a",
    "DOCK_CHARCOAL":  "#485e73",
    "DOCK_GREEN":     "#417f85",
    "DOCK_ORANGE":    "#8b746a",
}

# ── tray panel palettes (ui/tray_pages.PALETTES) ──────────────────────────
# Three named themes the panel resolves one per paint. `dark` DERIVES from
# `APP` above — the panel's dark look is the app look, with the panel's own
# key names — so the dark theme is written once, here, in `APP`. `light` and
# `high` are distinct themes the app palette does not carry, so they are
# written here in full.
PANEL = {
    "dark": {
        "base":         APP["BG"],
        "panel":        APP["PANEL"],
        "card":         APP["PANEL2"],
        "line":         APP["BORDER"],
        "line_accent":  APP["BORDER_A"],
        "text":         APP["TEXT"],
        "muted":        APP["DESKTOP_MUTED"],
        "accent":       APP["PRI"],
        "amber":        APP["ACC"],
        "red":          APP["RED"],
        "on_accent":    APP["BG"],
    },
    "light": {
        "base":         "#f6f9fb",
        "panel":        "#ffffff",
        "card":         "#ffffff",
        "line":         "#d8e3e9",
        "line_accent":  "#1d6fe8",
        "text":         "#0b1a24",
        "muted":        "#5b7480",
        "accent":       "#1d6fe8",
        "amber":        "#9a5b00",
        "red":          "#b3261e",
        "on_accent":    "#ffffff",
    },
    # HIGH CONTRAST — board 15's third contrast level. Same geometry as dark,
    # but every luminance is pushed to the maximum: black surfaces, pure white
    # text, and a bright cyan accent so a low-vision reader can separate every
    # element without a magnifier. It is a PALETTE, not a third theme setting.
    "high": {
        "base":         "#000000",
        "panel":        "#080808",
        "card":         "#141414",
        "line":         "#FFFFFF",
        "line_accent":  "#00E5FF",
        "text":         "#FFFFFF",
        "muted":        "#E8E8E8",
        "accent":       "#00E5FF",
        "amber":        "#FFD400",
        "red":          "#FF7A70",
        "on_accent":    "#000000",
    },
}

__all__ = ["APP", "PANEL"]
