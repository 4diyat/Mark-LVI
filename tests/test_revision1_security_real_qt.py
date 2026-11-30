"""The security page's permission rows ARE the real action gate.

Board 04 (artboard-04) re-skinned the desktop security page: a row touch on
the Izin akses card writes `core.tool_permissions`, the audit log records the
change, and `core.action_gate` refuses while the level is disabled.
"""
import os
import subprocess
import sys

import pytest


def test_the_permission_row_touch_controls_the_real_gate(tmp_path):
    code = r'''
import sys
try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    sys.exit(77)
from core import action_gate, audit_log, tool_permissions
from ui.shell import AmbientShell
from ui.main_surface import open_main
app = QApplication([]); app.setQuitOnLastWindowClosed(False)
tool_permissions.reset()
audit_log.reset_shared()
shell = AmbientShell(face_path='', assistant_name='JARVIS', app=app)
assert open_main(shell); shell._main_surface.workspace_button.click()
desktop = shell._desktop_workspace
desktop.navigate('security'); app.processEvents()
sec = desktop.security
# A row touch disables the medium level on the REAL gate...
sec._toggle_permission('medium'); app.processEvents()
assert not tool_permissions.is_allowed('medium')
ran = []
verdict = action_gate.check('file_controller', lambda: ran.append(1), {'action': 'delete'})
assert not verdict.ran and 'disabled' in verdict.message and not ran
# ...and the change is recorded in the audit log the page displays.
entries = audit_log.shared().entries()
assert any(r['tool'] == 'tool_permission:medium' and r['outcome'] == 'changed'
           for r in entries), entries
sec._toggle_permission('medium'); app.processEvents()
assert tool_permissions.is_allowed('medium')
desktop.close(); shell._main_surface.close()
print('GATE OK')
'''
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM='offscreen', JARVIS_STATE_DIR=str(tmp_path))
    result = subprocess.run([sys.executable, '-c', code], env=env,
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 77:
        pytest.skip('PyQt6 or its system libraries are unavailable')
    assert result.returncode == 0, result.stdout + result.stderr
