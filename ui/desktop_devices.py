"""Perangkat Terhubung — the gen-2 devices page (board 07, artboard-07.jpg).

WHAT THIS PAGE IS
    The pairing truth the dashboard server holds: a device-session count card
    and the "Tambah perangkat" card with a REAL one-time pairing code.

WHAT THE OMIT RULE CUT
    * the artboard's named device cards (Telepon · Baterai 76%, Jam tangan ·
      sensor pergelangan, Laptop · papan klip dibagikan) — no store names
      devices or measures their battery/sensors; the sessions the server
      holds are tokens, so the card shows a COUNT and the board-16 sentence
      when it is empty. Inventing "Telepon — Terhubung" would be the lie
      this page exists to avoid;
    * the "Getar untuk peringatan — Nyala" row — no wearable backend.

WHAT IS REAL
    * the code is minted by `dashboard.server.DashboardServer.new_key()` —
      consumable by the dashboard's /login, one-time, ten minutes to live;
    * no server (its optional dependencies missing) means the card says
      exactly that, and no fake code is drawn.
"""
from __future__ import annotations

import threading

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QBoxLayout, QFrame, QHBoxLayout, QLabel,
                             QPushButton, QVBoxLayout, QWidget)

from ui.components import desktop_frame, desktop_head
from ui.hud_pages import heading
from ui.qt_thread import run_on_qt_thread
from ui.tray_panel_model import _t
from ui.widget_data import mint_pairing_code, pairing_state
from ui.widget_home import _orb_pixmap


