"""The painters for board 6 — every pixel, and nothing that decides.

WHY THIS IS SEPARATE FROM `ui/voice_overlay.py`
    That module holds the window, the state and the rules; this one holds the
    Qt calls. Same split as `ui/tray_panel` / `ui/tray_paint`, and the same
    reason: the 600-line ceiling stopped the two being one file, and the line it
    fell on is a real boundary — everything here needs Qt, nothing here decides
    anything a test could not ask the overlay for.

WHAT IS DELIBERATELY NOT HERE
    * no state: every function takes the overlay and asks it;
    * no constants of its own — the artboard's numbers live in the overlay
      module, so a change to the layout is one edit in one place.

THE ONE RULE THAT MATTERS
    A failed repaint costs a frame. Every entry point swallows its exception and
    prints it, because the alternative is an exception escaping into the event
    loop of a window whose only job is to be looked at.
"""
from __future__ import annotations

from ui import voice_overlay as _model

#: The 21-landmark hand skeleton's bones, as landmark-index pairs. ONE table:
#: the overlay's tile paints it and the desktop's gen-2 stage paints the same
#: hand, so the two surfaces cannot disagree about what a hand is.
HAND_BONES = ((0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
              (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15),
              (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (17, 0))

# ── board 6's tokens, from `ui/tokens.py` ──────────────────────────
#
# THE SHEET IS UNUSUAL HERE AND THE CODE HAD DRIFTED FROM IT. Board 6 is drawn
# entirely with the same CYAN as every other artboard — the edge glow, the four
# 2 px border lines, the "MENDENGARKAN" label, the orb. This module used
# #00d4ff instead, in nine places: a lighter, bluer cyan that no other surface
# in the application uses. Beside the orb overlay it is visibly a different
# accent, and beside board 1's dashed box it is a different design.
#
# #1c3a4a (the camera tile's border) is the same story with a smaller gap:
# the sheet draws that tile with LINE_ACC (#243040). #7f97a6 is MUTED
# (#5e636c). #eaf6ff (the transcript) is TEXT (#ffffff).
CYAN = "#3486fe"
TEXT = "#ffffff"
MUTED = "#a6bbcb"
from ui.palette import APP as _APP
LINE_ACC = _APP["BORDER_A"]
PANEL = _APP["PANEL"]   # the transcript pill's surface, as the sheet fills it
TILE = "#071018"        # the camera inset, drawn as such in the sheet
_ORB_IMAGE = None




def _qt():
    """The six Qt names this module draws with, imported once per call.

    A module-level `from PyQt6 import ...` would make `ui.voice_paint`
    unimportable on a machine with no display, and every test in this repo runs
    on one.
    """
    from PyQt6.QtCore import QPointF, QRectF, Qt
    from PyQt6.QtGui import QColor, QPen, QRadialGradient


    return QPointF, QRectF, Qt, QColor, QPen, QRadialGradient


def paint_frame(painter, size, overlay) -> None:
    """Draw board 6, at whatever size the window actually is.

    `size` is the reference (1280, 720); everything below is in those
    coordinates and scaled once, at the top. That is why the artboard numbers
    are constants in this file rather than fractions: a future change to the
    window size must not require re-deriving the tile.
    """
    width, height = int(size[0]), int(size[1])
    if width <= 0 or height <= 0:
        return
    try:
        QPointF, QRectF, Qt, QColor, QPen, QRadialGradient = _qt()

        active = overlay.active
        alpha = overlay.glow()
        if active:
            painter.fillRect(QRectF(0, 0, width, height), QColor('#030912'))

        # Layered rounded strokes form the blue edge glow without claiming
        # anything about microphone permission or the health of a backend.
        if alpha > 0:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for inset, opacity, thickness in ((2, 25, 12), (4, 55, 6), (5, 230, 2)):
                edge = QColor(CYAN)
                edge.setAlphaF(opacity / 255.0)
                painter.setPen(QPen(edge, thickness))
                painter.drawRoundedRect(QRectF(inset, inset, width - inset * 2,
                                               height - inset * 2), 22, 22)

        _paint_camera(painter, overlay)
        if getattr(overlay, '_voice_orb', None) is None:
            _paint_orb(painter, overlay)
        _paint_live_levels(painter, overlay)
        _paint_pill(painter, overlay)
        _paint_words(painter, overlay)
        # The level bars are a listening readout: an overlay that is not
        # active draws neither them nor the edge, which is the same promise
        # the footnote's first line makes about the glow.
        # No microphone level reaches this overlay: don't draw a fake meter.
    except Exception as exc:                        # noqa: BLE001
        # A failed repaint costs a frame. Letting it escape would take down the
        # event loop of a window whose only job is to be seen.
        print(f"[JARVIS] Voice overlay: paint failed — "
              f"{type(exc).__name__}: {exc}")


def _paint_camera(painter, overlay) -> None:
    """Opt-in camera preview and genuine detector landmarks, never a fixture."""
    QPointF, QRectF, Qt, QColor, QPen, _QRadial = _qt()
    x, y, w, h = _model.CAMERA
    painter.setPen(QPen(QColor('#3a526a'), 1))
    painter.setBrush(QColor('#0b1520'))
    painter.drawRoundedRect(QRectF(x, y, w, h), 12, 12)
    painter.setPen(QColor('#67b8ff'))
    font = painter.font(); font.setPixelSize(11); painter.setFont(font)
    painter.drawText(QPointF(x + 14, y + 19), 'KONTROL GESTUR')
    image_rect = QRectF(x + 8, y + 27, w - 16, 86)
    painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(QColor('#07111c'))
    painter.drawRoundedRect(image_rect, 1, 1)
    image = getattr(overlay, '_camera_preview_image', None)
    if image is not None and overlay._camera_available:
        painter.drawImage(image_rect, image)
    points = getattr(overlay, '_gesture_points', ())
    # The generation-2 hand-display rules: the style setting decides WHAT is
    # drawn (full skeleton / cursor dot / nothing), the fade decides HOW MUCH
    # of it survives a hand that just left the frame. The camera tile above —
    # preview and chip — is the always-visible indicator and is drawn
    # regardless; gestures consume the same samples whatever is drawn here.
    from ui import hand_display
    if (overlay._camera_available and not overlay.gestures_paused
            and hand_display.hand_visible(overlay) and len(points) == 21):
        alpha = hand_display.hand_alpha(overlay)
        style = hand_display.hand_style()
        cyan = QColor('#68c9ff')
        painter.setOpacity(max(0.0, min(1.0, alpha)))
        if style == 'dot':
            hand = getattr(overlay, '_hand', None)
            if hand is not None:
                dot = QPointF(x + 8 + hand.x * (w - 16), y + 27 + hand.y * 86)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(cyan)
                painter.drawEllipse(dot, 3.0, 3.0)
                if bool(getattr(hand, 'pinch', False)):
                    ring = QColor(cyan); ring.setAlpha(110)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(ring, 1.5))
                    painter.drawEllipse(dot, 8.0, 8.0)
        else:
            positions = [QPointF(x + 8 + px * (w - 16), y + 27 + py * 86) for px, py in points]
            pen = QPen(cyan, 1.5); pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            for a, b in HAND_BONES:
                painter.drawLine(positions[a], positions[b])
            painter.setBrush(cyan)
            for point in positions:
                painter.drawEllipse(point, 2.5, 2.5)
        painter.setOpacity(1.0)
    # Board 21's privacy chip, drawn as the tile's own sentence: the capture
    # pipeline keeps frames in memory and drops them; nothing is written or
    # sent, and the tile says so where the camera is.
    from ui.voice_gesture_board import privacy_note
    painter.setPen(QColor('#7fa2c2'))
    font.setPixelSize(9); painter.setFont(font)
    painter.drawText(QPointF(x + 12, y + 129), privacy_note())
    painter.setPen(QColor('#b3c9da'))
    font.setPixelSize(10); painter.setFont(font)
    message = getattr(overlay, '_gesture_message',
                      _model.PAUSED_WORD if overlay.gestures_paused else _model.camera_label(overlay._camera_available))
    painter.drawText(QPointF(x + 12, y + 141), message)


def _paint_orb(painter, overlay) -> None:
    """Draw the shared workspace orb, with a fallback for Qt-less painters."""
    global _ORB_IMAGE
    QPointF, QRectF, Qt, QColor, QPen, QRadialGradient = _qt()
    x, y = _model.ORB_AT
    radius = _model.ORB_RADIUS
    try:
        from pathlib import Path
        from PyQt6.QtGui import QImage, QPainter
        if _ORB_IMAGE is None:
            image = QImage(str(Path(__file__).resolve().parent.parent / 'assets/workspace/orb-core.png'))
            if not image.isNull():
                image = image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
                mask = QRadialGradient(image.width() / 2, image.height() / 2, image.width() / 2)
                mask.setColorAt(0, QColor(0, 0, 0, 255))
                mask.setColorAt(.82, QColor(0, 0, 0, 255))
                mask.setColorAt(1, QColor(0, 0, 0, 0))
                layer = QPainter(image)
                layer.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
                layer.fillRect(image.rect(), mask)
                layer.end()
            _ORB_IMAGE = image
        if not _ORB_IMAGE.isNull():
            halo = QRadialGradient(QPointF(x, y), radius * 1.25)
            halo.setColorAt(0, QColor('#174a83')); halo.setColorAt(1, QColor(0, 0, 0, 0))
            painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(halo)
            painter.drawEllipse(QPointF(x, y), radius * 1.25, radius * 1.25)
            painter.drawImage(QRectF(x - radius * 1.25, y - radius * 1.25,
                                     radius * 2.5, radius * 2.5), _ORB_IMAGE)
            return
    except Exception:  # noqa: BLE001, S110 — Qt-less painters use the fallback below
        pass
    try:
        from ui.orb_paint import paint_ring
        paint_ring(painter, float(x), float(y), float(radius), mode='active',
                   state=overlay.state, level=getattr(overlay, '_audio_level', 0.0))
    except Exception as exc:                        # noqa: BLE001
        print(f"[JARVIS] Voice overlay: orb not drawn — {type(exc).__name__}: {exc}")


def _paint_live_levels(painter, overlay) -> None:
    """Dotted columns represent the current measured level, not a spectrum."""
    if not overlay.active:
        return
    _QPointF, QRectF, Qt, QColor, _QPen, _QRadial = _qt()
    level = max(0., min(1., getattr(overlay, '_audio_level', 0.0)))
    painter.setPen(Qt.PenStyle.NoPen)
    for x, factor in ((180, .30), (285, .60), (386, 1),
                      (886, 1), (987, .60), (1092, .30)):
        # One dim dot marks zero, rather than fabricating a live signal.
        count = int(level * 32 * factor)
        painter.setBrush(QColor('#163b60'))
        painter.drawRoundedRect(QRectF(x, 407, 8, 5), 2, 2)
        for i in range(count):
            painter.setBrush(QColor('#25dfb3' if i > 17 else '#36aaff'))
            painter.drawRoundedRect(QRectF(x, 407 - i * 8, 8, 5), 2, 2)


def _paint_pill(painter, overlay) -> None:
    """The transcript pill artboard `b04()` draws behind the transcript.

    The artboard fills a 640x76 rounded rect (`rect(tx, ty, tw, 76,
    "#101820", 26, LINE_ACC)`) with the panel surface and strokes it with the
    accent line, then sits the transcript and the level bars inside it. The
    overlay drew the pill's words but never the pill, so the transcript floated
    on the desktop with no surface under it. The pill is the transcript's
    surface: it is drawn with the panel fill and the accent-line border, at the
    artboard's radius, so the words and the bars have somewhere to sit.
    """
    QPointF, QRectF, Qt, QColor, QPen, _QRadial = _qt()
    left, top = _model.PILL_AT
    rect = QRectF(left, top, _model.PILL_W, _model.PILL_H)
    painter.setPen(QPen(QColor(LINE_ACC)))
    painter.setBrush(QColor(PANEL))
    painter.drawRoundedRect(rect, _model.PILL_RADIUS, _model.PILL_RADIUS)


def _draw_icon(painter, name, x, y, size=24):
    """The bundled vector icons (`ui.hud_icons`), with a glyph fallback.

    Same contract as `command_paint._draw_icon`: a Qt-less recording painter
    cannot load SVGs and falls back to a drawn diamond, so headless tests of
    the frame keep working.
    """
    try:
        from ui.command_paint import _draw_icon as draw

        draw(painter, name, x, y, size)
    except Exception:  # noqa: BLE001 — non-Qt painters cannot load SVGs
        from PyQt6.QtGui import QColor

        painter.setPen(QColor('#4ba2ff'))
        _text_like(painter, x, y, size, size)


def _text_like(painter, x, y, w, h):
    """The fallback diamond, drawn without a text call."""
    from PyQt6.QtCore import QPointF, Qt

    if hasattr(Qt, "PenStyle"):
        painter.setPen(Qt.PenStyle.NoPen)
    centre = QPointF(x + w / 2, y + h / 2)
    painter.drawEllipse(centre, w / 4, h / 4)


def _paint_words(painter, overlay) -> None:
    """The redesigned artboard's words: session chip, status, transcript."""
    QPointF, QRectF, Qt, QColor, QPen, _QRadial = _qt()
    font = painter.font()

    # THE SESSION CHIP, top-right: mic glyph, "Sesi suara", the state's dot
    # and word, the accent underline the artboard draws under it.
    active = overlay.state in ('listening', 'voice_idle')
    accent = QColor('#3486fe' if active else '#70aadb')
    chip_x, chip_y, chip_w, chip_h = 1064, 40, 196, 44
    painter.setPen(QPen(QColor('#1a2b47'), 1))
    painter.setBrush(QColor('#0b1526'))
    painter.drawRoundedRect(QRectF(chip_x, chip_y, chip_w, chip_h), 22, 22)
    _draw_icon(painter, 'mic', chip_x + 14, chip_y + 11, 22)
    painter.setPen(QColor(MUTED))
    font.setPixelSize(13); painter.setFont(font)
    painter.drawText(QPointF(chip_x + 44, chip_y + 27), 'Sesi suara')
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(accent))
    painter.drawEllipse(QPointF(chip_x + 124, chip_y + 22), 4, 4)
    painter.setPen(QColor(TEXT))
    painter.drawText(QPointF(chip_x + 136, chip_y + 27),
                     'Aktif' if active else _model.status_word(overlay.state))
    try:
        painter.setPen(QPen(QColor('#3486fe'), 2.6))
        painter.drawLine(QPointF(chip_x + 44, chip_y + chip_h - 6),
                         QPointF(chip_x + chip_w - 18, chip_y + chip_h - 6))
    except Exception:                               # noqa: BLE001, S110
        pass                                        # a decoration, never fatal

    # THE STATUS WORD, centred above the orb with its dot — the artboard
    # moves the state out of the corner to where the eyes already are.
    font.setPixelSize(17); painter.setFont(font)
    word = _model.status_word(overlay.state)
    word_w = _half_width(painter, word)
    dot_x = 640 - word_w - 18
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor('#3486fe') if active else QColor('#25405a'))
    painter.drawEllipse(QPointF(dot_x, 97), 5, 5)
    painter.setPen(QColor(TEXT))
    painter.drawText(QPointF(640 - word_w + 10, 103), word)

    # The transcript pill's words, with the LIVE-TRANSCRIPT chip top-right
    # and the LEVEL TRACK top-left — the pill's own top band — so the words
    # below are never crossed by either. An empty transcript draws neither
    # chip nor words; an idle level draws the track at zero.
    pill_left, pill_top = _model.PILL_AT
    level = max(0., min(1., getattr(overlay, '_audio_level', 0.0)))
    track_w, track_h = 220, 6
    track_x, track_y = pill_left + 18, pill_top + 20
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor('#0f1c30'))
    painter.drawRoundedRect(QRectF(track_x, track_y, track_w, track_h), 3, 3)
    if level > 0:
        painter.setBrush(QColor('#3486fe'))
        painter.drawRoundedRect(QRectF(track_x, track_y,
                                       max(6.0, track_w * level), track_h), 3, 3)
    painter.setPen(QColor(MUTED))
    font.setPixelSize(11); painter.setFont(font)
    painter.drawText(QPointF(track_x + track_w + 10, track_y + 6),
                     f'{round(level * 100)}%')

    transcript = _model.lines_for(overlay.transcript, 54)[:2]
    if transcript:
        chip_w2, chip_h2 = 150, 26
        chip_x2 = pill_left + _model.PILL_W - chip_w2 - 18
        chip_y2 = pill_top + 12
        painter.setPen(QPen(QColor('#243c66'), 1))
        painter.setBrush(QColor('#122239'))
        painter.drawRoundedRect(QRectF(chip_x2, chip_y2, chip_w2, chip_h2), 13, 13)
        painter.setPen(QColor('#cfe0f0'))
        font.setPixelSize(11); painter.setFont(font)
        painter.drawText(QPointF(chip_x2 + 14, chip_y2 + 17), 'Transkrip langsung')
        font.setPixelSize(19); painter.setFont(font); painter.setPen(QColor(TEXT))
        for index, line in enumerate(transcript):
            painter.drawText(QPointF(640 - _half_width(painter, line),
                                     588 + index * 23), line)
    # The answer reads UNDER the control row, on the footnote's band but
    # centred — the footnote is the left third, the answer the middle.
    font.setPixelSize(14); painter.setFont(font); painter.setPen(QColor('#c0d3e3'))
    answer = _model.lines_for(overlay.answer, 76)[:1]
    for line in answer:
        painter.drawText(QPointF(640 - _half_width(painter, line), 706), line)
    font.setPixelSize(10); painter.setFont(font); painter.setPen(QColor(MUTED))
    painter.drawText(QPointF(*_model.FOOTNOTE_AT), _model.footnote())


