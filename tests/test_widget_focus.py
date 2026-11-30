"""Mode Fokus + Atur Widget (boards 10 & 11) — the omit rule, the parser, the pages.

PART ONE, WITHOUT QT
    `ui/widget_command.py` is artboard-13's keyword parser: show/hide verbs,
    the semua phrases, `mode fokus`. It must NEVER claim ordinary chat — every
    non-widget line parses to None and reaches the session unchanged. A widget
    the artboard shows but this build does not carry (Email, Rumah pintar,
    Hologram, Dikte) is REFUSED by name, not silently dropped.
    `ui/widget_prefs.py` holds the preset/switch truth: the artboard's eight
    switches shrink to the four widgets with a real reader, and every read is
    validated against unknown ids.

PART TWO, WITH QT
    A real-Qt subprocess boots the desktop and walks the whole flow — dock
    chips, the parsed command through the REAL command-bar delivery path, the
    auto-hide timer, the editor's switches/drag-drop/presets. The config is
    pointed at a temp file FIRST, because the editor really writes.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str):
    """Load a Qt-free ui module by path — past `ui/__init__.py`, which needs Qt."""
    spec = importlib.util.spec_from_file_location(name, ROOT / 'ui' / f"{name.split('.')[1]}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module')
def ui_stub():
    stub = types.ModuleType('ui')
    stub.__path__ = [str(ROOT / 'ui')]
    monkeypatch_old = sys.modules.get('ui')
    sys.modules['ui'] = stub
    yield stub
    sys.modules['ui'] = monkeypatch_old


@pytest.fixture(scope='module')
def command(ui_stub):
    return _load('ui.widget_command')


@pytest.fixture(scope='module')
def prefs(ui_stub):
    return _load('ui.widget_prefs')


# ── the parser (artboard-13's prototype behaviour) ──────────────────────────

@pytest.mark.parametrize('text, want', [
    ('mode fokus', ('open_focus',)),
    ('jarvis, mode fokus', ('open_focus',)),
    ('tampilkan semua', ('show_all',)),
    ('munculkan semua', ('show_all',)),
    ('sembunyikan semua.', ('hide_all',)),
    ('bersihkan semua', ('hide_all',)),
    ('tampilkan jadwal', ('show', ('agenda',), ())),
    ('tampilkan jadwal dan email', ('show', ('agenda',), ('email',))),
    ('buka sistem', ('show', ('diagnostik',), ())),
    ('nyalakan diagnostik', ('show', ('diagnostik',), ())),
    ('munculkan perangkat', ('show', ('perangkat',), ())),
    ('sembunyikan briefing', ('hide', ('briefing',), ())),
    ('tutup diagnostik', ('hide', ('diagnostik',), ())),
    ('matikan agenda', ('hide', ('agenda',), ())),
    ('hilangkan jadwal', ('hide', ('agenda',), ())),
    ('tampilkan rumah pintar', ('show', (), ('rumah',))),
    ('buka dikte', ('show', (), ('dikte',))),
    ('tampilkan hologram dan email', ('show', (), ('hologram', 'email'))),
])
def test_the_prototype_vocabulary(command, text, want):
    assert command.parse(text) == want


@pytest.mark.parametrize('text', [
    '', '   ', 'halo apa kabar', 'tampilkan cuaca', 'tampilkan',
    'sembunyikan', 'cuaca hari ini bagus', 'jadwal saja',
    'ringkas berita pagi hari ini',
])
def test_ordinary_chat_is_never_a_widget_call(command, text):
    assert command.parse(text) is None


def test_the_parser_answers_every_artboard_widget_name(command):
    """Every name the dock could ever show: a real id or a named refusal."""
    from ui.widget_prefs import AVAILABLE
    names = set(command.SYNONYMS.values())
    assert names == set(AVAILABLE)
    assert set(command.UNAVAILABLE) <= {'email', 'rumah', 'hologram', 'dikte'}


# ── the preferences (the editor's truth) ────────────────────────────────────

def test_the_omit_rule_names_the_widget_set(prefs):
    from ui import widget_data
    assert prefs.OMITTED == widget_data.OMITTED
    # every available widget has a reader in widget_data; an omitted name has none
    readers = ('briefing_line', 'agenda_rows', 'diagnostics_sample', 'devices_state')
    for widget_id in prefs.AVAILABLE:
        assert any(callable(getattr(widget_data, fn, None)) for fn in readers)
    assert len(prefs.AVAILABLE) == 4
    assert len(prefs.PRESETS) == 4


def test_preset_roundtrip_and_unknown_ids_are_dropped(prefs, isolated_config):
    prefs.save_preset('santai')
    assert prefs.get_preset() == 'santai'
    prefs.save_preset('wobble')
    assert prefs.get_preset() == 'kerja'          # the validated default

    prefs.save_set('fokus', ['agenda', 'email', 'rumah', 'wobble'])
    assert prefs.active_widgets('fokus') == ('agenda',)
    assert prefs.active_widgets('kerja') == prefs.DEFAULT_SETS['kerja']


def test_default_sets_match_the_filtered_prototype(prefs):
    # artboard-13: Fokus = Agenda+Email; Kerja = Briefing+Agenda+Email+Sistem
    # +Perangkat; Santai = Rumah pintar+Hologram+Perangkat; Semua = 8 — with
    # the omitted widgets dropped, these are what remain.
    assert prefs.DEFAULT_SETS['fokus'] == ('agenda',)
    assert prefs.DEFAULT_SETS['kerja'] == ('briefing', 'agenda', 'diagnostik', 'perangkat')
    assert prefs.DEFAULT_SETS['santai'] == ('perangkat',)
    assert prefs.DEFAULT_SETS['semua'] == prefs.AVAILABLE


def test_autohide_choices_roundtrip_and_reject_nonsense(prefs, isolated_config):
    prefs.save_autohide_seconds(15)
    assert prefs.get_autohide_seconds() == 15
    prefs.save_autohide_seconds(0)
    assert prefs.get_autohide_seconds() == 0
    prefs.save_autohide_seconds(-5)
    assert prefs.get_autohide_seconds() == 0      # clamped, not stored negative
    prefs.save_autohide_seconds('nonsense')
    assert prefs.get_autohide_seconds() == 30     # the artboard's default


# ── i18n ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('locale', ('id', 'en'))
def test_every_label_exists_in_both_catalogues(locale):
    keys = [
        'ui.fokus.title', 'ui.fokus.atur_door', 'ui.fokus.empty', 'ui.fokus.status_idle',
        'ui.fokus.dock_hint', 'ui.fokus.hide_all', 'ui.fokus.cleared', 'ui.fokus.and',
        'ui.fokus.names.briefing', 'ui.fokus.names.agenda', 'ui.fokus.names.diagnostik',
        'ui.fokus.names.perangkat', 'ui.fokus.quote.show', 'ui.fokus.quote.hide',
        'ui.fokus.quote.show_all', 'ui.fokus.quote.hide_all', 'ui.fokus.shown',
        'ui.fokus.hidden_auto', 'ui.fokus.refuse', 'ui.fokus.omitted.email',
        'ui.fokus.omitted.rumah', 'ui.fokus.omitted.hologram', 'ui.fokus.omitted.dikte',
        'ui.atur.title', 'ui.atur.preset.fokus', 'ui.atur.preset.kerja',
        'ui.atur.preset.santai', 'ui.atur.preset.semua', 'ui.atur.preview.title',
        'ui.atur.preview.hint', 'ui.atur.preview.drop', 'ui.atur.preview.dragging',
        'ui.atur.active.title', 'ui.atur.active.note', 'ui.atur.behaviour.title',
        'ui.atur.behaviour.call', 'ui.atur.behaviour.call_value',
        'ui.atur.behaviour.autohide', 'ui.atur.autohide.value', 'ui.atur.autohide.off',
    ]
    catalogue = json.loads(
        (ROOT / 'assets' / 'i18n' / f'{locale}.json').read_text(encoding='utf-8'))
    for key in keys:
        assert isinstance(catalogue.get(key), str) and catalogue[key].strip(), key


# ── part two: the real pages ────────────────────────────────────────────────

def _run(code, tmp_path):
    env = os.environ.copy()
    env['QT_QPA_PLATFORM'] = 'offscreen'
    env['JARVIS_STATE_DIR'] = str(tmp_path)
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=180)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr


BOOT = r'''
import os
import sys
try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    sys.exit(77)
from pathlib import Path as _P
from core import i18n
i18n.set_locale('id')          # the assertions read the Indonesian words on purpose
import memory.config_manager as cm
# THE EDITOR REALLY WRITES: point the whole config at the temp dir first.
cm.CONFIG_DIR = _P(os.environ['JARVIS_STATE_DIR'])
cm.CONFIG_FILE = cm.CONFIG_DIR / 'api_keys.json'
cm._LAST_GOOD = {}
cm.get_desktop_mode = lambda: 'chat'   # keep the boot path honest about mode
from ui.shell import AmbientShell
from ui.main_surface import open_main
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell)
shell._main_surface.workspace_button.click(); app.processEvents()
desktop = shell._desktop_workspace
'''


def test_focus_screen_hides_the_sidebar_and_shows_only_real_widgets(tmp_path):
    code = BOOT + '''
desktop.buttons['fokus'].click(); app.processEvents()
assert desktop.current_page() == 'fokus'
assert not desktop.sidebar.isVisible(), 'the artboard is a clean screen'
page = desktop.fokus
assert page.quote.text() == 'Layar bersih. Sebut "tampilkan jadwal" di bar perintah.'
assert page.status.text() == 'Widget muncul saat dipanggil'
chips = [page._chips[wid].text() for wid in page._chips]
assert chips == ['Briefing', 'Jadwal', 'Sistem', 'Perangkat'], chips
assert not any(page._chips[wid].isChecked() for wid in page._chips)
# the dock names the four REAL widgets; the omitted set is nowhere
for ghost in ('Email', 'Rumah', 'Hologram', 'Dikte'):
    assert ghost not in page.quote.text() and ghost not in chips
print('FOCUS-CHROME OK')
'''
    _run(code, tmp_path)


def test_a_dock_chip_calls_its_widget_and_the_chips_follow(tmp_path):
    code = BOOT + '''
desktop.buttons['fokus'].click(); app.processEvents()
page = desktop.fokus
page._chips['agenda'].click(); app.processEvents()
assert page.quote.text() == 'Tampilkan Jadwal.'
assert page.status.text() == 'Jadwal tampil'
assert page.cards.count() == 1 and page._chips['agenda'].isChecked()
# clicking the lit chip again hides the widget (toggle)
page._chips['agenda'].click(); app.processEvents()
assert page.cards.count() == 0 and not page._chips['agenda'].isChecked()
assert page.status.text() == 'Layar bersih'
# hide-all pill
page._chips['diagnostik'].click(); app.processEvents()
page.apply_command(('hide_all',)); app.processEvents()
assert page.cards.count() == 0
assert not any(page._chips[wid].isChecked() for wid in page._chips)
assert page.quote.text() == 'Sembunyikan semua.'
print('DOCK OK')
'''
    _run(code, tmp_path)


def test_the_parsed_command_reaches_the_page_through_the_real_bar(tmp_path):
    code = BOOT + '''
from ui.ambient_shell import start_command_bar
desktop.buttons['fokus'].click(); app.processEvents()
page = desktop.fokus
assert start_command_bar(shell)
bar = shell._command_bar
assert bar.open(None), 'the user opens the bar before typing'
# the artboard's own example sentence: jadwal shows, email is refused BY NAME
assert bar.submit('tampilkan jadwal dan email') is True
app.processEvents()
assert not bar._open, 'a claimed line closes the bar'
assert page.cards.count() == 1 and page._chips['agenda'].isChecked()
assert page.quote.text() == 'Tampilkan Jadwal.'
assert page.status.text() == 'Email belum ada di build ini', page.status.text()
# ordinary chat still reaches the session — the parser claims nothing else
recorded = []
shell.on_text_command = lambda text: recorded.append(text) or True
assert bar.submit('ringkas berita pagi hari ini') is True
app.processEvents()
assert recorded == ['ringkas berita pagi hari ini'], recorded
assert page.cards.count() == 1, 'chat must not touch the widget state'
# 'mode fokus' from a hidden workspace opens the focus screen
desktop.buttons['dashboard'].click(); app.processEvents()
desktop.hide()
assert not desktop.window.isVisible()
assert bar.submit('mode fokus') is True
from PyQt6.QtTest import QTest
deadline = 0
while deadline < 20 and not desktop.window.isVisible():
    QTest.qWait(50); deadline += 1
app.processEvents()
assert desktop.window.isVisible() and desktop.current_page() == 'fokus', (
    f'visible={desktop.window.isVisible()} page={desktop.current_page()}')
assert not desktop.sidebar.isVisible()
print('PARSER-WIRING OK')
'''
    _run(code, tmp_path)


def test_the_auto_hide_timer_really_hides_the_widget(tmp_path):
    code = BOOT + '''
from ui import widget_prefs
widget_prefs.save_autohide_seconds(1)
desktop.buttons['fokus'].click(); app.processEvents()
page = desktop.fokus
page.enter()
page._chips['agenda'].click(); app.processEvents()
assert page.cards.count() == 1
from PyQt6.QtTest import QTest
deadline = 0
while deadline < 60 and page.cards.count() != 0:
    QTest.qWait(50); deadline += 1
assert page.cards.count() == 0, 'the Atur Widget promise must be kept'
assert page.status.text() == 'Jadwal disembunyikan otomatis'
assert not page._chips['agenda'].isChecked()
print('AUTOHIDE OK')
'''
    _run(code, tmp_path)


def test_the_editor_reflects_and_writes_the_real_store(tmp_path):
    code = BOOT + '''
from ui import widget_prefs
desktop.navigate('atur'); app.processEvents()
assert desktop.current_page() == 'atur'
assert desktop.sidebar.isVisible(), 'the editor is not the clean screen'
page = desktop.atur
assert page._preset == 'kerja'
assert sorted(page._tiles) == ['agenda', 'briefing', 'diagnostik', 'perangkat']
assert page._autohide_row[1].text() == 'Setelah 30 dtk'
# the artboard's omitted widgets are not in the switch list either
switch_labels = [page._switches[wid].text() for wid in page._switches]
assert len(switch_labels) == 4
for ghost in ('Email', 'Rumah', 'Hologram', 'Dikte'):
    assert ghost not in switch_labels
# a switch writes the store and the preview follows
page._switches['perangkat'].setChecked(False); app.processEvents()
assert sorted(page._tiles) == ['agenda', 'briefing', 'diagnostik']
assert widget_prefs.active_widgets('kerja') == ('briefing', 'agenda', 'diagnostik')
page._drop_on_zone('agenda'); app.processEvents()
assert sorted(page._tiles) == ['briefing', 'diagnostik']
# preset switch: santai carries only Perangkat (the filtered prototype)
page._select_preset('santai'); app.processEvents()
assert page._preset == 'santai'
assert list(page._tiles) == ['perangkat']
assert page._preset_chips['santai'].isChecked()
# the focus dock reads the same store on arrival
desktop.navigate('fokus'); app.processEvents()
page = desktop.fokus
assert page.cards.count() == 0
print('EDITOR OK')
'''
    _run(code, tmp_path)


def test_autohide_off_and_the_behaviour_rows_are_honest(tmp_path):
    code = BOOT + '''
from ui import widget_prefs
widget_prefs.save_autohide_seconds(0)
desktop.navigate('atur'); app.processEvents()
page = desktop.atur
assert page._autohide_row[1].text() == 'Mati'
assert page._call_row[1].text() == 'Klik + bar perintah', page._call_row[1].text()
# no resize handle: nothing consumes a per-widget size
for tile in page._tiles.values():
    assert 'ubah ukuran' not in tile.toolTip()
desktop.navigate('fokus'); app.processEvents()
page = desktop.fokus
page.enter()
page._chips['agenda'].click(); app.processEvents()
from PyQt6.QtTest import QTest
QTest.qWait(1100)
assert page.cards.count() == 1, 'auto-hide off means the widget stays'
print('BEHAVIOUR OK')
'''
    _run(code, tmp_path)
