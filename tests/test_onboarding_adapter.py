"""Tests for the board 7 onboarding adapter: `actions/onboarding.py`.

The adapter is the only place the pure policy touches a store. The stores are
mocked: `pages_people.record_consent` and `presence_mode.set_mode` are patched
at their real module so the adapter's import path is exercised, while no real
config file or mode state is written.

BOARD 20'S RULING SETS THE LADDER: key → presence → mic → done. The key step
records a fact, not a secret — the key text was already written by the UI's
field handler straight through `config_manager.save_api_keys`, so the adapter's
key answer must touch nothing and accept the decision. The old verify step is
gone from the ladder (its surface is board 20's own card), so there is nothing
left to fail honestly — the honest step is the one that no longer lies.
"""
from core.onboarding import DONE, KEY, MIC, PRESENCE, Onboarding

from actions.onboarding import answer_step, run_onboarding


def test_presence_writes_the_mode(monkeypatch):
    calls = []
    monkeypatch.setattr("core.presence_mode.set_mode",
                        lambda mode: calls.append(mode) or True)
    flow = Onboarding.start().answer(True)
    new_flow, ok = answer_step(flow, "focus")
    assert ok
    assert calls == ["focus"]
    assert new_flow.presence_mode == "focus"
    assert new_flow.current == MIC


def test_presence_unknown_mode_keeps_the_step_open(monkeypatch):
    monkeypatch.setattr("core.presence_mode.set_mode", lambda mode: False)
    flow = Onboarding.start().answer(True)
    new_flow, ok = answer_step(flow, "nonsense")
    assert not ok
    assert new_flow.current == PRESENCE


def test_key_records_the_fact_and_touches_no_store(monkeypatch):
    # The key TEXT never passes through here: the field handler wrote it to
    # the config file first. So the adapter must not read or write anything —
    # a secret smuggled through a flow object would be the leak the design
    # forbids — and the answer always succeeds.
    def boom(*a, **k):
        raise AssertionError("a key answer must not touch a store")
    monkeypatch.setattr("ui.pages_people.record_consent", boom)
    monkeypatch.setattr("core.presence_mode.set_mode", boom)
    flow = Onboarding.start()
    new_flow, ok = answer_step(flow, True)
    assert ok
    assert new_flow.is_done(KEY)
    assert new_flow.current == PRESENCE


def test_key_skip_records_skipped(monkeypatch):
    flow = Onboarding.start()
    new_flow, ok = answer_step(flow, False)
    assert ok
    assert new_flow.is_skipped(KEY)
    assert new_flow.current == PRESENCE


def test_mic_allow_writes_consent_true(monkeypatch):
    calls = []
    monkeypatch.setattr("ui.pages_people.record_consent",
                        lambda allowed: calls.append(allowed) or True)
    flow = Onboarding.start().answer(True).answer("active")
    new_flow, ok = answer_step(flow, True)
    assert ok
    assert calls == [True]
    assert new_flow.is_done(MIC)
    assert new_flow.current == DONE


def test_mic_deny_writes_consent_false(monkeypatch):
    calls = []
    monkeypatch.setattr("ui.pages_people.record_consent",
                        lambda allowed: calls.append(allowed) or True)
    flow = Onboarding.start().answer(True).answer("active")
    new_flow, ok = answer_step(flow, False)
    assert ok
    assert calls == [False]
    assert new_flow.is_skipped(MIC)


def test_mic_failed_write_keeps_the_step_open(monkeypatch):
    monkeypatch.setattr("ui.pages_people.record_consent", lambda allowed: False)
    flow = Onboarding.start().answer(True).answer("active")
    new_flow, ok = answer_step(flow, True)
    assert not ok
    # The returned flow is the pre-answer one: the step is still open.
    assert new_flow.current == MIC
    assert not new_flow.is_done(MIC)


def test_done_advances_without_touching_a_store(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a navigation step must not touch a store")
    monkeypatch.setattr("ui.pages_people.record_consent", boom)
    monkeypatch.setattr("core.presence_mode.set_mode", boom)
    flow = (Onboarding.start()
            .answer(True)
            .answer("active")
            .answer(True))
    new_flow, ok = answer_step(flow, "finish")
    assert ok
    assert new_flow.is_complete


def test_run_onboarding_walks_every_step(monkeypatch):
    monkeypatch.setattr("ui.pages_people.record_consent", lambda allowed: True)
    monkeypatch.setattr("core.presence_mode.set_mode", lambda mode: True)
    flow = run_onboarding(
        Onboarding.start(),
        [True, "active", True, "finish"],
    )
    assert flow.is_complete
    assert flow.presence_mode == "active"


def test_run_onboarding_stops_at_a_failed_write(monkeypatch):
    monkeypatch.setattr("ui.pages_people.record_consent", lambda allowed: True)
    monkeypatch.setattr("core.presence_mode.set_mode", lambda mode: False)
    flow = run_onboarding(
        Onboarding.start(),
        [True, "active", True, "finish"],
    )
    # Stopped at presence: the key was recorded, presence is still open.
    assert flow.current == PRESENCE
    assert flow.is_done(KEY)
    assert not flow.is_complete


def test_run_onboarding_with_a_skipped_key_reaches_the_end(monkeypatch):
    monkeypatch.setattr("ui.pages_people.record_consent", lambda allowed: True)
    monkeypatch.setattr("core.presence_mode.set_mode", lambda mode: True)
    flow = run_onboarding(
        Onboarding.start(),
        [False, "focus", False, "finish"],
    )
    assert flow.is_complete
    assert flow.is_skipped(KEY)
    assert flow.is_skipped(MIC)
