"""Tests for the board 7 onboarding policy: `core/onboarding.py`.

The policy is pure — no Qt, no config file, no store — so every path of the
four-step flow is driven here: the ladder, each step's decision, skip vs. done,
restoration, progress, and the summary that must read the record honestly.

BOARD 20's RULING SETS THE LADDER: "1 Kunci · 2 Pilih mode · 3 Izin mikrofon ·
4 Selesai". The key step leads (nothing else works without it), the voice
verification is GONE from the ladder — it has its own enrollment surface, and
a step that could only be skipped was one the ladder drew falsely.
"""
import pytest

from core.onboarding import (DONE, KEY, MIC, PRESENCE, STEPS, VERIFY,
                             Onboarding, OnboardingError)


def test_the_ladder_is_four_steps_in_the_artboards_order():
    assert STEPS == (KEY, PRESENCE, MIC, DONE)
    assert len(STEPS) == 4


def test_verify_is_no_longer_a_step():
    # The verification surface exists as board 20's own card; a ladder step
    # that could only ever be skipped was a false drawing.
    assert VERIFY not in STEPS


def test_start_begins_at_the_key_step():
    flow = Onboarding.start()
    assert flow.current == KEY
    assert flow.current_index == 0
    assert flow.total == 4
    assert not flow.is_complete
    assert flow.decided_count() == 0
    assert flow.progress() == (0, 4)


def test_key_stored_records_done_and_advances():
    flow = Onboarding.start().answer(True)
    assert flow.is_done(KEY)
    assert not flow.is_skipped(KEY)
    assert flow.current == PRESENCE


def test_key_skip_marks_the_step_skipped():
    flow = Onboarding.start().answer(False)
    assert flow.is_skipped(KEY)
    assert not flow.is_done(KEY)
    assert flow.current == PRESENCE


def test_key_rejects_a_non_bool_decision():
    # The key TEXT never enters the policy — the adapter writes it straight to
    # the config file and answers True. A string here would smuggle a secret
    # into a UI object.
    with pytest.raises(OnboardingError):
        Onboarding.start().answer("sk-abc123")


def test_presence_records_the_mode_and_advances():
    flow = Onboarding.start().answer(True).answer("focus")
    assert flow.is_done(PRESENCE)
    assert flow.presence_mode == "focus"
    assert flow.current == MIC


def test_presence_rejects_a_non_string_decision():
    with pytest.raises(OnboardingError):
        Onboarding.start().answer(True).answer(123)


def test_mic_allow_records_consent():
    flow = Onboarding.start().answer(True).answer("active").answer(True)
    assert flow.is_done(MIC)
    assert not flow.is_skipped(MIC)
    assert flow.current == DONE


def test_mic_deny_skips_without_recording_consent():
    flow = Onboarding.start().answer(True).answer("active").answer(False)
    assert flow.is_skipped(MIC)
    assert not flow.is_done(MIC)
    assert flow.current == DONE


def test_mic_rejects_a_non_bool_decision():
    flow = Onboarding.start().answer(True).answer("active")
    with pytest.raises(OnboardingError):
        flow.answer("yes")
    with pytest.raises(OnboardingError):
        flow.answer(None)


def test_done_completes_the_flow():
    flow = (Onboarding.start()
            .answer(True)
            .answer("active")
            .answer(True))
    assert flow.current == DONE
    assert not flow.is_complete
    flow = flow.answer("finish")
    assert flow.is_complete
    assert flow.decided_count() == 4
    assert flow.progress() == (4, 4)


def test_every_decision_yields_a_new_object():
    base = Onboarding.start()
    after = base.answer(True)
    assert after is not base
    assert base.current == KEY              # the original is untouched
    assert after.current == PRESENCE


def test_restore_recomputes_the_position_from_decisions():
    # Persisted as: key + presence + mic done — the flow should resume at the
    # step that is still open, not trust a stored index.
    flow = Onboarding.restore(
        done={KEY, PRESENCE, MIC},
        skipped=set(),
        presence="focus",
    )
    assert flow.current == DONE
    assert flow.is_done(KEY)
    assert flow.is_done(PRESENCE)
    assert flow.is_done(MIC)


def test_restore_accepts_a_skipped_key():
    # A flow stored before the key step existed (or one the user skipped)
    # resumes at the first OPEN step, not at the top.
    flow = Onboarding.restore(done={PRESENCE, MIC}, skipped={KEY},
                              presence="focus")
    assert flow.current == DONE
    assert flow.is_skipped(KEY)


def test_restore_with_everything_decided_shows_the_summary():
    flow = Onboarding.restore(
        done={KEY, PRESENCE, MIC, DONE},
        skipped=set(),
        presence="quiet",
    )
    assert flow.is_complete
    assert flow.current == DONE


def test_restore_clamps_a_stale_index():
    # A stored index beyond the ladder cannot point outside it.
    flow = Onboarding.restore(done=set(), skipped=set(), current=99)
    assert flow.current == KEY


def test_summary_states_consent_and_mode_honestly():
    flow = (Onboarding.start()
            .answer(True)
            .answer("focus")
            .answer(True)
            .answer("finish"))
    lines = flow.summary_lines()
    assert any("API key: stored" in line for line in lines)
    assert any("Microphone: consented" in line for line in lines)
    assert any("Presence mode: focus" in line for line in lines)
    assert any("4 of 4 steps done" in line for line in lines)


def test_summary_names_a_skipped_step_as_skipped():
    flow = (Onboarding.start()
            .answer(False)      # skip the key
            .answer("active")
            .answer(False)      # skip the microphone
            .answer("finish"))
    lines = flow.summary_lines()
    assert any("API key: skipped" in line for line in lines)
    assert any("Microphone: skipped" in line for line in lines)


def test_summary_reports_a_mode_never_chosen():
    # A flow where presence was never decided has no recorded mode.
    flow = Onboarding.restore(done={KEY, MIC, DONE}, skipped=set())
    lines = flow.summary_lines()
    assert any("Presence mode: not chosen" in line for line in lines)


def test_summary_counts_a_not_asked_step():
    # A fresh flow restored with nothing decided still reports the microphone
    # as not asked, because the summary reads the record rather than the screen.
    flow = Onboarding.restore()
    lines = flow.summary_lines()
    assert any("API key: not asked" in line for line in lines)
    assert any("Microphone: not asked" in line for line in lines)


def test_progress_counts_done_and_skipped():
    # presence wants a string, so a bool there raises — the walk below is
    # key done + presence done, mic skipped: three of four.
    flow = (Onboarding.start()
            .answer(True)
            .answer("active")
            .answer(False))
    assert flow.progress() == (3, 4)
