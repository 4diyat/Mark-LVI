"""Hand display: the three states the artboard draws, and the fade between them.

THE GENERATION-2 ARTBOARD THIS IMPLEMENTS (`design/redesign2`, artboard 3 —
"Status Tangan + Pengaturan") AGREED ON FOUR RULES:

    1. The hand appears ONLY while the camera sees it: fade in on entry, fade
       out for the configured window after it disappears, then the tile is
       clean.
    2. Three display levels: no hand (clean tile), hand detected (the thin
       skeleton), gesture active (the full skeleton, pinch lit). The ACTIVE
       state is the policy actually driving something — a held pinch — not
       merely a pinch frame.
    3. The style is a setting: full skeleton / cursor dot only / off. GESTURES
       KEEP WORKING IN ALL THREE — this is where the hand is DRAWN, not
       whether it is heard.
    4. The camera indicator is always visible while tracking runs (the tile
       and its privacy chip), even when the hand is not drawn.

WHY THE STATE IS PUBLISHED HERE AND NOT READ FROM WIDGETS
    The tray panel's pages read stores, not shells — the panel has no shell.
    The feed's pump (`hand_feed._pump_bridge`) is where every sample already
    crosses, so it publishes the live triple here; `live()` answers the last
    published truth with no Qt and no shell.
"""
from __future__ import annotations

import time

#: The artboard's three states, as data. 'off' is a tracking-off state, not
#: the style setting — the style lives in `memory.config_manager`.
NONE, DETECTED, ACTIVE = 'none', 'detected', 'active'

_LIVE = {'tracking': False, 'hand': False, 'pinch': False, 'at': 0.0}


# ── the live triple, published where the samples already cross ──────────────

def publish(tracking: bool, hand: bool, pinch: bool) -> None:
    """The feed's latest truth. Cheap; safe from any thread."""
    _LIVE.update(tracking=bool(tracking), hand=bool(hand), pinch=bool(pinch),
                 at=time.monotonic())


def live() -> dict:
    return dict(_LIVE)


def display_state(tracking: bool, hand: bool, pinch: bool) -> str:
    """Which of the artboard's three cards is lit right now.

    'Active' means the pinch is DOWN — a pinch frame that has not been held
    is a detected hand, not a working gesture. Tracking off is a card that is
    simply not lit; the page says so with the same three cards and none lit.
    """
    if not tracking:
        return NONE
    if pinch:
        return ACTIVE
    if hand:
        return DETECTED
    return NONE


# ── the fade, one question the painter asks ─────────────────────────────────

def fade_alpha(lost_at, now=None, fade_seconds=None) -> float:
    """1.0 while seen, then a linear ramp to 0.0 across the fade window.

    `lost_at` is `time.monotonic()` at the moment the hand left the frame
    (None while the hand is present). Pure so a test can drive the clock.
    """
    if lost_at is None:
        return 1.0
    try:
        lost = float(lost_at)
    except (TypeError, ValueError):
        return 0.0
    if lost != lost:  # NaN — a broken stamp is a gone hand, never a lit one
        return 0.0
    if fade_seconds is None:
        from memory.config_manager import get_hand_fade_seconds
        fade_seconds = get_hand_fade_seconds()
    fade = max(0.0, min(3.0, float(fade_seconds)))
    if fade <= 0.0:
        return 0.0
    now = time.monotonic() if now is None else float(now)
    elapsed = now - lost
    if elapsed != elapsed or elapsed <= 0.0:
        return 1.0
    return max(0.0, min(1.0, 1.0 - elapsed / fade))


def hand_alpha(overlay) -> float:
    """What the painter should draw the hand with, from the overlay itself."""
    if getattr(overlay, 'gestures_paused', False):
        return 0.0
    return fade_alpha(getattr(overlay, '_hand_lost_at', None))


def hand_style() -> str:
    """The saved style: 'skeleton' (full), 'dot' (cursor only), 'off'."""
    from memory.config_manager import get_hand_display_style
    return get_hand_display_style()


def hand_visible(overlay) -> bool:
    """Whether the painter draws the hand at all: style on, alpha over zero."""
    if hand_style() == 'off':
        return False
    return hand_alpha(overlay) > 0.0
