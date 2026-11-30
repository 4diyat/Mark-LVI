"""Briefing Pagi — the gen-2 morning-brief page (board 05, artboard-05.jpg).

WHAT THIS PAGE IS
    The desktop's morning brief: the greeting and today's count as ONE honest
    headline, the priorities and the Agenda card reading the ONE routine
    store, and a play control that sends the read-aloud request through the
    session's real command path.

WHAT THE OMIT RULE CUT
    * the artboard's weather and commute chips — nothing here measures the
      sky or a transit time, so no temperature and no minutes are written;
    * the Email penting card — this build has no email backend, so the card
      is not drawn and the headline never counts emails it cannot read;
    * the "1 mnt 20 dtk" duration — the length of a spoken summary is only
      known while it is being spoken, so the page states what it did, not
      how long it will take.

WHAT IS REAL
    * the count and every row come from `ui.widget_data.today_agenda` —
      today's fire moments from the one routine store;
    * "Putar" hands `bacakan ringkasan pagi` to `shell.on_text_command` —
      the same door a typed command uses; a session that is not ready is
      said so, not pretended.
"""
from __future__ import annotations

import threading

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QBoxLayout, QFrame, QHBoxLayout, QLabel,
                             QPushButton, QVBoxLayout, QWidget)

from ui.components import desktop_frame, desktop_head
from ui.hud_pages import heading
from ui.tray_panel_model import _t
from ui.widget_data import greeting, today_agenda
from ui.widget_home import _orb_pixmap


