"""Pusat Kendali — the gen-2 control-center page (board 03, artboard-03.jpg).

WHAT THIS PAGE IS
    The desktop's control centre: the diagnostics card the workspace already
    feeds (the SAME `widget_data.diagnostics_sample` reader the Beranda card
    uses — one reader, a ring shape drawn on top) and a search card over the
    ONE memory load the panel and the memory page already share.

WHAT THE OMIT RULE CUT
    * the Proaktif card ("Rapat dimulai 15 menit lagi…") — nothing here sees
      a calendar or an inbox, so no meeting is ever announced;
    * the Rumah pintar card — there is no lamp, no thermostat, no door lock
      and no music backend in this build, so no device row is drawn;
    * the Jaringan row ("Stabil · 48 ms") — no latency is measured anywhere;
    * the "Ringkas dokumen terpilih" action — this build has no summariser
      to point at a selected document.
    Each omission is a widget this build cannot back with truth, and the
    artboard's grid becomes two honest cards rather than four inventions.

WHAT IS REAL
    * CPU / RAM / battery come from `diagnostics_sample`, pushed live through
      the workspace's existing `_update_metrics` flow — the same numbers the
      Beranda diagnostics card shows;
    * the battery ring exists ONLY when `psutil.sensors_battery()` measures
      one — on a machine without the sensor the widget is dropped, not
      drawn with a made-up 91%;
    * the search card filters `core.surface_model.load_memory_entries_with_error`
      — the one memory load shared with the panel (R1); an unreadable store
      is stated, never shown as "0 results".
"""
from __future__ import annotations

import threading

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (QBoxLayout, QFrame, QHBoxLayout, QLabel,
                             QLineEdit, QVBoxLayout, QWidget)

from ui.components import desktop_frame, desktop_head
from ui.hud_pages import heading
from ui.tray_panel_model import _t
from ui.widget_data import diagnostics_sample
from ui.widget_home import _orb_pixmap


class _Ring(QWidget):
    """The artboard's gauge: one arc, one colour, the number underneath.

    Painted, not a QProgressBar, for the same reason the tray's LEDs are
    painted — the ring IS the widget, and a progress bar would drag chrome
    the artboard does not have.
    """

    def __init__(self, colour: str):
        super().__init__()
        self._colour = QColor(colour)
        self._value = None
        self._caption = ''
        self.setFixedSize(96, 96)

    def set_value(self, value, caption: str = '') -> None:
        self._value = value
        self._caption = caption
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QPen(QColor('#33353a'), 7)
        track.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(track)
        rect = QRectF(8, 6, 60, 60)
        painter.drawArc(rect, 0, 360 * 16)
        if self._value is not None:
            arc = QPen(self._colour, 7)
            arc.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(arc)
            painter.drawArc(rect, 90 * 16, -int(360 * self._value / 100) * 16)
        painter.setPen(QColor('#9ebbd7'))
        from ui.tokens import DESKTOP_META
        painter.setFont(QFont(self.font().family(), DESKTOP_META))
        text = f"{self._value:.0f}%" if self._value is not None else '—'
        painter.drawText(QRectF(0, 66, 76, 14),
                         Qt.AlignmentFlag.AlignCenter, text)


