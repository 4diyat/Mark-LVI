"""Board 01's right column: the desktop-ambient control panel.

The artboard (`design/redesign/artboard-desktop-ambient.png`, the style anchor
of the whole set) embeds the tray panel's composition in the desktop window's
right column: a brand header with a live presence chip, the
Aktif/Fokus/Senyap segments, five nav pills, two QUICK ACTION cards, an IZIN
card whose dots read real state, and a command field with a round send.

Nothing here is a copy of the tray's widget tree: this panel drives the same
modules underneath — `core.presence_mode`, `desktop_navigation`, the shared
draft field — so the desktop and the tray cannot disagree about the mode, the
draft, or what a permission row is allowed to claim.

HONESTY (R13–R19), row by row:
  * the chip and the segments read/write `presence_mode` — the one mode the
    toast scheduler and the tray also read;
  * the IZIN dots are capability hints, never OS grants: the microphone row
    says "not detected" (amber) when no input device answers, "muted" (amber)
    when the session muted it, "ready" (blue) otherwise; Layar is "on request"
    because screen vision runs only when asked; Berkas is "unavailable" (grey)
    because there is no file-access tool to grant — a row that cannot be true
    is not drawn blue;
  * the quick cards only prepare a draft or focus the field; nothing sends.
"""
from __future__ import annotations

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from ui.hud_icons import icon
from ui.hud_pages import heading, tr

#: Dot colours — the artboard's status colours, by name.
_ACCENT, _AMBER, _MUTED = '#5cb2ff', '#e8b45a', '#8fa0b5'

_PRESENCE = (('active', tr('Aktif', 'Active'), 'zap'),
             ('focus', tr('Fokus', 'Focus'), 'circle-dot'),
             ('quiet', tr('Senyap', 'Quiet'), 'shield'))


class PanelAction(QPushButton):
    """The artboard's two-line quick card: icon, title + subtitle, chevron."""

    def __init__(self, title, description, symbol, colour, callback):
        super().__init__()
        self.setObjectName('quickCard')
        self.setMinimumHeight(78)
        self.setAccessibleName(title)
        self.setToolTip(description)
        self.clicked.connect(callback)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(10)
        badge = heading('', 'quickIcon')
        badge.setPixmap(icon(symbol, colour, 26).pixmap(QSize(26, 26)))
        badge.setFixedSize(30, 30)
        row.addWidget(badge)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(heading(title, 'cardTitle'))
        col.addWidget(heading(description, 'quickDesc'))
        row.addLayout(col, 1)
        arrow = heading('', 'quickIcon')
        arrow.setPixmap(icon('arrow-right', '#7fb6e8', 18).pixmap(QSize(18, 18)))
        row.addWidget(arrow)


def _dot():
    mark = QLabel()
    mark.setObjectName('permDot')
    mark.setFixedSize(10, 10)
    return mark


