"""Hologram 3D · Dua Tangan — the gen-2 hologram page (board 08, artboard-08.jpg).

WHAT THIS PAGE IS, HONESTLY
    The artboard's centre is a 3D hologram of a model this build does not
    have: there is no model store, no renderer and no layer count anywhere in
    the backend, and the widget parser already refuses the name (`ui.widget_
    command.UNAVAILABLE` lists 'hologram'). The omit rule decides: the widget
    without a backend is NOT drawn with invented geometry or invented layer
    counts. The page is the artboard's FRAME around a clean stage — the voice
    card quotes the session's real words, the model card states the absence,
    and the gesture chips draw the tracker's real vocabulary.

WHAT IS REAL
    * the parser's refusal is real: `parse('tampilkan hologram arsitektur
      sistem')` refuses by name, and this page shows exactly that outcome;
    * the gesture chips are `voice_gesture_board.legend_pairs()` — the same
      ONE legend reader board 01 uses; the artboard's Zoom/Putar/Reset chips
      name gestures the tracker does not run, so they are not drawn;
    * the voice card is the conversation fan-out's last user utterance, the
      same flow the dictation pad and the gesture stage listen to.

WHEN A MODEL BACKEND LANDS
    The stage paints it; until then the stage stays clean — that is the
    difference between a hologram page and a hologram picture.
"""
from __future__ import annotations

import threading

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QBoxLayout, QFrame, QHBoxLayout, QLabel,
                             QPushButton, QVBoxLayout, QWidget)

from ui.components import desktop_frame, desktop_head
from ui.hud_pages import heading
from ui.tray_panel_model import _t
from ui.widget_home import _orb_pixmap


