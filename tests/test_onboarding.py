"""Tests for the board 7 onboarding policy: `core/onboarding.py`.

The policy is pure — no Qt, no config file, no store — so every path of the
four-step flow is driven here: the ladder, each step's decision, skip vs. done,
restoration, progress, and the summary that must read the record honestly.

R4 reorders the ladder: presence leads (the first decision a user makes),
then the microphone, then the optional voice verification, then the summary.
"""
import pytest

from core.onboarding import (DONE, MIC, PRESENCE, STEPS, VERIFY,
                             Onboarding, OnboardingError)


def test_the_ladder_is_four_steps_in_order():
    assert STEPS == (PRESENCE, MIC, VERIFY, DONE)
    assert len(STEPS) == 4


def test_start_begins_at_the_presence_step():
    flow = Onboarding.start()
    assert flow.current == PRESENCE
    assert flow.current_index == 0
    assert flow.total == 4
    assert not flow.is_complete
    assert flow.decided_count() == 0
    assert flow.progress() == (0, 4)


def test_presence_records_the_mode_and_advances():
    flow = Onboarding.start().answer("focus")
    assert flow.is_done(PRESENCE)
    assert flow.presence_mode == "focus"
    assert flow.current == MIC


def test_presence_rejects_a_non_string_decision():
    with pytest.raises(OnboardingError):
        Onboarding.start().answer(123)


def test_mic_allow_records_consent():
    # The presence step is a real decision, so answer it first; then allow.
    flow = Onboarding.start().answer("active")
    flow = flow.answer(True)          # allow the microphone
    assert flow.is_done(MIC)
    assert not flow.is_skipped(MIC)
    assert flow.current == VERIFY


def test_mic_deny_skips_without_recording_consent():
    flow = Onboarding.start().answer("active").answer(False)
    assert flow.is_skipped(MIC)
    assert not flow.is_done(MIC)
    assert flow.current == VERIFY


def test_mic_rejects_a_non_bool_decision():
    flow = Onboarding.start().answer("active")
    with pytest.raises(OnboardingError):
        flow.answer("yes")
    with pytest.raises(OnboardingError):
        flow.answer(None)


def test_verify_is_optional_and_skip_advances():
    flow = Onboarding.start().answer("active").answer(True).answer(False)
    assert flow.is_skipped(VERIFY)
    assert not flow.is_done(VERIFY)
    assert flow.current == DONE


def test_verify_attempt_records_done():
    flow = (Onboarding.start()
            .answer("active")
            .answer(True)
            .answer(True))
    assert flow.is_done(VERIFY)
    assert flow.current == DONE


def test_verify_rejects_a_non_bool_decision():
    flow = Onboarding.start().answer("active").answer(True)
    with pytest.raises(OnboardingError):
        flow.answer("now")


def test_done_completes_the_flow():
    flow = (Onboarding.start()
            .answer("active")
            .answer(True)
            .answer(False))
    assert flow.current == DONE
    assert not flow.is_complete
    flow = flow.answer("finish")
    assert flow.is_complete
    assert flow.decided_count() == 4
    assert flow.progress() == (4, 4)


def test_every_decision_yields_a_new_object():
    base = Onboarding.start()
    after = base.answer("active")
    assert after is not base
    assert base.current == PRESENCE          # the original is untouched
    assert after.current == MIC


def test_restore_recomputes_the_position_from_decisions():
    # Persisted as: presence + mic done, verify skipped — the flow should
    # resume at the step that is still open, not trust a stored index.
    flow = Onboarding.restore(
        done={PRESENCE, MIC},
        skipped={VERIFY},
        presence="focus",
    )
    assert flow.current == DONE
    assert flow.is_done(PRESENCE)
    assert flow.is_done(MIC)
    assert flow.is_skipped(VERIFY)


def test_restore_with_everything_decided_shows_the_summary():
    flow = Onboarding.restore(
        done={PRESENCE, MIC, VERIFY, DONE},
        skipped=set(),
        presence="quiet",
    )
    assert flow.is_complete
    assert flow.current == DONE


def test_restore_clamps_a_stale_index():
    # A stored index beyond the ladder cannot point outside it.
    flow = Onboarding.restore(done=set(), skipped=set(), current=99)
    assert flow.current == PRESENCE


def test_summary_states_consent_and_mode_honestly():
    flow = (Onboarding.start()
            .answer("focus")
            .answer(True)
            .answer(False)
            .answer("finish"))
    lines = flow.summary_lines()
    assert any("Microphone: consented" in line for line in lines)
    assert any("Presence mode: focus" in line for line in lines)
    assert any("Voice verification: skipped" in line for line in lines)
    assert any("4 of 4 steps done" in line for line in lines)


def test_summary_names_a_skipped_step_as_skipped():
    flow = (Onboarding.start()
            .answer("active")
            .answer(False)      # skip the microphone
            .answer(False)      # skip the optional verification
            .answer("finish"))
    lines = flow.summary_lines()
    assert any("Microphone: skipped" in line for line in lines)


def test_summary_reports_a_mode_never_chosen():
    # A flow where presence was never decided has no recorded mode.
    flow = Onboarding.restore(done={MIC, VERIFY, DONE}, skipped=set())
    lines = flow.summary_lines()
    assert any("Presence mode: not chosen" in line for line in lines)


def test_summary_counts_a_not_asked_step():
    # A fresh flow restored with nothing decided still reports the microphone
    # as not asked, because the summary reads the record rather than the screen.
    flow = Onboarding.restore()
    lines = flow.summary_lines()
    assert any("Microphone: not asked" in line for line in lines)


def test_progress_counts_done_and_skipped():
    flow = (Onboarding.start()
            .answer("active")
            .answer(False))     # presence done, mic skipped
    assert flow.progress() == (2, 4)