def build(surface, parent) -> QFrame:
    """Build the control panel and hang its widgets on `surface`."""
    shell = surface.shell
    panel = QFrame(parent)
    panel.setObjectName('homePanel')
    lay = QVBoxLayout(panel)
    lay.setContentsMargins(18, 16, 18, 16)
    lay.setSpacing(12)

    # ── brand + live presence chip ────────────────────────────────────────
    header = QHBoxLayout()
    brand = QVBoxLayout()
    brand.setSpacing(0)
    name = str(getattr(shell, '_assistant_name', '') or 'JARVIS')
    brand.addWidget(heading(name, 'brandMini'))
    brand.addWidget(heading(tr('ASISTEN INTELIGEN', 'AI ASSISTANT'), 'eyebrow'))
    header.addLayout(brand)
    header.addStretch()
    chip = QFrame()
    chip.setObjectName('statusChip')
    chip_row = QHBoxLayout(chip)
    chip_row.setContentsMargins(10, 4, 12, 4)
    chip_row.setSpacing(7)
    surface.presence_chip_dot = QLabel()
    surface.presence_chip_dot.setObjectName('chipDot')
    surface.presence_chip_dot.setFixedSize(9, 9)
    chip_row.addWidget(surface.presence_chip_dot)
    surface.presence_chip_text = heading('', 'chipText')
    chip_row.addWidget(surface.presence_chip_text)
    header.addWidget(chip)
    lay.addLayout(header)

    # ── Aktif / Fokus / Senyap: the real presence mode ────────────────────
    surface.segment = QFrame()
    surface.segment.setObjectName('segmented')
    segment_layout = QHBoxLayout(surface.segment)
    segment_layout.setContentsMargins(3, 3, 3, 3)
    segment_layout.setSpacing(0)
    surface.presence_buttons = {}
    for key, text, symbol in _PRESENCE:
        button = QPushButton(' ' + text)
        button.setIcon(icon(symbol, '#a8d9ff', 18))
        button.setIconSize(QSize(17, 17))
        button.setObjectName('nav')
        button.setCheckable(True)
        button.setMinimumHeight(42)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda checked=False, m=key: set_presence(surface, m))
        segment_layout.addWidget(button, 1)
        surface.presence_buttons[key] = button
    lay.addWidget(surface.segment)

    # ── Chat | Suara: the dual-mode switch, the redesign's own control ────
    # Voice entry is gated on the same readiness the full-screen view uses;
    # a refused click snaps back and says why (dual_mode.refuse_reason).
    from ui.dual_mode import current as current_mode, set_mode as set_dual_mode
    surface.mode_segment = QFrame()
    surface.mode_segment.setObjectName('segmented')
    mode_layout = QHBoxLayout(surface.mode_segment)
    mode_layout.setContentsMargins(3, 3, 3, 3)
    mode_layout.setSpacing(0)
    surface.mode_buttons = {}
    for key, text, symbol in (('chat', tr('Chat', 'Chat'), 'message-circle'),
                              ('voice', tr('Suara', 'Voice'), 'mic')):
        button = QPushButton(' ' + text)
        button.setIcon(icon(symbol, '#a8d9ff', 18))
        button.setIconSize(QSize(17, 17))
        button.setObjectName('nav')
        button.setCheckable(True)
        button.setMinimumHeight(40)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setAccessibleName(tr('Mode ' + text, text + ' mode'))
        def pick(checked=False, m=key, b=button):
            if not set_dual_mode(surface, m):
                b.setChecked(current_mode(surface) == m)
        button.clicked.connect(pick)
        mode_layout.addWidget(button, 1)
        surface.mode_buttons[key] = button
    lay.addWidget(surface.mode_segment)

    # ── five nav pills (board 01) ─────────────────────────────────────────
    from ui.desktop_navigation import open_desktop
    pills = QHBoxLayout()
    pills.setSpacing(8)
    surface.nav_buttons = {}
    for key, text, symbol in (('orb', tr('Orb', 'Orb'), 'house'),
                              ('history', tr('Riwayat', 'History'), 'clock-3'),
                              ('memory', tr('Memori', 'Memory'), 'brain'),
                              ('tools', tr('Alat', 'Tools'), 'wrench'),
                              ('settings', tr('Setelan', 'Settings'), 'settings')):
        button = QPushButton(' ' + text)
        button.setIcon(icon(symbol, '#a8d9ff', 17))
        button.setIconSize(QSize(16, 16))
        button.setObjectName('pill')
        button.setCheckable(True)
        button.setMinimumHeight(38)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip(tr('Buka di ruang kerja', 'Open in the workspace'))
        button.clicked.connect(lambda checked=False, page=key: surface.navigate(page)
                               if page == 'orb' else open_desktop(shell, page))
        pills.addWidget(button, 1)
        surface.nav_buttons[key] = button
    lay.addLayout(pills)

    # ── AKSI CEPAT: two cards, draft-only (chat mode's block; voice mode
    #    swaps this whole block for the voice session card below) ──────────
    surface.quick_heading = heading(tr('AKSI CEPAT', 'QUICK ACTIONS'), 'eyebrow')
    lay.addWidget(surface.quick_heading)
    surface.quick_block = QFrame()
    surface.quick_block.setObjectName('quickBlock')
    quick_lay = QVBoxLayout(surface.quick_block)
    quick_lay.setContentsMargins(0, 0, 0, 0)
    quick_lay.setSpacing(12)
    surface.cards = {
        'chat': PanelAction(tr('Ngobrol dengan JARVIS', 'Chat with JARVIS'),
                            tr('Tanya apa saja, kapan saja', 'Ask anything, anytime'),
                            'message-circle', '#55b7ff',
                            lambda checked=False: surface.prepare('chat')),
        'summarize': PanelAction(tr('Ringkas dokumen', 'Summarize a document'),
                                 tr('Rangkum, sorot, dan dapatkan inti',
                                    'Summarize, highlight, and get the gist'),
                                 'file-text', '#a89aff',
                                 lambda checked=False: surface.prepare('summarize')),
    }
    for card in surface.cards.values():
        quick_lay.addWidget(card)
    lay.addWidget(surface.quick_block)

    # ── the voice session card: voice mode's body, hidden until asked ─────
    from ui.voice_session_card import build as build_voice_card
    surface.voice_card = build_voice_card(surface, panel)
    lay.addWidget(surface.voice_card)

    # ── IZIN: capability hints, never OS grants ───────────────────────────
    lay.addWidget(heading(tr('IZIN', 'PERMISSIONS'), 'eyebrow'))
    perm_card = QFrame()
    perm_card.setObjectName('permCard')
    perm_lay = QVBoxLayout(perm_card)
    perm_lay.setContentsMargins(14, 10, 14, 10)
    perm_lay.setSpacing(8)
    surface.perm_rows = {}
    for key in ('screen', 'microphone', 'files'):
        row = QHBoxLayout()
        row.setSpacing(9)
        dot = _dot()
        text = heading('', 'permText')
        row.addWidget(dot)
        row.addWidget(text, 1)
        perm_lay.addLayout(row)
        surface.perm_rows[key] = (dot, text)
    lay.addWidget(perm_card)

    lay.addStretch()

    # ── footer: the three real doors that have no pill ────────────────────
    footer = QHBoxLayout()
    footer.setSpacing(8)
    status_button = QPushButton(tr('Status sistem', 'System status'))
    status_button.setObjectName('secondary')
    status_button.clicked.connect(surface.show_system_card)
    footer.addWidget(status_button)
    surface.modules_button = QPushButton(tr('Modul', 'Modules'))
    surface.modules_button.setObjectName('secondary')
    surface.modules_button.clicked.connect(lambda: surface.navigate('modules'))
    footer.addWidget(surface.modules_button)
    surface.workspace_button = QPushButton(tr('Ruang kerja', 'Workspace'))
    surface.workspace_button.setObjectName('secondary')
    surface.workspace_button.clicked.connect(lambda: open_desktop(shell))
    footer.addWidget(surface.workspace_button)
    lay.addLayout(footer)

    # ── command field + round send (the panel's own view of the draft) ────
    command = QFrame()
    command.setObjectName('panelCommand')
    command_row = QHBoxLayout(command)
    command_row.setContentsMargins(10, 6, 6, 6)
    command_row.setSpacing(8)
    mark = heading('', 'quickIcon')
    mark.setPixmap(icon('arrow-right', '#7fb6e8', 18).pixmap(QSize(18, 18)))
    command_row.addWidget(mark)
    surface.panel_field = QLineEdit()
    surface.panel_field.setPlaceholderText(tr('Tulis perintah…', 'Type a command…'))
    surface.panel_field.setAccessibleName(tr('Tulis perintah', 'Type a command'))
    surface.panel_field.returnPressed.connect(surface.submit)
    command_row.addWidget(surface.panel_field, 1)
    surface.panel_send = QPushButton()
    surface.panel_send.setObjectName('sendRound')
    surface.panel_send.setIcon(icon('send', '#ffffff', 20))
    surface.panel_send.setIconSize(QSize(20, 20))
    surface.panel_send.setFixedSize(42, 42)
    surface.panel_send.setAccessibleName(tr('Kirim', 'Send'))
    surface.panel_send.clicked.connect(surface.submit)
    command_row.addWidget(surface.panel_send)
    lay.addWidget(command)
    return panel