def _paint_waveform(painter, overlay) -> None:
    """The five level bars `b04()` draws at the right end of the transcript.

    The artboard's pill carries a five-bar listening-level readout at its
    right edge — `for i, h in enumerate((8, 16, 26, 14, 6))`. The overlay
    drew the pill's words but never the bars, so the readout was absent. They
    are a fixed shape: 4 px wide, 12 px pitch, centred on the transcript row,
    in the accent cyan at 80 % opacity.
    """
    _QPointF, QRectF, Qt, QColor, QPen, _QRadial = _qt()
    base_x, base_y = _model.WAVEFORM_AT
    colour = QColor(CYAN)
    colour.setAlphaF(_model.WAVEFORM_ALPHA)
    painter.setPen(QPen(colour))
    painter.setBrush(Qt.BrushStyle.SolidPattern)
    for index, height in enumerate(_model.WAVEFORM_BARS):
        bar_x = base_x + index * _model.WAVEFORM_PITCH
        top = base_y - height / 2.0
        painter.drawRect(QRectF(bar_x, top, _model.WAVEFORM_WIDTH, height))


def _half_width(painter, text: str) -> float:
    """Half the drawn width, so a centred line is centred.

    `QFontMetrics.horizontalAdvance` is the correct call and is used when it
    exists; the stub has no metrics, and a centring that raised would take the
    whole frame down — so the fallback estimates from the character count,
    which is wrong by a few pixels and never by a crash.
    """
    try:
        metrics = painter.fontMetrics()
        return metrics.horizontalAdvance(text) / 2.0
    except Exception:                               # noqa: BLE001
        return len(text) * 3.2


