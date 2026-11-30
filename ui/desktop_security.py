"""Verifikasi & Izin — the gen-2 security page (board 04, artboard-04.jpg).

WHAT THIS PAGE IS
    The desktop's verification-and-permission page, re-skinned to the
    generation-2 artboard: one identity card on the left (ring, welcome,
    the voice pill), Izin akses and Log aktivitas on the right. Every card
    reads its store through `ui/security_data`; every change writes a real
    store (the gate's session policy, the audit log).

WHAT THE OMIT RULE CUT
    * the artboard's face pill and its "Wajah cocok 97%" — no face backend,
      nothing is scored or lit for a verifier this build does not have;
    * the artboard's Suara/Gestur source labels — the audit log records no
      source, so the rows carry the real outcome word instead;
    * the generation-1 page's export/filter/guest chrome — not on the
      artboard. The audit export machinery stays in `core/audit_export`.

WHAT STAYS REACHABLE
    The voice enrollment flow (register/verify/delete the voiceprint) is the
    real `ui.desktop_voice_card.VoiceVerifyCard`, opened by the Sidik suara
    pill — complex controls stay functional behind one honest door, and the
    page itself stays the artboard's clean card.
"""
from __future__ import annotations

import threading

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QBoxLayout, QFrame, QHBoxLayout, QLabel,
                             QPushButton, QVBoxLayout, QWidget)

from ui.components import desktop_frame, desktop_head
from ui.hud_pages import heading
from ui.security_data import (_ALLOWED_VALUES, activity_rows, permission_rows,
                              verification_line)
from ui.tray_panel_model import _t

_RING = {}   # cache per ring state — painted once, reused


