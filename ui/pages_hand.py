"""Board 30 — the generation-2 artboard "Perilaku Tampilan Tangan".

WHAT THE PAGE IS (artboard-02.jpg, `design/redesign2/`)
    Three numbered state cards — 1 · Tidak ada tangan, 2 · Tangan terdeteksi,
    3 · Gestur aktif — each with a painted hand glyph, lit from the feed's
    PUBLISHED truth (`ui.hand_display.live()`); the settings card under them
    with the three real controls the artboard names:

    * Gaya visual — an OPTION LIST (Kerangka penuh / Hanya kursor titik /
      Mati (gestur tetap bekerja)): selecting a row writes that style.
      Visual only; the sentence says gestures keep working.
    * Sensitivitas gestur — the artboard's Rendah–Tinggi slider, as its three
      discrete stops (Rendah / Sedang / Tinggi) selected directly; the
      tracker measures with the saved ratio from the next frame.
    * Hilang otomatis setelah — the fade window, value + "Ubah".

    And the PRIVACY column as three pill rows stating what is already true:
    the camera indicator always shows, video is processed on the device, and
    gesture recordings are "Mati" — nothing is recorded, so the row says so
    instead of offering a switch nothing would honour.

Board number 30: the first generation-2 artboard to become a page.
"""
from __future__ import annotations

from ui.tray_pages import _at


#: The style option list, in artboard order: (style id, i18n key).
STYLE_OPTIONS = (('skeleton', 'ui.page.hand.style.skeleton'),
                 ('dot', 'ui.page.hand.style.dot'),
                 ('off', 'ui.page.hand.style.off'))

#: The sensitivity stops, low → high: (mode id, i18n key). The artboard's
#: slider reads Rendah → Tinggi; these are its three stops.
SENSITIVITY_STOPS = (('relaxed', 'ui.page.hand.sens.relaxed'),
                     ('balanced', 'ui.page.hand.sens.balanced'),
                     ('sensitive', 'ui.page.hand.sens.sensitive'))


def hand_states() -> tuple:
    """The three cards, in artboard order: (state key, name key, note key)."""
    return (('none', 'ui.page.hand.state.none', 'ui.page.hand.state.none_note'),
            ('detected', 'ui.page.hand.state.detected', 'ui.page.hand.state.detected_note'),
            ('active', 'ui.page.hand.state.active', 'ui.page.hand.state.active_note'))


def build_hand(panel, page) -> None:
    """The three state cards, the settings card, and the privacy pills."""
    from PyQt6.QtWidgets import QLabel, QPushButton

    page.hide()
    panel._pages["hand"] = page

    # ── the three numbered state cards, glyph left, caption right ─────────
    for index, (_key, name_key, note_key) in enumerate(hand_states()):
        y = 96 + index * 72
        card = _at(page, QLabel, 24, y, 412, 64, "")
        card.setStyleSheet("border-radius:12px;")
        panel._labels[f"hd_card:{index}"] = card
        panel._labels[f"hd_glyph:{index}"] = _at(page, QLabel, 32, y + 6, 52, 52, "")
        panel._labels[f"hd_name:{index}"] = _at(page, QLabel, 96, y + 8, 300, 18, "")
        note = _at(page, QLabel, 96, y + 27, 334, 34, "")
        note.setWordWrap(True)
        panel._labels[f"hd_note:{index}"] = note

    # ── the settings card: option list, sensitivity stops, fade row ───────
    panel._labels["hd_settings_header"] = _at(page, QLabel, 24, 316, 300, 16, "")
    for index, (style_id, _key) in enumerate(STYLE_OPTIONS):
        y = 334 + index * 34
        option = QPushButton("", page)
        option.setGeometry(24, y, 412, 30)
        option.setObjectName(f"hd_style:{style_id}")
        option.setCheckable(True)
        option.setCursor(page.cursor())
        option.clicked.connect(lambda _checked=False, sid=style_id:
                               panel._call("hand_cycle", "hd_style", sid))
        panel._buttons[f"hd_style:{style_id}"] = option
        panel._labels[f"hd_style_dot:{style_id}"] = _at(page, QLabel, 414, y + 10, 10, 10, "")

    panel._labels["hd_sens_label"] = _at(page, QLabel, 24, 440, 240, 16, "")
    for index, (mode_id, _key) in enumerate(SENSITIVITY_STOPS):
        stop = QPushButton("", page)
        stop.setGeometry(24 + index * 140, 458, 132, 30)
        stop.setObjectName(f"hd_sens:{mode_id}")
        stop.setCheckable(True)
        stop.setCursor(page.cursor())
        stop.clicked.connect(lambda _checked=False, mid=mode_id:
                             panel._call("hand_cycle", "hd_sens", mid))
        panel._buttons[f"hd_sens:{mode_id}"] = stop

    panel._labels["hd_fade_label"] = _at(page, QLabel, 24, 500, 220, 16, "")
    panel._labels["hd_fade_value"] = _at(page, QLabel, 250, 500, 100, 16, "")
    fade_button = QPushButton("", page)
    fade_button.setGeometry(350, 497, 86, 26)
    fade_button.setObjectName("hd_fade_btn")
    fade_button.clicked.connect(lambda _checked=False:
                                panel._call("hand_cycle", "hd_fade_btn"))
    panel._buttons["hd_fade_btn"] = fade_button

    # ── the privacy pills: the build's own truths, stated not switched ─────
    panel._labels["hd_privacy_header"] = _at(page, QLabel, 24, 534, 120, 16, "")
    for index, key in enumerate(('camera', 'local', 'record')):
        y = 552 + index * 30
        pill = _at(page, QLabel, 24, y, 412, 26, "")
        pill.setStyleSheet("border-radius:13px;")
        panel._labels[f"hd_privacy_pill:{key}"] = pill
        dot = _at(page, QLabel, 38, y + 8, 10, 10, "")
        dot.setStyleSheet("border-radius:5px;")
        panel._labels[f"hd_privacy_dot:{key}"] = dot
        panel._labels[f"hd_privacy_text:{key}"] = _at(page, QLabel, 58, y + 4, 260, 18, "")
        panel._labels[f"hd_privacy_value:{key}"] = _at(page, QLabel, 330, y + 4, 92, 18, "")
