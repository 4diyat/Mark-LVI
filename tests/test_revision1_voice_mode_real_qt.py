"""Voice mode is a STATE of the desktop, and the full-screen view is its variant.

The dual-mode contract, exercised on real Qt widgets:
  * entering voice mode is explicit (segmented Suara / the button / Ctrl+M)
    and gated — a muted microphone or a dead session refuses and says why;
  * the morph is the mode: the headline becomes the live status word, the
    panel swaps its quick cards for the voice session card, and NO window
    opens on top;
  * transcript and answer reach the card through the same wiring that feeds
    the overlay, so the two views of voice mode cannot disagree;
  * muting inside voice mode keeps the mode and says so;
  * the full-screen variant exists only through its own door
    (`activate_voice_mode`), and Esc from it ends all the way back in Chat.
"""
import os
import subprocess
import sys

import pytest


def test_voice_mode_is_the_desktop_morph_not_a_window(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtTest import QTest
    from PyQt6.QtCore import Qt
except ImportError:
    sys.exit(77)
from core import i18n
i18n.set_locale('id')   # the assertions read the Indonesian words on purpose
import memory.config_manager as cm
cm.get_desktop_mode = lambda: 'chat'   # keep the repo config out of the boot path
cm.save_desktop_mode = lambda mode: None
from ui.shell import AmbientShell
from ui.main_surface import open_main
from ui.voice_overlay import VoiceOverlay
from ui import voice_wiring
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell)
overlay = VoiceOverlay(on_close=lambda: voice_wiring._on_close(shell))
assert overlay.start(active=False); shell._voice_overlay = overlay
surface = shell._main_surface
shell.set_state('LISTENING'); app.processEvents()
assert not overlay.active and not shell._voice_mode_active and surface._mode == 'chat'
assert surface.voice_card.isHidden() and not surface.quick_block.isHidden()
# Entry through the segmented Suara: the morph, never a window.
surface.mode_buttons['voice'].click(); app.processEvents()
assert shell._voice_mode_active and surface._mode == 'voice' and not overlay.active
assert not surface.voice_card.isHidden() and surface.quick_block.isHidden()
assert surface.mode_buttons['voice'].isChecked() and not surface.mode_buttons['chat'].isChecked()
assert surface.empty_title.text().startswith('\u25cf')
# The transcript flows through the same wiring, without any overlay.
voice_wiring.set_transcript(shell, 'ringkas dokumen rapat kemarin')
assert 'ringkas dokumen rapat' in surface.voice_transcript.text()
voice_wiring.set_answer(shell, 'Sudah diringkas, ada tiga poin.')
assert surface.voice_answer.isVisible() and 'tiga poin' in surface.voice_answer.text()
# Mute through the card's own button: the mode stays and says so, honestly.
surface.voice_buttons['mute'].click(); app.processEvents()
assert surface._mode == 'voice' and 'dibisukan' in surface.voice_status.text()
assert 'Bunyikan' in surface.voice_buttons['mute'].text()
surface.voice_buttons['mute'].click(); app.processEvents()
assert 'Bisukan' in surface.voice_buttons['mute'].text()
# Hentikan returns to Chat; the overlay was never up.
surface.voice_buttons['stop'].click(); app.processEvents()
assert surface._mode == 'chat' and not shell._voice_mode_active and not overlay.active
assert surface.voice_card.isHidden()
# A muted microphone refuses ENTRY, with the reason, on the same surface.
shell.muted = True
surface.voice_mode_button.click(); app.processEvents()
assert not shell._voice_mode_active and surface._mode == 'chat'
shell.muted = False
# The full-screen variant is its own door, and Esc from it ends in Chat.
assert voice_wiring.activate_voice_mode(shell) and overlay.active
app.processEvents()
assert surface._mode == 'voice' and shell._voice_fullscreen
QTest.keyClick(overlay._window, Qt.Key.Key_Escape); app.processEvents()
assert not overlay.active and not shell._voice_mode_active and surface._mode == 'chat'
assert not shell.muted
overlay.stop(); surface.close()
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path),
               LD_LIBRARY_PATH='/tmp/qt-libs')
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=25)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr


def test_a_saved_voice_mode_restores_once_the_session_is_ready(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    sys.exit(77)
from core import i18n
i18n.set_locale('id')   # the restore note is asserted in Indonesian
import memory.config_manager as cm
cm.get_desktop_mode = lambda: 'voice'
cm.save_desktop_mode = lambda mode: None
from ui.shell import AmbientShell
from ui.main_surface import open_main
from ui import voice_wiring
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell)
surface = shell._main_surface
# The session is not live yet (INITIALISING): the preference waits, honestly.
assert surface._mode == 'chat' and surface._voice_mode_pending
assert any('dipulihkan' in note for note in [surface.feedback.text()] if surface.feedback.isVisible())
shell.set_state('LISTENING')
from ui.dual_mode import tick
tick(surface)
assert surface._mode == 'voice' and not surface._voice_mode_pending
assert shell._voice_mode_active
assert surface.voice_card.isVisibleTo(surface.voice_card.parentWidget()) or not surface.voice_card.isHidden()
surface.close()
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path),
               LD_LIBRARY_PATH='/tmp/qt-libs')
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=25)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
