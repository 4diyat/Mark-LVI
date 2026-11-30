"""The floating ask bar — board 01's composer, built here so the surface can
stay under its line ceiling.

Dual-mode note (the agreed redesign): the SAME bar serves both modes. In Chat
it is a typing field with suggestions; in voice mode it keeps typing alive —
the keyboard never stops working — while the microphone stays the first
citizen on its left. `voice_placeholder()` is the one place the two
placeholders are decided, and `refresh_send(surface)` is the enable rule the
send button follows.
"""
from __future__ import annotations

from PyQt6.QtCore import QSize
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QMenu, QPushButton

from ui.hud_icons import icon
from ui.hud_orb import MicButton
from ui.hud_pages import heading, tr
from ui.tray_panel_model import _t


def voice_placeholder() -> str:
    return tr('Bicara atau ketik di sini…', 'Speak or type here…')


def build(surface, outer) -> None:
    """The floating ask bar: mute, the shared draft, suggestions, send."""
    composer = QFrame()
    surface.composer = composer
    composer.setMinimumHeight(74)
    composer.setObjectName('askBar')
    input_row = QHBoxLayout(composer)
    input_row.setContentsMargins(10, 7, 7, 7)
    input_row.setSpacing(8)
    surface.mic_button = MicButton()
    surface.mic = surface.mic_button
    surface.mic.setObjectName('micSmall')
    surface.mic.setFixedSize(42, 42)
    surface.mic.clicked.connect(surface.toggle_mic)
    input_row.addWidget(surface.mic)
    divider = QFrame()
    divider.setObjectName('micDivider')
    divider.setFixedSize(1, 40)
    input_row.addWidget(divider)
    surface.field = QLineEdit()
    palette = surface.field.palette()
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor('#a6b6ca'))
    surface.field.setPalette(palette)
    surface.field.setPlaceholderText(_t('ui.main.placeholder'))
    surface.field.setAccessibleName(_t('ui.main.placeholder'))
    surface.field.returnPressed.connect(surface.submit)
    input_row.addWidget(surface.field, 1)
    surface.sparkle_button = QPushButton()
    surface.sparkle_button.setObjectName('sparkle')
    surface.sparkle_button.setIcon(icon('sparkles', '#bdcfe4', 22))
    surface.sparkle_button.setIconSize(QSize(22, 22))
    surface.sparkle_button.setFixedSize(42, 42)
    surface.sparkle_button.setAccessibleName(tr('Saran perintah', 'Prompt suggestions'))
    surface.sparkle_button.setToolTip(tr('Pilih saran untuk mengisi draf',
                                         'Choose a suggestion for your draft'))
    menu = QMenu(surface.sparkle_button)
    for key in ('summarize', 'meeting', 'analyze', 'command'):
        action = menu.addAction(_t(f'ui.main.card.{key}'))
        action.triggered.connect(lambda checked=False, k=key: surface.prepare(k))
    surface.sparkle_button.setMenu(menu)
    input_row.addWidget(surface.sparkle_button)
    surface.send_button = QPushButton(_t('ui.main.send'))
    surface.send_button.setIcon(icon('send', '#ffffff', 22))
    surface.send_button.setIconSize(QSize(22, 22))
    surface.send_button.setFixedSize(58, 58)
    surface.send_button.setObjectName('send')
    surface.send_button.clicked.connect(surface.submit)
    input_row.addWidget(surface.send_button)
    surface.retry_inline_panel = QFrame()
    surface.retry_inline_panel.setObjectName('retryPanel')
    retry_row = QHBoxLayout(surface.retry_inline_panel)
    retry_row.setContentsMargins(12, 5, 8, 5)
    surface.retry_inline_text = heading('', 'emptyDescription')
    retry_row.addWidget(surface.retry_inline_text, 1)
    surface.retry_inline = QPushButton(tr('Coba lagi', 'Retry'))
    surface.retry_inline.setIcon(icon('refresh-cw', '#cbe5ff', 18))
    surface.retry_inline.setObjectName('secondary')
    surface.retry_inline.clicked.connect(surface.retry_connection)
    retry_row.addWidget(surface.retry_inline)
    surface.retry_inline_panel.hide()
    outer.addWidget(surface.retry_inline_panel)
    outer.addWidget(composer)


def refresh_send(surface) -> None:
    """The send pair follows the connection and the in-flight send."""
    connected = surface.field.isEnabled()
    surface.send_button.setEnabled(connected and not surface.sending)
    surface.panel_send.setEnabled(connected and not surface.sending)
