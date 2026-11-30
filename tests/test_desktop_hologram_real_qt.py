"""Hologram 3D (board 08) is honest about the model this build does not have.

The artboard's centre is a hologram of a model with no store, no renderer and
no layer count in the backend — and the widget parser already refuses the
name. The page keeps the artboard's FRAME with a CLEAN stage: the refusal is
the parser's real outcome, the gesture chips are the tracker's real
vocabulary, and nothing is drawn with invented geometry or layer counts.
"""
import os
import subprocess
import sys

import pytest


def test_hologram_page_states_the_absence_and_shows_real_stores(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication, QLabel
except ImportError:
    sys.exit(77)
from core import i18n
i18n.set_locale('id')
import memory.config_manager as cm
cm.get_desktop_mode = lambda: 'chat'
from ui.shell import AmbientShell
from ui.main_surface import open_main
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell)
shell._main_surface.workspace_button.click(); app.processEvents()
desktop = shell._desktop_workspace
desktop.navigate('hologram'); app.processEvents()
assert desktop.current_page() == 'hologram'
holo = desktop.hologram

# ── the model card: the absence, stated ──────────────────────────────────
assert holo.model_state.text() == ('Belum ada model — lapisan dan zoom '
                                   'tidak ditampilkan.')
assert holo.stage_note.text() == 'Belum ada model 3D di build ini.'
# nothing is drawn with sample data: no layer rows, no zoom factor
for ghost in ('model_rows', 'layer_rows', 'zoom_row', 'cube_pixmap',
              'layers_label'):
    assert not hasattr(holo, ghost), ghost
texts = ' '.join(l.text() for l in holo.findChildren(QLabel))
for invented in ('Lapisan aktif', '4 dari 6', '1.5×', 'Zoom', 'Putar', 'Reset'):
    assert invented not in texts, invented

# ── the refusal is the parser's REAL outcome ─────────────────────────────
from ui import widget_command
action = widget_command.parse('tampilkan hologram arsitektur sistem')
# the real parse: 'sistem' maps to the diagnostics widget, 'hologram' refuses
assert action is not None and action[0] == 'show'
assert action[1] == ('diagnostik',) and 'hologram' in action[2], action
holo._try_parser(); app.processEvents()
note = holo.command_note.text()
assert 'Parser menolak: hologram' in note, note

# ── the gesture chips: the ONE legend reader, real gestures only ─────────
rows = [holo.legend_host.itemAt(i).widget()
        for i in range(holo.legend_host.count())]
pairs = [(w.findChildren(QLabel)[0].text(), w.findChildren(QLabel)[1].text())
         for w in rows]
assert pairs == [('Cubit', 'Klik'), ('Dua jari', 'Gulir'), ('Telapak', 'Kursor')], pairs

# ── the voice card: the fan-out's last user utterance ────────────────────
assert holo.quote.text() == 'Belum ada ucapan — sesi belum mendengarkan.'
from ui.conversation_state import publish
publish(shell, 'user', 'Jarvis, tampilkan arsitektur sistem.')
app.processEvents()
assert holo.quote.text() == '“Jarvis, tampilkan arsitektur sistem.”', holo.quote.text()
# the same message the dictation pad and the stage received — one truth
assert ('user', 'Jarvis, tampilkan arsitektur sistem.') in shell._session_messages
print('HOLOGRAM OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