class DevicesPage(QWidget):
    """The artboard-07 page. `refresh()` re-reads the server's truth."""

    def __init__(self, shell, window):
        super().__init__()
        self.shell = shell
        self.dialog_parent = window
        self.owner = threading.get_ident()
        self._code_live = False
        self._build()
        self.refresh()

    # ── construction ────────────────────────────────────────────────────────

    def _build(self):
        from ui.style2 import AMBER, BLUE, GLASS_RADIUS, GREEN
        from ui.tokens import DESKTOP_CARD_TITLE, DESKTOP_DISPLAY, DESKTOP_LABEL, DESKTOP_META
        self.setObjectName('gen2Dev')
        card_sheet = (
            f"QFrame#gen2Card {{ background:#202126; border:1px solid #2c2d31;"
            f" border-radius:{GLASS_RADIUS}px; }}"
            f"QFrame#gen2Pair {{ background:#202126; border:1px solid {AMBER};"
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
            f"QLabel#gen2Amber {{ color:{AMBER}; font-size:{DESKTOP_LABEL}px;"
            " font-weight:600; }"
            f"QLabel#gen2Code {{ color:#eef1f4; font-size:{DESKTOP_DISPLAY}px;"
            f" font-weight:700; }}"
            f"QLabel#gen2Ok {{ color:{GREEN}; font-size:{DESKTOP_META}px; }}"
            "QPushButton#gen2Pill { color:#dfe3e8; background:#232529;"
            " border:1px solid #33353a; border-radius:18px; padding:9px 22px;"
            f" font-size:{DESKTOP_META}px; }}"
            f"QPushButton#gen2Pill:hover {{ border-color:{BLUE}; }}")

        head = desktop_head()
        head.addWidget(heading(_t('ui.perangkat.title'), 'desktopHeading'))
        orb = QLabel()
        orb.setPixmap(_orb_pixmap())
        head.addWidget(orb)
        head.addStretch()
        body = QVBoxLayout()
        body.setSpacing(18)
        self.columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.columns.setSpacing(18)

        # ── left: the device-session truth ─────────────────────────────────
        left = QFrame()
        left.setObjectName('gen2Card')
        side = QVBoxLayout(left)
        side.setContentsMargins(24, 22, 24, 22)
        side.setSpacing(12)
        side.addWidget(QLabel(_t('ui.perangkat.devices.title')), 0,
                       Qt.AlignmentFlag.AlignTop)
        self.sessions_line = QLabel('')
        self.sessions_line.setObjectName('gen2Title')
        self.sessions_line.setWordWrap(True)
        side.addWidget(self.sessions_line)
        self.sessions_note = QLabel('')
        self.sessions_note.setObjectName('gen2Muted')
        self.sessions_note.setWordWrap(True)
        side.addWidget(self.sessions_note)
        side.addStretch()
        self.columns.addWidget(left, 5)
        self.columns.setAlignment(left, Qt.AlignmentFlag.AlignTop)

        # ── right: Tambah perangkat, the real one-time code ────────────────
        right = QFrame()
        right.setObjectName('gen2Pair')
        pair = QVBoxLayout(right)
        pair.setContentsMargins(24, 22, 24, 22)
        pair.setSpacing(12)
        label = QLabel(_t('ui.perangkat.pair.title'))
        label.setObjectName('gen2Amber')
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pair.addWidget(label)
        self.code = QLabel('—')
        self.code.setObjectName('gen2Code')
        self.code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pair.addWidget(self.code)
        self.code_note = QLabel('')
        self.code_note.setObjectName('gen2Muted')
        self.code_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.code_note.setWordWrap(True)
        pair.addWidget(self.code_note)
        self.state_row = QFrame()
        self.state_row.setObjectName('gen2Row')
        state_lay = QHBoxLayout(self.state_row)
        state_lay.setContentsMargins(14, 10, 14, 10)
        self.state = QLabel('')
        self.state.setObjectName('gen2Text')
        state_lay.addWidget(self.state, 1)
        self.refresh_button = QPushButton(_t('ui.perangkat.pair.refresh'))
        self.refresh_button.setObjectName('gen2Pill')
        self.refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_button.clicked.connect(self._mint)
        state_lay.addWidget(self.refresh_button)
        pair.addWidget(self.state_row)
        pair.addStretch()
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
            state = pairing_state(self.shell)
            if state['dashboard']:
                count = state['sessions']
                if count:
                    self.sessions_line.setText(
                        _t('ui.perangkat.devices.connected', count=count))
                    self.sessions_note.setText(
                        _t('ui.perangkat.devices.count_note'))
                else:
                    self.sessions_line.setText(_t('ui.perangkat.devices.none'))
                    self.sessions_note.setText(_t('ui.beranda.devices.state'))
            else:
                self.sessions_line.setText(_t('ui.perangkat.devices.none'))
                self.sessions_note.setText(_t('ui.perangkat.devices.off_note'))
            if getattr(self, '_code_live', False) and self.code.text() != '—':
                self.state.setText(_t('ui.perangkat.pair.waiting'))
            else:
                self._mint()
        except Exception as exc:  # noqa: BLE001 — a page read must not take the page down
            print(f"[JARVIS] perangkat tidak bisa menyegarkan — {type(exc).__name__}: {exc}")

    def _mint(self):
        """Mint a REAL one-time code — off-thread, the server locks its keys."""
        self.state.setText(_t('ui.perangkat.pair.waiting'))
        self.code_note.setText(_t('ui.perangkat.pair.code_note'))

        def work():
            code = mint_pairing_code(self.shell)
            run_on_qt_thread(self.owner, lambda: self._code_ready(code))
        try:
            threading.Thread(target=work, name='pairing-mint', daemon=True).start()
        except RuntimeError as exc:
            print(f'[JARVIS] pairing mint unavailable: {exc}')

    def _code_ready(self, code):
        if not code:
            self.code.setText('—')
            self._code_live = False
            self.state.setText(_t('ui.perangkat.pair.no_server'))
            self.code_note.setText(_t('ui.perangkat.devices.off_note'))
            return
        self._code_live = True
        self.code.setText(' '.join(code[i:i + 3] for i in range(0, len(code), 3)))
        self.state.setText(_t('ui.perangkat.pair.waiting'))