class _Wave(QWidget):
    """A quiet level line. The control page keeps it flat — real audio lives
    on the dictation page, which owns the live push."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(26)

    def paintEvent(self, _event) -> None:
        pass


class ControlPage(QWidget):
    """The artboard-03 page. `refresh()` re-reads the stores; `update_metrics`
    is the workspace's live metric push."""

    def __init__(self, shell, window):
        super().__init__()
        self.shell = shell
        self.dialog_parent = window
        self.owner = threading.get_ident()
        self._build()
        self.refresh()

    # ── construction ────────────────────────────────────────────────────────

    def _build(self):
        from ui.style2 import AMBER, BLUE, GLASS_RADIUS, GREEN
        from ui.tokens import DESKTOP_CARD_TITLE, DESKTOP_LABEL, DESKTOP_META
        self.setObjectName('gen2Control')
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
            "QLineEdit#gen2Search { background:#232529; color:#eef1f4;"
            " border:1px solid #33353a; border-radius:14px;"
            f" padding:10px 14px; font-size:{DESKTOP_META}px; }}"
            "QLineEdit#gen2Search:focus { border-color:#4b9fff; }")

        head = desktop_head()
        head.addWidget(heading(_t('ui.kendali.title'), 'desktopHeading'))
        # The ONE cached gen-2 orb, reused (no second painter).
        orb = QLabel()
        orb.setPixmap(_orb_pixmap())
        head.addWidget(orb)
        head.addStretch()
        body = QVBoxLayout()
        body.setSpacing(18)
        self.columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.columns.setSpacing(18)

        # ── left: Diagnostik sistem — the rings the workspace feeds ────────
        left = QFrame()
        left.setObjectName('gen2Card')
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(24, 22, 24, 22)
        left_lay.setSpacing(14)
        left_lay.addWidget(QLabel(_t('ui.beranda.diagnostics.title')),
                           0, Qt.AlignmentFlag.AlignTop)
        rings = QHBoxLayout()
        rings.setSpacing(18)
        self.cpu_ring = _Ring(BLUE)
        self.ram_ring = _Ring(AMBER)
        rings.addWidget(self.cpu_ring)
        rings.addWidget(self.ram_ring)
        # The battery ring is built only when a sensor measures one — on a
        # desktop without the sensor the widget is dropped, never faked.
        self.battery_ring = None
        sample = diagnostics_sample()
        if sample['battery'] is not None:
            self.battery_ring = _Ring(GREEN)
            rings.addWidget(self.battery_ring)
        left_lay.addLayout(rings)
        self.diag_note = QLabel(_t('ui.beranda.diagnostics.note'))
        self.diag_note.setObjectName('gen2Muted')
        self.diag_note.setWordWrap(True)
        left_lay.addWidget(self.diag_note)
        left_lay.addStretch()
        self.columns.addWidget(left, 5)
        self.columns.setAlignment(left, Qt.AlignmentFlag.AlignTop)

        # ── right: Cari & analisis — the one memory load, filtered ─────────
        right = QFrame()
        right.setObjectName('gen2Card')
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(24, 22, 24, 22)
        right_lay.setSpacing(12)
        right_lay.addWidget(QLabel(_t('ui.kendali.search.title')),
                            0, Qt.AlignmentFlag.AlignTop)
        self.search = QLineEdit()
        self.search.setObjectName('gen2Search')
        self.search.setPlaceholderText(_t('ui.kendali.search.placeholder'))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._render_results)
        right_lay.addWidget(self.search)
        self.results_host = QVBoxLayout()
        self.results_host.setSpacing(8)
        right_lay.addLayout(self.results_host)
        self.results_note = QLabel('')
        self.results_note.setObjectName('gen2Muted')
        self.results_note.setWordWrap(True)
        right_lay.addWidget(self.results_note)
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
            self._refresh_rings()
            self._reload_results()
        except Exception as exc:  # noqa: BLE001 — a page read must not take the page down
            print(f"[JARVIS] kendali tidak bisa menyegarkan — {type(exc).__name__}: {exc}")

    def _refresh_rings(self):
        sample = diagnostics_sample()
        self._apply_sample(sample)

    def _apply_sample(self, sample):
        self.cpu_ring.set_value(sample['cpu'],
                                _t('ui.kendali.diag.cpu'))
        self.ram_ring.set_value(sample['ram'],
                                _t('ui.kendali.diag.mem'))
        if self.battery_ring is not None:
            self.battery_ring.set_value(sample['battery'],
                                        _t('ui.beranda.diagnostics.battery'))

    def update_metrics(self, cpu, ram):
        """The workspace's metric flow, extended to this page's rings.

        The same push the Beranda card gets; the values are the sampler's
        real ones, read through the same `diagnostics_sample` reader.
        """
        self._apply_sample(diagnostics_sample(cpu=cpu, ram=ram))

    def _reload_results(self):
        """Load the ONE memory store off-thread, then paint what it returned."""

        def work():
            from core.surface_model import load_memory_entries_with_error
            rows, error = load_memory_entries_with_error()
            from ui.qt_thread import run_on_qt_thread
            run_on_qt_thread(self.owner,
                             lambda: self._paint_results(rows, error))

        try:
            threading.Thread(target=work, name='kendali-search',
                             daemon=True).start()
        except RuntimeError as exc:
            print(f"[JARVIS] kendali search unavailable: {exc}")

    def _paint_results(self, rows, error):
        self._entries = list(rows or [])
        self._error = error
        self._render_results()

    def _render_results(self):
        query = (self.search.text() or '').strip().lower()
        words = [w for w in query.split() if len(w) > 1]
        self._clear(self.results_host)
        if getattr(self, '_error', None):
            self.results_note.setText(
                _t('ui.kendali.search.unavailable', error=self._error))
            return
        entries = getattr(self, '_entries', [])
        if not entries:
            self.results_note.setText(_t('ui.kendali.search.store_empty'))
            return
        if words:
            hits = [e for e in entries
                    if all(w in f"{e.category} {e.key} {e.value}".lower()
                           for w in words)]
            if not hits:
                self.results_note.setText(
                    _t('ui.kendali.search.empty', query=self.search.text()))
                return
            shown = hits[:4]
            self.results_note.setText(
                _t('ui.kendali.search.count', count=len(hits)))
        else:
            shown = entries[:4]
            self.results_note.setText('')
        for entry in shown:
            self.results_host.addWidget(
                self._result_row(entry.value, entry.updated or ''))

    def _result_row(self, text, when):
        """The artboard's row: the fact left, the date it changed right."""
        row = QFrame()
        row.setObjectName('gen2Row')
        row_lay = QHBoxLayout(row)
        row_lay.setContentsMargins(14, 10, 14, 10)
        label = QLabel(text)
        label.setObjectName('gen2Text')
        label.setWordWrap(True)
        # The store's ISO stamp, cut to the day the artboard shows: the
        # timestamp belongs to the memory page, not to a search result.
        day = QLabel(when[:10].replace('-', '.') if when else '')
        day.setObjectName('gen2Muted')
        row_lay.addWidget(label, 1)
        if when:
            row_lay.addWidget(day)
        return row

    # ── small helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _clear(layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