class HologramPage(QWidget):
    """The artboard-08 page, honest about what this build can show."""

    def __init__(self, shell, window):
        super().__init__()
        self.shell = shell
        self.dialog_parent = window
        self.owner = threading.get_ident()
        shell._desktop_hologram = self
        self._build()
        self.refresh()

    # ── construction ────────────────────────────────────────────────────────

    def _build(self):
        from ui.style2 import AMBER, BLUE, GLASS_RADIUS, GREEN
        from ui.tokens import DESKTOP_CARD_TITLE, DESKTOP_LABEL, DESKTOP_META
        self.setObjectName('gen2Hologram')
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
            f"QLabel#gen2Amber {{ color:{AMBER}; font-size:{DESKTOP_LABEL}px;"
            f" font-weight:600; }}"
            f"QLabel#gen2Text {{ color:#c9cdd3; font-size:{DESKTOP_META}px; }}"
            f"QLabel#gen2Muted {{ color:#8f959e; font-size:{DESKTOP_LABEL}px; }}"
            f"QLabel#gen2Quote {{ color:#eef1f4; font-size:{DESKTOP_META}px; }}"
            f"QLabel#gen2Big {{ color:#8f959e; font-size:{DESKTOP_CARD_TITLE}px; }}"
            f"QPushButton#gen2Play {{ background:{BLUE}; color:#101216; border:0;"
            f" border-radius:22px; font-weight:700; }}"
            "QPushButton#gen2Play:hover { background:#5ea7f5; }"
            f"QLabel#gen2Chip {{ color:#dfe3e8; background:#232529;"
            " border:1px solid #33353a; border-radius:16px;"
            f" padding:6px 14px; font-size:{DESKTOP_LABEL}px; }}"
            f"QLabel#gen2Ok {{ color:{GREEN}; font-size:{DESKTOP_META}px; }}")

        head = desktop_head()
        head.addWidget(heading(_t('ui.hologram.title'), 'desktopHeading'))
        # The ONE cached gen-2 orb, reused (no second painter).
        orb = QLabel()
        orb.setPixmap(_orb_pixmap())
        head.addWidget(orb)
        head.addStretch()

        body = QVBoxLayout()
        body.setSpacing(16)
        columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        columns.setSpacing(16)

        # ── left: the command card ─────────────────────────────────────────
        left = QFrame()
        left.setObjectName('gen2Card')
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(22, 20, 22, 20)
        left_lay.setSpacing(10)
        left_lay.addWidget(QLabel(_t('ui.hologram.command.title')),
                           0, Qt.AlignmentFlag.AlignTop)
        self.command_note = QLabel('')
        self.command_note.setObjectName('gen2Text')
        self.command_note.setWordWrap(True)
        left_lay.addWidget(self.command_note)
        self.quote = QLabel(_t('ui.gestur.voice.empty'))
        self.quote.setObjectName('gen2Quote')
        self.quote.setWordWrap(True)
        left_lay.addWidget(self.quote)
        self.try_button = QPushButton(_t('ui.hologram.command.try'))
        self.try_button.setObjectName('gen2Play')
        self.try_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.try_button.clicked.connect(self._try_parser)
        left_lay.addWidget(self.try_button, 0, Qt.AlignmentFlag.AlignLeft)
        columns.addWidget(left, 4)
        columns.setAlignment(left, Qt.AlignmentFlag.AlignTop)

        # ── centre: the CLEAN stage — no model, no invented cube ───────────
        stage = QFrame()
        stage.setObjectName('gen2Card')
        stage_lay = QVBoxLayout(stage)
        stage_lay.setContentsMargins(22, 20, 22, 20)
        stage_lay.setSpacing(10)
        self.stage_note = QLabel(_t('ui.hologram.stage.absent'))
        self.stage_note.setObjectName('gen2Big')
        self.stage_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stage_lay.addWidget(self.stage_note, 1)
        self.stage_sub = QLabel(_t('ui.hologram.stage.sub'))
        self.stage_sub.setObjectName('gen2Muted')
        self.stage_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stage_sub.setWordWrap(True)
        stage_lay.addWidget(self.stage_sub)
        columns.addWidget(stage, 5)

        # ── right: the model card, and the tracker's real vocabulary ───────
        right = QFrame()
        right.setObjectName('gen2Card')
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(22, 20, 22, 20)
        right_lay.setSpacing(10)
        right_lay.addWidget(QLabel(_t('ui.hologram.model.title')),
                            0, Qt.AlignmentFlag.AlignTop)
        self.model_state = QLabel('')
        self.model_state.setObjectName('gen2Amber')
        self.model_state.setWordWrap(True)
        right_lay.addWidget(self.model_state)
        self.legend_host = QVBoxLayout()
        self.legend_host.setSpacing(8)
        right_lay.addLayout(self.legend_host)
        self.legend_note = QLabel('')
        self.legend_note.setObjectName('gen2Muted')
        self.legend_note.setWordWrap(True)
        right_lay.addWidget(self.legend_note)
        right_lay.addStretch()
        columns.addWidget(right, 4)
        columns.setAlignment(right, Qt.AlignmentFlag.AlignTop)

        body.addLayout(columns)
        desktop_frame(self, head=head, body=body)
        # See briefing: target the post-frame objectName, or the rule never matches.
        self.setStyleSheet(
            f"QWidget#desktopPage {{ background:{'#171719'}; }}" + card_sheet)

    # ── the truth, painted ──────────────────────────────────────────────────

    def refresh(self) -> None:
        try:
            self._refresh_model()
            self._refresh_legend()
            self._refresh_voice()
        except Exception as exc:  # noqa: BLE001 — a page read must not take the page down
            print(f"[JARVIS] hologram tidak bisa menyegarkan — {type(exc).__name__}: {exc}")

    def _refresh_model(self):
        self.model_state.setText(_t('ui.hologram.model.absent'))

    def _refresh_legend(self):
        """The ONE legend reader (board 01 uses it too) — real gestures only."""
        from ui.voice_gesture_board import legend_pairs
        self._clear(self.legend_host)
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
        self.legend_note.setText(_t('ui.hologram.legend.note'))

    def _refresh_voice(self):
        rows = getattr(self.shell, '_session_messages', ()) or ()
        for role, text in reversed(rows):
            if role == 'user':
                self.quote.setText(f'“{text}”')
                return
        self.quote.setText(_t('ui.gestur.voice.empty'))

    def _try_parser(self):
        """Run the REAL parser on the artboard's sentence and show the truth."""
        from ui import widget_command
        action = widget_command.parse(_t('ui.hologram.command.sample'))
        refused = list(action[2]) if action and action[0] in ('show', 'hide') else []
        if refused:
            self.command_note.setText(
                _t('ui.hologram.command.refused', names=', '.join(refused)))
        else:
            self.command_note.setText(_t('ui.hologram.command.opened'))

    def add_message(self, role, text):
        """The conversation fan-out's hook — only the user's words are quotes."""
        if role == 'user' and str(text or '').strip():
            self._refresh_voice()

    # ── small helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _clear(layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
