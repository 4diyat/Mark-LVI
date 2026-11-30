"""Mode Fokus — the gen-2 focus screen (board 10, artboard-10.jpg).

WHAT THIS PAGE IS
    A clean ambient state of the desktop workspace: the sidebar hides, the
    orb sits alone under the letterspaced MODE FOKUS title, and ONE widget
    at a time drifts into the middle when called — by clicking a dock chip,
    or by a parsed keyword command (see `ui/widget_command`). The artboard's
    dock has seven widgets; the omit rule leaves four with a real reader
    (Briefing, Jadwal, Sistem, Perangkat), so the dock shows those four plus
    `Sembunyikan semua` — and nothing invented.

WHAT STAYS HONEST
    * the quote line echoes the command's meaning, never a transcript it
      did not receive;
    * the status line says what actually happened, including refusals:
      a widget the artboard shows but this build does not carry answers
      "<nama> belum ada di build ini";
    * the auto-hide row in Atur Widget really drives this page's timer;
    * every card body reads its store through `ui/widget_data`.
"""
from __future__ import annotations

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer  # noqa: F401
from PyQt6.QtGui import QFont, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QFrame, QGraphicsOpacityEffect, QHBoxLayout,  # noqa: F401
                             QLabel, QPushButton, QVBoxLayout, QWidget)

from ui.style2 import BLUE, GLASS_RADIUS, GREEN
from ui.tray_panel_model import _t
from ui.widget_data import diagnostics_sample, agenda_rows, briefing_line
from ui.widget_home import _orb_pixmap
from ui.widget_prefs import AVAILABLE, get_autohide_seconds


