"""Capture board 04 (Verifikasi & Izin) — the gen-2 security page.

Run with QT_QPA_PLATFORM=offscreen. Config reads are patched to synthetic
local values, the audit file lives in a temp state dir, and the records on
the log card are written through the REAL audit log — no invented columns
(no face score, no source labels; the artboard's face pill is omitted).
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
    cm.CONFIG_DIR = Path(tempfile.mkdtemp(prefix='jarvis-capture-'))
    cm.CONFIG_FILE = cm.CONFIG_DIR / 'api_keys.json'
    cm._LAST_GOOD = {}
    cm.get_desktop_mode = lambda: 'chat'
    cm.get_user_name = lambda: 'Adi'

    from core import audit_log, voice_auth
    audit_log.reset_shared()
    audit_log.shared().record('schedule_open', 'safe', 'done', 'Membuka jadwal')
    audit_log.shared().record('panel_move', 'safe', 'done', 'Memindahkan panel')
    audit_log.shared().record('file_delete', 'risky', 'requested', 'Minta izin hapus berkas')
    voice_auth.set_status('verified')

    from ui.shell import AmbientShell
    from ui.main_surface import open_main
    shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
    open_main(shell)
    shell._main_surface.workspace_button.click()
    QTest.qWait(120)
    desktop = shell._desktop_workspace
    desktop.navigate('security')
    QTest.qWait(200)
    save(desktop.window.grab(), 'verif')
    print('CAPTURE OK')


if __name__ == '__main__':
    main()
