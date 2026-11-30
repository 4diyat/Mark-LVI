"""Dual-mode desktop: Chat and Suara are two states of ONE surface.

THE REDESIGN THIS IMPLEMENTS
    Until now "voice mode" meant a separate full-screen window
    (`ui/voice_overlay.py`) drawn over the desktop. The agreed dual-mode
    design makes voice a MODE of the desktop itself: the ambient column
    morphs (status headline, reactive orb, mic-first ask bar), the panel
    swaps its quick-action cards for the voice session card, and the old
    overlay survives as the explicit "Layar penuh" variant of the same mode.

    Mode is one flag on the surface (`surface._mode`), mirrored to the
    shell's `_voice_mode_active` — the flag the idle face, the sleep
    transition and the overlay wiring already read — so the rest of the
    program cannot disagree about whether voice is on.

GATES (honesty, R13–R19)
    Entering voice mode uses exactly the readiness gates the full-screen
    presentation always used (`voice_wiring.activate_voice_mode`): the
    session must be connected, the microphone unmuted, and the state one of
    the live voice states. A refused entry says WHY on the feedback line —
    "session not connected", "microphone muted" — never a generic error.

PERSISTENCE
    The chosen mode is saved via `memory.config_manager.save_desktop_mode`.
    A saved "voice" is restored only when the gates pass: at boot that may
    be later than launch, so a pending restore re-checks on the surface's
    existing 500 ms mic refresh and applies once, with a note. State-driven
    exits (sleep, overlay close) do NOT rewrite the saved preference — only
    an explicit user action does.

KEYBOARD CONTRACT (R20), stated on the voice card itself
    * Ctrl+M  — switch mode, from anywhere in the desktop window
    * Esc     — leave voice mode back to Chat (inline only; the full-screen
      overlay keeps its own Esc, closing the presentation entirely)
"""
from __future__ import annotations

MODES = ('chat', 'voice')

_LIVE_STATES = frozenset({'listening', 'idle', 'thinking', 'processing', 'speaking'})


def current(surface) -> str:
    return 'voice' if getattr(surface, '_mode', 'chat') == 'voice' else 'chat'


def _connection(shell) -> bool | None:
    """The session's own truth, three-valued: True / False / unknown.

    In the running app the getter is always present and returns a bool
    (`main.py` sets `get_session_connected = lambda: self.session is not None`).
    A shell without the getter, or one answering None, simply does not track
    the session — unknown is not "disconnected"; a getter that RAISES is
    treated as disconnected, because a status read that fails must never
    fake readiness.
    """
    getter = getattr(shell, 'get_session_connected', None)
    if not callable(getter):
        return None
    try:
        value = getter()
    except Exception:  # noqa: BLE001
        return False
    return None if value is None else bool(value)


def voice_ready(surface) -> bool:
    """The same gate the full-screen presentation uses, read-only."""
    shell = surface.shell
    if _connection(shell) is False:
        return False
    if bool(getattr(shell, 'muted', False)):
        return False
    state = str(getattr(shell, '_state', '') or '').strip().lower()
    return state in _LIVE_STATES


def refuse_reason(surface) -> str:
    """Why voice mode cannot open right now, in the user's words."""
    shell = surface.shell
    if _connection(shell) is False:
        from ui.hud_pages import tr
        return tr('Sesi belum tersambung — mode Suara menunggu koneksi.',
                  'Session not connected — voice mode is waiting for it.')
    if bool(getattr(shell, 'muted', False)):
        from ui.hud_pages import tr
        return tr('Mikrofon dibisukan — bunyikan untuk memakai mode Suara.',
                  'Microphone muted — unmute it to use voice mode.')
    from ui.hud_pages import tr
    return tr('Mode Suara belum siap. Periksa sesi dan mikrofon.',
              'Voice mode is not ready. Check the session and microphone.')


def set_mode(surface, mode, save: bool = True) -> bool:
    """Switch the desktop between chat and voice. Refusals are honest.

    `save=False` for restorations and state-driven moves: only an explicit
    user action rewrites the stored preference.
    """
    mode = str(mode or '').strip().lower()
    if mode not in MODES:
        return False
    if mode == current(surface):
        return True
    shell = getattr(surface, 'shell', None)
    if shell is None:
        return False
    if mode == 'voice':
        if not voice_ready(surface):
            try:
                surface.show_feedback(refuse_reason(surface))
            except Exception as exc:  # noqa: BLE001 — the refusal must still be said
                print(f'[JARVIS] Mode refusal not shown: {type(exc).__name__}: {exc}')
            return False
        shell._voice_mode_active = True
        # Preserve a full-screen variant that is already up: `follow_shell`
        # runs inside `activate_voice_mode`'s own sync, and the morph it
        # triggers must not silently close the window the user just asked for.
        shell._voice_fullscreen = bool(getattr(shell, '_voice_fullscreen', False))
    else:
        shell._voice_mode_active = False
        shell._voice_fullscreen = False
    surface._mode = mode
    if save:
        try:
            from memory.config_manager import save_desktop_mode
            save_desktop_mode(mode)
        except Exception as exc:  # noqa: BLE001 — a failed write must not flip the UI back
            print(f'[JARVIS] Desktop mode not saved: {type(exc).__name__}: {exc}')
    try:
        surface.apply_mode(mode)
    except Exception as exc:  # noqa: BLE001
        print(f'[JARVIS] Mode morph failed: {type(exc).__name__}: {exc}')
    try:
        from ui.voice_wiring import sync
        sync(shell)   # idempotent: hides the overlay when leaving voice
    except Exception as exc:  # noqa: BLE001
        print(f'[JARVIS] Mode switch did not sync: {type(exc).__name__}: {exc}')
    return True


