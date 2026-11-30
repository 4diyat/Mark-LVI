"""Beranda Widget (board 09) — the omit rule held, the data truth, the build.

PART ONE, WITHOUT QT
    `ui/widget_data.py` is the page's one reader of truth, deliberately
    importable without Qt — loaded by path here, like the other Qt-free ui
    tests. The agreed omit rule is held in both directions: the omitted
    widgets are a named constant and none of them has a reader, and every
    reader that exists reads a real store and fails to an honest default.

PART TWO, WITH QT
    A real-Qt subprocess boots the desktop and opens the page, and the screen
    must show what the stores actually measure — a battery row only when a
    battery exists, no verified chip when the gate has not verified, the
    pairing truth on the devices card — and the centre door must open the
    real command bar, not a picture of one.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# Every label the page can paint, held present in BOTH catalogues.
I18N_KEYS = (
    'ui.beranda.title', 'ui.beranda.command_door', 'ui.beranda.centre_note',
    'ui.beranda.briefing.title', 'ui.beranda.briefing.on', 'ui.beranda.briefing.off',
    'ui.beranda.agenda.title', 'ui.beranda.agenda.empty',
    'ui.beranda.devices.title', 'ui.beranda.devices.state',
    'ui.beranda.diagnostics.title', 'ui.beranda.diagnostics.note',
    'ui.beranda.diagnostics.battery',
    'ui.beranda.security.title', 'ui.beranda.security.voice', 'ui.beranda.security.payments',
)


def _load_widget_data():
    """Load `ui/widget_data.py` by path — past `ui/__init__.py`, which needs Qt."""
    spec = importlib.util.spec_from_file_location(
        'ui.widget_data', ROOT / 'ui' / 'widget_data.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['ui.widget_data'] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module')
def data():
    return _load_widget_data()


# ── the omit rule ───────────────────────────────────────────────────────────

def test_the_omitted_widgets_are_named_and_have_no_reader(data):
    assert data.OMITTED == ('smart_home', 'email', 'hologram', 'dictation',
                            'proactive', 'face_verification')
    for token in data.OMITTED:
        readers = [name for name in vars(data)
                   if token in name and callable(getattr(data, name))]
        assert not readers, f'a reader exists for an omitted widget: {token}'


def test_the_data_reader_is_pure_no_qt_anywhere():
    source = (ROOT / 'ui' / 'widget_data.py').read_text(encoding='utf-8')
    assert 'PyQt6' not in source and 'QWidget' not in source


# ── i18n ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('locale', ('id', 'en'))
def test_every_label_exists_in_both_catalogues(locale):
    catalogue = json.loads(
        (ROOT / 'assets' / 'i18n' / f'{locale}.json').read_text(encoding='utf-8'))
    for key in I18N_KEYS:
        assert isinstance(catalogue.get(key), str) and catalogue[key].strip(), key


# ── briefing ────────────────────────────────────────────────────────────────

def test_briefing_reads_the_real_switch(data, monkeypatch):
    import memory.config_manager as cm
    monkeypatch.setattr(cm, 'get_brief_enabled', lambda: False)
    assert data.briefing_line() == {'enabled': False}
    monkeypatch.setattr(cm, 'get_brief_enabled', lambda: True)
    assert data.briefing_line() == {'enabled': True}


def test_a_dead_config_reader_fails_safe_to_the_real_default(data, monkeypatch):
    import memory.config_manager as cm

    def broken():
        raise RuntimeError('config gone')

    monkeypatch.setattr(cm, 'get_brief_enabled', broken)
    assert data.briefing_line() == {'enabled': True}  # config_manager's own default


# ── agenda ──────────────────────────────────────────────────────────────────

class _Routine:
    """A stand-in with the real Routine field names (payload, not command)."""

    def __init__(self, schedule, payload):
        self.schedule = schedule
        self.payload = payload


class _Store:
    def __init__(self, routines):
        self._routines = routines

    def all(self):
        return list(self._routines)


def test_agenda_lists_the_real_routines_soonest_first(data, monkeypatch):
    import datetime as dt

    import core.routines as routines
    import memory.routine_store as store_mod

    base = dt.datetime(2026, 11, 29, 9, 0)
    monkeypatch.setattr(store_mod, 'default_store', lambda: _Store([
        _Routine('later', 'buka spotify'),
        _Routine('soon', 'ringkas berita'),
        _Routine('broken', 'tidak pernah muncul'),
    ]))
    monkeypatch.setattr(routines, 'next_fire', lambda schedule, moment: (
        None if schedule == 'broken'
        else moment + dt.timedelta(hours=2 if schedule == 'later' else 1)))
    rows = data.agenda_rows(3, now=base)
    assert [row[1] for row in rows] == ['ringkas berita', 'buka spotify']
    assert rows[0][2] == '2026-11-29T10:00'          # the fire moment, verbatim
    assert rows[0][0] == '10.00'                     # the artboard's clock face


def test_the_agenda_limit_is_respected(data, monkeypatch):
    import core.routines as routines
    import memory.routine_store as store_mod

    monkeypatch.setattr(store_mod, 'default_store',
                        lambda: _Store([_Routine(str(i), f'perintah {i}') for i in range(5)]))
    monkeypatch.setattr(routines, 'next_fire',
                        lambda schedule, moment: moment.replace(hour=int(schedule) % 24))
    assert len(data.agenda_rows(3)) == 3


def test_agenda_reads_the_real_store_shape(data, tmp_path, monkeypatch):
    """Guard against field drift: the REAL Routine class, REAL next_fire."""
    import datetime as dt

    from core.routines import Routine, Schedule
    from memory.routine_store import RoutineStore

    store = RoutineStore(tmp_path / 'routines.json')
    store.add(Routine(id='r1', name='Stand-up',
                      schedule=Schedule(time='10:00'), payload='ringkas berita pagi'))
    monkeypatch.setattr('memory.routine_store.default_store', lambda: store)
    rows = data.agenda_rows(3, now=dt.datetime(2026, 11, 29, 9, 0))
    assert rows and rows[0][1] == 'ringkas berita pagi'
    assert rows[0][0] == '10.00' and rows[0][2].startswith('2026-11-29T10:00')


# ── devices ─────────────────────────────────────────────────────────────────

def test_devices_states_the_pairing_truth_and_invents_nothing(data):
    assert data.devices_state() == {'paired': [], 'code': None}


# ── diagnostics ─────────────────────────────────────────────────────────────

def test_diagnostics_uses_the_pushed_metrics(data):
    assert data.diagnostics_sample(cpu=12.0, ram=34.0) == {'cpu': 12.0, 'ram': 34.0,
                                                          'battery': None}


def test_battery_row_exists_only_when_measured(data, monkeypatch):
    import psutil

    class _Battery:
        percent = 87.4

    monkeypatch.setattr(psutil, 'cpu_percent', lambda interval=None: 41.0)
    monkeypatch.setattr(psutil, 'virtual_memory', lambda: types.SimpleNamespace(percent=55.5))
    monkeypatch.setattr(psutil, 'sensors_battery', lambda: _Battery(), raising=False)
    assert data.diagnostics_sample() == {'cpu': 41.0, 'ram': 55.5, 'battery': 87.0}
    monkeypatch.setattr(psutil, 'sensors_battery', lambda: None, raising=False)
    assert data.diagnostics_sample()['battery'] is None


def test_nan_and_out_of_range_metrics_are_not_drawn(data, monkeypatch):
    """A pushed metric that is not sane is measured again, never painted."""
    import psutil

    monkeypatch.setattr(psutil, 'cpu_percent', lambda interval=None: 41.0)
    monkeypatch.setattr(psutil, 'virtual_memory', lambda: types.SimpleNamespace(percent=55.5))
    sample = data.diagnostics_sample(cpu=float('nan'), ram=999.0)
    assert sample['cpu'] == 41.0 and sample['ram'] == 55.5
    sample = data.diagnostics_sample(cpu=None, ram=None)
    assert sample['cpu'] == 41.0 and sample['ram'] == 55.5


# ── security ────────────────────────────────────────────────────────────────

def test_security_rows_read_the_real_voice_gate(data, monkeypatch):
    import core.voice_auth as voice_auth

    for state, word, lit in (('verified', 'Terverifikasi', True),
                             ('unenrolled', 'Belum terdaftar', False),
                             ('off', 'Mati', False)):
        monkeypatch.setattr(voice_auth, 'status', lambda state=state: state)
        rows = {key: (value, is_lit) for key, value, is_lit in data.security_rows()}
        assert rows['ui.beranda.security.voice'] == (word, lit)


def test_an_unknown_voice_gate_state_is_shown_verbatim_not_invented(data, monkeypatch):
    import core.voice_auth as voice_auth

    monkeypatch.setattr(voice_auth, 'status', lambda: 'wobble')
    rows = {key: (value, is_lit) for key, value, is_lit in data.security_rows()}
    assert rows['ui.beranda.security.voice'] == ('wobble', False)


def test_payments_are_stated_never_offered(data):
    rows = {key: (value, is_lit) for key, value, is_lit in data.security_rows()}
    assert rows['ui.beranda.security.payments'] == ('Nonaktif', False)


# ── the chips ───────────────────────────────────────────────────────────────

def test_mode_chip_words_the_saved_desktop_mode(data, monkeypatch):
    import memory.config_manager as cm

    monkeypatch.setattr(cm, 'get_desktop_mode', lambda: 'voice')
    assert data.mode_chip() == {'mode': 'voice', 'label': 'Suara'}
    monkeypatch.setattr(cm, 'get_desktop_mode', lambda: 'chat')
    assert data.mode_chip() == {'mode': 'chat', 'label': 'Chat'}


def test_gesture_chip_reads_the_published_feed(data, monkeypatch):
    import ui.hand_display as hand_display

    monkeypatch.setattr(hand_display, 'live', lambda: {'tracking': False})
    assert data.gesture_chip() == {'lit': False, 'label': 'Gestur: mati'}
    monkeypatch.setattr(hand_display, 'live', lambda: {'tracking': True, 'pinch': True})
    assert data.gesture_chip() == {'lit': True, 'label': 'Gestur: cubit'}
    monkeypatch.setattr(hand_display, 'live',
                        lambda: {'tracking': True, 'pinch': False, 'hand': True})
    assert data.gesture_chip() == {'lit': True, 'label': 'Gestur: tangan terdeteksi'}


def test_clock_text_is_the_artboards_chip(data):
    assert re.fullmatch(r'\w+ · \d{2}\.\d{2}', data.clock_text()), data.clock_text()


def test_the_verified_chip_exists_only_when_verified(data, monkeypatch):
    import core.voice_auth as voice_auth
    import memory.config_manager as cm

    monkeypatch.setattr(voice_auth, 'status', lambda: 'unenrolled')
    assert data.verified_chip() is None
    monkeypatch.setattr(voice_auth, 'status', lambda: 'verified')
    monkeypatch.setattr(cm, 'get_user_name', lambda: 'Adi')
    assert data.verified_chip() == {'label': 'Terverifikasi: Adi'}


# ── part two: the real build ────────────────────────────────────────────────

def _run(code, tmp_path):
    env = os.environ.copy()
    env['QT_QPA_PLATFORM'] = 'offscreen'
    env['JARVIS_STATE_DIR'] = str(tmp_path)
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=120)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_page_shows_only_what_the_stores_measure(tmp_path):
    code = r'''
import os
import sys
try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    sys.exit(77)
from core import i18n
i18n.set_locale('id')          # the assertions read the Indonesian words on purpose
import memory.config_manager as cm
cm.get_desktop_mode = lambda: 'chat'   # keep the repo config out of the boot path
# The routine store's default path sits beside the source and ignores
# JARVIS_STATE_DIR — point it at the state dir explicitly, before the page's
# first refresh reads it.
import memory.routine_store as routine_store
from pathlib import Path as _Path
routine_store.default_store = lambda: routine_store.RoutineStore(
    _Path(os.environ['JARVIS_STATE_DIR']) / 'routines.json')
from ui.shell import AmbientShell
from ui.main_surface import open_main
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell)
shell._main_surface.workspace_button.click(); app.processEvents()
desktop = shell._desktop_workspace
assert desktop.window.isVisible()
desktop.buttons['beranda'].click(); app.processEvents()
assert desktop.current_page() == 'beranda'
page = desktop.beranda
assert re.fullmatch(r'\w+ · \d{2}\.\d{2}', page.clock_chip.text()), page.clock_chip.text()
assert page.mode_chip_widget.text() == 'Chat'
assert page.gesture_chip_widget.text() == 'Gestur: mati'
assert not page.verified_chip.isVisible()
# agenda: a fresh TEMP store, no routines — the empty sentence, not invented rows
assert page.agenda_empty.isVisible() and 'rutinitas' in page.agenda_empty.text()
assert all(not row.isVisible() for row in page.agenda_rows)
# devices: the build's own pairing truth (board 16's sentence)
assert 'Belum ada perangkat terhubung' in page.devices_text.text()
# security: the gate's state in the user's words, payments stated as Nonaktif
security = [page.security_rows[i].text() for i in range(2)]
assert any('Sidik suara' in row for row in security), security
assert any('Nonaktif' in row for row in security), security
# diagnostics: no battery measured in this state, and the pushed metrics land
assert not page.battery_row.isVisible()
desktop._update_metrics(12.0, 34.0); app.processEvents()
assert '12' in page.diag_rows[0].text(), page.diag_rows[0].text()
assert '34' in page.diag_rows[1].text(), page.diag_rows[1].text()
# the centre is a door, not a promise: it opens the real command bar
bar = getattr(shell, '_command_bar', None)
assert bar is None or not getattr(bar, '_open', False)
page.door.click(); app.processEvents()
bar = shell._command_bar
assert bar is not None and bar._open and bar._window.isVisible()
# navigate away and back re-reads the stores
desktop.buttons['dashboard'].click(); app.processEvents()
assert desktop.current_page() == 'dashboard'
desktop.buttons['beranda'].click(); app.processEvents()
assert desktop.current_page() == 'beranda'
print('BERANDA OK')
'''
    _run('import re\n' + code, tmp_path)