class SecurityPage(QWidget):
    """The artboard-04 page. `refresh()` re-reads all three stores."""

    def __init__(self, shell, window):
        super().__init__()
        self.shell = shell
        self.dialog_parent = window
        self.owner = threading.get_ident()
        self._build()
        self.refresh()

    # ── construction ────────────────────────────────────────────────────────

    def _build(self):
        from ui.style2 import GLASS_RADIUS, GREEN, RED, AMBER
        from ui.tokens import (DESKTOP_CARD_TITLE, DESKTOP_DISPLAY, DESKTOP_LABEL,
                               DESKTOP_META)
        self.setObjectName('gen2Verif')
        # Sizes come from the desktop scale (the token contract); colours from
        # the generation-2 palette this page adopts.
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
            f"QLabel#gen2Welcome {{ color:#eef1f4; font-size:{DESKTOP_DISPLAY}px;"
            " font-weight:700; }"
            f"QLabel#gen2Ok {{ color:{GREEN}; font-size:{DESKTOP_META}px; }}"
            f"QLabel#gen2Warn {{ color:{AMBER}; font-size:{DESKTOP_META}px; }}"
            f"QLabel#gen2Bad {{ color:{RED}; font-size:{DESKTOP_META}px; }}"
            "QPushButton#gen2Pill { color:#dfe3e8; background:#232529;"
            f" border:1px solid #33353a; border-radius:18px; padding:9px 22px;"
            f" font-size:{DESKTOP_META}px; }}"
            f"QPushButton#gen2Pill:checked {{ border-color:{GREEN}; }}"
            "QPushButton#gen2Pill:hover { border-color:#4b9fff; }")

        head = desktop_head()
        head.addWidget(heading(_t('ui.verif.title'), 'desktopHeading'))
        body = QVBoxLayout()
        body.setSpacing(18)
        self.columns = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.columns.setSpacing(18)

        # ── left: the identity card ────────────────────────────────────────
        left = QFrame()
        left.setObjectName('gen2Card')
        side = QVBoxLayout(left)
        side.setContentsMargins(24, 22, 24, 22)
        side.setSpacing(10)
        self.ring = QLabel()
        self.ring.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(self.ring)
        eyebrow = QLabel(_t('ui.verif.eyebrow'))
        eyebrow.setObjectName('gen2Header')
        eyebrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(eyebrow)
        self.welcome = QLabel('')
        self.welcome.setObjectName('gen2Welcome')
        self.welcome.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side.addWidget(self.welcome)
        self.status_line = QLabel('')
        self.status_line.setObjectName('gen2Muted')
        self.status_line.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_line.setWordWrap(True)
        side.addWidget(self.status_line)
        side.addSpacing(6)
        pills = QHBoxLayout()
        pills.addStretch()
        self.voice_pill = QPushButton(_t('ui.verif.voice_pill'))
        self.voice_pill.setObjectName('gen2Pill')
        self.voice_pill.setCheckable(True)
        self.voice_pill.setCursor(Qt.CursorShape.PointingHandCursor)
        self.voice_pill.setToolTip(_t('ui.verif.voice_pill_hint'))
        self.voice_pill.clicked.connect(self._open_voice_dialog)
        pills.addWidget(self.voice_pill)
        pills.addStretch()
        side.addLayout(pills)
        side.addStretch()
        self.columns.addWidget(left, 4)
        self.columns.setAlignment(left, Qt.AlignmentFlag.AlignTop)

        # ── right: Izin akses + Log aktivitas ──────────────────────────────
        right = QVBoxLayout()
        right.setSpacing(18)

        perm_card = QFrame()
        perm_card.setObjectName('gen2Card')
        perm_lay = QVBoxLayout(perm_card)
        perm_lay.setContentsMargins(20, 16, 20, 16)
        perm_lay.setSpacing(10)
        perm_lay.addWidget(QLabel(_t('ui.verif.perm.title')), 0,
                           Qt.AlignmentFlag.AlignTop)
        self.perm_rows_host = QVBoxLayout()
        self.perm_rows_host.setSpacing(8)
        perm_lay.addLayout(self.perm_rows_host)
        perm_note = QLabel(_t('ui.verif.perm.note'))
        perm_note.setObjectName('gen2Muted')
        perm_note.setWordWrap(True)
        perm_lay.addWidget(perm_note)
        right.addWidget(perm_card)

        log_card = QFrame()
        log_card.setObjectName('gen2Card')
        log_lay = QVBoxLayout(log_card)
        log_lay.setContentsMargins(20, 16, 20, 16)
        log_lay.setSpacing(10)
        log_lay.addWidget(QLabel(_t('ui.verif.log.title')), 0,
                          Qt.AlignmentFlag.AlignTop)
        self.log_rows_host = QVBoxLayout()
        self.log_rows_host.setSpacing(8)
        log_lay.addLayout(self.log_rows_host)
        self.log_note = QLabel('')
        self.log_note.setObjectName('gen2Muted')
        self.log_note.setWordWrap(True)
        log_lay.addWidget(self.log_note)
        right.addWidget(log_card, 1)

        self.columns.addLayout(right, 6)
        body.addLayout(self.columns)
        desktop_frame(self, head=head, body=body)
        # See briefing: target the post-frame objectName, or the rule never matches.
        self.setStyleSheet(
            f"QWidget#desktopPage {{ background:{'#171719'}; }}" + card_sheet)

    # ── the truth, painted ──────────────────────────────────────────────────

    def refresh(self) -> None:
        """Re-read verification, the gate policy, and the audit log."""
        try:
            self._refresh_verification()
            self._refresh_permissions()
            self._refresh_activity()
        except Exception as exc:  # noqa: BLE001 — a page read must not take the page down
            print(f"[JARVIS] verifikasi tidak bisa menyegarkan — {type(exc).__name__}: {exc}")

    def _refresh_verification(self):
        line = verification_line()
        self.ring.setPixmap(_ring_pixmap(line['verified']))
        self.welcome.setText(_t('ui.verif.welcome', name=line['name']))
        self.status_line.setText(_t(f"ui.verif.state.{line['state']}"))
        self.voice_pill.setChecked(line['verified'])

    def _refresh_permissions(self):
        self._clear(self.perm_rows_host)
        for level, allowed in permission_rows():
            self.perm_rows_host.addWidget(
                self._permission_row(level, allowed))

    def _permission_row(self, level, allowed):
        row = QFrame()
        row.setObjectName('gen2Row')
        row.setCursor(Qt.CursorShape.PointingHandCursor)
        row_lay = QHBoxLayout(row)
        row_lay.setContentsMargins(14, 10, 14, 10)
        name = QLabel(_t(f'ui.verif.perm.{level}'))
        name.setObjectName('gen2Text')
        value = QLabel(_t('ui.verif.perm.disabled') if not allowed
                       else _t(f"ui.verif.perm.value.{_ALLOWED_VALUES[level]}"))
        value.setObjectName('gen2Bad' if not allowed else
                            ('gen2Warn' if level == 'risky' else 'gen2Text'))
        row_lay.addWidget(name, 1)
        row_lay.addWidget(value)
        row.mouseReleaseEvent = (  # noqa: N802 — one row, one toggle
            lambda event, lv=level: self._toggle_permission(lv))
        return row

    def _toggle_permission(self, level):
        from core import audit_log, tool_permissions
        allowed = not tool_permissions.is_allowed(level)
        try:
            tool_permissions.set_allowed(level, allowed)
        except ValueError as exc:
            print(f'[JARVIS] permission refused: {exc}')
            return
        audit_log.record('tool_permission:' + level, 'safe', 'changed',
                         'allowed' if allowed else 'blocked')
        self.refresh()

    def _refresh_activity(self):
        self._clear(self.log_rows_host)
        log = activity_rows()
        if log['rows'] is None:
            self.log_note.setText(_t('ui.verif.log.unreadable'))
            return
        if not log['rows']:
            self.log_note.setText(_t('ui.verif.log.empty'))
            return
        for row in log['rows']:
            self.log_rows_host.addWidget(self._activity_row(row))
        if log['total'] > len(log['rows']):
            self.log_note.setText(_t('ui.verif.log.from', count=log['total']))
        else:
            self.log_note.setText('')

    def _activity_row(self, row):
        tile = QFrame()
        tile.setObjectName('gen2Row')
        tile_lay = QHBoxLayout(tile)
        tile_lay.setContentsMargins(14, 10, 14, 10)
        line = QLabel(f"{row['time']}  ·  {row['text']}")
        line.setObjectName('gen2Text')
        line.setWordWrap(True)
        outcome = QLabel(_t(f"ui.verif.out.{row['outcome']}"))
        outcome.setObjectName({'requested': 'gen2Warn', 'failed': 'gen2Bad',
                               'done': 'gen2Ok'}.get(row['outcome'], 'gen2Muted'))
        tile_lay.addWidget(line, 1)
        tile_lay.addWidget(outcome)
        line.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return tile

    # ── the one door: the voice enrollment flow ─────────────────────────────

    def _open_voice_dialog(self):
        """The Sidik suara pill opens the REAL enrollment card, in a dialog."""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout
        dialog = QDialog(self.dialog_parent)
        dialog.setWindowTitle(_t('ui.verif.voice_pill'))
        dialog.setObjectName('gen2VoiceDialog')
        lay = QVBoxLayout(dialog)
        lay.setContentsMargins(16, 16, 16, 16)
        from ui.desktop_voice_card import VoiceVerifyCard
        card = VoiceVerifyCard(self.shell, dialog, self.owner,
                               on_changed=self.refresh)
        lay.addWidget(card)
        dialog.exec()

    # ── small helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _clear(layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()


def _ring_pixmap(verified: bool):
    """The artboard's ring: a dashed outer ring, and an inner ring that is a
    green check when the gate verified — never lit for anything else."""
    global _RING
    key = bool(verified)
    if key in _RING:
        return _RING[key]
    from PyQt6.QtCore import QPointF, Qt
    from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap

    pixmap = QPixmap(180, 180)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    centre = QPointF(90, 90)
    dashed = QPen(QColor('#4b9fff'), 2)
    dashed.setStyle(Qt.PenStyle.DashLine)
    dashed.setDashPattern([3.0, 4.0])
    painter.setPen(dashed)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(centre, 86, 86)
    if verified:
        painter.setPen(QPen(QColor('#00ff88'), 5))
        painter.drawEllipse(centre, 66, 66)
        pen = QPen(QColor('#00ff88'), 7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(64, 92), QPointF(83, 111))
        painter.drawLine(QPointF(83, 111), QPointF(118, 72))
    else:
        painter.setPen(QPen(QColor('#3d4657'), 5))
        painter.drawEllipse(centre, 66, 66)
    painter.end()
    _RING[key] = pixmap
    return pixmap


