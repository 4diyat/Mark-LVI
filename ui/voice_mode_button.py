"""Explicit entry to voice mode; does not unmute the microphone.

The dual-mode redesign: this button opens the INLINE voice mode (the desktop
morph). The full-screen variant is reached from the voice session card's
"Layar penuh" button, which goes through `voice_wiring.activate_voice_mode`.
"""


def audio_level(value):
    try:
        value = float(value)
        return max(0.0, min(1.0, value)) if value == value else 0.0
    except (TypeError, ValueError):
        return 0.0


def install_escape(window, handler):
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QKeySequence, QShortcut
    shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), window)
    shortcut.activated.connect(handler)
    return shortcut


def install(surface, layout):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QPushButton
    from ui.hud_pages import tr
    from ui.dual_mode import set_mode

    button = QPushButton(tr('Buka mode suara', 'Open voice mode'))
    button.setObjectName('secondary')
    button.setToolTip(tr('Morph desktop ke mode Suara saat sesi dan mikrofon siap.',
                         'Morph the desktop to voice mode when the session and microphone are ready.'))

    def open_mode():
        # A refusal already says why on the feedback line (session, mute, state).
        set_mode(surface, 'voice')

    button.clicked.connect(open_mode)
    layout.addWidget(button, 0, Qt.AlignmentFlag.AlignHCenter)
    surface.voice_mode_button = button
