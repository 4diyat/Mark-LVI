"""Capture boards 01 & 08 (Suara + Gestur, Hologram) — the gen-2 pages.

Run with QT_QPA_PLATFORM=offscreen. The stage hand is the REAL landmark shape
(21 points, the tile's own bone table), the agenda rows come from the REAL
routine store, and the hologram page shows the parser's REAL refusal — no
invented cube, no invented layer counts.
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
    cm.get_hand_display_style = lambda: 'skeleton'

    # ── the routines: the REAL store, pinned to the artboard's morning ────
    from core.routines import Routine, Schedule
    import memory.routine_store as routine_store
    routine_store.default_store = lambda: routine_store.RoutineStore(
        Path(os.environ['JARVIS_STATE_DIR']) / 'routines.json')
    store = routine_store.default_store()
    store.add(Routine(id='cap-1', name='Kirim laporan',
                      schedule=Schedule(time='16:30'), payload='kirim laporan harian'))
    store.add(Routine(id='cap-2', name='Review UI',
                      schedule=Schedule(time='13:00'), payload='review desain UI'))
    store.add(Routine(id='cap-3', name='Stand-up',
                      schedule=Schedule(time='10:00'), payload='stand-up tim pagi ini'))

    import datetime as _dt
    import ui.widget_data as widget_data
    widget_data._local_now = lambda: _dt.datetime(2026, 11, 29, 7, 30)

    from ui.shell import AmbientShell
    from ui.main_surface import open_main
    shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
    open_main(shell)
    shell._main_surface.workspace_button.click()
    QTest.qWait(120)
    desktop = shell._desktop_workspace

    # ── the overlay's hand: the landmarks' REAL shape, a held pinch ───────
    class FakeHand:
        x = 0.46
        y = 0.52
        pinch = True
    overlay = type('O', (), {})()
    overlay._camera_available = True
    overlay.gestures_paused = False
    overlay._hand_lost_at = None
    overlay._hand = FakeHand()
    # 21 landmarks in the REAL hand's layout: wrist low, thumb curled to the
    # index tip (the held pinch), four fingers up — the MediaPipe order the
    # bone table expects.
    points = [
        (0.42, 0.80),                                  # wrist
        (0.31, 0.70), (0.26, 0.61), (0.29, 0.46), (0.32, 0.36),   # thumb
        (0.38, 0.58), (0.37, 0.46), (0.36, 0.38), (0.36, 0.32),   # index
        (0.46, 0.56), (0.46, 0.42), (0.46, 0.33), (0.46, 0.27),   # middle
        (0.54, 0.58), (0.55, 0.46), (0.56, 0.37), (0.57, 0.30),   # ring
        (0.61, 0.62), (0.63, 0.51), (0.64, 0.43), (0.65, 0.37),   # pinky
    ]
    overlay._gesture_points = tuple(points)
    shell._voice_overlay = overlay

    from ui.conversation_state import publish
    publish(shell, 'user', 'Hei Jarvis, buka jadwal hari ini dan pindahkan ke kanan.')

    desktop.navigate('gestur')
    desktop.gestur._tick()
    QTest.qWait(160)
    save(desktop.window.grab(), 'gestur')

    # ── board 08: the honest page, the REAL refusal shown ─────────────────
    desktop.navigate('hologram')
    desktop.hologram._try_parser()
    QTest.qWait(120)
    save(desktop.window.grab(), 'hologram')
    print('CAPTURE OK')


if __name__ == '__main__':
    main()
