"""Capture board 09 (Beranda Widget) — the gen-2 dashboard, three columns.

Run with QT_QPA_PLATFORM=offscreen. The state dir is a fresh temp dir: the
routines on the agenda card come from the REAL routine store written with
synthetic local data, the gesture chip from the feed's real publish path,
and every other card reads its honest fresh-boot truth (no battery, no
verified chip, no paired devices). Nothing touches the repository config.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('JARVIS_STATE_DIR', tempfile.mkdtemp(prefix='jarvis-capture-'))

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
    cm.get_desktop_mode = lambda: 'chat'
    for name in ('save_desktop_mode', 'save_hand_display_style',
                 'save_hand_pinch_mode', 'save_hand_fade_seconds'):
        setattr(cm, name, lambda *a, **k: None)

    from ui.shell import AmbientShell
    from ui.main_surface import open_main

    shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
    open_main(shell)

    # ── synthetic local data on the REAL stores ───────────────────────────
    # The routines go to a TEMP store: `default_store()`'s default path is
    # `memory/routines.json` beside the source and does not follow
    # JARVIS_STATE_DIR, and the capture must not write there.
    from core.routines import Routine, Schedule
    import memory.routine_store as routine_store
    routine_store.default_store = lambda: routine_store.RoutineStore(
        Path(os.environ['JARVIS_STATE_DIR']) / 'routines.json')
    store = routine_store.default_store()
    store.add(Routine(id='cap-1', name='Ringkasan pagi',
                      schedule=Schedule(time='09:30'), payload='ringkas berita pagi hari ini'))
    store.add(Routine(id='cap-2', name='Stand-up',
                      schedule=Schedule(time='13:00'), payload='rangkum progres tugas hari ini'))
    store.add(Routine(id='cap-3', name='Cek sistem',
                      schedule=Schedule(time='17:45'), payload='periksa pemakaian cpu dan memori'))

    from ui import hand_display
    hand_display.publish(tracking=True, hand=True, pinch=False)

    # ── the desktop, on the beranda page ──────────────────────────────────
    shell._main_surface.workspace_button.click()
    QTest.qWait(120)
    desktop = shell._desktop_workspace
    desktop.buttons['beranda'].click()
    QTest.qWait(200)
    desktop._update_metrics(24.0, 58.0)
    QTest.qWait(120)
    save(desktop.window.grab(), 'home')
    print('CAPTURE OK')


if __name__ == '__main__':
    main()
