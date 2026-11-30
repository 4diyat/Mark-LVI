"""Capture boards 05 & 07 (Briefing Pagi, Perangkat Terhubung) — gen-2 pages.

Run with QT_QPA_PLATFORM=offscreen. The routines go to a TEMP store (the real
`RoutineStore`), the devices page reads a REAL `DashboardServer` (its one-time
code and its token sessions are the actual stores), and everything the
artboards show without a backend here — weather/commute chips, the email
card, named phones, a reading duration — is absent from the capture.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('JARVIS_STATE_DIR', tempfile.mkdtemp(prefix='jarvis-cap-'))

from PyQt6.QtTest import QTest

from core import i18n

OUT = Path(__file__).resolve().parent / 'snapshots'


def save(image, name):
    path = OUT / f'gen2-{name}.png'
    if not image.save(str(path)):
        raise RuntimeError(f'could not save {path}')
    print(path)


def main():
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    i18n.set_locale('id')

    import memory.config_manager as cm
    cm.CONFIG_DIR = Path(tempfile.mkdtemp(prefix='jarvis-capture-'))
    cm.CONFIG_FILE = cm.CONFIG_DIR / 'api_keys.json'
    cm._LAST_GOOD = {}
    cm.get_desktop_mode = lambda: 'chat'
    cm.get_user_name = lambda: 'Adi'

    # ── the routines: the REAL store, in a temp dir ───────────────────────
    from core.routines import Routine, Schedule
    import memory.routine_store as routine_store
    routine_store.default_store = lambda: routine_store.RoutineStore(
        Path(os.environ['JARVIS_STATE_DIR']) / 'routines.json')
    store = routine_store.default_store()
    store.add(Routine(id='cap-1', name='Kirim laporan',
                      schedule=Schedule(time='16:30'), payload='kirim laporan harian'))
    store.add(Routine(id='cap-2', name='Review desain UI',
                      schedule=Schedule(time='13:00'), payload='ikuti review desain UI'))
    store.add(Routine(id='cap-3', name='Stand-up tim',
                      schedule=Schedule(time='10:00'), payload='stand-up tim pagi ini'))

    from ui.shell import AmbientShell
    from ui.main_surface import open_main
    shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
    open_main(shell)

    # The capture pins the clock to a morning, like the artboard's "Selamat
    # pagi": the greeting period and today's agenda both come from the real
    # clock through widget_data, so the pin is the synthetic local data.
    import datetime as _dt
    import ui.widget_data as widget_data
    widget_data._local_now = lambda: _dt.datetime(2026, 11, 29, 7, 30)

    # ── the dashboard: the REAL server object (deps exist) ────────────────
    from dashboard.server import DashboardServer
    dash = DashboardServer()
    shell._dashboard = dash
    # two tokens = the sessions the server would hold; a session is a token,
    # so the count card counts exactly this dict.
    dash._device_sessions['cap-phone'] = {'session_key': 'k1', 'scope': 'full', 'last_seen': 0}
    dash._device_sessions['cap-tablet'] = {'session_key': 'k2', 'scope': 'full', 'last_seen': 0}

    shell._main_surface.workspace_button.click()
    QTest.qWait(120)
    desktop = shell._desktop_workspace

    desktop.navigate('briefing')
    QTest.qWait(200)
    desktop.briefing.play.clearFocus()   # the artboard draws no focus ring
    save(desktop.window.grab(), 'briefing')

    desktop.navigate('perangkat')
    QTest.qWait(300)          # the pairing code is minted off-thread
    save(desktop.window.grab(), 'devices')
    print('CAPTURE OK')


if __name__ == '__main__':
    main()
