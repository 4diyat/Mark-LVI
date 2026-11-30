"""Dikte & Kendali Suara — the gen-2 dictation page (board 06, artboard-06.jpg).

WHAT THIS PAGE IS
    The dictation pad: the session's REAL live transcription of the user's
    speech, delivered here through `ui.conversation_state` (the same fan-out
    the main surface and the tray panel receive), a status bar fed by the
    session's real connection state and the REAL audio level, and a voice-
    path card that reads only stores that exist.

WHAT THE OMIT RULE CUT
    * the language pills ("Bahasa Indonesia / English") — the UI-language
      control already lives in the tray panel and is pointed at from the
      settings page; duplicating a control is the one thing this redesign
      does not do, and dictation has no separate language setting of its own;
    * the "Perintah suara" rows — this build has no dictation grammar that
      maps "Baris baru" to a key or "Ubah jadi formal" to an AI pass, and
      "Kirim email" has no email to send; rows naming commands the session
      does not parse would invent behaviour;
    * the "Minta konfirmasi" badge — the gate (`core.tool_permissions`)
      confirms RISKY TOOL actions by policy; an editor pad has no send, so
      promising a voice confirmation would be a lie.

WHAT IS REAL
    * every word in the draft pad arrived through the session's live STT —
      `conversation_state.publish(shell, 'user', …)` reaches this page exactly
      as it reaches the other surfaces; the pad is also editable by hand;
    * the bar's "Mendikte…" state is the session's real connection answer,
      and its wave moves with the level `qt_thread.set_audio_level` pushes —
      the same 20×/second flow the orb paints;
    * the voice-path card reads `config_manager.get_input_device` (the saved
      microphone), `core.input_source` (how the last command arrived) and
      `shell.get_session_connected()` — three stores that already exist.
"""
from __future__ import annotations

import threading

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import (QBoxLayout, QFrame, QHBoxLayout, QLabel,
                             QPlainTextEdit, QVBoxLayout, QWidget)

from ui.components import desktop_frame, desktop_head
from ui.hud_pages import heading
from ui.tray_panel_model import _t
from ui.widget_home import _orb_pixmap


class _Wave(QWidget):
    """The artboard's dictation wave: a sine whose amplitude is the REAL
    microphone level. Level 0 draws the resting line — never a fake motion."""

    def __init__(self):
        super().__init__()
        self._level = 0.0
        self.setFixedHeight(34)
        self.setMinimumWidth(120)

    def set_audio_level(self, level) -> None:
        """The qt_thread fan-out calls this 20×/second on the Qt thread."""
        try:
            self._level = max(0.0, min(1.0, float(level)))
        except (TypeError, ValueError):
            self._level = 0.0
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor('#7fd7ff'), 2.2)
        painter.setPen(pen)
        width, height = float(self.width()), float(self.height())
        mid = height / 2
        amp = max(2.0, 14.0 * self._level)
        step = max(1, int(width / 4))
        points: list[QPointF] = []
        for x in range(0, int(width) + 1, step):
            y = mid + amp * ((x / 22.0) % 2 and 1 or -1)
            points.append(QPointF(x, mid + (y - mid)))
        painter.drawPolyline(QPolygonF(points))


