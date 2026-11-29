"""The desktop-ambient home (board 01) on real Qt: composition, honesty, wiring.

The artboard (`design/redesign/artboard-desktop-ambient.png`) splits the window
into an ambient column (orb, headline, ask bar) and a control panel
(`ui/ambient_panel.py`). This test drives the real widget tree offscreen and
asserts the three things the redesign must not lose:

  1. the artboard's composition is real — five pills, two quick cards, the
     presence chip and segments, the IZIN card, two views of ONE draft;
  2. the honesty rules — the IZIN rows are capability hints never grants, the
     headline says "not connected" when it is not, the chip reads the mode the
     toast scheduler reads;
  3. the behaviours survived — honest status lines, retry backoff, the system
     card, the modules page, reduce-motion, mute, and the real audio path.
"""
import os
import subprocess
import sys

import pytest


def test_hud_navigation_and_truthful_controls():
    code = r'''
import sys, threading, time
try:
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtTest import QTest
except ImportError:
    sys.exit(77)
from core import i18n
i18n.set_locale('id')
from ui.shell import AmbientShell
from ui.main_surface import open_main
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell)
hud = shell._main_surface
hud.window.resize(1440, 900); app.processEvents()
assert hud.current_page() == 'orb'
# BOARD 01'S PANEL: five pills, the presence chip + segments, quick cards.
assert set(hud.nav_buttons) == {'orb', 'history', 'memory', 'tools', 'settings'}
assert hud.nav_buttons['history'].isEnabled() and hud.nav_buttons['tools'].isEnabled()
assert set(hud.presence_buttons) == {'active', 'focus', 'quiet'}
assert hud.presence_chip_text.text() == 'Aktif'
assert set(hud.cards) == {'chat', 'summarize'}
assert 'Space Grotesk' in hud.window.font().family()
assert hud.orb.isVisible() and hud.empty_panel.isVisible()
assert hud.segment.objectName() == 'segmented'
assert hud.composer.height() >= 72 and hud.send_button.height() >= 56
assert hud.sparkle_button.toolTip() and not hud.sparkle_button.icon().isNull()
assert hud.orb.level == 0
assert 'online' not in hud.connection_label.text().lower()
# The segments write the ONE mode the toast scheduler reads; the chip says so.
from core import presence_mode
hud.presence_buttons['focus'].click(); app.processEvents()
assert presence_mode.current() == 'focus' and hud.presence_chip_text.text() == 'Fokus'
assert hud.presence_buttons['focus'].isChecked() and not hud.presence_buttons['active'].isChecked()
hud.presence_buttons['active'].click(); app.processEvents()
assert presence_mode.current() == 'active' and hud.presence_chip_text.text() == 'Aktif'
# IZIN rows are capability hints, never OS grants: Berkas has no tool, so its
# dot is grey; Layar runs on request; the mic row answers a real device query.
texts = {k: hud.perm_rows[k][1].text() for k in hud.perm_rows}
assert texts['screen'] == 'Layar — Saat diminta'
assert texts['files'] == 'Berkas — Tidak tersedia'
assert texts['microphone'].startswith('Mikrofon — ')
assert 'online' not in texts['microphone'].lower()
shell.get_session_connected = lambda: False
hud.refresh_mic(); app.processEvents()
assert 'tidak tersambung' in hud.connection_label.text().lower()
assert not hud.field.isEnabled() and not hud.send_button.isEnabled()
assert not hud.panel_send.isEnabled() and not hud.panel_field.isEnabled()
assert all(not card.isEnabled() for card in hud.cards.values())
# Disconnected is stated in the headline, not papered over with a greeting.
assert 'belum tersambung' in hud.empty_title.text()
calls = []
shell.get_retry_state = lambda: (time.monotonic() + 5, True)
shell.on_retry_connection = lambda: calls.append(True) or True
hud.refresh_mic()
assert hud.retry_button.isEnabled() and 'detik' in hud.countdown_label.text()
hud.retry_button.click()
assert calls == [True]
del shell.get_retry_state
shell.get_session_connected = lambda: True
hud.refresh_mic(); app.processEvents()
assert 'sesi aktif' in hud.connection_label.text().lower() and hud.avatar.connected is True
assert hud.field.isEnabled() and all(card.isEnabled() for card in hud.cards.values())
assert 'siap membantu' in hud.empty_title.text()
del shell.get_session_connected
assert not hud.mic_button.isEnabled()
# TWO VIEWS OF ONE DRAFT: either field edits the same draft.
hud.field.setText('tetap di sini'); app.processEvents()
assert hud.panel_field.text() == 'tetap di sini'
hud.panel_field.clear(); app.processEvents()
assert hud.field.text() == ''
hud.field.setText('tetap di sini')
hud.prepare('summarize')
assert hud.field.text() == 'tetap di sini', 'a suggestion must not clobber a draft'
# Real audio goes via the shared Qt dispatcher; no fabricated waveform.
shell.set_state('LISTENING')
shell.on_text_command = lambda text: True
thread = threading.Thread(target=lambda: shell.set_audio_level(0.65))
thread.start(); thread.join()
end = time.monotonic()+2
while hud.orb.level < 0.6 and time.monotonic()<end:
    app.processEvents(); QTest.qWait(5)
assert hud.orb.level >= 0.6 and max(hud.orb.samples) >= 0.6
assert 'mendengarkan' in hud.status_label.text().lower()
assert hud.mic_button.isEnabled()
hud.mic_button.click(); assert shell.muted
app.processEvents()
assert 'dibisukan' in hud.status_label.text().lower()
assert 'Dibisukan' in hud.perm_rows['microphone'][1].text()
hud.mic_button.click(); assert not shell.muted
hud.reduce_motion.setChecked(True)
assert hud.orb.reduced_motion and not hud.orb.timer.isActive()
hud.reduce_motion.setChecked(False)
assert hud.orb.timer.isActive()
# The panel's doors: system card, modules page, workspace.
hud.show_system_card(); app.processEvents(); QTest.qWait(30)
assert not hud.system_card.isHidden() and hud.system_card.height() >= 170
from PyQt6.QtCore import QPoint, QRect
def in_window(w):
    return QRect(w.mapTo(hud.window, QPoint(0, 0)), w.size())
assert not in_window(hud.cards['summarize']).intersects(in_window(hud.chat_stack)), (
    'the panel\'s quick cards must not cover the conversation')
assert not hud.system_card.clean.isEnabled()
hud.system_card.later.click(); assert hud.system_card.isHidden()
hud.modules_button.click()
assert hud.current_page() == 'modules'
assert set(hud.modules.cards) == {'agenda','home','code','markets','search','memory'}
assert not hud.modules.cards['home'].isEnabled()
assert hud.modules.cards['memory'].isEnabled()
assert 'Tidak tersedia' in hud.modules.ping_value.text()
hud.modules.cards['code'].click()
assert hud.current_page() == 'orb' and hud.field.text() == 'tetap di sini'
shell.set_state('NO MIC'); app.processEvents()
assert not hud.mic_button.isEnabled()
hud.add_message('assistant', 'Respons nyata untuk uji rendering')
assert hud.chat_stack.currentWidget() is hud.chat
shell.get_session_connected = lambda: False
shell.get_retry_state = lambda: (time.monotonic() + 5, True)
shell.on_retry_connection = lambda: calls.append(True) or True
hud.refresh_mic(); app.processEvents()
assert hud.retry_inline_panel.isVisible() and hud.retry_inline.isEnabled()
hud.retry_inline.click()
assert len(calls) == 2
assert hud.avatar.connected is False
hud.window.close()
assert not hud.sampler.timer.isActive()
assert open_main(shell) and hud.sampler.timer.isActive()
hud.window.close()
'''
    env = os.environ.copy()
    env['QT_QPA_PLATFORM'] = 'offscreen'
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=30)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr


def test_metrics_are_read_off_thread_and_failure_is_not_zero():
    code = r'''
import sys, threading, time
try:
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtTest import QTest
    import psutil
except ImportError:
    sys.exit(77)
from ui.qt_thread import init_dispatcher
from ui.hud_metrics import MetricsSampler
app = QApplication([]); init_dispatcher()
owner = threading.get_ident(); reads = []; delivered = []
def cpu(interval):
    reads.append((threading.get_ident(), interval))
    raise OSError('not available')
psutil.cpu_percent = cpu
sampler = MetricsSampler(owner, lambda cpu, ram: delivered.append((threading.get_ident(), cpu, ram)))
sampler.refresh()
end = time.monotonic() + 3
while not delivered and time.monotonic() < end:
    app.processEvents(); QTest.qWait(5)
assert reads and reads[0][0] != owner
assert delivered == [(owner, None, None)]
assert not sampler.running
'''
    env = os.environ.copy()
    env['QT_QPA_PLATFORM'] = 'offscreen'
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=30)
    if result.returncode == 77:
        pytest.skip('PyQt6, psutil or system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