def toggle(surface) -> bool:
    """Ctrl+M: switch to the other mode."""
    return set_mode(surface, 'voice' if current(surface) == 'chat' else 'chat')


def follow_shell(surface) -> None:
    """Keep the morph in step with the shell's own voice flag.

    `voice_wiring.sync` calls this on every state change. It also refreshes
    the voice card's status line while voice mode is up, so the card reads
    the same truth the headline does.
    """
    shell = getattr(surface, 'shell', None)
    if shell is None:
        return
    active = bool(getattr(shell, '_voice_mode_active', False))
    mode = current(surface)
    if active and mode != 'voice':
        set_mode(surface, 'voice', save=False)
    elif not active and mode == 'voice':
        set_mode(surface, 'chat', save=False)
    elif mode == 'voice':
        try:
            from ui.voice_session_card import refresh
            refresh(surface)
        except Exception as exc:  # noqa: BLE001 — a status refresh must not break a state change
            print(f'[JARVIS] Voice card status stale: {type(exc).__name__}: {exc}')


def restore(surface) -> None:
    """Boot: apply the saved preference, gated on readiness.

    A saved voice mode that cannot open yet stays pending and re-checks on
    the surface's 500 ms refresh (`tick`) — it applies once, with a note,
    and never re-applies after an explicit exit in the same session.
    """
    try:
        from memory.config_manager import get_desktop_mode
        mode = get_desktop_mode()
    except Exception as exc:  # noqa: BLE001
        print(f'[JARVIS] Desktop mode not restored: {type(exc).__name__}: {exc}')
        return
    if mode != 'voice' or current(surface) == 'voice':
        return
    if set_mode(surface, 'voice', save=False):
        try:
            surface.show_feedback(_tr('Mode Suara dipulihkan.', 'Voice mode restored.'))
        except Exception as exc:  # noqa: BLE001
            print(f'[JARVIS] Restore note not shown: {type(exc).__name__}: {exc}')
        return
    surface._voice_mode_pending = True
    try:
        surface.show_feedback(_tr('Mode Suara akan dipulihkan saat sesi siap…',
                                  'Voice mode will be restored once the session is ready…'))
    except Exception as exc:  # noqa: BLE001
        print(f'[JARVIS] Pending note not shown: {type(exc).__name__}: {exc}')


def tick(surface) -> None:
    """Apply a pending restore the moment the gates pass. Cheap, idempotent."""
    if not getattr(surface, '_voice_mode_pending', False):
        return
    if not voice_ready(surface):
        return
    surface._voice_mode_pending = False
    if set_mode(surface, 'voice', save=False):
        try:
            surface.show_feedback(_tr('Mode Suara dipulihkan.', 'Voice mode restored.'))
        except Exception as exc:  # noqa: BLE001
            print(f'[JARVIS] Restore note not shown: {type(exc).__name__}: {exc}')


def refresh_entry(surface) -> None:
    """The panel's Suara button tells the truth about why it cannot open."""
    buttons = getattr(surface, 'mode_buttons', None)
    if not buttons:
        return
    voice_button = buttons.get('voice')
    if voice_button is None:
        return
    if current(surface) == 'voice':
        voice_button.setEnabled(True)
        voice_button.setToolTip(_tr('Mode Suara aktif — klik untuk kembali ke Chat.',
                                    'Voice mode is active — click to return to Chat.'))
        return
    ready = voice_ready(surface)
    voice_button.setEnabled(ready)
    voice_button.setToolTip(refuse_reason(surface) if not ready
                            else _tr('Berpindah ke mode Suara (Ctrl+M).',
                                     'Switch to voice mode (Ctrl+M).'))


def install(surface) -> None:
    """The keyboard contract: Ctrl+M switches, Esc returns to Chat."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QKeySequence, QShortcut

    window = getattr(surface, 'window', None)
    if window is None:
        return
    toggle_shortcut = QShortcut(QKeySequence('Ctrl+M'), window)
    toggle_shortcut.activated.connect(lambda: toggle(surface))
    escape_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), window)
    escape_shortcut.activated.connect(
        lambda: set_mode(surface, 'chat') if current(surface) == 'voice' else None)
    surface._dual_mode_shortcuts = (toggle_shortcut, escape_shortcut)


def _tr(indonesian: str, english: str) -> str:
    from ui.hud_pages import tr
    return tr(indonesian, english)
