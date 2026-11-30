"""Capture board 30 (Status Tangan + Pengaturan) and the hand-display styles.

Run with QT_QPA_PLATFORM=offscreen. Application screenshots with synthetic
local data, no Live, no camera: the hand comes from a synthetic 21-landmark
ring. Config writes are patched out, and the read path is pointed at
in-memory values, so nothing touches the repository config.
"""
import math
import os
import sys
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
    cm.get_hand_display_style = lambda: 'skeleton'
    for name in ('save_hand_display_style', 'save_hand_pinch_mode',
                 'save_hand_fade_seconds', 'save_desktop_mode'):
        setattr(cm, name, lambda *a, **k: None)
    cm.get_desktop_mode = lambda: 'chat'

    from ui.shell import AmbientShell
    from ui.main_surface import open_main
    from ui.tray_panel_wiring import actions_for
    from ui.tray_panel import TrayPanel

    shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
    open_main(shell)

    # ── the panel's board-30 page ─────────────────────────────────────────
    panel = TrayPanel(actions_for(shell), app=app)
    assert panel.open() is True
    panel._call('page', 'hand')
    QTest.qWait(120)
    save(panel._window.grab(), 'hand-page')
    from ui import hand_display
    hand_display.publish(tracking=True, hand=True, pinch=True)
    panel.refresh()
    QTest.qWait(120)
    save(panel._window.grab(), 'hand-page-aktif')
    panel.close()

    # ── the overlay's hand styles, from one synthetic sample ──────────────
    from ui.voice_overlay import VoiceOverlay
    from ui import voice_wiring
    overlay = VoiceOverlay(on_close=lambda: None)
    assert overlay.start(active=False)
    shell._voice_overlay = overlay
    shell.set_state('LISTENING')
    assert voice_wiring.activate_voice_mode(shell)
    overlay.set_camera_available(True)
    overlay._gesture_points = tuple(
        (0.5 + 0.18 * math.cos(i * math.pi / 10), 0.5 + 0.18 * math.sin(i * math.pi / 10))
        for i in range(21))
    overlay.set_hand((0.5, 0.5, True))
    QTest.qWait(120)
    for style, name in (('skeleton', 'hand-skeleton'), ('dot', 'hand-dot'), ('off', 'hand-off')):
        cm.get_hand_display_style = lambda s=style: s
        overlay._refresh()
        QTest.qWait(60)
        save(overlay._window.grab().copy(40, 485, 250, 175), name)
    cm.get_hand_display_style = lambda: 'skeleton'
    voice_wiring.stop_voice_overlay(shell)


if __name__ == '__main__':
    main()
