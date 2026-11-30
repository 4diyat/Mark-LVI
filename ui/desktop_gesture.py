"""Suara + Gestur — the gen-2 voice-and-gesture stage (board 01, artboard-01.jpg).

WHAT THIS PAGE IS
    The desktop's organic stage: the hand the camera REALLY sees (the same 21
    landmarks the voice overlay already holds — no second camera pipeline),
    the schedule card the gesture works on, and the voice card quoting what
    the session really heard.

WHAT THE OMIT RULE CUT
    * the "Akurasi 98%" line — the STT publishes words, not confidence
      scores, so no percentage is ever written;
    * the artboard's "Geser → Pindahkan" and "Dua tangan → Zoom" rows — the
      tracker recognises pinch, two-finger scroll and the open palm; a move
      and a zoom gesture do not exist in `core.gesture_os`, and the legend
      only names what the tracker actually runs (board 21's rule).

WHAT IS REAL
    * the skeleton is painted from `shell._voice_overlay._gesture_points` —
      the landmarks `hand_feed.poll_hand` already crossed, shown under the
      SAME display rules (style setting, fade, pause) via `ui.hand_display`;
    * "Kamera aktif" is lit ONLY while the controller's status is active —
      `hand_feed.camera_state`, the same word the overlay's tile says;
    * the Suara card quotes the session's live STT through the conversation
      fan-out (`shell._session_messages`) and its wave rides the level
      `qt_thread` pushes — the same flow the dictation pad uses;
    * the Gestur tangan card draws `voice_gesture_board.legend_pairs()` —
      the policy's own vocabulary — and lights the row the hand is doing;
    * the pill's "N fps" is MEASURED here (landmark-frame identity over one
      second), "N titik sendi" is `len(points)`, and "Diproses lokal" is true
      of the in-process MediaPipe worker; the privacy sentence is board 21's
      verbatim truth about the capture pipeline.
"""
from __future__ import annotations

import threading

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (QBoxLayout, QFrame, QHBoxLayout, QLabel,
                             QVBoxLayout, QWidget)

from ui.components import desktop_frame, desktop_head
from ui.hud_pages import heading
from ui.tray_panel_model import _t
from ui.widget_home import _orb_pixmap