# ── the control row ─────────────────────────────────────────────────────

# ── the redesigned artboard's control row (artboard-voice-mode.png) ──────
# REAL widget tiles (built by `voice_paint.build_control_row`), so the
# geometry lives with the frame's other artboard numbers.
TILE_W, TILE_H, TILE_PITCH = 112, 52, 116
TILE_ROW_Y = 642
TILE_ROW_X0 = 452

def build_control_row(overlay, window) -> None:
    """The artboard's bottom tiles as REAL controls, one action each.

    The painter draws the frame; these tiles are widgets because a
    control that only looked pressed would be a drawing, not a button.
    A tile whose handler the wiring did not supply is NOT built —
    the row keeps its own honesty slot for a backend that is not there.
    THE WHOLE ROW IS A DECORATION'S BETTER COUSIN: on a Qt that cannot
    build buttons (a recording stub, a headless build) the frame still
    starts, Esc still closes, and the row is simply absent.
    """
    try:
        _build_tiles(overlay, window)
    except Exception as exc:                     # noqa: BLE001
        print(f"[JARVIS] Voice overlay: control row unavailable — "
              f"{type(exc).__name__}: {exc}")


def _build_tiles(overlay, window) -> None:
    from PyQt6.QtCore import QSize
    from PyQt6.QtGui import QIcon
    from PyQt6.QtWidgets import QPushButton

    try:
        from ui import tray_glyphs
    except Exception:                            # noqa: BLE001
        tray_glyphs = None

    TILE = ('QPushButton { background:rgba(11,21,38,220); color:#cfe0f0;'
            'border:1px solid #1a2b47; border-radius:12px; font-size:12px;'
            'padding-top:6px; padding-bottom:4px; }'
            'QPushButton:hover { background:rgba(18,34,57,230); }')

    def tile(label, icon_key, handler, accessible):
        button = QPushButton(label, window)
        button.setGeometry(*_tile_rect(overlay))
        if tray_glyphs is not None:
            button.setIcon(QIcon(tray_glyphs.pixmap(icon_key, '#58aaff', 22)))
            button.setIconSize(QSize(22, 22))
        button.setAccessibleName(accessible)
        button.setStyleSheet(TILE)
        button.clicked.connect(lambda _checked=False: handler())
        button.show()
        overlay._tiles.append(button)
        overlay._tile_index += 1
        return button

    overlay._tiles = []
    overlay._tile_index = 0
    if overlay._on_pause is not None:
        tile("Hentikan", "pause", _press_pause,
             "Hentikan pelacakan gestur")
    if overlay._on_camera is not None:
        tile("Kamera", "camera", _press_camera,
             "Nyalakan atau matikan kamera gestur")
    tile("Tutup", "close", overlay.handle_escape, "Tutup tampilan suara (Esc)")

def _tile_rect(overlay):
    """The next tile slot, left to right, at the artboard's bottom row."""
    x = TILE_ROW_X0 + overlay._tile_index * TILE_PITCH
    return (x, TILE_ROW_Y, TILE_W, TILE_H)

def _press_pause(overlay) -> None:
    try:
        overlay._on_pause()
    except Exception as exc:                     # noqa: BLE001
        print(f"[JARVIS] Voice overlay: pause refused — "
              f"{type(exc).__name__}: {exc}")

def _press_camera(overlay) -> None:
    try:
        overlay._on_camera()
    except Exception as exc:                     # noqa: BLE001
        print(f"[JARVIS] Voice overlay: camera toggle refused — "
              f"{type(exc).__name__}: {exc}")