def apply_mode(surface, mode: str) -> None:
    """Swap the panel's body for the mode's own content.

    Chat keeps the quick-action cards; voice swaps them for the voice session
    card. Presence, permissions, nav pills and the command field belong to
    BOTH modes and never move.
    """
    voice = mode == 'voice'
    for key, button in getattr(surface, 'mode_buttons', {}).items():
        button.setChecked(key == mode)
    block = getattr(surface, 'quick_block', None)
    if block is not None:
        block.setVisible(not voice)
        getattr(surface, 'quick_heading').setVisible(not voice)
    card = getattr(surface, 'voice_card', None)
    if card is not None:
        card.setVisible(voice)
        if voice:
            from ui.voice_session_card import refresh
            refresh(surface)


def set_presence(surface, mode: str) -> bool:
    """Write the mode through `presence_mode`; a refused write keeps the old one."""
    from core import presence_mode

    if not presence_mode.set_mode(str(mode)):
        refresh_presence(surface)
        return False
    refresh_presence(surface)
    return True


def refresh_presence(surface) -> None:
    """Chip + segment states, from the one mode everything else reads."""
    from core import presence_mode

    mode = str(presence_mode.current() or 'active')
    if mode not in {key for key, _t, _i in _PRESENCE}:
        mode = 'active'
    colours = {'active': _ACCENT, 'focus': _AMBER, 'quiet': _MUTED}
    surface.presence_chip_dot.setStyleSheet(
        f'background:{colours[mode]};border-radius:4px;')
    for key, text, _symbol in _PRESENCE:
        if key == mode:
            surface.presence_chip_text.setText(text)
        surface.presence_buttons[key].setChecked(key == mode)


def refresh_permissions(surface) -> None:
    """Three rows, each from the only place its truth lives."""
    from core import audio_devices

    rows = surface.perm_rows
    rows['screen'][0].setStyleSheet(f'background:{_ACCENT};border-radius:5px;')
    rows['screen'][1].setText(tr('Layar — Saat diminta', 'Screen — On request'))
    dot, text = rows['microphone']
    muted = bool(getattr(surface.shell, 'muted', False))
    try:
        can_hear = bool(audio_devices.input_available())
    except Exception:  # noqa: BLE001 — a device-query failure is "not detected"
        can_hear = False
    if not can_hear:
        dot.setStyleSheet(f'background:{_AMBER};border-radius:5px;')
        text.setText(tr('Mikrofon — Tidak terdeteksi', 'Microphone — Not detected'))
    elif muted:
        dot.setStyleSheet(f'background:{_AMBER};border-radius:5px;')
        text.setText(tr('Mikrofon — Dibisukan', 'Microphone — Muted'))
    else:
        dot.setStyleSheet(f'background:{_ACCENT};border-radius:5px;')
        text.setText(tr('Mikrofon — Siap', 'Microphone — Ready'))
    rows['files'][0].setStyleSheet(f'background:{_MUTED};border-radius:5px;')
    rows['files'][1].setText(tr('Berkas — Tidak tersedia', 'Files — Unavailable'))
