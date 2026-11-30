"""Beranda Widget — the generation-2 widget home (board 09, artboard-09.jpg).

WHAT THIS PAGE IS
    The desktop workspace's gen-2 home: three columns of glass cards under the
    agreed gen-2 tokens (`ui/style2.py`), each card reading a store through
    `ui/widget_data`. The OMIT rule shapes the layout: the artboard's Rumah
    pintar, Email penting, Hologram, Dikte and proactive suggestion have no
    backend here, so they are not built — `ui/widget_data` names the omitted
    set, and a test holds it.

WHO FEEDS IT
    * CPU/RAM flow in through the workspace's existing `_update_metrics`;
    * agenda, security and the chips re-read on every `refresh()`, which
      `desktop_navigation.navigate` calls when this page opens, and on the
      page's minute timer;
    * the centre is a DOOR, not a promise: the real command bar behind Ctrl+K.

WHAT STAYS HONEST
    The battery row exists only when psutil measures a battery; the verified
    chip only when the voice gate says verified; the devices card states the
    build's own pairing truth (board 16's sentence); the diagnostics note
    says unmeasured rows do not show. Labels come from the i18n catalogues
    (`ui.beranda.*`, id+en).
"""
from __future__ import annotations

_ORB = None


def build(workspace) -> QWidget:
    """Build the page, hang its widgets on it, and return it."""
    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, \
        QPushButton, QScrollArea, QVBoxLayout, QWidget

    from ui.style2 import BG, GLASS_RADIUS
    from ui.tray_panel_model import _t

    page = QWidget()
    page.setObjectName('gen2Home')
    page.setStyleSheet(
        f"QWidget#gen2Home {{ background:{BG}; }}"
        # The scroll viewport paints itself; without these two id rules it
        # stays the platform white and pale text on it vanishes.
        "QWidget#gen2Body, QWidget#gen2Viewport { background:#171719; }"
        "QFrame#gen2Card { background:#202126; border:1px solid #2c2d31;"
        f" border-radius:{GLASS_RADIUS}px; }}"
        "QLabel#gen2Header { color:#4b9fff; font-size:13px; font-weight:600; }"
        "QLabel#gen2Title { color:#eef1f4; font-size:16px; font-weight:700; }"
        "QLabel#gen2Text { color:#c9cdd3; font-size:12px; }"
        "QLabel#gen2Muted { color:#8f959e; font-size:11px; }"
        "QLabel#gen2Chip { color:#dfe3e8; background:#232529; border:1px solid #33353a;"
        " border-radius:14px; padding:3px 12px; font-size:11px; }"
        "QPushButton#gen2Door { background:#4b9fff; color:#101216; border:0;"
        " border-radius:16px; padding:8px 18px; font-size:12px; font-weight:600; }"
        "QPushButton#gen2Door:hover { background:#5ea7f5; }")

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    body = QWidget()
    body.setObjectName('gen2Body')
    scroll.viewport().setObjectName('gen2Viewport')
    grid = QGridLayout(body)
    grid.setContentsMargins(8, 6, 8, 12)
    grid.setHorizontalSpacing(16)
    grid.setVerticalSpacing(14)

    left = QVBoxLayout(); left.setSpacing(14)
    centre = QVBoxLayout(); centre.setSpacing(14)
    right = QVBoxLayout(); right.setSpacing(14)

    # ── the top chips: clock, saved mode, gesture feed, verified? ─────────
    chips = QHBoxLayout()
    chips.addStretch()
    page.clock_chip = _chip(chips)
    page.mode_chip_widget = _chip(chips)
    page.gesture_chip_widget = _chip(chips)
    page.verified_chip = _chip(chips)
    page.verified_chip.hide()
    centre.addLayout(chips)
    centre.addStretch()

    # ── centre: the orb and the command-bar door, one centred block ───────
    page.orb_label = QLabel()
    page.orb_label.setPixmap(_orb_pixmap())
    page.orb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    centre.addWidget(page.orb_label, 0, Qt.AlignmentFlag.AlignCenter)
    centre.addWidget(heading(_t('ui.beranda.title'), 'gen2Title'),
                     0, Qt.AlignmentFlag.AlignCenter)
    door = QPushButton(_t('ui.beranda.command_door'))
    door.setObjectName('gen2Door')
    door.setCursor(Qt.CursorShape.PointingHandCursor)
    door.clicked.connect(workspace._open_command_bar)
    page.door = door                      # the test clicks the real door
    centre.addWidget(door, 0, Qt.AlignmentFlag.AlignCenter)
    hint = heading(_t('ui.beranda.centre_note'), 'gen2Muted')
    hint.setWordWrap(True)
    hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
    centre.addWidget(hint)
    centre.addStretch()

    # ── left column: briefing, agenda, devices ────────────────────────────
    page.briefing_card = _card(left, _t('ui.beranda.briefing.title'))
    page.briefing_dot, page.briefing_text = _dot_text(page.briefing_card)

    page.agenda_card = _card(left, _t('ui.beranda.agenda.title'))
    page.agenda_rows = [_row(page.agenda_card) for _ in range(3)]
    page.agenda_empty = _text(page.agenda_card)

    page.devices_card = _card(left, _t('ui.beranda.devices.title'))
    page.devices_text = _text(page.devices_card)

    # ── right column: diagnostics, security ───────────────────────────────
    page.diag_card = _card(right, _t('ui.beranda.diagnostics.title'))
    page.diag_rows = [_row(page.diag_card) for _ in range(3)]
    page.battery_row = page.diag_rows[2]
    page.battery_row.hide()
    page.diag_note = _note(page.diag_card)

    page.security_card = _card(right, _t('ui.beranda.security.title'))
    page.security_rows = [_row(page.security_card) for _ in range(2)]

    left.addStretch(); right.addStretch()
    grid.addLayout(left, 0, 0)
    grid.addLayout(centre, 0, 1)
    grid.addLayout(right, 0, 2)
    grid.setColumnStretch(0, 3)
    grid.setColumnStretch(1, 4)
    grid.setColumnStretch(2, 3)
    scroll.setWidget(body)

    outer = QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.addWidget(scroll)
    page.refresh = lambda: refresh(page)   # navigate() calls this on arrival
    page.update_metrics = lambda cpu, ram: update_metrics(page, cpu, ram)
    page._timer = QTimer(page)
    page._timer.setInterval(60_000)
    page._timer.timeout.connect(page.refresh)
    page._timer.start()
    refresh(page)
    return page


