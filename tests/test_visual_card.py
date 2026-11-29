"""Board 22's gesture map and board 23's visual card: the new surfaces' contracts.

Both surfaces turn an artboard into a real control over a real store:

  * the gesture map reads `core.gesture_binding` through its adapter and its
    "Ganti aksi" walks the policy's action cycle and persists — while the
    page's honest sentence states the limit that remains (controllers still
    follow the built-in map);
  * the visual card draws `plugins/visualize_data`'s validated payload, and
    the message the plugin relays is decided BEFORE the Qt marshal, so a
    chart is only ever claimed when valid data actually reached the card.

The store-backed paths are monkeypatched at `memory.config_manager`, so no
test writes a real config file.
"""
import os
import subprocess
import sys

import pytest


@pytest.fixture()
def indonesian():
    """Locale id, then back — the same pin the other board tests use."""
    from core import i18n

    i18n.reload()
    i18n.set_locale("id")
    yield
    i18n.set_locale("en")


@pytest.fixture()
def panel_module(indonesian):
    """The stub Qt panel + painter pair, the way the board tests drive them."""
    from tests.qtstub import fresh_ui, restore_ui

    saved = fresh_ui()
    try:
        from ui import tray_paint, tray_panel

        yield tray_panel, tray_paint
    finally:
        restore_ui(saved)


# ── board 22: the gesture map ────────────────────────────────────────────────

def test_board_22_maps_three_real_actions_and_rebinds_persistently(panel_module,
                                                                   monkeypatch):
    """The chips read the store, "Ganti aksi" cycles it, and the page states
    its limit instead of pretending a saved map is a running one."""
    tray_panel, tray_paint = panel_module

    from core.gesture_binding import ACTIONS, GESTURES
    from core import i18n

    bindings = {"open_palm": "interface_call", "pinch": "click", "fist": "media_pause"}
    saved = []
    monkeypatch.setattr("actions.gesture_binding.read_state",
                        lambda: dict(bindings))
    monkeypatch.setattr("memory.config_manager.save_gesture_binding",
                        lambda g, a: bindings.__setitem__(g, a)
                        or saved.append((g, a)) or True)

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("gestures")
    tray_paint.paint(panel, panel.snapshot)

    for index in range(3):
        chip = panel._labels[f"gs_chip:{index}"]
        action = bindings[GESTURES[index]]
        assert chip.text() == i18n.label(f"ui.page.gestures.action.{action}"), (
            f"card {index} must show the STORE's action, not the page's guess")
        edit = panel._buttons[f"gs_edit:{index}"]
        assert edit.isEnabled() and edit.text() == i18n.label(
            "ui.page.gestures.change")
    header = panel._labels["gs_action_header"].text()
    assert header, "the AKSI TERSEDIA header is part of the artboard"
    for chip in range(len(ACTIONS)):
        assert panel._labels[f"gs_action:{chip}"].text() == i18n.label(
            f"ui.page.gestures.action.{ACTIONS[chip]}")

    # The LIMIT is on the page, in the place the old "hanya gambar" sat: a
    # reader must learn that a saved map is not yet a running one.
    absent = panel._labels["gs_absent"].text().lower()
    assert ("klik" in absent or "click" in absent) and ("gestur" in absent or
                                                        "controller" in absent or
                                                        "pengendali" in absent)

    # "Ganti aksi" walks the cycle and persists through the adapter.
    says = []
    panel._actions["gesture_rebind"] = lambda i: _rebind(panel, i, says)
    assert panel._call("gesture_rebind", 0) is True
    assert saved == [("open_palm", "click")], (
        "the cycle walks interface_call -> click, and reaches the store")
    assert panel._labels["gs_chip:0"].text() == i18n.label(
        f"ui.page.gestures.action.{saved[-1][1]}"), (
        "the handler refreshed, so the chip says what the store now says")
    panel.close()


def _rebind(panel, index, says):
    from ui import pages_actions

    shell = type("Shell", (), {"_panel": panel})()
    pages_actions._say = lambda *a, **k: says.append(a)
    return pages_actions.gesture_rebind(shell, index)


