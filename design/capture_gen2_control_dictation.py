"""Capture boards 03 & 06 (Pusat Kendali, Dikte) — the gen-2 pages.

Run with QT_QPA_PLATFORM=offscreen. The metrics are the REAL sampler's
numbers (pinned through the workspace's metric flow), the memory entries are
REAL store rows in a temp dir, and the dictation pad is fed through the REAL
conversation fan-out — no invented meeting, no smart-home row, no command
grammar that does not exist.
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
    cm.get_input_device = lambda: ''

    # ── the memory: the REAL store, in a temp dir ─────────────────────────
    import memory.memory_manager as memory
    memory.MEMORY_PATH = Path(os.environ['JARVIS_STATE_DIR']) / 'memory.json'
    memory.save_memory({
        'profil': {'nama': {'value': 'Nama pengguna adalah Adi',
                            'updated': '2026-11-29T08:00:00'}},
        'preferensi': {'bahasa': {'value': 'Berbahasa Indonesia',
                                  'updated': '2026-11-28T07:00:00'}},
        'pekerjaan': {'proyek': {'value': 'Mengerjakan proposal klien',
                                 'updated': '2026-11-24T09:30:00'}},
    })

    from ui.shell import AmbientShell
    from ui.main_surface import open_main
    shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
    open_main(shell)

    shell._main_surface.workspace_button.click()
    QTest.qWait(120)
    desktop = shell._desktop_workspace

    # ── board 03: the rings get the workspace's real push ─────────────────
    desktop.navigate('kendali')
    desktop._update_metrics(42.0, 68.0)
    QTest.qWait(400)          # the memory rows load off-thread
    save(desktop.window.grab(), 'kendali')

    # ── board 06: the pad receives REAL fan-out speech ────────────────────
    desktop.navigate('dikte')
    QTest.qWait(120)
    from ui.conversation_state import publish
    publish(shell, 'user', 'Halo tim, terima kasih atas revisi desainnya.')
    publish(shell, 'user', 'Mohon siapkan versi final untuk presentasi hari Jumat.')
    shell.get_session_connected = lambda: True
    desktop.dikte.refresh()
    desktop.dikte.wave.set_audio_level(0.55)
    QTest.qWait(120)
    save(desktop.window.grab(), 'dikte')
    print('CAPTURE OK')


if __name__ == '__main__':
    main()
