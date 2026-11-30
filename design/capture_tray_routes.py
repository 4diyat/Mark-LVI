"""Capture the tray panel's More menu after the generation-2 integration.

Run with QT_QPA_PLATFORM=offscreen. The panel is built with the REAL wiring
(`actions_for`) so the route rows are the rows the user actually gets; the
three group pages are captured as they really paint — routes leading each
group, artboard numbers as the badges. Config writes are patched out and the
read path pointed at synthetic local values, so nothing touches the repo
config and nothing lies about data the build does not have.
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
    path = OUT / f'{name}.png'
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

    from ui.shell import AmbientShell
    from ui.main_surface import open_main
    from ui.tray_panel_wiring import actions_for
    from ui.tray_panel import TrayPanel

    shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
    open_main(shell)

    panel = TrayPanel(actions_for(shell), app=app)
    assert panel.open() is True

    # The rows carry no text until the painter runs (the tests go through
    # `tray_paint.paint` after every group switch — same here, or the list
    # photographs as an empty box).
    from ui import tray_paint
    from ui.page_registry import GROUPS

    panel._call('page', 'more')
    QTest.qWait(120)
    for group, _label in GROUPS:
        assert panel.select_more_group(group)
        QTest.qWait(50)   # process the previous group's deleteLater'd rows
        tray_paint.paint(panel, panel.snapshot)
        save(panel._window.grab(), f'tray-more-{group}')
    panel.close()
    print('CAPTURE OK')


if __name__ == '__main__':
    main()
