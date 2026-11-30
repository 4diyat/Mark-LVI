"""The painter for board 30 — the generation-2 hand-behaviour page (artboard-02).

WHY ITS OWN MODULE
    `pages_paint.py` sits exactly at the 600-line ceiling, and `tray_paint`
    resolves painters by name on that module; this one is the sanctioned
    second home. `tray_paint.paint_board_pages` falls back here for any name
    it cannot find on `pages_paint`, so the painter table stays one list.

EVERYTHING LIT IS THE PUBLISHED TRUTH
    The three state cards read `ui.hand_display.live()` — what the feed last
    pumped — through the same pure `display_state` the tests hold; the
    settings rows read the adapter's store read. A card that is not true is
    simply not lit; no card invents a hand. The privacy pills state the
    build's own facts (indicator always on, local processing, no recording)
    with the green dot only where the fact is true.

THE GLYPHS
    The artboard's three card illustrations, drawn once and cached: a dotted
    circle (no hand), a thin hand outline (detected), the same hand lit with
    a glowing pinch dot (active). Painted at paint time — real Qt only — and
    reused from the cache on every later refresh.
"""
from __future__ import annotations

from ui.pages_hand import SENSITIVITY_STOPS, STYLE_OPTIONS, hand_states
from ui.tray_panel_model import _t
from ui.tray_pages import PALETTES

_GLYPH_CACHE: dict = {}


def paint_hand(panel, snap) -> None:
    """Board 30's cards, settings and privacy pills, from published truth."""
    from ui import hand_display

    labels, pal = panel._labels, PALETTES[panel._theme]
    state = hand_display.display_state(**_live_booleans())
    saved = _read_state()
    card_style = (f"background:{pal['card']};border:1px solid {pal['line']};"
                  "border-radius:12px;")
    pill_style = (f"background:{pal['card']};border:1px solid {pal['line']};"
                  "border-radius:13px;")

    # ── the three numbered cards ──────────────────────────────────────────
    for index, (key, name_key, note_key) in enumerate(hand_states()):
        lit = key == state
        active = lit and key == 'active'
        labels[f"hd_card:{index}"].setStyleSheet(_lit_card(card_style, pal, active, lit))
        labels[f"hd_glyph:{index}"].setPixmap(_glyph(key, pal, active))
        number = f"{index + 1} · "
        name = labels[f"hd_name:{index}"]
        name.setText(number + _t(name_key))
        name.setStyleSheet(_name_style(pal, active))
        # `label` substitutes str.format and is loud when a field is MISSING;
        # an extra kwarg on a template without the slot is harmless, so every
        # note gets the seconds — the one template that uses it renders it.
        seconds = _t("ui.page.hand.fade_short", seconds=f"{saved['fade']:g}")
        labels[f"hd_note:{index}"].setText(_t(note_key, seconds=seconds))

    # ── the settings card ─────────────────────────────────────────────────
    labels["hd_settings_header"].setText(_t("ui.page.hand.settings_header"))
    labels["hd_settings_header"].setStyleSheet(_header_style(pal))
    for style_id, key in STYLE_OPTIONS:
        chosen = saved['style'] == style_id
        button = panel._buttons[f"hd_style:{style_id}"]
        button.setText(' ' + _t(key))
        button.setCheckable(True)
        button.setChecked(chosen)
        button.setStyleSheet(_option_style(pal, chosen))
        dot = labels[f"hd_style_dot:{style_id}"]
        dot.setVisible(chosen)
        dot.setStyleSheet(f"background:{pal['accent']};border-radius:5px;"
                          if chosen else "border-radius:5px;")
    labels["hd_sens_label"].setText(_t("ui.page.hand.sens_label"))
    labels["hd_sens_label"].setStyleSheet(_field_style(pal))
    for mode_id, key in SENSITIVITY_STOPS:
        chosen = saved['mode'] == mode_id
        button = panel._buttons[f"hd_sens:{mode_id}"]
        button.setText(_t(key))
        button.setCheckable(True)
        button.setChecked(chosen)
        button.setStyleSheet(_option_style(pal, chosen))
    labels["hd_fade_label"].setText(_t("ui.page.hand.fade_label"))
    labels["hd_fade_label"].setStyleSheet(_field_style(pal))
    labels["hd_fade_value"].setText(_t("ui.page.hand.fade_fmt", seconds=f"{saved['fade']:g}"))
    labels["hd_fade_value"].setStyleSheet(_field_style(pal))
    panel._buttons["hd_fade_btn"].setText(_t("ui.page.hand.change"))

    # ── the privacy pills: the build's facts ──────────────────────────────
    labels["hd_privacy_header"].setText(_t("ui.page.hand.privacy_header"))
    labels["hd_privacy_header"].setStyleSheet(_header_style(pal))
    truths = {'camera': True, 'local': True, 'record': False}
    for key in ('camera', 'local', 'record'):
        labels[f"hd_privacy_pill:{key}"].setStyleSheet(pill_style)
        dot = labels[f"hd_privacy_dot:{key}"]
        if truths[key]:
            dot.setStyleSheet("background:#00ff88;border-radius:5px;")   # style2 GREEN
        else:
            dot.setStyleSheet(f"background:{pal['muted']};border-radius:5px;")
        dot.setVisible(True)
        text = labels[f"hd_privacy_text:{key}"]
        text.setText(_t(f"ui.page.hand.privacy.{key}"))
        text.setStyleSheet(_field_style(pal))
        value = labels[f"hd_privacy_value:{key}"]
        value.setText("" if truths[key] else _t("ui.page.hand.privacy.off"))
        value.setStyleSheet(_field_style(pal))


