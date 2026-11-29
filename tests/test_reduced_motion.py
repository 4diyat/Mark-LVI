"""R22 — `reduced_motion` stops every decorative animation source.

The orb (HUD + voice overlay), the toast stack and the command bar are the
animated surfaces. With motion reduced the orb stops its timer and refuses new
levels, the voice overlay zeroes its audio, and the toast/command-bar surfaces
have no decorative animation to gate in the first place.
"""
from __future__ import annotations

from collections import deque

import pytest

from tests.qtstub import fresh_ui, restore_ui

_SAVED = None


@pytest.fixture(scope="module", autouse=True)
def _stub_qt_session():
    """The stub lives for THIS module's tests, not for the collection.

    THE STUB MUST NOT BE INSTALLED AT MODULE LEVEL. Collection imports this
    file before ANY test runs, so a stub installed there sits in sys.modules
    under every test file alphabetically earlier — core.avatar bound a stub
    QColor and numpy met None where a float should be, and eight avatar
    tests failed for something they never did. Same window, same fix as
    test_theme_contrast.
    """
    global _SAVED, OrbCore, audio, set_reduced_motion
    _SAVED = fresh_ui()
    from ui.hud_orb import OrbCore  # noqa: E402
    from ui.voice_orb import audio, set_reduced_motion  # noqa: E402
    globals().update(OrbCore=OrbCore, audio=audio,
                     set_reduced_motion=set_reduced_motion)
    yield
    restore_ui(_SAVED)


class _FakeTimer:
    def __init__(self):
        self.started = False
        self.stopped = False

    def start(self, _ms):
        self.started = True
        self.stopped = False

    def stop(self):
        self.stopped = True
        self.started = False


def _orb() -> OrbCore:
    orb = OrbCore.__new__(OrbCore)
    orb.timer = _FakeTimer()
    orb.level = 0.0
    orb.samples = deque([0.0] * 96, maxlen=96)
    orb.reduced_motion = False
    orb.update = lambda *a, **k: None
    return orb


def test_orb_reduced_motion_stops_timer_and_resets_level():
    orb = _orb()
    orb.timer.start(80)
    OrbCore.set_reduced_motion(orb, True)
    assert orb.timer.stopped
    assert orb.level == 0.0
    assert orb.reduced_motion is True


def test_orb_reduced_motion_off_restarts_timer():
    orb = _orb()
    OrbCore.set_reduced_motion(orb, True)
    OrbCore.set_reduced_motion(orb, False)
    assert orb.timer.started
    assert orb.reduced_motion is False


def test_orb_set_level_ignores_samples_when_reduced():
    orb = _orb()
    OrbCore.set_reduced_motion(orb, True)
    OrbCore.set_level(orb, 0.9)
    assert orb.level == 0.0  # no sample accepted


def test_voice_overlay_audio_zeroed_when_reduced():
    overlay = _FakeOverlay(active=True, reduced=True)
    audio(overlay, 0.8)
    assert overlay.audio_level == 0.0


def test_voice_overlay_audio_passes_through_when_not_reduced():
    overlay = _FakeOverlay(active=True, reduced=False)
    audio(overlay, 0.8)
    assert overlay.audio_level == 0.8


def test_voice_set_reduced_motion_propagates_to_orb():
    overlay = _FakeOverlay(active=True, reduced=False)
    set_reduced_motion(overlay, True)
    assert overlay.reduced is True
    assert overlay.orb.reduced_motion is True
    assert overlay.audio_level == 0.0


class _FakeOverlay:
    def __init__(self, active: bool, reduced: bool):
        self.active = active
        self._reduced_motion = reduced
        self._audio_level = 0.0
        self._last_voice_sample = 0.0
        self._voice_orb = _FakeOrb()

    def _refresh(self):
        pass

    @property
    def audio_level(self) -> float:
        return self._audio_level

    @property
    def orb(self):
        return self._voice_orb

    @property
    def reduced(self) -> bool:
        return self._reduced_motion


class _FakeOrb:
    def __init__(self):
        self.reduced_motion = False
        self.timer = _FakeTimer()

    def set_reduced_motion(self, reduced):
        self.reduced_motion = bool(reduced)

    def set_level(self, _value):
        pass


def test_toast_stack_has_no_decorative_animation():
    """Toast polls on one timer for expiry; there is no property animation."""
    from pathlib import Path
    import ui.toast_stack as toast
    src = Path(toast.__file__).read_text()
    assert "QPropertyAnimation" not in src
    assert "animate" not in src.lower()


def test_command_bar_has_no_animation_source():
    from pathlib import Path
    import ui.command_bar as bar
    src = Path(bar.__file__).read_text()
    assert "QPropertyAnimation" not in src
    assert "QTimer" not in src


def test_reduced_motion_flag_persists_in_config(isolated_config):
    from ui.pages_admin import MOTION_KEY, reduced_motion, set_reduced_motion
    assert reduced_motion() is False
    assert set_reduced_motion(True) is True
    assert reduced_motion() is True
    from memory.config_manager import load_api_keys
    assert load_api_keys().get(MOTION_KEY) is True