class DictationPage(QWidget):
    """The artboard-06 page. `add_message` receives the session's live STT."""

    def __init__(self, shell, window):
        super().__init__()
        self.shell = shell
        self.dialog_parent = window
        self.owner = threading.get_ident()
        # The conversation fan-out and the audio-level fan-out reach this page
        # the same way they reach the main surface: a shell attribute the
        # publishers probe. Registered here, so speech flows from the moment
        # the page exists.
        shell._desktop_dictation = self
        self._build()
        self.refresh()

    # ── construction ────────────────────────────────────────────────────────

    def _build(self):
        from ui.style2 import GLASS_RADIUS, RED
        from ui.tokens import (DESKTOP_BODY, DESKTOP_CARD_TITLE,
                               DESKTOP_LABEL, DESKTOP_META)
        self.setObjectName('gen2Dictation')
        card_sheet = (
            f"QFrame#gen2Card {{ background:#202126; border:1px solid #2c2d31;"
            f" border-radius:{GLASS_RADIUS}px; }}"
            "QFrame#gen2Row { background:#232529; border:1px solid #33353a;"
            " border-radius:14px; }"
            "QFrame#gen2Row:hover { border-color:#4b9fff; }"
            f"QLabel#gen2Title {{ color:#eef1f4; font-size:{DESKTOP_CARD_TITLE}px;"
            " font-weight:700; }"
            f"QLabel#gen2Header {{ color:#4b9fff; font-size:{DESKTOP_LABEL}px;"
            " font-weight:600; }"
            f"QLabel#gen2Text {{ color:#c9cdd3; font-size:{DESKTOP_META}px; }}"
            f"QLabel#gen2Muted {{ color:#8f959e; font-size:{DESKTOP_LABEL}px; }}"
            f"QLabel#gen2Live {{ color:{RED}; font-size:{DESKTOP_LABEL}px;"
            f" font-weight:700; }}"
            "QPlainTextEdit#gen2Draft { background:#1b1c20; color:#eef1f4;"
            " border:1px solid #2c2d31; border-radius:18px;"
            f" padding:16px; font-size:{DESKTOP_BODY}px; }}"
            "QPlainTextEdit#gen2Draft:focus { border-color:#4b9fff; }")

        head = desktop_head()
        head.addWidget(heading(_t('ui.dikte.title'), 'desktopHeading'))
        # The ONE cached gen-2 orb, reused (no second painter). The artboard's
        # language pills are OMITTED — see the module docstring.
        orb = QLabel()
        orb.setPixmap(_orb_pixmap())
        head.addWidget(orb)
        head.addStretch()
        body = QVBoxLayout()
        body.setSpacing(18)
        self.columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.columns.setSpacing(18)

        # ── left: the dictation pad — the session's real transcription ─────
        left_col = QVBoxLayout()
        left_col.setSpacing(14)
        pad = QFrame()
        pad.setObjectName('gen2Card')
        pad_lay = QVBoxLayout(pad)
        pad_lay.setContentsMargins(24, 22, 24, 22)
        pad_lay.setSpacing(12)
        self.draft_label = QLabel(_t('ui.dikte.draft.title'))
        self.draft_label.setObjectName('gen2Header')
        pad_lay.addWidget(self.draft_label)
        self.draft = QPlainTextEdit()
        self.draft.setObjectName('gen2Draft')
        self.draft.setPlaceholderText(_t('ui.dikte.draft.placeholder'))
        pad_lay.addWidget(self.draft, 1)
        left_col.addWidget(pad, 1)

        # ── the dictation bar: real session state, real audio level ────────
        bar = QFrame()
        bar.setObjectName('gen2Card')
        bar_lay = QHBoxLayout(bar)
        bar_lay.setContentsMargins(24, 14, 24, 14)
        bar_lay.setSpacing(14)
        self.live_dot = QLabel('●')
        self.live_dot.setObjectName('gen2Live')
        bar_lay.addWidget(self.live_dot)
        self.bar_status = QLabel('')
        self.bar_status.setObjectName('gen2Text')
        bar_lay.addWidget(self.bar_status, 0, Qt.AlignmentFlag.AlignVCenter)
        self.wave = _Wave()
        bar_lay.addWidget(self.wave, 1)
        left_col.addWidget(bar)
        self.columns.addLayout(left_col, 5)

        # ── right: Kendali suara — the voice path's real stores ────────────
        right = QFrame()
        right.setObjectName('gen2Card')
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(24, 22, 24, 22)
        right_lay.setSpacing(12)
        right_lay.addWidget(QLabel(_t('ui.dikte.card.title')),
                            0, Qt.AlignmentFlag.AlignTop)
        self.path_host = QVBoxLayout()
        self.path_host.setSpacing(8)
        right_lay.addLayout(self.path_host)
        self.path_note = QLabel('')
        self.path_note.setObjectName('gen2Muted')
        self.path_note.setWordWrap(True)
        right_lay.addWidget(self.path_note)
        right_lay.addStretch()
        self.columns.addWidget(right, 4)
        self.columns.setAlignment(right, Qt.AlignmentFlag.AlignTop)

        body.addLayout(self.columns)
        desktop_frame(self, head=head, body=body)
        # See briefing: target the post-frame objectName, or the rule never matches.
        self.setStyleSheet(
            f"QWidget#desktopPage {{ background:{'#171719'}; }}" + card_sheet)

    # ── the truth, painted ──────────────────────────────────────────────────

    def refresh(self) -> None:
        try:
            self._refresh_bar()
            self._refresh_path()
        except Exception as exc:  # noqa: BLE001 — a page read must not take the page down
            print(f"[JARVIS] dikte tidak bisa menyegarkan — {type(exc).__name__}: {exc}")

    def _refresh_bar(self):
        connected = None
        getter = getattr(self.shell, 'get_session_connected', None)
        if callable(getter):
            try:
                value = getter()
                connected = None if value is None else bool(value)
            except Exception as exc:  # noqa: BLE001
                print(f"[JARVIS] Session status unavailable: {type(exc).__name__}: {exc}")
        if connected is True:
            self.bar_status.setText(_t('ui.dikte.bar.live'))
            self.live_dot.setVisible(True)
        else:
            self.bar_status.setText(_t('ui.dikte.bar.off' if connected is False
                                       else 'ui.dikte.bar.unknown'))
            self.live_dot.setVisible(False)

    def _refresh_path(self):
        """The three rows read the stores that really exist."""
        self._clear(self.path_host)
        mic = self._mic_name()
        source = self._source_word()
        session = self._session_word()
        for label, value in ((mic[0], mic[1]), (source[0], source[1]),
                             (session[0], session[1])):
            self.path_host.addWidget(self._path_row(label, value))
        self.path_note.setText(_t('ui.dikte.card.note'))

    def _mic_name(self):
        try:
            from memory.config_manager import get_input_device
            saved = str(get_input_device() or '').strip()
        except Exception:  # noqa: BLE001 — a config read must not take the page down
            saved = ''
        if not saved:
            return (_t('ui.dikte.card.mic'), _t('ui.dikte.card.mic_default'))
        from core.audio_devices import resolve
        found = resolve(saved, 'input')
        return (_t('ui.dikte.card.mic'),
                saved if found is not None
                else _t('ui.dikte.card.mic_gone', name=saved))

    def _source_word(self):
        from core import input_source
        current = input_source.current()
        word = {'voice': _t('ui.dikte.card.source_voice'),
                'typed': _t('ui.dikte.card.source_typed'),
                }.get(current, _t('ui.dikte.card.source_unknown'))
        return (_t('ui.dikte.card.source'), word)

    def _path_row(self, label, value):
        """The artboard's row shape: the store's label left, its truth right."""
        row = QFrame()
        row.setObjectName('gen2Row')
        row_lay = QHBoxLayout(row)
        row_lay.setContentsMargins(14, 10, 14, 10)
        name = QLabel(label)
        name.setObjectName('gen2Text')
        val = QLabel(value)
        val.setObjectName('gen2Muted')
        row_lay.addWidget(name, 1)
        row_lay.addWidget(val)
        return row

    def _session_word(self):
        connected = None
        getter = getattr(self.shell, 'get_session_connected', None)
        if callable(getter):
            try:
                value = getter()
                connected = None if value is None else bool(value)
            except Exception:  # noqa: BLE001
                connected = None
        if connected is True:
            word = _t('ui.dikte.card.session_on')
        elif connected is False:
            word = _t('ui.dikte.card.session_off')
        else:
            word = _t('ui.dikte.card.session_unknown')
        return (_t('ui.dikte.card.session'), word)

    # ── the session's speech arrives here ───────────────────────────────────

    def add_message(self, role, text):
        """`conversation_state.publish` delivers the session's turns here.

        Only the USER's words are dictation — the assistant's replies are not
        what the user said, so they never enter the pad.
        """
        if role != 'user':
            return
        text = str(text or '').strip()
        if not text:
            return
        cursor = self.draft.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        if not self.draft.toPlainText().strip():
            cursor.insertText(text)
        else:
            cursor.insertText('\n' + text)
        self.draft.setTextCursor(cursor)
        self.draft.ensureCursorVisible()

    # ── small helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _clear(layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
