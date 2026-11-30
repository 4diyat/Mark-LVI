"""Board 30's rules without Qt: the three states, the fade, and the knobs.

The page paints what this module publishes and the config stores; these tests
hold the contract the artboard agreed on:
    * the three states are the FEED's truth — a pinch is 'active' only while
      it holds, tracking off means no card is lit;
    * the fade decays over the saved window and stops — a frozen hand past
      its window would be a picture of a hand that is not there;
    * the style is visual only — 'off' hides the drawing, never the gesture;
    * the sensitivity knob really reaches the tracker's measurement.
"""
from __future__ import annotations

import pytest

import memory.config_manager as cm
from ui import hand_display


@pytest.fixture(autouse=True)
def indonesian():
    """The labels the page paints are asserted in the user's words."""
    from core import i18n
    i18n.reload()
    i18n.set_locale('id')
    yield
    i18n.set_locale('en')


@pytest.fixture(autouse=True)
def _fresh_live():
    hand_display._LIVE.update(tracking=False, hand=False, pinch=False, at=0.0)


# ── the three states ────────────────────────────────────────────────────────

def test_tracking_off_means_no_card_is_lit_even_with_a_pinch():
    assert hand_display.display_state(False, True, True) == hand_display.NONE


def test_a_detected_hand_without_a_held_pinch_is_not_active():
    assert hand_display.display_state(True, True, False) == hand_display.DETECTED


def test_only_a_held_pinch_lights_the_active_card():
    assert hand_display.display_state(True, True, True) == hand_display.ACTIVE
    assert hand_display.display_state(True, False, True) == hand_display.ACTIVE


def test_publish_then_live_round_trips_the_feed_truth():
    hand_display.publish(tracking=True, hand=True, pinch=False)
    live = hand_display.live()
    assert live['tracking'] and live['hand'] and not live['pinch']


# ── the fade ────────────────────────────────────────────────────────────────

def test_a_present_hand_draws_at_full_strength():
    assert hand_display.fade_alpha(None) == 1.0


def test_the_decay_ramps_across_the_saved_window(monkeypatch):
    monkeypatch.setattr(cm, 'get_hand_fade_seconds', lambda: 1.0)
    lost = 100.0
    assert hand_display.fade_alpha(lost, now=100.0) == 1.0
    assert hand_display.fade_alpha(lost, now=100.5) == pytest.approx(0.5)
    assert hand_display.fade_alpha(lost, now=101.5) == 0.0


def test_a_zero_window_is_an_instant_cut_and_nan_lost_is_gone():
    assert hand_display.fade_alpha(10.0, now=10.0, fade_seconds=0.0) == 0.0
    assert hand_display.fade_alpha(float('nan')) == 0.0


def test_the_window_is_clamped_to_three_seconds(monkeypatch):
    monkeypatch.setattr(cm, 'get_hand_fade_seconds', lambda: 99.0)
    assert hand_display.fade_alpha(10.0, now=13.0) == 0.0
    # The saved 99 s is capped at 3: at 2.9 s elapsed the hand is nearly gone.
    assert hand_display.fade_alpha(10.0, now=12.9) == pytest.approx(1 / 30)


def test_hand_alpha_reads_the_overlay_and_a_pause_cuts_now():
    import time

    class Overlay:
        gestures_paused = False
        _hand_lost_at = None

    assert hand_display.hand_alpha(Overlay()) == 1.0
    Overlay._hand_lost_at = time.monotonic()   # the fade runs on the real clock
    assert 0.0 < hand_display.hand_alpha(Overlay()) < 1.0
    Overlay.gestures_paused = True
    assert hand_display.hand_alpha(Overlay()) == 0.0


def test_style_off_hides_the_drawing_and_nothing_else(monkeypatch):
    monkeypatch.setattr(cm, 'get_hand_display_style', lambda: 'off')

    class Overlay:
        gestures_paused = False
        _hand_lost_at = None

    assert not hand_display.hand_visible(Overlay())
    monkeypatch.setattr(cm, 'get_hand_display_style', lambda: 'skeleton')
    assert hand_display.hand_visible(Overlay())


# ── the store: round-trips and cycles ───────────────────────────────────────

