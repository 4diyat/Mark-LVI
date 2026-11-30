"""Pusat Kendali (board 03) reads the stores the workspace already owns.

The diagnostics rings are fed by the SAME `widget_data.diagnostics_sample`
reader the Beranda card uses — pushed live through the workspace's metric
flow — and the battery ring is built ONLY when a sensor measures one. The
search card filters the ONE memory load shared with the panel; the omitted
artboard cards (Proaktif, Rumah pintar, Jaringan, Ringkas dokumen) are not
drawn, because nothing here can back them with truth.
"""
import os
import subprocess
import sys

import pytest


def test_control_rings_and_search_are_real(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication, QLabel, QLineEdit
except ImportError:
    sys.exit(77)
from pathlib import Path
import os
from core import i18n
i18n.set_locale('id')
import memory.config_manager as cm
cm.get_desktop_mode = lambda: 'chat'
cm.get_user_name = lambda: 'Adi'
# The memory store is redirected BEFORE the page opens: the same file the
# memory contract uses, so the search card reads real entries end-to-end.
import memory.memory_manager as memory
memory.MEMORY_PATH = Path(os.environ['JARVIS_STATE_DIR']) / 'memory.json'
from ui.shell import AmbientShell
from ui.main_surface import open_main
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell)
shell._main_surface.workspace_button.click(); app.processEvents()
desktop = shell._desktop_workspace
desktop.navigate('kendali'); app.processEvents()
assert desktop.current_page() == 'kendali'
ctrl = desktop.kendali

# ── the rings: the workspace's real metric push, exact values ────────────
desktop._update_metrics(42.0, 68.0); app.processEvents()
assert ctrl.cpu_ring._value == 42.0, ctrl.cpu_ring._value
assert ctrl.ram_ring._value == 68.0, ctrl.ram_ring._value
assert ctrl.cpu_ring._caption == 'CPU' and ctrl.ram_ring._caption == 'Memori'
# the battery ring exists ONLY where a sensor measures one
import psutil
sensor = _safe_battery = None
if hasattr(psutil, 'sensors_battery'):
    reading = psutil.sensors_battery()
    sensor = None if reading is None else reading.percent
if sensor is None:
    assert ctrl.battery_ring is None, 'no sensor, no battery ring'
else:
    assert ctrl.battery_ring is not None
    assert ctrl.battery_ring._value is not None
# the ring paints — a painter bug shows up as a blank or a traceback
assert not ctrl.cpu_ring.grab().isNull()

# ── the omitted artboard cards are absent, not faked ─────────────────────
for ghost in ('proactive_card', 'smart_home_card', 'network_row',
              'summarize_action'):
    assert not hasattr(ctrl, ghost), ghost
texts = ' '.join(l.text() for l in ctrl.findChildren(QLabel))
for invented in ('Rapat dimulai', 'Rumah pintar', 'Jaringan',
                 'Ringkas dokumen', 'Lampu ruang kerja'):
    assert invented not in texts, invented

# ── the search card: real entries, filtered, counted ─────────────────────
memory.MEMORY_PATH.write_text(
    '{"profil": {"nama": {"value": "Adi", "updated": "2026-11-29T08:00:00"}},'
    ' "preferensi": {"bahasa": {"value": "Indonesia", "updated": "2026-11-28T07:00:00"}}}',
    encoding='utf8')
ctrl.refresh()
import time; time.sleep(0.5); app.processEvents()
assert ctrl.results_host.count() == 2, ctrl.results_host.count()
rows = [ctrl.results_host.itemAt(i).widget() for i in range(ctrl.results_host.count())]
row_texts = [w.findChildren(QLabel)[0].text() for w in rows]
assert 'Adi' in row_texts and 'Indonesia' in row_texts, row_texts
# newest first: the 29th's entry leads
assert row_texts[0] == 'Adi', row_texts
ctrl.search.setText('profil'); app.processEvents(); time.sleep(0.1)
rows = [ctrl.results_host.itemAt(i).widget() for i in range(ctrl.results_host.count())]
assert ctrl.results_host.count() == 1
assert rows[0].findChildren(QLabel)[0].text() == 'Adi'
assert ctrl.results_note.text() == '1 hasil', ctrl.results_note.text()
ctrl.search.setText('zzztidakada'); app.processEvents(); time.sleep(0.1)
assert ctrl.results_host.count() == 0
assert ctrl.results_note.text() == 'Tidak ada yang cocok dengan "zzztidakada".'
# a corrupt store degrades loudly to empty — the ONE load's real answer,
# the same "masih kosong" the panel and the memory page would show
memory.MEMORY_PATH.write_text('{bad\n', encoding='utf8')
ctrl.refresh(); time.sleep(0.5); app.processEvents()
assert ctrl.results_note.text() == 'Memori masih kosong.', ctrl.results_note.text()
assert ctrl.results_host.count() == 0
assert memory.MEMORY_PATH.read_text() == '{bad\n'
print('CONTROL OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
