"""Verifikasi & Izin (board 04) uses actual policy and audit, not inventions.

The artboard-04 page shows three cards; each one must state what its store
really holds:
    * the identity card verifies through `core.voice_auth` ONLY — no face
      pill, no percentage score, no lit ring for a verifier this build
      does not have;
    * the Izin akses rows ARE the gate's real session policy
      (`core.tool_permissions` over the three `core.risk_policy` levels),
      and a row touch writes the gate and the audit log;
    * the Log aktivitas rows ARE `core.audit_log` records — newest first,
      the real outcome word, and a corrupt log reads "unavailable",
      never a false empty list.
"""
import os
import subprocess
import sys

import pytest


def test_verification_permissions_and_activity_are_real(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    sys.exit(77)
from pathlib import Path
import os
from core import i18n, audit_log, risk_policy, tool_permissions, voice_auth
i18n.set_locale('id')          # the assertions read the Indonesian words on purpose
audit_log.reset_shared()
import memory.config_manager as cm
cm.get_desktop_mode = lambda: 'chat'
cm.get_user_name = lambda: 'Adi'
from ui.shell import AmbientShell
from ui.main_surface import open_main
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell)
shell._main_surface.workspace_button.click(); app.processEvents()
desktop = shell._desktop_workspace
desktop.buttons['security'].click(); app.processEvents()
assert desktop.current_page() == 'security'
sec = desktop.security

# ── the identity card: voice only, no invented scores ────────────────────
assert sec.welcome.text() == 'Selamat datang, Adi'
assert sec.status_line.text() == 'Sidik suara · Mati'
assert not sec.voice_pill.isChecked()
assert 'Wajah' not in sec.status_line.text() and 'wajah' not in sec.welcome.text()
page_text = sec.welcome.text() + sec.status_line.text() + sec.voice_pill.text()
assert '%' not in page_text, 'no invented percentage scores'
assert '97' not in page_text and '99' not in page_text
voice_auth.set_status('verified')
sec.refresh(); app.processEvents()
assert sec.status_line.text() == 'Sidik suara · Terverifikasi'
assert sec.voice_pill.isChecked()
voice_auth.set_status('off'); sec.refresh(); app.processEvents()

# ── Izin akses: the gate's real three levels, and a touch writes ─────────
rows = [sec.perm_rows_host.itemAt(i).widget() for i in range(sec.perm_rows_host.count())]
assert len(rows) == 3
labels = [w.findChildren(type(sec.welcome))[0].text() for w in rows]
values = [w.findChildren(type(sec.welcome))[1].text() for w in rows]
assert labels == ['Tindakan aman', 'Tindakan perubahan', 'Tindakan berisiko']
assert values == ['Jalan otomatis', 'Bisa dibatalkan', 'Selalu tanya']
audit_log.reset_shared()
sec._toggle_permission('risky'); app.processEvents()
assert tool_permissions.is_allowed('risky') is False
rows = [sec.perm_rows_host.itemAt(i).widget() for i in range(sec.perm_rows_host.count())]
assert rows[2].findChildren(type(sec.welcome))[1].text() == 'Dinonaktifkan'
entries = audit_log.shared().entries()
assert any(r['tool'] == 'tool_permission:risky' and r['outcome'] == 'changed'
           for r in entries), entries
sec._toggle_permission('risky'); app.processEvents()
assert tool_permissions.is_allowed('risky') is True
rows = [sec.perm_rows_host.itemAt(i).widget() for i in range(sec.perm_rows_host.count())]
assert rows[2].findChildren(type(sec.welcome))[1].text() == 'Selalu tanya'

# ── Log aktivitas: real records, newest first, honest words ──────────────
# reset_shared rebuilds the reader; the FILE holds the records, so start
# from a deleted file — the same store the page reads.
Path(os.environ['JARVIS_STATE_DIR'], 'audit.jsonl').unlink(missing_ok=True)
audit_log.reset_shared()
assert audit_log.shared().record('schedule_open', 'safe', 'done', 'Membuka jadwal')
assert audit_log.shared().record('panel_move', 'safe', 'done', 'Memindahkan panel')
assert audit_log.shared().record('file_delete', 'risky', 'requested', 'Minta izin hapus berkas')
sec.refresh(); app.processEvents()
import re as _re
w_list = [sec.log_rows_host.itemAt(i).widget() for i in range(sec.log_rows_host.count())]
texts = [w.findChildren(type(sec.welcome))[0].text() for w in w_list]
outcomes = [w.findChildren(type(sec.welcome))[1].text() for w in w_list]
assert len(texts) == 3 and texts[0].endswith('Minta izin hapus berkas'), texts
assert _re.fullmatch(r'\d{2}:\d{2}  ·  .*', texts[0]), texts[0]   # the HH.MM face
assert outcomes == ['Menunggu', 'Selesai', 'Selesai'], outcomes
# empty log says empty, not something invented
Path(os.environ['JARVIS_STATE_DIR'], 'audit.jsonl').unlink(missing_ok=True)
audit_log.reset_shared(); sec.refresh(); app.processEvents()
assert sec.log_note.text() == 'Belum ada aktivitas tercatat.'
assert sec.log_rows_host.count() == 0
# a corrupt log is unavailable, not a false empty
Path(os.environ['JARVIS_STATE_DIR'], 'audit.jsonl').write_text('{bad\n', encoding='utf8')
sec.refresh(); app.processEvents()
assert sec.log_rows_host.count() == 0
assert 'tidak bisa dibaca' in sec.log_note.text()
assert Path(os.environ['JARVIS_STATE_DIR'], 'audit.jsonl').read_text() == '{bad\n'
# the generation-1 chrome is gone: the artboard carries none of it
for ghost in ('export_button', 'filter', 'mic_status', 'risk_counts', 'audit_cards'):
    assert not hasattr(sec, ghost), ghost
print('VERIF OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_pill_opens_the_real_enrollment_dialog(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication, QDialog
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
desktop.navigate('security'); app.processEvents()
sec = desktop.security
# The pill's door opens the REAL enrollment card — the page stays the artboard.
from PyQt6.QtCore import QTimer
from ui.desktop_voice_card import VoiceVerifyCard
opened = []
def peek():
    dialog = QApplication.activeModalWidget()
    assert isinstance(dialog, QDialog)
    assert dialog.windowTitle() == 'Sidik suara'
    assert dialog.findChild(VoiceVerifyCard) is not None, 'the real enrollment card'
    opened.append(True)
    dialog.reject()
QTimer.singleShot(0, peek)
sec.voice_pill.click(); app.processEvents()
assert opened == [True]
print('PILL-DOOR OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