def _lit_card(card_style, pal, active: bool, lit: bool) -> str:
    """The card frame: green for the ACTIVE card, accent for detected."""
    if active:
        return (f"background:{pal['card']};border:1px solid #00ff88;"
                "border-radius:12px;")
    if lit:
        return (f"background:{pal['card']};border:1px solid {pal['accent']};"
                "border-radius:12px;")
    return card_style


def _name_style(pal, active: bool) -> str:
    """The active card's caption reads green, per the artboard."""
    return "color:#00ff88;font-size:13px;font-weight:600;" if active \
        else f"color:{pal['text']};font-size:13px;font-weight:600;"


def _header_style(pal) -> str:
    return f"color:{pal['accent']};font-size:12px;font-weight:600;"


def _field_style(pal) -> str:
    return f"color:{pal['text']};font-size:11px;"


def _option_style(pal, chosen: bool) -> str:
    """The option rows: the artboard's selected pill (accent fill) or plain."""
    if chosen:
        return (f"QPushButton {{ background:{pal['accent']}; color:{pal['on_accent']};"
                "border:1px solid transparent; border-radius:15px; font-size:11px;"
                "text-align:left; padding:0 12px; }")
    return (f"QPushButton {{ background:{pal['card']}; color:{pal['text']};"
            f"border:1px solid {pal['line']}; border-radius:15px; font-size:11px;"
            "text-align:left; padding:0 12px; } "
            f"QPushButton:hover {{ border-color:{pal['line_accent']}; }}")


def _glyph(state: str, pal, active: bool):
    """The card's illustration: dotted circle, thin hand, or lit hand.

    Drawn once per (state, lit) pair and cached — a pixmap factory that runs
    only under real Qt, at paint time.
    """
    key = (state, active, pal['accent'])
    if key in _GLYPH_CACHE:
        return _GLYPH_CACHE[key]
    from PyQt6.QtCore import QPointF, QRectF, Qt
    from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap

    pixmap = QPixmap(52, 52)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    centre = QPointF(26, 26)
    body = QColor('#bcd9f5')
    if state == 'none':
        # The artboard's dotted circle with a dim centre dot.
        dot_colour = QColor(pal['muted'])
        pen = QPen(dot_colour, 1.2, Qt.PenStyle.DotLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(centre, 18, 18)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(dot_colour)
        painter.drawEllipse(centre, 3, 3)
    else:
        colour = QColor('#eef7ff' if active else body)
        pen = QPen(colour, 2.2 if active else 1.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        # Palm, then five fingers fanning from its top edge.
        painter.drawEllipse(QRectF(16, 26, 20, 22))
        for tip_x, tip_y in ((18, 12), (23, 8), (29, 7), (35, 10), (40, 16)):
            painter.drawLine(QPointF(26 + (tip_x - 26) * .45, 30),
                             QPointF(tip_x, tip_y))
        if active:
            # The glowing pinch dot at the thumb tip (style2 GREEN).
            from PyQt6.QtGui import QRadialGradient
            pinch = QPointF(19, 16)
            glow = QRadialGradient(pinch, 9)
            glow.setColorAt(0, QColor(0, 255, 136, 190))
            glow.setColorAt(1, QColor(0, 255, 136, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(pinch, 9, 9)
            painter.setBrush(QColor('#00ff88'))
            painter.drawEllipse(pinch, 3.2, 3.2)
    painter.end()
    _GLYPH_CACHE[key] = pixmap
    return pixmap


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