def refresh(page) -> None:
    """Repaint every card from its own truth. Never raises."""
    from ui import widget_data as data
    from ui.tray_panel_model import _t

    try:
        page.clock_chip.setText(data.clock_text())
        mode = data.mode_chip()
        page.mode_chip_widget.setText(mode['label'])
        gesture = data.gesture_chip()
        page.gesture_chip_widget.setText(gesture['label'])
        page.gesture_chip_widget.setStyleSheet(
            'color:#00ff88;' if gesture['lit'] else 'color:#8f959e;')
        verified = data.verified_chip()
        if verified is None:
            page.verified_chip.hide()
        else:
            page.verified_chip.setText(verified['label'])
            page.verified_chip.show()

        brief = data.briefing_line()
        page.briefing_dot.setStyleSheet(
            'background:#00ff88;border-radius:5px;' if brief['enabled']
            else 'background:#8f959e;border-radius:5px;')
        page.briefing_text.setText(_t(
            'ui.beranda.briefing.on' if brief['enabled'] else 'ui.beranda.briefing.off'))

        rows = data.agenda_rows(3)
        for index, row_label in enumerate(page.agenda_rows):
            if index < len(rows):
                when, command, _iso = rows[index]
                row_label.setText(f'{when}  ·  {command}')
                row_label.show()
            else:
                row_label.hide()
        page.agenda_empty.setVisible(not rows)
        page.agenda_empty.setText(_t('ui.beranda.agenda.empty'))

        page.devices_text.setText(_t('ui.beranda.devices.state'))

        for row, (key, value, _lit) in zip(page.security_rows, data.security_rows()):
            row.setText(f'{_t(key)}  ·  {value}')

        page.diag_note.setText(_t('ui.beranda.diagnostics.note'))
    except Exception as exc:  # noqa: BLE001 — a widget must not take the page down
        print(f'[JARVIS] beranda tidak bisa menyegarkan — {type(exc).__name__}: {exc}')


