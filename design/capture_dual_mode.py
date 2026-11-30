"""Capture the dual-mode desktop with synthetic local data, no Live or devices.

Run with QT_QPA_PLATFORM=offscreen. These are application screenshots of the
agreed dual-mode redesign, not proof of native hotkeys, audio, camera, OS
permissions, or server execution:

  * dual-chat       — boot default: Chat, quick cards, the mode segment;
  * dual-suara      — the voice MORPH: status headline, voice session card,
                      quick cards gone, no window on top;
  * dual-suara-penuh — the full-screen VARIANT reached from the card.

The mode switch is NOT saved (config writes are patched out): these captures
must not touch the repository's config.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from core import i18n

OUT = Path(__file__).resolve().parent / 'snapshots'


def wait(app, predicate, timeout=5):
    deadline = time.monotonic() + timeout
    while not predicate() and time.monotonic() < deadline:
        app.processEvents(); QTest.qWait(10)
    if not predicate():
        raise RuntimeError('timed out waiting for application state')
    app.processEvents(); QTest.qWait(100)


def save(widget, name):
    path = OUT / f'dual-{name}-simulasi.png'
    if not widget.grab().save(str(path)):
        raise RuntimeError(f'could not save {path}')
    print(path)


def main():
    app = QApplication([]); app.setQuitOnLastWindowClosed(False)
    i18n.set_locale('id')
    import memory.config_manager as cm
    cm.get_desktop_mode = lambda: 'chat'
    cm.save_desktop_mode = lambda mode: None

    from ui.shell import AmbientShell
    from ui.main_surface import open_main
    from ui import voice_wiring

    shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
    assert open_main(shell)
    assert voice_wiring.start_voice_overlay(shell)
    surface = shell._main_surface
    shell.set_state('LISTENING')
    wait(app, lambda: surface.orb_state.text())

    save(surface.window, 'chat')

    # The morph: the SAME window, voice mode's state.
    assert surface.mode_buttons['voice'].isEnabled()
    surface.mode_buttons['voice'].click()
    wait(app, lambda: not surface.voice_card.isHidden())
    voice_wiring.set_transcript(shell, 'Halo JARVIS, ringkas dokumen rapat kemarin')
    voice_wiring.set_answer(shell, 'Sudah — tiga poin utama dan dua tindakan.')
    app.processEvents(); QTest.qWait(120)
    save(surface.window, 'suara')

    # The full-screen variant of the SAME mode.
    assert voice_wiring.activate_voice_mode(shell)
    wait(app, lambda: shell._voice_overlay.active)
    voice_wiring.set_transcript(shell, 'Halo JARVIS, ringkas dokumen rapat kemarin')
    voice_wiring.set_answer(shell, 'Sudah — tiga poin utama dan dua tindakan.')
    app.processEvents(); QTest.qWait(120)
    save(shell._voice_overlay._window, 'suara-penuh')

    voice_wiring.stop_voice_overlay(shell)
    surface.close()


if __name__ == '__main__':
    main()