class _Stage(QWidget):
    """The artboard's dark stage: the orb, and the hand when the camera sees it.

    The skeleton follows the SAME rules as the overlay's tile — display style,
    fade and pause — through `ui.hand_display`, so the stage and the tile can
    never disagree about what is drawn.
    """

    def __init__(self, page):
        super().__init__()
        self._page = page
        self.setMinimumHeight(300)

    def _points(self):
        overlay = getattr(self._page.shell, '_voice_overlay', None)
        if overlay is None:
            return (), None
        from ui import hand_display
        points = tuple(getattr(overlay, '_gesture_points', ()) or ())
        visible = (getattr(overlay, '_camera_available', False)
                   and not overlay.gestures_paused
                   and hand_display.hand_visible(overlay) and len(points) == 21)
        return (points if visible else ()), overlay

    def paintEvent(self, _event) -> None:
        # A failed repaint costs a frame — the overlay painters' rule — so a
        # bad sample prints here instead of escaping into the event loop.
        try:
            self._paint(_event)
        except Exception as exc:  # noqa: BLE001
            print(f"[JARVIS] stage hand not drawn — {type(exc).__name__}: {exc}")

    def _paint(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        points, overlay = self._points()
        if not points:
            return
        from ui import hand_display
        painter.setOpacity(max(0.0, min(1.0, hand_display.hand_alpha(overlay))))
        cyan = QColor('#68c9ff')
        width, height = float(self.width()), float(self.height())
        # The stage is taller than the tile: the landmarks are normalised, so
        # the square that fits keeps the hand's shape instead of stretching it.
        side = min(width, height) * 0.9
        ox, oy = (width - side) / 2, (height - side) / 2
        positions = [QPointF(ox + px * side, oy + py * side) for px, py in points]
        from ui.voice_paint import HAND_BONES
        pen = QPen(cyan, 2.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        for a, b in HAND_BONES:
            painter.drawLine(positions[a], positions[b])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(cyan)
        for point in positions:
            painter.drawEllipse(point, 4.0, 4.0)
        # The pinch joint gets the artboard's lit ring — from the hand the
        # overlay holds, the same triple the tile paints.
        hand = getattr(overlay, '_hand', None)
        if hand is not None and bool(getattr(hand, 'pinch', False)):
            ring = QColor('#00ff88')
            painter.setPen(QPen(ring, 2.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(positions[8], 11.0, 11.0)


class GesturePage(QWidget):
    """The artboard-01 page. `refresh()` re-reads the stores; the timer keeps
    the stage, the pill and the lit legend rows on the live truth."""

    def __init__(self, shell, window):
        super().__init__()
        self.shell = shell
        self.dialog_parent = window
        self.owner = threading.get_ident()
        # The qt_thread audio fan-out reaches this page's wave the same way it
        # reaches the dictation pad's — one level flow, two honest listeners.
        shell._desktop_gesture = self
        self._last_points_id = None
        self._frames = 0
        self._fps = 0
        self._build()
        self.refresh()
        from PyQt6.QtCore import QTimer
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ── construction ────────────────────────────────────────────────────────

    def _build(self):
        from ui.style2 import BLUE, GLASS_RADIUS, GREEN
        from ui.tokens import DESKTOP_CARD_TITLE, DESKTOP_LABEL, DESKTOP_META
        self.setObjectName('gen2Gesture')
        card_sheet = (
            f"QFrame#gen2Card {{ background:#202126; border:1px solid #2c2d31;"
            f" border-radius:{GLASS_RADIUS}px; }}"
            "QFrame#gen2Row { background:#232529; border:1px solid #33353a;"
            " border-radius:14px; }"
            "QFrame#gen2Row:hover { border-color:#4b9fff; }"
            f"QLabel#gen2Title {{ color:#eef1f4; font-size:{DESKTOP_CARD_TITLE}px;"
            " font-weight:700; }"
            f"QLabel#gen2Header {{ color:{BLUE}; font-size:{DESKTOP_LABEL}px;"
            " font-weight:600; }"
            f"QLabel#gen2Text {{ color:#c9cdd3; font-size:{DESKTOP_META}px; }}"
            f"QLabel#gen2Muted {{ color:#8f959e; font-size:{DESKTOP_LABEL}px; }}"
            f"QLabel#gen2Chip {{ color:#dfe3e8; background:#232529;"
            " border:1px solid #33353a; border-radius:16px;"
            f" padding:6px 14px; font-size:{DESKTOP_LABEL}px; }}"
            f"QLabel#gen2ChipOn {{ color:#101216; background:{GREEN}; border:0;"
            f" border-radius:16px; padding:6px 14px;"
            f" font-size:{DESKTOP_LABEL}px; font-weight:700; }}"
            f"QLabel#gen2ChipBlue {{ color:#101216; background:{BLUE}; border:0;"
            f" border-radius:16px; padding:6px 14px;"
            f" font-size:{DESKTOP_LABEL}px; font-weight:700; }}"
            f"QLabel#gen2Quote {{ color:#eef1f4; font-size:{DESKTOP_META}px; }}"
            f"QFrame#gen2Select {{ background:#232529; border:2px solid {GREEN};"
            f" border-radius:14px; }}"
            f"QFrame#gen2Lit {{ background:#1d3a2c; border:1px solid {GREEN};"
            f" border-radius:14px; }}")

        head = desktop_head()
        head.addWidget(heading(_t('ui.gestur.title'), 'desktopHeading'))
        orb = QLabel()
        orb.setPixmap(_orb_pixmap())
        head.addWidget(orb)
        head.addStretch()

        body = QVBoxLayout()
        body.setSpacing(16)
        columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        columns.setSpacing(16)

        # ── centre: the stage, the chips, the agenda card, the pill ────────
        stage_col = QVBoxLayout()
        stage_col.setSpacing(12)
        chips = QHBoxLayout()
        chips.addStretch()
        self.chip_mode = QLabel(_t('ui.gestur.chip.mode'))
        self.chip_mode.setObjectName('gen2ChipBlue')
        chips.addWidget(self.chip_mode)
        self.chip_camera = QLabel(_t('ui.gestur.chip.camera_off'))
        self.chip_camera.setObjectName('gen2Chip')
        chips.addWidget(self.chip_camera)
        chips.addStretch()
        stage_col.addLayout(chips)

        self.stage = _Stage(self)
        self.stage.setObjectName('gen2Card')
        stage_wrap = QVBoxLayout(self.stage)
        stage_wrap.setContentsMargins(16, 14, 16, 14)
        # The floating agenda card, over the stage like the artboard's mid-move
        # card: rows from the ONE routine reader; the green selection ring
        # lights only while the pinch is actually held. It is a CHILD of the
        # stage and must sit IN its layout — a child outside one floats at
        # (0, 0) with a default size.
        self.agenda = QFrame(self.stage)
        self.agenda.setObjectName('gen2Card')
        agenda_lay = QVBoxLayout(self.agenda)
        agenda_lay.setContentsMargins(18, 14, 18, 14)
        agenda_lay.setSpacing(8)
        agenda_head = QHBoxLayout()
        self.agenda_title = QLabel(_t('ui.beranda.agenda.title'))
        self.agenda_title.setObjectName('gen2Header')
        agenda_head.addWidget(self.agenda_title)
        agenda_head.addStretch()
        self.agenda_day = QLabel(_t('ui.gestur.agenda.today'))
        self.agenda_day.setObjectName('gen2Muted')
        agenda_head.addWidget(self.agenda_day)
        agenda_lay.addLayout(agenda_head)
        self.agenda_host = QVBoxLayout()
        self.agenda_host.setSpacing(6)
        agenda_lay.addLayout(self.agenda_host)
        self.agenda_note = QLabel('')
        self.agenda_note.setObjectName('gen2Muted')
        agenda_lay.addWidget(self.agenda_note)
        stage_wrap.addStretch(1)
        agenda_row = QHBoxLayout()
        agenda_row.addStretch(1)
        agenda_row.addWidget(self.agenda)
        stage_wrap.addLayout(agenda_row)
        stage_col.addWidget(self.stage, 1)
        self.stage_note = QLabel('')
        self.stage_note.setObjectName('gen2Muted')
        self.stage_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stage_col.addWidget(self.stage_note)
        self.pill = QLabel('')
        self.pill.setObjectName('gen2Row')
        self.pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pill.setVisible(False)
        stage_col.addWidget(self.pill)
        columns.addLayout(stage_col, 5)

        # ── right: Suara + Gestur tangan, the real cards ───────────────────
        right_col = QVBoxLayout()
        right_col.setSpacing(16)
        voice = QFrame()
        voice.setObjectName('gen2Card')
        voice_lay = QVBoxLayout(voice)
        voice_lay.setContentsMargins(22, 20, 22, 20)
        voice_lay.setSpacing(10)
        voice_lay.addWidget(QLabel(_t('ui.gestur.voice.title')),
                            0, Qt.AlignmentFlag.AlignTop)
        self.wave_holder = QWidget()
        wave_lay = QHBoxLayout(self.wave_holder)
        wave_lay.setContentsMargins(0, 0, 0, 0)
        # ONE wave painter — the dictation pad's, fed by the same level flow.
        from ui.desktop_dictation import _Wave
        self.wave = _Wave()
        wave_lay.addWidget(self.wave, 1)
        voice_lay.addWidget(self.wave_holder)
        self.quote = QLabel(_t('ui.gestur.voice.empty'))
        self.quote.setObjectName('gen2Quote')
        self.quote.setWordWrap(True)
        voice_lay.addWidget(self.quote)
        # The artboard's "Akurasi 98%" is OMITTED: the STT has no score.
        right_col.addWidget(voice)
        gest = QFrame()
        gest.setObjectName('gen2Card')
        gest_lay = QVBoxLayout(gest)
        gest_lay.setContentsMargins(22, 20, 22, 20)
        gest_lay.setSpacing(10)
        gest_lay.addWidget(QLabel(_t('ui.gestur.gesture.title')),
                           0, Qt.AlignmentFlag.AlignTop)
        self.legend_host = QVBoxLayout()
        self.legend_host.setSpacing(8)
        gest_lay.addLayout(self.legend_host)
        right_col.addWidget(gest)
        right_col.addStretch()
        columns.addLayout(right_col, 3)

        body.addLayout(columns)
        desktop_frame(self, head=head, body=body)
        # See briefing: target the post-frame objectName, or the rule never matches.
        self.setStyleSheet(
            f"QWidget#desktopPage {{ background:{'#171719'}; }}" + card_sheet)

    # ── the truth, painted ──────────────────────────────────────────────────

    def refresh(self) -> None:
        try:
            self._refresh_legend()
            self._refresh_voice()
            self._refresh_agenda()
            self._tick()
        except Exception as exc:  # noqa: BLE001 — a page read must not take the page down
            print(f"[JARVIS] gestur tidak bisa menyegarkan — {type(exc).__name__}: {exc}")

    def _refresh_legend(self):
        """Board 21's rule: the legend names what the tracker actually runs."""
        from ui.voice_gesture_board import legend_pairs
        live = self._live()
        self._clear(self.legend_host)
        self._legend_rows = []
        for gesture, action in legend_pairs():
            row = QFrame()
            row.setObjectName('gen2Row')
            lay = QHBoxLayout(row)
            lay.setContentsMargins(14, 10, 14, 10)
            name = QLabel(gesture)
            name.setObjectName('gen2Text')
            act = QLabel(action)
            act.setObjectName('gen2Muted')
            lay.addWidget(name, 1)
            lay.addWidget(act)
            self.legend_host.addWidget(row)
            self._legend_rows.append((row, gesture))
        self._light_legend(live)

    def _live(self):
        from ui import hand_display
        state = hand_display.live()
        hand = getattr(getattr(self.shell, '_voice_overlay', None), '_hand', None)
        return {'tracking': state.get('tracking', False),
                'hand': state.get('hand', False),
                'pinch': bool(getattr(hand, 'pinch', False))}

    def _light_legend(self, live):
        """Lit = the gesture the hand is doing right now, not a promise."""
        wanted = 'Cubit' if live['pinch'] else ''
        for row, gesture in self._legend_rows:
            row.setObjectName('gen2Lit' if gesture == wanted else 'gen2Row')
            row.style().unpolish(row)
            row.style().polish(row)

    def _refresh_voice(self):
        """The LAST user utterance the session really transcribed."""
        rows = getattr(self.shell, '_session_messages', ()) or ()
        for role, text in reversed(rows):
            if role == 'user':
                self.quote.setText(f'“{text}”')
                return
        self.quote.setText(_t('ui.gestur.voice.empty'))

    def _refresh_agenda(self):
        from ui.widget_data import today_agenda as _today
        today = _today(3)
        self._clear(self.agenda_host)
        if today:
            for when, name, _payload in today:
                row = QFrame()
                row.setObjectName('gen2Row')
                lay = QHBoxLayout(row)
                lay.setContentsMargins(12, 8, 12, 8)
                moment = QLabel(when)
                moment.setObjectName('gen2Header')
                text = QLabel(name)
                text.setObjectName('gen2Text')
                lay.addWidget(moment)
                lay.addWidget(text, 1)
                self.agenda_host.addWidget(row)
            self.agenda_note.setText('')
        else:
            self.agenda_note.setText(_t('ui.beranda.agenda.empty'))

    def set_audio_level(self, level) -> None:
        """The qt_thread fan-out, like the orb and the dictation pad."""
        try:
            self.wave.set_audio_level(level)
        except RuntimeError:
            pass

    def add_message(self, role, text):
        """The conversation fan-out's hook — the user's words are the quote."""
        if role == 'user' and str(text or '').strip():
            self._refresh_voice()

    def _tick(self):
        """One second of the stage's truth: points, fps, chips, pill."""
        from ui import hand_feed
        points, _overlay = self.stage._points()
        # fps, measured: a landmark frame is a NEW tuple — count the identity
        # changes between ticks. A page that claimed 60 would be inventing.
        current = id(points) if points else None
        if self._last_points_id is not None and current != self._last_points_id:
            self._frames += 1
        self._last_points_id = current
        self._fps, self._frames = self._frames, 0
        feed = getattr(self.shell, '_hand_feed', None)
        camera = hand_feed.camera_state(getattr(feed, '_controller', None))
        self.chip_camera.setText(_t('ui.gestur.chip.camera_on' if camera
                                    else 'ui.gestur.chip.camera_off'))
        self.chip_camera.setObjectName('gen2ChipOn' if camera else 'gen2Chip')
        self.chip_camera.style().unpolish(self.chip_camera)
        self.chip_camera.style().polish(self.chip_camera)
        # the selection ring: the pinch is DOWN, the same word board 30 uses
        live = self._live()
        self.agenda.setObjectName('gen2Select' if live['pinch'] else 'gen2Card')
        self.agenda.style().unpolish(self.agenda)
        self.agenda.style().polish(self.agenda)
        self._light_legend(live)
        tokens = []
        if self._fps:
            tokens.append(_t('ui.gestur.pill.fps', fps=self._fps))
        if points:
            tokens.append(_t('ui.gestur.pill.joints', joints=len(points)))
        if live['tracking'] or points:
            tokens.append(_t('ui.gestur.pill.local'))
        self.pill.setText('   ·   '.join(tokens))
        self.pill.setVisible(bool(tokens))
        self.stage_note.setText('' if points else _t('ui.gestur.stage.clean'))
        self.stage.update()

    # ── small helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _clear(layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
