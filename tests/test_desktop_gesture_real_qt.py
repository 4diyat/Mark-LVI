"""Suara + Gestur (board 01) shows the hand the tracker really sees.

The stage paints the SAME 21 landmarks the voice overlay already holds, under
the SAME display rules (`ui.hand_display`); the legend is board 21's real
vocabulary, lit by what the hand is doing; the pill's numbers are MEASURED,
not claimed. The artboard's invented furniture — the "Akurasi 98%" line and
the Zoom/Pindahkan gesture rows — is absent, because no store backs them.
"""
import os
import subprocess
import sys

import pytest


def test_gesture_stage_legend_and_pill_are_real(tmp_path):
    code = r'''
import sys, time
try:
    from PyQt6.QtWidgets import QApplication, QLabel
except ImportError:
    sys.exit(77)
from pathlib import Path
import os
from core import i18n
i18n.set_locale('id')
import memory.config_manager as cm
cm.get_desktop_mode = lambda: 'chat'
cm.get_user_name = lambda: 'Adi'
import memory.routine_store as routine_store
from core.routines import Routine, Schedule
ROWS = [Routine(id='a', name='Stand-up', schedule=Schedule(time='10:00', days=()),
                payload='stand-up tim', enabled=True)]
class FakeStore:
    def all(self):
        return list(ROWS)
routine_store.default_store = lambda: FakeStore()
import ui.widget_data as widget_data
widget_data._local_now = lambda: __import__('datetime').datetime(2026, 11, 29, 7, 30)
from ui.shell import AmbientShell
from ui.main_surface import open_main
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell)
shell._main_surface.workspace_button.click(); app.processEvents()
desktop = shell._desktop_workspace
desktop.navigate('gestur'); app.processEvents()
assert desktop.current_page() == 'gestur'
gest = desktop.gestur

# ── the chips: mode always; camera ONLY when the controller is active ────
assert gest.chip_mode.text() == 'Suara + Gestur'
assert gest.chip_camera.text() == 'Kamera nonaktif'
assert gest.chip_camera.objectName() == 'gen2Chip'
class ActiveController:
    status = 'active'
class FakeFeed:
    _controller = ActiveController()
shell._hand_feed = FakeFeed()
gest._tick(); app.processEvents()
assert gest.chip_camera.text() == 'Kamera aktif'
assert gest.chip_camera.objectName() == 'gen2ChipOn'

# ── the agenda card: the ONE routine reader's rows ────────────────────────
rows = [gest.agenda_host.itemAt(i).widget()
        for i in range(gest.agenda_host.count())]
texts = [[l.text() for l in w.findChildren(QLabel)] for w in rows]
assert texts == [['10.00', 'Stand-up']], texts

# ── the legend: board 21's real vocabulary, not the artboard's wishes ────
pairs = [(w.findChildren(QLabel)[0].text(), w.findChildren(QLabel)[1].text())
         for w, _g in gest._legend_rows]
assert pairs == [('Cubit', 'Klik'), ('Dua jari', 'Gulir'), ('Telapak', 'Kursor')], pairs
page_text = (gest.quote.text() + gest.stage_note.text() + gest.pill.text()
             + ' '.join(t for pair in pairs for t in pair))
for invented in ('Akurasi', '98%', 'Zoom', 'Pindahkan', 'Dua tangan'):
    assert invented not in page_text, invented
for ghost in ('accuracy_label', 'zoom_row', 'move_row', 'fps_label'):
    assert not hasattr(gest, ghost), ghost

# ── the stage: the overlay's OWN landmarks, under the SAME rules ─────────
# no overlay -> clean stage, no pill tokens
assert gest.stage_note.text() == 'Tangan muncul di sini saat kamera melihatnya.'
assert not gest.pill.isVisible()
class FakeHand:
    x = 0.5; y = 0.4; pinch = True
overlay = type('O', (), {})()
overlay._camera_available = True
overlay.gestures_paused = False
overlay._hand_lost_at = None
overlay._hand = FakeHand()
overlay._gesture_points = tuple((0.3 + 0.02 * i, 0.3 + 0.01 * (i % 7))
                                for i in range(21))
shell._voice_overlay = overlay
gest._tick(); app.processEvents()
assert '21 titik sendi' in gest.pill.text(), gest.pill.text()
assert 'Diproses lokal' in gest.pill.text()
assert gest.stage_note.text() == ''
assert not gest.stage.grab().isNull()
# the pinch lights the Cubit row AND the agenda card's selection ring
assert [name for row, name in gest._legend_rows
        if row.objectName() == 'gen2Lit'] == ['Cubit']
assert gest.agenda.objectName() == 'gen2Select'
overlay._hand.pinch = False
gest._tick(); app.processEvents()
assert [name for row, name in gest._legend_rows
        if row.objectName() == 'gen2Lit'] == []
assert gest.agenda.objectName() == 'gen2Card'

# ── fps is MEASURED, not claimed ─────────────────────────────────────────
gest._timer.stop()          # the page timer would race the controlled ticks
gest._fps = 0
overlay._gesture_points = tuple((0.4, 0.4) for _ in range(21))
gest._tick(); app.processEvents()          # arms the baseline
overlay._gesture_points = tuple((0.41, 0.4) for _ in range(21))
gest._tick(); app.processEvents()          # one NEW frame between ticks
assert gest._fps == 1, gest._fps
assert gest._fps != 60, 'the artboard number is never claimed'

# ── the voice card: the fan-out's last user utterance ────────────────────
from ui.conversation_state import publish
publish(shell, 'user', 'Hei Jarvis, buka jadwal hari ini.')
app.processEvents()
assert gest.quote.text() == '“Hei Jarvis, buka jadwal hari ini.”', gest.quote.text()
publish(shell, 'assistant', 'Jadwal dibuka.')
app.processEvents()
assert 'Jadwal dibuka' not in gest.quote.text()
print('GESTURE OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