class FocusPage(QWidget):
    """The focus state. Widgets arrive on `apply_command` — whatever thread
    parsed them, the workspace hands the call over on the Qt thread."""

    def __init__(self, workspace):
        super().__init__()
        self._workspace = workspace
        self._shown = []          # widget ids, in the order they were called
        self._build()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._auto_hide)
        self._shortcut = QShortcut(QKeySequence('Esc'), self)
        self._shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._shortcut.activated.connect(
            lambda: self._workspace.navigate('beranda'))

    # ── construction ────────────────────────────────────────────────────────

    def _build(self):
        self.setObjectName('gen2Focus')
        self.setStyleSheet(
            "QWidget#gen2Focus { background:#0b1120; }"
            f"QFrame#gen2Card {{ background:#1b2534; border:1px solid #2b3850;"
            f" border-radius:{GLASS_RADIUS}px; }}"
            "QLabel#gen2Title { color:#eef1f4; font-size:16px; font-weight:700; }"
            "QLabel#gen2Quote { color:#eef1f4; font-size:17px; font-weight:600; }"
            "QLabel#gen2Text { color:#c9cdd3; font-size:13px; }"
            "QLabel#gen2Muted { color:#8f959e; font-size:12px; }"
            f"QLabel#gen2Mode {{ color:{BLUE}; font-size:14px; font-weight:700; }}"
            f"QPushButton#gen2Chip {{ color:#dfe3e8; background:#1b2534;"
            f" border:1px solid #2b3850; border-radius:16px; padding:7px 16px;"
            f" font-size:12px; }}"
            f"QPushButton#gen2Chip:checked {{ background:{BLUE}; color:#101216;"
            f" border:1px solid {BLUE}; font-weight:600; }}"
            f"QPushButton#gen2Chip:hover {{ border-color:{GREEN}; }}"
            f"QPushButton#gen2Door {{ color:#dfe3e8; background:#1b2534;"
            f" border:1px solid #2b3850; border-radius:16px; padding:7px 16px;"
            f" font-size:12px; }}"
            f"QPushButton#gen2Door:hover {{ border-color:{BLUE}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 24)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.addStretch()
        mode = QLabel(_t('ui.fokus.title'))
        mode.setObjectName('gen2Mode')
        font = mode.font()
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 6.0)
        mode.setFont(font)
        header.addWidget(mode)
        header.addStretch()
        door = QPushButton(_t('ui.fokus.atur_door'))
        door.setObjectName('gen2Door')
        door.setCursor(Qt.CursorShape.PointingHandCursor)
        door.clicked.connect(lambda: self._workspace.navigate('atur'))
        header.addWidget(door)
        root.addLayout(header)

        root.addStretch()
        orb = QLabel()
        orb.setPixmap(_orb_pixmap())
        orb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(orb)
        self.quote = QLabel(_t('ui.fokus.empty'))
        self.quote.setObjectName('gen2Quote')
        self.quote.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.quote.setWordWrap(True)
        root.addWidget(self.quote)
        self.status = QLabel(_t('ui.fokus.status_idle'))
        self.status.setObjectName('gen2Muted')
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.status)

        self.cards = QVBoxLayout()
        self.cards.setSpacing(12)
        root.addLayout(self.cards)
        root.addStretch()

        dock = QFrame()
        dock.setObjectName('gen2Card')
        dock_lay = QVBoxLayout(dock)
        dock_lay.setContentsMargins(24, 14, 24, 16)
        dock_lay.setSpacing(10)
        hint = QLabel(_t('ui.fokus.dock_hint'))
        hint.setObjectName('gen2Muted')
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setWordWrap(True)
        dock_lay.addWidget(hint)
        chips = QHBoxLayout()
        chips.setSpacing(10)
        chips.addStretch()
        self._chips = {}
        for widget_id in AVAILABLE:
            chip = QPushButton(_t(f'ui.fokus.names.{widget_id}'))
            chip.setObjectName('gen2Chip')
            chip.setCheckable(True)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(
                lambda checked, wid=widget_id: self.toggle(wid))
            chips.addWidget(chip)
            self._chips[widget_id] = chip
        clear = QPushButton(_t('ui.fokus.hide_all'))
        clear.setObjectName('gen2Chip')
        clear.setCursor(Qt.CursorShape.PointingHandCursor)
        clear.clicked.connect(lambda: self.apply_command(('hide_all',)))
        chips.addWidget(clear)
        chips.addStretch()
        dock_lay.addLayout(chips)
        root.addWidget(dock)

    # ── the command interface ───────────────────────────────────────────────

    def apply_command(self, action) -> None:
        """One parsed action, already on the Qt thread. Never raises."""
        try:
            self._apply(action)
        except Exception as exc:  # noqa: BLE001 — a widget call must not take the page down
            print(f"[JARVIS] mode fokus tidak bisa memproses — {type(exc).__name__}: {exc}")

    def _apply(self, action):
        kind = action[0]
        if kind == 'open_focus':
            return
        if kind == 'show_all':
            self._show_many(list(AVAILABLE), (), 'show_all')
        elif kind == 'hide_all':
            self._clear()
            self.quote.setText(_t('ui.fokus.quote.hide_all'))
            self.status.setText(_t('ui.fokus.cleared'))
        elif kind in ('show', 'hide'):
            _kind, ids, refused = action
            if kind == 'show':
                self._show_many(ids, refused, 'show')
            else:
                self._hide_many(ids, refused)
        self._sync_chips()
        self._restart_autohide()

    def toggle(self, widget_id):
        """A dock chip: call the widget, or hide it if it is already shown."""
        if widget_id in self._shown:
            self.apply_command(('hide', (widget_id,), ()))
        else:
            self.apply_command(('show', (widget_id,), ()))

    # ── the actual state changes ────────────────────────────────────────────

    def _show_many(self, ids, refused, verb):
        for widget_id in ids:
            if widget_id in AVAILABLE and widget_id not in self._shown:
                self._shown.append(widget_id)
                self._add_card(widget_id)
        self.quote.setText(_t(f'ui.fokus.quote.{verb}',
                              names=_join([_t(f'ui.fokus.names.{wid}') for wid in ids])))
        self._status_after(ids, refused, self._shown[-1] if self._shown else None)

    def _hide_many(self, ids, refused):
        for widget_id in ids:
            if widget_id in self._shown:
                self._shown.remove(widget_id)
        self._rebuild_cards()
        if not self._shown:
            self.status.setText(_t('ui.fokus.cleared'))
        else:
            self._status_after((), (), self._shown[-1])
        self.quote.setText(_t('ui.fokus.quote.hide',
                              names=_join([_t(f'ui.fokus.names.{wid}') for wid in ids])))

    def _clear(self):
        self._shown.clear()
        self._rebuild_cards()
        self._timer.stop()

    def _auto_hide(self):
        """The Atur Widget row's real consumer: widgets hide themselves."""
        if not self._shown:
            return
        last = self._shown[-1]
        self._clear()
        self._sync_chips()
        self.status.setText(_t('ui.fokus.hidden_auto',
                               name=_t(f'ui.fokus.names.{last}')))

    def _status_after(self, ids, refused, last_shown):
        if refused:
            self.status.setText(_t('ui.fokus.refuse',
                                   name=_t(f"ui.fokus.omitted.{refused[0]}")))
        elif last_shown:
            self.status.setText(_t('ui.fokus.shown',
                                   name=_t(f'ui.fokus.names.{last_shown}')))
        elif not self._shown:
            self.status.setText(_t('ui.fokus.cleared'))

    def _restart_autohide(self):
        seconds = get_autohide_seconds()
        if seconds <= 0 or not self._shown:
            self._timer.stop()
            return
        self._timer.start(seconds * 1000)

    def enter(self):
        """Arriving on the page: the auto-hide promise re-reads its config."""
        self._restart_autohide()

    # ── painting the cards ──────────────────────────────────────────────────

    def _add_card(self, widget_id):
        card = QFrame()
        card.setObjectName('gen2Card')
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 14, 20, 16)
        lay.setSpacing(6)
        lay.addWidget(QLabel(_t(f'ui.fokus.names.{widget_id}')), 0,
                      Qt.AlignmentFlag.AlignHCenter)
        body = QLabel(self._body_text(widget_id))
        body.setObjectName('gen2Text')
        body.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        body.setWordWrap(True)
        lay.addWidget(body)
        self.cards.addWidget(card)
        self._drift_in(card, widget_id)

    def _rebuild_cards(self):
        while self.cards.count():
            item = self.cards.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        for widget_id in self._shown:
            self._add_card(widget_id)
        self._sync_chips()

    def _body_text(self, widget_id):
        if widget_id == 'briefing':
            return _t('ui.beranda.briefing.on' if briefing_line()['enabled']
                      else 'ui.beranda.briefing.off')
        if widget_id == 'agenda':
            rows = agenda_rows(5)
            if not rows:
                return _t('ui.beranda.agenda.empty')
            return '\n'.join(f'{when}  ·  {command}' for when, command, _iso in rows)
        if widget_id == 'diagnostik':
            sample = diagnostics_sample()
            lines = [f"CPU  ·  {sample['cpu']:.0f}%" if sample['cpu'] is not None
                     else 'CPU  ·  —',
                     f"RAM  ·  {sample['ram']:.0f}%" if sample['ram'] is not None
                     else 'RAM  ·  —']
            if sample['battery'] is not None:
                lines.append(f"{_t('ui.beranda.diagnostics.battery')}"
                             f"  ·  {sample['battery']:.0f}%")
            return '\n'.join(lines)
        if widget_id == 'perangkat':
            return _t('ui.beranda.devices.state')
        return ''

    def _drift_in(self, card, widget_id):
        """The artboard's entrance: the card drifts in from a side, fading."""
        try:
            effect = QGraphicsOpacityEffect(card)
            effect.setOpacity(0.0)
            card.setGraphicsEffect(effect)
            fade = QPropertyAnimation(effect, b'opacity', card)
            fade.setDuration(220)
            fade.setStartValue(0.0)
            fade.setEndValue(1.0)
            fade.setEasingCurve(QEasingCurve.Type.OutCubic)
            QTimer.singleShot(0, fade.start)
        except Exception as exc:  # noqa: BLE001 — motion is decoration, never load-bearing
            print(f"[JARVIS] animasi kartu dilewati — {type(exc).__name__}: {exc}")

    def _sync_chips(self):
        for widget_id, chip in self._chips.items():
            chip.setChecked(widget_id in self._shown)


def _join(names):
    from ui.tray_panel_model import _t
    return _t('ui.fokus.and').join(names)