def test_config_round_trips_validate_the_values(monkeypatch):
    seen = {}
    monkeypatch.setattr(cm, '_save_flag', lambda k, v: seen.update({k: v}))
    cm.save_hand_display_style('dot')
    assert seen['hand_display_style'] == 'dot'
    cm.save_hand_display_style('spin')
    assert seen['hand_display_style'] == 'skeleton'
    cm.save_hand_pinch_mode('sensitive')
    assert seen['hand_pinch_mode'] == 'sensitive'
    cm.save_hand_pinch_mode('wild')
    assert seen['hand_pinch_mode'] == 'balanced'
    cm.save_hand_fade_seconds(0.5)
    assert seen['hand_fade_seconds'] == pytest.approx(0.5)
    cm.save_hand_fade_seconds(50)
    assert seen['hand_fade_seconds'] == 3.0
    cm.save_hand_fade_seconds('x')
    assert seen['hand_fade_seconds'] == 1.0


def test_the_adapter_cycles_and_reloads_the_policy(monkeypatch):
    """The adapter binds its config names at import time — patch THEM, and the
    saves land in the test's own dict, not in a config file."""
    from actions import hand_display as adapter
    from core import workspace_gesture

    values = {'style': 'skeleton', 'mode': 'balanced', 'fade': 1.0}
    monkeypatch.setattr(adapter, 'get_hand_display_style', lambda: values['style'])
    monkeypatch.setattr(adapter, 'save_hand_display_style',
                        lambda v: values.update(style=v))
    monkeypatch.setattr(adapter, 'get_hand_pinch_mode', lambda: values['mode'])
    monkeypatch.setattr(adapter, 'save_hand_pinch_mode',
                        lambda v: values.update(mode=v))
    monkeypatch.setattr(adapter, 'get_hand_fade_seconds', lambda: values['fade'])
    monkeypatch.setattr(adapter, 'save_hand_fade_seconds',
                        lambda v: values.update(fade=v))
    reloaded = []
    monkeypatch.setattr(workspace_gesture, 'reload_sensitivity', lambda: reloaded.append(1))

    assert adapter.cycle_style() == 'dot' and values['style'] == 'dot'
    assert adapter.cycle_sensitivity() == 'relaxed' and values['mode'] == 'relaxed'
    assert reloaded == [1], 'the tracker must re-read the ratio after a save'
    assert adapter.cycle_fade() == 2.0 and values['fade'] == 2.0
    assert adapter.cycle_fade() == 0.5 and values['fade'] == 0.5


def test_the_tracker_measures_with_the_saved_ratio(monkeypatch):
    from core import workspace_gesture

    workspace_gesture.reload_sensitivity()
    monkeypatch.setattr(cm, 'get_hand_pinch_ratio', lambda: 0.30)
    assert workspace_gesture.pinch_ratio() == pytest.approx(0.30)
    workspace_gesture.reload_sensitivity()
    monkeypatch.setattr(cm, 'get_hand_pinch_ratio', lambda: 0.38)
    assert workspace_gesture.pinch_ratio() == pytest.approx(0.38)
    workspace_gesture.reload_sensitivity()


# ── direct selection (the artboard-02 option list) ──────────────────────────

def test_the_style_list_selects_one_row_directly(monkeypatch):
    from actions import hand_display as adapter
    values = {'style': 'skeleton'}

    def _save(v):
        # The real save normalises; the fake must too, or the refusal below
        # would read back a value the store could never hold.
        values['style'] = v if v in ('skeleton', 'dot', 'off') else 'skeleton'

    monkeypatch.setattr(adapter, 'get_hand_display_style', lambda: values['style'])
    monkeypatch.setattr(adapter, 'save_hand_display_style', _save)
    assert adapter.select_style('dot') == 'dot' and values['style'] == 'dot'
    assert adapter.select_style('nonsense') == 'skeleton', \
        'an unknown id keeps the saved one — the page never claims a style the store refused'


def test_the_sensitivity_stops_select_directly_and_reload(monkeypatch):
    from actions import hand_display as adapter
    from core import workspace_gesture
    values = {'mode': 'balanced'}
    monkeypatch.setattr(adapter, 'get_hand_pinch_mode', lambda: values['mode'])
    monkeypatch.setattr(adapter, 'save_hand_pinch_mode',
                        lambda v: values.update(mode=v))
    reloaded = []
    monkeypatch.setattr(workspace_gesture, 'reload_sensitivity', lambda: reloaded.append(1))
    assert adapter.select_sensitivity('sensitive') == 'sensitive'
    assert values['mode'] == 'sensitive' and reloaded == [1]