class BriefingPage(QWidget):
    """The artboard-05 page. `refresh()` re-reads the routine store."""

    def __init__(self, shell, window):
        super().__init__()
        self.shell = shell
        self.dialog_parent = window
        self._build()
        self.refresh()

    # ── construction ────────────────────────────────────────────────────────

    def _build(self):
        from ui.style2 import BLUE, GLASS_RADIUS
        from ui.tokens import DESKTOP_CARD_TITLE, DESKTOP_DISPLAY, DESKTOP_LABEL, DESKTOP_META
        self.setObjectName('gen2Brief')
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
            f"QLabel#gen2Welcome {{ color:#4b9fff; font-size:{DESKTOP_META}px;"
            f" font-weight:600; }}"
            f"QLabel#gen2Headline {{ color:#eef1f4; font-size:{DESKTOP_DISPLAY}px;"
            f" font-weight:700; }}"
            f"QPushButton#gen2Play {{ background:{BLUE}; color:#101216; border:0;"
            f" border-radius:22px; font-weight:700; }}"
            "QPushButton#gen2Play:hover { background:#5ea7f5; }"
            "QPushButton#gen2Pill { color:#dfe3e8; background:#232529;"
            " border:1px solid #33353a; border-radius:18px; padding:9px 22px;"
            f" font-size:{DESKTOP_META}px; }}"
            "QPushButton#gen2Pill:hover { border-color:#4b9fff; }")

        head = desktop_head()
        head.addWidget(heading(_t('ui.briefing.title'), 'desktopHeading'))
        # The artboard's small orb sits between the columns' top edge — the
        # ONE cached gen-2 orb, reused (no second painter).
        orb = QLabel()
        orb.setPixmap(_orb_pixmap())
        head.addWidget(orb)
        head.addStretch()
        body = QVBoxLayout()
        body.setSpacing(18)
        self.columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.columns.setSpacing(18)

        # ── left: greeting, headline, play, priorities ─────────────────────
        left = QFrame()
        left.setObjectName('gen2Card')
        side = QVBoxLayout(left)
        side.setContentsMargins(24, 22, 24, 22)
        side.setSpacing(12)
        self.welcome = QLabel('')
        self.welcome.setObjectName('gen2Welcome')
        side.addWidget(self.welcome)
        self.headline = QLabel('')
        self.headline.setObjectName('gen2Headline')
        self.headline.setWordWrap(True)
        side.addWidget(self.headline)
        self.play = QPushButton(_t('ui.briefing.play'))
        self.play.setObjectName('gen2Play')
        self.play.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play.clicked.connect(self._play_summary)
        side.addWidget(self.play, 0, Qt.AlignmentFlag.AlignLeft)
        self.play_status = QLabel(_t('ui.briefing.play_status'))
        self.play_status.setObjectName('gen2Muted')
        self.play_status.setWordWrap(True)
        side.addWidget(self.play_status)
        side.addSpacing(8)
        self.priorities_host = QVBoxLayout()
        self.priorities_host.setSpacing(8)
        side.addLayout(self.priorities_host)
        self.priorities_note = QLabel('')
        self.priorities_note.setObjectName('gen2Muted')
        self.priorities_note.setWordWrap(True)
        side.addWidget(self.priorities_note)
        side.addStretch()
        self.columns.addWidget(left, 5)
        self.columns.setAlignment(left, Qt.AlignmentFlag.AlignTop)

        # ── right: the Agenda card (the omitted Email card is not drawn) ───
        right = QFrame()
        right.setObjectName('gen2Card')
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(24, 22, 24, 22)
        right_lay.setSpacing(12)
        right_lay.addWidget(QLabel(_t('ui.beranda.agenda.title')), 0,
                            Qt.AlignmentFlag.AlignTop)
        self.agenda_host = QVBoxLayout()
        self.agenda_host.setSpacing(10)
        right_lay.addLayout(self.agenda_host)
        self.agenda_note = QLabel('')
        self.agenda_note.setObjectName('gen2Muted')
        self.agenda_note.setWordWrap(True)
        right_lay.addWidget(self.agenda_note)
        right_lay.addStretch()
        self.columns.addWidget(right, 4)
        self.columns.setAlignment(right, Qt.AlignmentFlag.AlignTop)

        body.addLayout(self.columns)
        desktop_frame(self, head=head, body=body)
        # desktop_frame renames this widget to 'desktopPage'; the background
        # must target that id or the rule never matches (Qt then logs a parse
        # warning every time a child is added).
        self.setStyleSheet(
            f"QWidget#desktopPage {{ background:{'#171719'}; }}" + card_sheet)

    # ── the truth, painted ──────────────────────────────────────────────────

    def refresh(self) -> None:
        try:
            self._refresh_greeting()
            self._refresh_lists()
        except Exception as exc:  # noqa: BLE001 — a page read must not take the page down
            print(f"[JARVIS] briefing tidak bisa menyegarkan — {type(exc).__name__}: {exc}")

    def _refresh_greeting(self):
        hello = greeting()
        self.welcome.setText(_t('ui.briefing.welcome',
                                period=_t(f'ui.briefing.period.{hello["period"]}'),
                                name=hello['name']))

    def _refresh_lists(self):
        today = today_agenda(3)
        count = len(today)
        self.headline.setText(_t('ui.briefing.headline', count=count))
        self._clear(self.priorities_host)
        if today:
            for index, (when, name, _payload) in enumerate(today, start=1):
                self.priorities_host.addWidget(
                    self._priority_row(index, name, when))
            self.priorities_note.setText('')
        else:
            self.priorities_note.setText(_t('ui.beranda.agenda.empty'))
        self._clear(self.agenda_host)
        if today:
            for when, name, payload in today:
                self.agenda_host.addWidget(self._agenda_row(when, name, payload))
            self.agenda_note.setText('')
        else:
            self.agenda_note.setText(_t('ui.beranda.agenda.empty'))

    def _priority_row(self, index, name, when):
        """The artboard's numbered row: the routine's NAME, its time right."""
        row = QFrame()
        row.setObjectName('gen2Row')
        row_lay = QHBoxLayout(row)
        row_lay.setContentsMargins(14, 10, 14, 10)
        label = QLabel(_t('ui.briefing.priority', index=index, text=name))
        label.setObjectName('gen2Text')
        label.setWordWrap(True)
        due = QLabel(_t('ui.briefing.at', when=when))
        due.setObjectName('gen2Muted')
        row_lay.addWidget(label, 1)
        row_lay.addWidget(due)
        return row

    def _agenda_row(self, when, name, payload):
        """The artboard's agenda row: time · name, the payload as detail."""
        row = QFrame()
        row.setObjectName('gen2Row')
        row_lay = QHBoxLayout(row)
        row_lay.setContentsMargins(14, 10, 14, 10)
        moment = QLabel(when)
        moment.setObjectName('gen2Header')
        text = QLabel(name)
        text.setObjectName('gen2Text')
        text.setWordWrap(True)
        if payload and payload != name:
            text.setToolTip(payload)
        row_lay.addWidget(moment)
        row_lay.addWidget(text, 1)
        return row

    # ── the play control: the session's real command path ───────────────────

    def _play_summary(self):
        """Hand the read-aloud request to the session, like a typed command."""
        send = getattr(self.shell, 'on_text_command', None)
        if not callable(send):
            self.play_status.setText(_t('ui.briefing.play_unready'))
            return

        def work():
            try:
                send(_t('ui.briefing.play_command'))
            except Exception as exc:  # noqa: BLE001 — reported, not raised
                print(f'[JARVIS] briefing play failed: {type(exc).__name__}: {exc}')
        try:
            threading.Thread(target=work, name='briefing-play', daemon=True).start()
        except RuntimeError as exc:
            print(f'[JARVIS] briefing play unavailable: {exc}')
            return
        # The honest status: the request went out — the length of the reading
        # is known only while it is being spoken, so no duration is claimed.
        self.play_status.setText(_t('ui.briefing.play_sent'))

    # ── small helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _clear(layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

