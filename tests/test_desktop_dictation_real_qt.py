"""Dikte & Kendali Suara (board 06) shows the session's real voice path.

The draft pad receives the session's live STT through `conversation_state`
— the same fan-out the main surface and the tray panel sit on — and only
the USER's words enter it (the assistant's replies are not dictation). The
bar states the session's real connection answer and its wave moves with the
level `qt_thread` pushes. The omitted artboard furniture — language pills
(the tray panel owns that control), the voice-command grammar rows and the
"Minta konfirmasi" badge — is not drawn.
"""
import os
import subprocess
import sys

import pytest


def test_dictation_receives_the_session_speech_and_states_the_truth(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication, QLabel, QPushButton
except ImportError:
    sys.exit(77)
from core import i18n
i18n.set_locale('id')
import memory.config_manager as cm
cm.get_desktop_mode = lambda: 'chat'
cm.get_input_device = lambda: ''      # the deterministic saved-mic answer
from ui.shell import AmbientShell
from ui.main_surface import open_main
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell)
shell._main_surface.workspace_button.click(); app.processEvents()
desktop = shell._desktop_workspace
desktop.navigate('dikte'); app.processEvents()
assert desktop.current_page() == 'dikte'
dik = desktop.dikte

# ── the pad: the session's REAL speech arrives through the fan-out ───────
assert dik.draft.toPlainText() == '', 'an empty session dictates nothing'
from ui.conversation_state import publish
publish(shell, 'user', 'Catat rapat jam dua.')
app.processEvents()
assert dik.draft.toPlainText() == 'Catat rapat jam dua.', dik.draft.toPlainText()
publish(shell, 'user', 'Tolong siapkan ringkasannya.')
app.processEvents()
assert dik.draft.toPlainText().count('\n') == 1
# the assistant's replies are NOT dictation — only the user's words enter
publish(shell, 'assistant', 'Baik, saya catat.')
app.processEvents()
assert 'Baik, saya catat' not in dik.draft.toPlainText()
# the same fan-out holds the message the pad shows — one truth, no copy
assert ('user', 'Catat rapat jam dua.') in shell._session_messages

# ── the voice-path card: the stores that really exist ────────────────────
rows = [dik.path_host.itemAt(i).widget()
        for i in range(dik.path_host.count())]
assert len(rows) == 3
labels = [w.findChildren(QLabel)[0].text() for w in rows]
values = [w.findChildren(QLabel)[1].text() for w in rows]
assert labels == ['Mikrofon', 'Sumber terakhir', 'Sesi'], labels
assert values == ['Bawaan sistem', 'Tidak diketahui', 'Tidak diketahui'], values

# ── the bar: the session's real connection answer ────────────────────────
assert dik.bar_status.text() == 'Status sesi tidak diketahui.'
assert not dik.live_dot.isVisible()
shell.get_session_connected = lambda: True
dik.refresh(); app.processEvents()
assert dik.bar_status.text() == 'Mendikte…'
assert dik.live_dot.isVisible()
shell.get_session_connected = lambda: False
dik.refresh(); app.processEvents()
assert dik.bar_status.text() == 'Sesi tidak tersambung — diktasi tidak berjalan.'
assert not dik.live_dot.isVisible()
# the card reads the SAME answer the bar just patched in — one truth
rows = [dik.path_host.itemAt(i).widget()
        for i in range(dik.path_host.count())]
assert rows[2].findChildren(QLabel)[1].text() == 'Tidak tersambung'

# ── the wave: the level push the orb also paints ─────────────────────────
dik.wave.set_audio_level(0.8); app.processEvents()
assert dik.wave._level == 0.8
assert not dik.wave.grab().isNull()

# ── the omitted artboard furniture is absent, not faked ──────────────────
for ghost in ('language_pills', 'command_rows', 'send_row', 'confirm_badge'):
    assert not hasattr(dik, ghost), ghost
buttons = [b.text() for b in dik.findChildren(QPushButton)]
assert not any('English' in t or 'Bahasa' in t for t in buttons), buttons
page_text = (dik.draft_label.text() + dik.bar_status.text()
             + ' '.join(values))
for invented in ('Kirim email', 'Minta konfirmasi', 'Ubah jadi formal',
                 'Terjemahkan ke Inggris', 'Draf email'):
    assert invented not in page_text, invented
print('DICTATION OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
