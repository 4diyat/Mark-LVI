"""Briefing Pagi (board 05) reads the ONE routine store — it invents nothing.

The artboard-05 page greets by the real clock and the real user name, counts
only the agenda it can actually read (`ui.widget_data.today_agenda`, the same
reader the Beranda agenda card uses — there is no second routine reader), and
its Putar button hands the real command `bacakan ringkasan pagi` to the
session the way a typed command would. Everything the artboard shows without
a backend here — weather chips, the commute chip, the email card, a reading
duration — is absent, not faked.
"""
import os
import subprocess
import sys

import pytest


def test_briefing_greeting_count_and_agenda_are_real(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication, QLabel
except ImportError:
    sys.exit(77)
from core import i18n
i18n.set_locale('id')          # the assertions read the Indonesian words on purpose
import memory.config_manager as cm
cm.get_desktop_mode = lambda: 'chat'
cm.get_user_name = lambda: 'Adi'
# The store is patched BEFORE any page opens (the store path is fixed at
# import), and the clock is pinned so the assertions are exact.
import memory.routine_store as routine_store
from core.routines import Routine, Schedule
ROWS = [
    Routine(id='a', name='Minum obat',
            schedule=Schedule(time='08:00', days=()),
            payload='ingatkan minum obat', enabled=True),
    Routine(id='b', name='Laporan',
            schedule=Schedule(time='09:30', days=()),
            payload='buat laporan harian', enabled=True),
]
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
desktop.navigate('briefing'); app.processEvents()
assert desktop.current_page() == 'briefing'
brief = desktop.briefing

# ── the greeting: real clock period + real user name ─────────────────────
assert brief.welcome.text() == 'Selamat pagi, Adi', brief.welcome.text()

# ── the headline counts ONLY the agenda the store holds ──────────────────
assert brief.headline.text() == 'Hari ini ada 2 agenda.', brief.headline.text()

# ── priorities: numbered rows of the same reader's output ────────────────
rows = [brief.priorities_host.itemAt(i).widget()
        for i in range(brief.priorities_host.count())]
labels = [w.findChildren(QLabel)[0].text() for w in rows]
times = [w.findChildren(QLabel)[1].text() for w in rows]
# the artboard labels a routine by its NAME; the payload stays the detail
assert labels == ['Prioritas 1 · Minum obat',
                  'Prioritas 2 · Laporan'], labels
assert times == ['08.00', '09.30'], times
assert brief.priorities_note.text() == ''

# ── the Agenda card: (HH.MM, name) rows, soonest first ───────────────────
cards = [brief.agenda_host.itemAt(i).widget()
         for i in range(brief.agenda_host.count())]
card_texts = [[l.text() for l in w.findChildren(QLabel)] for w in cards]
assert card_texts == [['08.00', 'Minum obat'],
                      ['09.30', 'Laporan']], card_texts

# ── the artboard's backendless furniture is absent, not faked ────────────
page_text = (brief.welcome.text() + brief.headline.text()
             + brief.play.text() + brief.play_status.text())
for chip in ('Cerah', '27°C', 'Jalan ke kantor', '35 mnt', 'Email penting',
             'mnt 20 dtk', '1 mnt'):
    assert chip not in page_text, chip
for ghost in ('weather_chip', 'commute_chip', 'email_card', 'duration_label'):
    assert not hasattr(brief, ghost), ghost

# ── an empty store reads empty — the count and both notes agree ──────────
class EmptyStore:
    def all(self):
        return []
routine_store.default_store = lambda: EmptyStore()
brief.refresh(); app.processEvents()
assert brief.headline.text() == 'Hari ini ada 0 agenda.'
assert brief.priorities_note.text() == 'Belum ada rutinitas — tambahkan di halaman Rutinitas.'
assert brief.agenda_note.text() == 'Belum ada rutinitas — tambahkan di halaman Rutinitas.'
assert brief.priorities_host.count() == 0 and brief.agenda_host.count() == 0
print('BRIEFING DATA OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr


def test_putar_sends_the_real_read_aloud_command(tmp_path):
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
shell._main_surface.workspace_button.click(); app.processEvents()
desktop = shell._desktop_workspace
desktop.navigate('briefing'); app.processEvents()
brief = desktop.briefing
# The button is a doorway, not a player: it hands the SAME command a user
# would type to the session, and says only that the request went out.
recorded = []
shell.on_text_command = lambda text: recorded.append(text) or True
brief.play.click()
import time; time.sleep(0.3); app.processEvents()
assert recorded == ['bacakan ringkasan pagi'], recorded
assert brief.play_status.text() == 'Permintaan dikirim — Jarvis membacakan ringkasan.'
assert 'mnt' not in brief.play_status.text(), 'no invented reading duration'
# a shell without the doorway says so honestly instead of pretending
class Bare:
    on_text_command = None
brief.shell = Bare()
brief.play.click(); app.processEvents()
assert recorded == ['bacakan ringkasan pagi']
assert brief.play_status.text() == 'Sesi belum siap — nyalakan sesi dulu untuk membacakan.'
print('PLAY OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
