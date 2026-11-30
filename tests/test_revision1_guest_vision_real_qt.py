"""The gates the security page no longer shows stay enforced without it.

Board 04 (artboard-04) re-skinned the desktop security page: the gen-1
guest/vision chrome is gone from the page (not on the artboard), but the
GATES themselves live in their cores and must keep biting — a page removing
a switch must never un-enforce the rule behind it. (`test_revision1_security`
holds the page's own permission rows against the real gate.)
"""
import os
import subprocess
import sys

import pytest


def test_the_guest_and_vision_gates_stay_bitten_without_their_page_chrome(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    sys.exit(77)
from core import guest_mode, vision_access
from actions import screen_processor
from ui.shell import AmbientShell
from ui.main_surface import open_main
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell); shell._main_surface.workspace_button.click()
desktop = shell._desktop_workspace
desktop.navigate('security'); app.processEvents()
sec = desktop.security
# The artboard-04 page carries NO guest/vision controls — assert their absence.
for ghost in ('vision_checks', 'guest_button', 'guest_enabling', 'guest_card'):
    assert not hasattr(sec, ghost), ghost
# The gates themselves keep biting, through the cores the tray still reaches.
vision_access.set_allowed('camera', False)
try:
    screen_processor._capture_camera()
except PermissionError:
    pass
else:
    raise AssertionError('camera capture should be blocked')
vision_access.set_allowed('camera', True)
guest_mode.enable()
assert guest_mode.active() and guest_mode.storage_guard() is not None
guest_mode._reset_for_tests()
desktop.close(); shell._main_surface.close()
print('GATES OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