def update_metrics(page, cpu, ram) -> None:
    """The workspace's metric flow, extended to the diagnostics card."""
    from ui import widget_data as data

    sample = data.diagnostics_sample(cpu=cpu, ram=ram)
    rows = page.diag_rows
    rows[0].setText(f"CPU  ·  {sample['cpu']:.0f}%" if sample['cpu'] is not None
                    else 'CPU  ·  —')
    rows[1].setText(f"RAM  ·  {sample['ram']:.0f}%" if sample['ram'] is not None
                    else 'RAM  ·  —')
    if sample['battery'] is not None:
        rows[2].setText(f"{_tr('ui.beranda.diagnostics.battery')}  ·  {sample['battery']:.0f}%")
        rows[2].show()
    else:
        rows[2].hide()


def _tr(key: str) -> str:
    from ui.tray_panel_model import _t
    return _t(key)


# ── small builders ──────────────────────────────────────────────────────────

def _chip(row):
    from PyQt6.QtWidgets import QLabel
    chip = QLabel()
    chip.setObjectName('gen2Chip')
    row.addWidget(chip)
    return chip


def _card(column, title):
    from PyQt6.QtWidgets import QFrame, QVBoxLayout
    card = QFrame()
    card.setObjectName('gen2Card')
    lay = QVBoxLayout(card)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.setSpacing(8)
    lay.addWidget(heading(title, 'gen2Header'))
    column.addWidget(card)
    return card


def _dot_text(card):
    """A status dot and its sentence on one row — briefing's lit state."""
    from PyQt6.QtWidgets import QHBoxLayout, QLabel
    row = QHBoxLayout()
    row.setSpacing(8)
    dot = QLabel()
    dot.setFixedSize(10, 10)
    row.addWidget(dot)
    text = heading('', 'gen2Text')
    text.setWordWrap(True)
    row.addWidget(text, 1)
    card.layout().addLayout(row)
    return dot, text


def _text(card):
    text = heading('', 'gen2Text')
    text.setWordWrap(True)
    card.layout().addWidget(text)
    return text


def _note(card):
    note = heading('', 'gen2Muted')
    note.setWordWrap(True)
    card.layout().addWidget(note)
    return note


def _row(card):
    row = heading('', 'gen2Text')
    row.setWordWrap(True)
    card.layout().addWidget(row)
    return row


def _orb_pixmap():
    """The gen-2 orb: a gradient sphere with two orbit rings — the artboard's
    centrepiece, painted once and cached. Decorative: it states nothing."""
    global _ORB
    if _ORB is not None:
        return _ORB
    from PyQt6.QtCore import QPointF, Qt
    from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap, QRadialGradient

    pixmap = QPixmap(180, 150)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    centre = QPointF(90, 75)
    glow = QRadialGradient(centre - QPointF(10, 14), 34)
    glow.setColorAt(0, QColor('#dceaff'))
    glow.setColorAt(0.55, QColor('#5ea7f5'))
    glow.setColorAt(1, QColor('#1d3a66'))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glow)
    painter.drawEllipse(centre, 34, 34)
    pen = QPen(QColor('#6ea8e0'), 1)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(centre, 62, 22)
    painter.save()
    painter.translate(centre)
    painter.rotate(-28)
    painter.drawEllipse(QPointF(0, 0), 58, 20)
    painter.restore()
    painter.end()
    _ORB = pixmap
    return pixmap


from PyQt6.QtWidgets import QWidget  # noqa: E402 — the annotation above
from ui.hud_pages import heading  # noqa: E402
