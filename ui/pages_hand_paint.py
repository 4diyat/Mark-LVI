"""The painter for board 30 — the generation-2 hand-status page.

WHY ITS OWN MODULE
    `pages_paint.py` sits exactly at the 600-line ceiling, and `tray_paint`
    resolves painters by name on that module; this one is the sanctioned
    second home. `tray_paint.paint_board_pages` falls back here for any name
    it cannot find on `pages_paint`, so the painter table stays one list.

EVERYTHING LIT IS THE PUBLISHED TRUTH
    The three state cards read `ui.hand_display.live()` — what the feed last
    pumped — through the same pure `display_state` the tests hold; the
    settings rows read the adapter's store read. A card that is not true is
    simply not lit; no card invents a hand.
"""
from __future__ import annotations

from ui.pages_hand import hand_states
from ui.tray_panel_model import _t
from ui.tray_pages import PALETTES


def paint_hand(panel, snap) -> None:
    """Board 30's cards and cycles, painted from the published live state."""
    from ui import hand_display

    labels, pal = panel._labels, PALETTES[panel._theme]
    state = hand_display.display_state(**_live_booleans())
    saved = _read_state()

    card_style = (f"background:{pal['card']};border:1px solid {pal['line']};"
                  "border-radius:12px;")
    lit_style = (f"background:{pal['card']};border:1px solid {pal['accent']};"
                 "border-radius:12px;")
    for index, (key, name_key, desc_key) in enumerate(hand_states()):
        lit = key == state
        labels[f"hd_card:{index}"].setStyleSheet(lit_style if lit else card_style)
        labels[f"hd_dot:{index}"].setStyleSheet(_dot_style(pal, key, lit))
        labels[f"hd_name:{index}"].setText(_t(name_key))
        labels[f"hd_desc:{index}"].setText(_t(desc_key))

    labels["hd_style_label"].setText(_t("ui.page.hand.style_label"))
    labels["hd_style_value"].setText(_t(f"ui.page.hand.style.{saved['style']}"))
    labels["hd_sens_label"].setText(_t("ui.page.hand.sens_label"))
    labels["hd_sens_value"].setText(_t(f"ui.page.hand.sens.{saved['mode']}"))
    labels["hd_fade_label"].setText(_t("ui.page.hand.fade_label"))
    labels["hd_fade_value"].setText(
        _t("ui.page.hand.fade_fmt", seconds=f"{saved['fade']:g}"))
    for button_key in ("hd_style_btn", "hd_sens_btn", "hd_fade_btn"):
        if button_key in panel._buttons:
            panel._buttons[button_key].setText(_t("ui.page.hand.change"))
    labels["hd_privacy"].setText(_t("ui.page.hand.privacy"))


def _live_booleans() -> dict:
    """The published triple as `display_state`'s keyword arguments."""
    from ui import hand_display
    live = hand_display.live()
    return {'tracking': live.get('tracking', False),
            'hand': live.get('hand', False),
            'pinch': live.get('pinch', False)}


def _read_state() -> dict:
    """The adapter's read, with a failure answer that paints, not raises."""
    try:
        from actions.hand_display import read_state
        return read_state()
    except Exception as exc:  # noqa: BLE001 — a broken store paints defaults
        print(f"[JARVIS] hand settings not read — {type(exc).__name__}: {exc}")
        return {'style': 'skeleton', 'mode': 'balanced', 'ratio': 0.38, 'fade': 1.0}


def _dot_style(pal, key: str, lit: bool) -> str:
    """The card's dot: the generation-2 green marks the lit state, muted
    marks the rest — a status colour, not decoration."""
    if lit and key == 'active':
        colour = '#00ff88'   # ui/style2.py GREEN — the set's active colour
    elif lit:
        colour = pal['accent']
    else:
        colour = pal['muted']
    return f"background:{colour};border-radius:6px;"
