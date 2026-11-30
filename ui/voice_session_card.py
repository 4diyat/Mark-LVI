"""The voice session card — the control deck of INLINE voice mode (board 20).

The dual-mode design keeps one window; when the desktop is in voice mode the
panel's quick-action cards give way to this card, which carries what
`artboard-voice-mode.png` draws inside the panel column:

  * the live-transcript tile with its "Transkrip langsung" chip;
  * the assistant's last answer as a line, NOT a fake progress bar — the
    artboard's "40%" has no source in the backend, and a card must not claim
    a progress nothing measures (R13–R19);
  * a status row read from the same places the toast reads: session
    connection, mute, the shell's own state word;
  * a camera note that states the capture pipeline's own truth — the same
    sentence board 21 draws on the camera tile: "Video tidak pernah
    disimpan atau dikirim" — shown only when gesture tracking is on;
  * four buttons: Bisukan (the real mute), Kamera (real tracking toggle),
    Layar penuh (the full-screen variant of THIS mode), Hentikan (back to
    Chat).

Everything the card shows is fed by the same wiring that feeds the overlay
(`voice_wiring.set_transcript` / `set_answer`), so the card and the
full-screen view can never disagree about what was heard.

THE KEYBOARD CONTRACT (R20) IS STATED HERE, ON THE PAGE:
    Ctrl+M ganti mode · Esc kembali ke Chat
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QVBoxLayout

from ui.hud_pages import heading, tr

_ACCENT, _AMBER, _MUTED = '#5cb2ff', '#e8b45a', '#8fa0b5'


def build(surface, parent) -> QFrame:
    """Build the card (hidden), hang its widgets on `surface`."""
    card = QFrame(parent)
    card.setObjectName('voiceCard')
    lay = QVBoxLayout(card)
    lay.setContentsMargins(2, 0, 2, 0)
    lay.setSpacing(9)

    lay.addWidget(heading(tr('SESI SUARA', 'VOICE SESSION'), 'eyebrow'))

    # ── the live-transcript tile ──────────────────────────────────────────
    tile = QFrame()
    tile.setObjectName('voiceTile')
    tile_lay = QVBoxLayout(tile)
    tile_lay.setContentsMargins(13, 8, 13, 11)
    tile_lay.setSpacing(4)
    chip_row = QHBoxLayout()
    chip_row.addStretch()
    chip_row.addWidget(heading(tr('Transkrip langsung', 'Live transcript'), 'voiceChip'))
    tile_lay.addLayout(chip_row)
    surface.voice_transcript = heading(tr('Belum ada yang didengar…', 'Nothing heard yet…'),
                                       'voiceTranscript')
    surface.voice_transcript.setWordWrap(True)
    surface.voice_transcript.setAlignment(Qt.AlignmentFlag.AlignLeft)
    tile_lay.addWidget(surface.voice_transcript)
    lay.addWidget(tile)

    # ── the answer, as a line — never a fake progress bar ─────────────────
    surface.voice_answer = heading('', 'voiceAnswer')
    surface.voice_answer.setWordWrap(True)
    surface.voice_answer.hide()
    lay.addWidget(surface.voice_answer)

    # ── status row: the same truth the toast reads ────────────────────────
    surface.voice_status = heading('', 'voiceStatus')
    surface.voice_status.setWordWrap(True)
    lay.addWidget(surface.voice_status)

    # ── camera note: the capture pipeline's own sentence ──────────────────
    surface.voice_camera_note = heading('', 'voicePrivacy')
    surface.voice_camera_note.setWordWrap(True)
    surface.voice_camera_note.hide()
    lay.addWidget(surface.voice_camera_note)

    lay.addStretch()

    # ── the four real controls ────────────────────────────────────────────
    surface.voice_buttons = {}
    row = QHBoxLayout()
    row.setSpacing(7)
    for key, label, callback in (
            ('mute', lambda: tr('Bisukan', 'Mute'), lambda: surface.toggle_mic()),
            ('camera', lambda: tr('Kamera', 'Camera'), lambda: _toggle_camera(surface)),
            ('fullscreen', lambda: tr('Layar penuh', 'Fullscreen'), lambda: _fullscreen(surface)),
            ('stop', lambda: tr('Hentikan', 'Stop'), lambda: _stop(surface))):
        button = QPushButton(label())
        button.setObjectName('voiceButton')
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda checked=False, fn=callback: (fn(), refresh(surface)))
        row.addWidget(button, 1)
        surface.voice_buttons[key] = button
    lay.addLayout(row)

    # ── the keyboard contract, stated on the page (R20) ───────────────────
    lay.addWidget(heading(tr('Ctrl+M ganti mode · Esc kembali ke Chat',
                             'Ctrl+M switches mode · Esc returns to Chat'),
                          'voiceFootnote'))
    card.hide()
    return card


def _toggle_camera(surface):
    """Real tracking toggle; builds the voice stack on first use, honestly."""
    shell = surface.shell
    if getattr(shell, '_voice_overlay', None) is None:
        from ui.voice_wiring import start_voice_overlay
        if not start_voice_overlay(shell):
            surface.show_feedback(tr('Kamera tidak tersedia di desktop ini.',
                                     'Camera is not available on this desktop.'))
            return
    from ui.voice_gesture_controls import toggle_tracking
    toggle_tracking(shell)


def _fullscreen(surface):
    """The full-screen variant of the SAME voice mode."""
    shell = surface.shell
    if getattr(shell, '_voice_overlay', None) is None:
        from ui.voice_wiring import start_voice_overlay
        if not start_voice_overlay(shell):
            surface.show_feedback(tr('Tampilan layar penuh tidak tersedia di desktop ini.',
                                     'The full-screen view is not available on this desktop.'))
            return
    from ui.voice_wiring import activate_voice_mode
    if not activate_voice_mode(shell):
        surface.show_feedback(tr('Mode Suara belum siap. Periksa sesi dan mikrofon.',
                                 'Voice mode is not ready. Check the session and microphone.'))


def _stop(surface):
    from ui.dual_mode import set_mode
    set_mode(surface, 'chat')


def set_transcript(surface, text) -> None:
    """What the session heard. The tile keeps the last line, word-wrapped."""
    label = getattr(surface, 'voice_transcript', None)
    if label is None:
        return
    value = str(text or '').strip()
    label.setText(value if value else tr('Belum ada yang didengar…', 'Nothing heard yet…'))


def set_answer(surface, text) -> None:
    """What the assistant answered, as a line. Empty answers change nothing."""
    label = getattr(surface, 'voice_answer', None)
    if label is None:
        return
    value = str(text or '').strip()
    if not value:
        return
    label.setText(value)
    label.show()


def refresh(surface) -> None:
    """Status, camera note and button labels — each from the only place its
    truth lives. Never raises; the callers run on state changes."""
    status = getattr(surface, 'voice_status', None)
    if status is None:
        return
    shell = surface.shell
    state = str(getattr(shell, '_state', '') or '').strip().lower()
    muted = bool(getattr(shell, 'muted', False))
    getter = getattr(shell, 'get_session_connected', None)
    try:
        connected = bool(getter()) if callable(getter) else None
    except Exception:  # noqa: BLE001
        connected = None
    if connected is False:
        text, colour = tr('Sesi tidak tersambung', 'Session not connected'), _MUTED
    elif muted:
        text, colour = tr('Mikrofon dibisukan', 'Microphone muted'), _AMBER
    elif state == 'listening':
        text, colour = tr('Mendengarkan…', 'Listening…'), _ACCENT
    elif state in ('thinking', 'processing'):
        text, colour = tr('Mengolah…', 'Thinking…'), _ACCENT
    elif state == 'speaking':
        text, colour = tr('Menjawab…', 'Answering…'), _ACCENT
    elif state == 'sleeping':
        text, colour = tr('Tertidur — kata panggilan membangunkan.',
                          'Asleep — the wake word brings it back.'), _MUTED
    else:
        text, colour = tr('Menunggu sesi…', 'Waiting for session…'), _MUTED
    status.setText('●  ' + text)
    status.setStyleSheet(f'color:{colour};font-size:14px;font-weight:600;')

    # Camera note: only the tracking state's own truth, and the one sentence
    # board 21 already established for the capture pipeline.
    note = getattr(surface, 'voice_camera_note', None)
    feed = getattr(shell, '_hand_feed', None)
    running = feed is not None and bool(getattr(feed, '_started', False))
    if note is not None:
        if running:
            note.setText(tr('Kamera gestur menyala — video tidak pernah disimpan atau dikirim.',
                            'Gesture camera is on — video is never stored or sent.'))
        else:
            note.setText(tr('Kamera gestur mati.', 'Gesture camera is off.'))
        note.setVisible(running)

    buttons = getattr(surface, 'voice_buttons', {})
    mute = buttons.get('mute')
    if mute is not None:
        mute.setText(tr('Bunyikan', 'Unmute') if muted else tr('Bisukan', 'Mute'))
        mute.setEnabled(bool(getattr(surface, 'mic_button', None) and surface.mic_button.isEnabled()))
    camera = buttons.get('camera')
    if camera is not None:
        camera.setText(tr('Matikan kamera', 'Turn camera off') if running
                       else tr('Nyalakan kamera', 'Turn camera on'))
