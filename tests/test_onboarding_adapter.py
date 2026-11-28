"""Tests for the board 7 onboarding adapter: `actions/onboarding.py`.

The adapter is the only place the pure policy touches a store. The stores are
mocked: `pages_people.record_consent` and `presence_mode.set_mode` are patched
at their real module so the adapter's import path is exercised, while no real
config file or mode state is written. The verify step's voice gate is the one
store that does not exist yet (R18), so its attempts are asserted to fail
honestly until the surface is built.
"""
from core.onboarding import DONE, MIC, PRESENCE, VERIFY, Onboarding

from actions.onboarding import answer_step, run_onboarding


def test_presence_writes_the_mode(monkeypatch):
    calls = []
    monkeypatch.setattr("core.presence_mode.set_mode",
                        lambda mode: calls.append(mode) or True)
    flow = Onboarding.start()
    new_flow, ok = answer_step(flow, "focus")
    assert ok
    assert calls == ["focus"]
    assert new_flow.presence_mode == "focus"
    assert new_flow.current == MIC


def test_presence_unknown_mode_keeps_the_step_open(monkeypatch):
    monkeypatch.setattr("core.presence_mode.set_mode", lambda mode: False)
    flow = Onboarding.start()
    new_flow, ok = answer_step(flow, "nonsense")
    assert not ok
    assert new_flow.current == PRESENCE


def test_mic_allow_writes_consent_true(monkeypatch):
    calls = []
    monkeypatch.setattr("ui.pages_people.record_consent",
                        lambda allowed: calls.append(allowed) or True)
    flow = Onboarding.start().answer("active")
    new_flow, ok = answer_step(flow, True)
    assert ok
    assert calls == [True]
    assert new_flow.is_done(MIC)
    assert new_flow.current == VERIFY


def test_mic_deny_writes_consent_false(monkeypatch):
    calls = []
    monkeypatch.setattr("ui.pages_people.record_consent",
                        lambda allowed: calls.append(allowed) or True)
    flow = Onboarding.start().answer("active")
    new_flow, ok = answer_step(flow, False)
    assert ok
    assert calls == [False]
    assert new_flow.is_skipped(MIC)


def test_mic_failed_write_keeps_the_step_open(monkeypatch):
    monkeypatch.setattr("ui.pages_people.record_consent", lambda allowed: False)
    flow = Onboarding.start().answer("active")
    new_flow, ok = answer_step(flow, True)
    assert not ok
    # The returned flow is the pre-answer one: the step is still open.
    assert new_flow.current == MIC
    assert not new_flow.is_done(MIC)


def test_verify_skip_needs_no_store(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a skipped verify must not touch a store")
    monkeypatch.setattr("ui.pages_people.record_consent", boom)
    monkeypatch.setattr("core.presence_mode.set_mode", boom)
    flow = Onboarding.start().answer("active").answer(True)
    new_flow, ok = answer_step(flow, False)
    assert ok
    assert new_flow.is_skipped(VERIFY)
    assert new_flow.current == DONE


def test_verify_attempt_fails_honestly_until_the_surface_exists(monkeypatch):
    # The verification surface (R18) is not built, so a "verify now" cannot
    # complete: the adapter returns False and the step stays open, never
    # recording a verification that did not happen.
    flow = Onboarding.start().answer("active").answer(True)
    new_flow, ok = answer_step(flow, True)
    assert not ok
    assert new_flow.current == VERIFY
    assert not new_flow.is_done(VERIFY)


def test_done_advances_without_touching_a_store(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a navigation step must not touch a store")
    monkeypatch.setattr("ui.pages_people.record_consent", boom)
    monkeypatch.setattr("core.presence_mode.set_mode", boom)
    flow = (Onboarding.start()
            .answer("active")
            .answer(True)
            .answer(False))
    new_flow, ok = answer_step(flow, "finish")
    assert ok
    assert new_flow.is_complete


def test_run_onboarding_walks_every_step(monkeypatch):
    monkeypatch.setattr("ui.pages_people.record_consent", lambda allowed: True)
    monkeypatch.setattr("core.presence_mode.set_mode", lambda mode: True)
    flow = run_onboarding(
        Onboarding.start(),
        ["active", True, False, "finish"],
    )
    assert flow.is_complete
    assert flow.presence_mode == "active"


def test_run_onboarding_stops_at_a_failed_write(monkeypatch):
    monkeypatch.setattr("ui.pages_people.record_consent", lambda allowed: True)
    monkeypatch.setattr("core.presence_mode.set_mode", lambda mode: False)
    flow = run_onboarding(
        Onboarding.start(),
        ["active", True, False, "finish"],
    )
    # Stopped at presence: nothing is decided, presence is still open.
    assert flow.current == PRESENCE
    assert not flow.is_complete
