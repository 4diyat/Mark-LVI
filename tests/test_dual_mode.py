"""The dual-mode desktop: gates, persistence and the shell-follow rule.

WHY WITHOUT QT
    `ui/dual_mode.py` owns the PRODUCT rules — when voice may open, what is
    saved, and how the surface follows the shell's flag. Those rules cost
    nothing to verify with a surface-shaped fake, and keeping them here means
    a Qt-less CI still catches a lie about readiness. The morph itself (real
    widgets) is covered by `tests/test_revision1_voice_mode_real_qt.py`.

THE CONTRACT
    * voice entry uses exactly the readiness gates the full-screen view has
      always used; every refusal says WHY, in the user's words;
    * chat is always available;
    * an explicit move saves the preference; a state-driven one does not;
    * a saved voice mode restores only once the gates pass, then never
      re-applies after an exit in the same session;
    * `follow_shell` keeps `surface._mode` and `shell._voice_mode_active`
      from ever disagreeing.
"""
from __future__ import annotations

import pytest

import memory.config_manager as cm
from ui import dual_mode


@pytest.fixture(autouse=True)
def indonesian():
    """The assertions read the user's words; the labels come from tr()."""
    from core import i18n
    i18n.reload()
    i18n.set_locale('id')
    yield
    i18n.set_locale('en')


class FakeShell:
    def __init__(self):
        self._state = 'INITIALISING'
        self.muted = False
        self._connected = None

    def get_session_connected(self):
        return self._connected


class FakeSurface:
    def __init__(self):
        self.shell = FakeShell()
        self._mode = 'chat'
        self.notes = []
        self.applied = []

    def apply_mode(self, mode):
        self.applied.append(mode)

    def show_feedback(self, text):
        self.notes.append(text)


def _ready(surface):
    surface.shell._state = 'LISTENING'


# ── the gates ────────────────────────────────────────────────────────────────

def test_entry_refuses_for_a_disconnected_session_and_says_so():
    surface = FakeSurface()
    surface.shell._connected = False
    surface.shell._state = 'LISTENING'
    assert not dual_mode.set_mode(surface, 'voice')
    assert surface._mode == 'chat' and surface.applied == []
    assert any('Sesi belum tersambung' in note for note in surface.notes)


def test_entry_refuses_a_muted_microphone_and_says_so():
    surface = FakeSurface()
    surface.shell._state = 'LISTENING'
    surface.shell.muted = True
    assert not dual_mode.set_mode(surface, 'voice')
    assert surface._mode == 'chat'
    assert any('dibisukan' in note for note in surface.notes)


def test_entry_refuses_a_state_that_is_not_a_live_voice_state():
    surface = FakeSurface()          # INITIALISING
    assert not dual_mode.set_mode(surface, 'voice')
    assert surface._mode == 'chat'
    assert any('belum siap' in note for note in surface.notes)


def test_entry_succeeds_when_the_gates_pass_and_flags_the_shell():
    surface = FakeSurface()
    _ready(surface)
    assert dual_mode.set_mode(surface, 'voice')
    assert surface._mode == 'voice' and surface.applied == ['voice']
    assert surface.shell._voice_mode_active is True
    assert surface.shell._voice_fullscreen is False, \
        'the morph must never open the full-screen window on its own'


def test_chat_is_always_available_and_clears_the_flags():
    surface = FakeSurface()
    _ready(surface)
    assert dual_mode.set_mode(surface, 'voice')
    assert dual_mode.set_mode(surface, 'chat')
    assert surface._mode == 'chat' and surface.applied == ['voice', 'chat']
    assert surface.shell._voice_mode_active is False
    assert surface.shell._voice_fullscreen is False


def test_an_unknown_mode_is_refused():
    surface = FakeSurface()
    assert not dual_mode.set_mode(surface, 'orbit')
    assert surface._mode == 'chat'


def test_toggling_returns_to_where_it_started():
    surface = FakeSurface()
    _ready(surface)
    assert dual_mode.toggle(surface) and surface._mode == 'voice'
    assert dual_mode.toggle(surface) and surface._mode == 'chat'


# ── persistence ──────────────────────────────────────────────────────────────

def test_only_explicit_moves_are_saved(monkeypatch):
    saved = []
    monkeypatch.setattr(cm, 'save_desktop_mode', lambda mode: saved.append(mode))
    surface = FakeSurface()
    _ready(surface)
    assert dual_mode.set_mode(surface, 'voice')             # explicit
    assert saved == ['voice']
    assert dual_mode.set_mode(surface, 'chat', save=False)  # state-driven
    assert saved == ['voice']


def test_the_config_round_trip_validates_the_mode(monkeypatch):
    seen = {}
    monkeypatch.setattr(cm, '_save_flag', lambda key, value: seen.update({key: value}))
    cm.save_desktop_mode('voice')
    assert seen['desktop_mode'] == 'voice'
    cm.save_desktop_mode('nonsense')
    assert seen['desktop_mode'] == 'chat'
    monkeypatch.setattr(cm, 'load_api_keys', lambda: {'desktop_mode': 'voice'})
    assert cm.get_desktop_mode() == 'voice'
    monkeypatch.setattr(cm, 'load_api_keys', lambda: {'desktop_mode': '???'})
    assert cm.get_desktop_mode() == 'chat'


# ── boot restore ─────────────────────────────────────────────────────────────

def test_a_saved_voice_mode_waits_for_readiness_then_applies_once(monkeypatch):
    monkeypatch.setattr(cm, 'get_desktop_mode', lambda: 'voice')
    monkeypatch.setattr(cm, 'save_desktop_mode', lambda mode: None)
    surface = FakeSurface()          # boots in INITIALISING
    dual_mode.restore(surface)
    assert surface._mode == 'chat' and surface._voice_mode_pending
    surface.shell._state = 'LISTENING'
    dual_mode.tick(surface)
    assert surface._mode == 'voice' and not surface._voice_mode_pending
    assert surface.shell._voice_mode_active is True


def test_a_pending_restore_stays_honest_while_muted(monkeypatch):
    monkeypatch.setattr(cm, 'get_desktop_mode', lambda: 'voice')
    surface = FakeSurface()
    surface.shell._state = 'LISTENING'
    surface.shell.muted = True
    dual_mode.restore(surface)
    assert surface._mode == 'chat' and surface._voice_mode_pending
    dual_mode.tick(surface)
    assert surface._mode == 'chat' and surface._voice_mode_pending


def test_a_saved_chat_mode_restores_nothing(monkeypatch):
    monkeypatch.setattr(cm, 'get_desktop_mode', lambda: 'chat')
    surface = FakeSurface()
    dual_mode.restore(surface)
    assert surface._mode == 'chat'
    assert not getattr(surface, '_voice_mode_pending', False)


# ── the shell is the one truth ───────────────────────────────────────────────

def test_follow_shell_pulls_the_surface_after_the_flag(monkeypatch):
    monkeypatch.setattr(cm, 'save_desktop_mode', lambda mode: None)
    surface = FakeSurface()
    _ready(surface)
    dual_mode.set_mode(surface, 'voice')
    surface.shell._voice_mode_active = False   # e.g. sleeping dropped the mode
    dual_mode.follow_shell(surface)
    assert surface._mode == 'chat'
    surface.shell._voice_mode_active = True    # e.g. the full-screen variant
    dual_mode.follow_shell(surface)
    assert surface._mode == 'voice'
