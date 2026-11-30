"""Board 30 — the generation-2 artboard "Status Tangan + Pengaturan".

WHAT THE PAGE IS
    The three hand-display states the artboard draws side by side — TIDAK ADA
    TANGAN / TANGAN TERDETEKSI / GESTUR AKTIF — lit from the feed's PUBLISHED
    truth (`ui.hand_display.live()`, not a guess), over the three real
    settings the artboard names: the display style (skeleton / dot / off —
    visual only, gestures keep working), the pinch sensitivity (the ratio the
    tracker measures with), and the fade window after a hand leaves the frame.

WHAT STAYS HONEST
    The privacy block is READ-ONLY and states what is already true of the
    pipeline: the camera indicator is always drawn while tracking runs, the
    frames are processed locally and never stored or sent (board 21's
    sentence). Sensitivity and fade cycle through values the backend really
    consumes; nothing on this page is decoration pretending to be a control.

Board number 30: the first generation-2 artboard to become a page.
"""
from __future__ import annotations

from ui.page_kit import at, text_box
from ui.tray_pages import _at


def hand_states() -> tuple:
    """The three cards, in artboard order: (state key, name key, desc key)."""
    return (('none', 'ui.page.hand.state.none', 'ui.page.hand.state.none_note'),
            ('detected', 'ui.page.hand.state.detected', 'ui.page.hand.state.detected_note'),
            ('active', 'ui.page.hand.state.active', 'ui.page.hand.state.active_note'))


def build_hand(panel, page) -> None:
    """The three state cards, the three cycles, and the read-only privacy rows."""
    from PyQt6.QtWidgets import QLabel, QPushButton

    page.hide()
    panel._pages["hand"] = page
    for index, (_key, name_key, desc_key) in enumerate(hand_states()):
        y = 128 + index * 68
        card = _at(page, QLabel, 24, y, 412, 58, "")
        card.setStyleSheet("border-radius:12px;")
        panel._labels[f"hd_card:{index}"] = card
        panel._labels[f"hd_dot:{index}"] = _at(page, QLabel, 38, y + 23, 12, 12, "")
        panel._labels[f"hd_name:{index}"] = _at(page, QLabel, 62, y + 8, 220, 20, "")
        desc = _at(page, QLabel, 62, y + 29, 362, 26, "")
        desc.setWordWrap(True)
        panel._labels[f"hd_desc:{index}"] = desc

    rows = (("hd_style", "hd_style_btn", 340),
            ("hd_sens", "hd_sens_btn", 388),
            ("hd_fade", "hd_fade_btn", 436))
    for label_key, button_key, y in rows:
        panel._labels[f"{label_key}_label"] = at(
            page, QLabel, text_box(24, y + 2, 10.5, width=210), "")
        panel._labels[f"{label_key}_value"] = at(
            page, QLabel, text_box(240, y, 10.5, width=120), "")
        button = QPushButton("", page)
        button.setGeometry(366, y - 1, 70, 26)
        button.setObjectName(button_key)
        button.clicked.connect(lambda _checked=False, k=button_key: panel._call("hand_cycle", k))
        panel._buttons[button_key] = button

    privacy = _at(page, QLabel, 24, 478, 412, 44, "")
    privacy.setWordWrap(True)
    panel._labels["hd_privacy"] = privacy