def test_gesture_rebind_reports_a_failed_write(monkeypatch):
    """A write that fails is said, never painted as a moved map."""
    from ui import pages_actions

    monkeypatch.setattr("actions.gesture_binding.read_state",
                        lambda: {"open_palm": "interface_call",
                                 "pinch": "click", "fist": "media_pause"})
    monkeypatch.setattr("memory.config_manager.save_gesture_binding",
                        lambda g, a: False)
    says = []
    monkeypatch.setattr(pages_actions, "_say",
                        lambda shell, text: says.append(str(text)))
    shell = type("Shell", (), {})()
    assert pages_actions.gesture_rebind(shell, 0) is False
    assert says and "tidak bisa disimpan" in says[0].lower()
    # An index the page does not have is refused, not silently accepted.
    assert pages_actions.gesture_rebind(shell, 99) is False


# ── board 23: the visual card ────────────────────────────────────────────────

DATA = {"title": "Harga penutupan mingguan", "source": "data yang kamu berikan",
        "observed": "minggu ini", "unit": "ribu", "chart_type": "bar",
        "points": [{"label": "Sen", "value": 4.12}, {"label": "Sel", "value": 4.48},
                   {"label": "Rab", "value": 4.30}, {"label": "Kam", "value": 4.45},
                   {"label": "Jum", "value": 4.9}]}


def test_board_23_shell_answers_honestly_before_any_qt():
    """No surface, no chart: the message says so, and never 'shown'."""
    from ui.shell import AmbientShell

    shell = AmbientShell.__new__(AmbientShell)   # no Qt, no surface
    message = shell.show_visual_content(DATA)["message"]
    assert "desktop" in message.lower() and "no chart was opened" in message.lower()
    bad = dict(DATA, points=[{"label": "x", "value": "nope"}])
    message = shell.show_visual_content(bad)["message"]
    assert "cannot display a chart" in message.lower()
    assert "no chart was opened" in message.lower()
    assert "shown on the desktop" not in message.lower()


def test_board_23_card_shows_the_artboard_composition():
    """The real card on the real home: header, chart, table, chips, footer."""
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication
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
data = {'title': 'Harga penutupan mingguan', 'source': 'data yang kamu berikan',
        'observed': 'minggu ini', 'unit': 'ribu', 'chart_type': 'bar',
        'points': [{'label': 'Sen', 'value': 4.12}, {'label': 'Sel', 'value': 4.48},
                   {'label': 'Rab', 'value': 4.30}, {'label': 'Kam', 'value': 4.45},
                   {'label': 'Jum', 'value': 4.9}]}
assert shell.show_visual_content(data)['message'].startswith('The chart is shown')
app.processEvents()
assert hud.current_page() == 'visual'
assert hud.visual_chart_title.text() == 'Harga penutupan mingguan'
assert hud.visual_unit.text() == 'satuan: ribu'
assert hud.visual_count.text() == '1 plugin'
assert hud.visual_source.text() == 'sumber: data yang kamu berikan'
assert hud.visual_source_chip.text() == 'sumber tidak diverifikasi'
assert hud.visual_observed.text() == 'periode: minggu ini'
assert hud.visual_rows.count() == 5
assert not hud.visual_canvas.grab().isNull()
# The chart and the table read ONE list: a bar chart's five points are the
# table's five rows, and neither can drift from the other.
hud.navigate('orb')
assert hud.current_page() == 'orb'
line = {'title': 'Tren', 'source': 'log', 'chart_type': 'line',
        'points': [{'label': 'a', 'value': 1}, {'label': 'b', 'value': 3},
                   {'label': 'c', 'value': 2}]}
assert shell.show_visual_content(line)['message'].startswith('The chart is shown')
app.processEvents()
assert hud.current_page() == 'visual' and hud.visual_rows.count() == 3
assert not hud.visual_canvas.grab().isNull()
bad = {'title': 'x', 'source': 's', 'chart_type': 'bar',
       'points': [{'label': 'a', 'value': 'nope'}]}
assert 'Cannot display a chart' in shell.show_visual_content(bad)['message']
app.processEvents()
assert hud.current_page() == 'visual', 'a rejected payload must not move the view'
hud.window.close()
'''
    env = os.environ.copy()
    env['QT_QPA_PLATFORM'] = 'offscreen'
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=30)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr


def test_visualize_plugin_relays_the_cards_message(monkeypatch):
    """The plugin's message is whatever the card's boundary decided — and a
    player without the surface still gets the honest desktop sentence."""
    from plugins import visualize_data

    seen = {}
    class Player:
        def show_visual_content(self, data):
            seen['data'] = data
            return {"message": "The chart is shown on the desktop."}

    result = visualize_data.run(dict(DATA), player=Player())
    assert result == "The chart is shown on the desktop."
    assert seen['data']['points'][0]['label'] == 'Sen'
    assert "requires the JARVIS desktop" in visualize_data.run(dict(DATA))
