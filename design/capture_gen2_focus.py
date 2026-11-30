"""Capture boards 10 & 11 (Mode Fokus + Atur Widget) — the gen-2 focus pair.

Run with QT_QPA_PLATFORM=offscreen. The whole config is pointed at a temp
dir BEFORE any page exists, because the Atur Widget editor really writes.
The widget called on the focus screen arrives through the REAL parser path
(the command bar's widget branch), no fake direct state.
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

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
    state = Path(tempfile.mkdtemp(prefix='jarvis-capture-'))
    cm.CONFIG_DIR = state
    cm.CONFIG_FILE = state / 'api_keys.json'
    cm._LAST_GOOD = {}
    cm.get_desktop_mode = lambda: 'chat'

    from ui.shell import AmbientShell
    from ui.main_surface import open_main
    shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
    open_main(shell)
    shell._main_surface.workspace_button.click()
    QTest.qWait(120)
    desktop = shell._desktop_workspace

    # ── board 10: the focus screen, one widget called through the parser ──
    desktop.buttons['fokus'].click()
    QTest.qWait(200)
    from ui.ambient_shell import start_command_bar
    assert start_command_bar(shell)
    bar = shell._command_bar
    assert bar.open(None)
    assert bar.submit('tampilkan jadwal') is True
    QTest.qWait(350)          # the entrance drift completes
    save(desktop.window.grab(), 'focus')

    # ── board 11: the editor, on the Kerja preset ─────────────────────────
    desktop.navigate('atur')
    QTest.qWait(200)
    save(desktop.window.grab(), 'prefs')
    print('CAPTURE OK')


if __name__ == '__main__':
    main()
