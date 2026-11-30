"""Perangkat Terhubung (board 07) shows what the dashboard server really holds.

There are no named devices to show — a session is a token — so the page
counts the server's real `_device_sessions`, and the "Tambah perangkat" card
mints a REAL one-time key through `DashboardServer.new_key()` (8 characters,
grouped three-three-two, exactly what the phone's /login consumes). A shell
without the server says so; nothing about the artboard's named phones,
battery meters or a vibration toggle is invented.
"""
import os
import subprocess
import sys

import pytest


def test_devices_count_and_pairing_code_are_real(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication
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
# The REAL server object the boot path builds (deps exist here): its
# `new_key` and `_device_sessions` are the stores the page must read.
from dashboard.server import DashboardServer
shell._dashboard = DashboardServer()
shell._main_surface.workspace_button.click(); app.processEvents()
desktop = shell._desktop_workspace
desktop.navigate('perangkat'); app.processEvents()
assert desktop.current_page() == 'perangkat'
dev = desktop.perangkat

# ── the count card: zero sessions reads the board-16 sentence ────────────
assert dev.sessions_line.text() == 'Belum ada perangkat terhubung', dev.sessions_line.text()
assert dev.sessions_note.text() == ('Belum ada perangkat terhubung. Kode pairing '
                                    'diterbitkan oleh server dasbor saat aktif.'), dev.sessions_note.text()

# ── the pairing code: a REAL one-time key, grouped 3-3-2 ─────────────────
import time; time.sleep(0.3); app.processEvents()
code_text = dev.code.text()
assert code_text != '—', 'a live server mints a code'
grouped = code_text.split(' ')
assert len(grouped) == 3 and [len(g) for g in grouped] == [3, 3, 2], grouped
ungrouped = ''.join(grouped)
keys = list(shell._dashboard._pending_keys)
assert ungrouped in keys, (ungrouped, keys)
assert dev.state.text() == 'Menunggu perangkat…', dev.state.text()
assert dev.code_note.text() == ('Masukkan kode ini di perangkat baru — '
                                'sekali pakai, kedaluwarsa 10 menit.')

# ── one session opens: the count follows the server, not a guess ─────────
shell._dashboard._device_sessions['phone-token'] = {
    'session_key': 'k', 'scope': 'full', 'last_seen': 0}
dev.refresh(); app.processEvents()
assert dev.sessions_line.text() == '1 sesi perangkat aktif', dev.sessions_line.text()
# the live code is not re-minted by a refresh
assert dev.code.text() == code_text

# ── without the server: honest absence on both cards ─────────────────────
class NoServer:
    pass
dev.shell = NoServer()
dev._code_live = False
dev.refresh(); app.processEvents()
time.sleep(0.3); app.processEvents()
assert dev.sessions_line.text() == 'Belum ada perangkat terhubung'
assert dev.sessions_note.text() == ('Server dasbor tidak aktif — jalankan aplikasi '
                                    'dengan dependensi dasbor untuk pairing.')
assert dev.code.text() == '—'
assert dev.state.text() == 'Server dasbor tidak aktif — kode tidak bisa diterbitkan.'

# ── the artboard's backendless furniture is absent, not faked ────────────
page_text = (dev.sessions_line.text() + dev.sessions_note.text()
             + dev.state.text() + dev.code_note.text())
for named in ('Telepon', 'Jam tangan', 'Laptop', 'Baterai', 'Getar'):
    assert named not in page_text, named
for ghost in ('device_cards', 'battery_row', 'vibrate_toggle', 'phone_row'):
    assert not hasattr(dev, ghost), ghost
print('DEVICES OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr


def test_refresh_button_mints_a_fresh_one_time_key(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication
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
from dashboard.server import DashboardServer
dash = DashboardServer()
shell._dashboard = dash
shell._main_surface.workspace_button.click(); app.processEvents()
desktop = shell._desktop_workspace
desktop.navigate('perangkat'); app.processEvents()
dev = desktop.perangkat
import time; time.sleep(0.3); app.processEvents()
first = dev.code.text().replace(' ', '')
# the button mints a NEW key — one-time means the old one may be retired
dev.refresh_button.click(); app.processEvents()
time.sleep(0.3); app.processEvents()
second = dev.code.text().replace(' ', '')
assert second in dash._pending_keys, second
assert dev.state.text() == 'Menunggu perangkat…'
# every key is exactly the /login shape: 8 characters, no separators
assert len(second) == 8 and second.isalnum(), second
print('MINT OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
