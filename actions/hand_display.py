"""The hand-display adapter: between the settings page and the config store.

WHAT THIS DOES
    Reads the saved hand-display settings (`memory.config_manager`) for the
    page, and cycles them: style (skeleton / dot / off), pinch sensitivity
    (the ratio `core.workspace_gesture` measures with), and the fade window
    after a hand disappears. The cycles are the page's ONLY write path, so a
    failed write is reported rather than claimed.

WHY THE ADAPTER SHAPE
    Same split as `actions.gesture_binding`: the page decides nothing about
    what the values mean; the store owns the truth; the gesture side gets its
    cache reloaded here so the next camera frame measures with the saved
    ratio. Visual-only settings — the policy and the pointer bridge consume
    the same samples whatever the style is.
"""
from __future__ import annotations

from memory.config_manager import (
    HAND_DISPLAY_STYLES, HAND_PINCH_MODES,
    get_hand_display_style, get_hand_fade_seconds, get_hand_pinch_mode,
    save_hand_display_style, save_hand_fade_seconds, save_hand_pinch_mode,
)


def read_state() -> dict:
    """Everything the page paints, in one safe read."""
    return {
        'style': get_hand_display_style(),
        'mode': get_hand_pinch_mode(),
        'ratio': _ratio_of(get_hand_pinch_mode()),
        'fade': get_hand_fade_seconds(),
    }


def _ratio_of(mode: str) -> float:
    from memory.config_manager import HAND_PINCH_RATIOS
    return HAND_PINCH_RATIOS.get(mode, 0.38)


def cycle_style() -> str:
    """The next display style. Returns what was saved."""
    following = HAND_DISPLAY_STYLES[(HAND_DISPLAY_STYLES.index(get_hand_display_style()) + 1)
                                    % len(HAND_DISPLAY_STYLES)]
    save_hand_display_style(following)
    return following


def cycle_sensitivity() -> str:
    """The next pinch mode — and the measuring loop picks it up on the next frame."""
    following = HAND_PINCH_MODES[(HAND_PINCH_MODES.index(get_hand_pinch_mode()) + 1)
                                 % len(HAND_PINCH_MODES)]
    save_hand_pinch_mode(following)
    _reload_policy()
    return following


def cycle_fade() -> float:
    """The next fade window, stepping 0.5 → 1.0 → 2.0 → back to 0.5 seconds."""
    steps = (0.5, 1.0, 2.0)
    try:
        current = get_hand_fade_seconds()
    except Exception:  # noqa: BLE001
        current = 1.0
    following = next((step for step in steps if step > current + .001), steps[0])
    save_hand_fade_seconds(following)
    return following


def _reload_policy() -> None:
    try:
        from core.workspace_gesture import reload_sensitivity
        reload_sensitivity()
    except Exception as exc:  # noqa: BLE001 — a failed reload reads the old value
        print(f'[JARVIS] pinch sensitivity not reloaded — {type(exc).__name__}: {exc}')


def select_style(style: str) -> str:
    """Select one display style directly (the artboard's option list).

    Returns the saved style; an unknown name keeps the current one.
    """
    save_hand_display_style(style)
    return get_hand_display_style()


def select_sensitivity(mode: str) -> str:
    """Select one pinch mode directly (the artboard's Rendah–Tinggi stops).

    Returns the saved mode; the measuring loop picks it up on the next frame.
    """
    save_hand_pinch_mode(mode)
    _reload_policy()
    return get_hand_pinch_mode()
