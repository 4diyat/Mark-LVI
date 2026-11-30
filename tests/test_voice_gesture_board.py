"""Board 21's gesture legend and action feedback: honest by construction.

The legend names what `core.gesture_os`'s pointer policy actually runs — not
the artboard's aspirational bindings (a fist does nothing in that policy, and
the rebinding table does not drive it; the map page says so). The feedback
line reports the bridge's real intents, and never invents a target the
policy cannot know.
"""
from types import SimpleNamespace

import pytest

from core.gesture_os import Intent


@pytest.fixture(autouse=True)
def indonesian():
    """The board's words are the artboard's Indonesian; pin the locale."""
    from core import i18n

    i18n.reload()
    i18n.set_locale("id")
    yield
    i18n.set_locale("en")


def test_legend_is_the_policys_real_vocabulary():
    from ui.voice_gesture_board import legend_pairs, privacy_note

    assert legend_pairs() == (("Cubit", "Klik"), ("Dua jari", "Gulir"),
                              ("Telapak", "Kursor"))
    assert privacy_note() == "Video tidak pernah disimpan atau dikirim"


def test_feedback_reports_only_delivered_discrete_actions():
    from ui.voice_gesture_board import feedback_text

    assert feedback_text(Intent(action="click", press=True)) == "Cubit → klik turun"
    assert feedback_text(Intent(action="click", press=False)) == "Cubit → klik naik"
    assert feedback_text(Intent(action="scroll", amount=3)) == "Dua jari → gulir"
    # POINTER fires every frame — the card would be noise.
    assert feedback_text(Intent(action="pointer", x=.4, y=.4)) is None
    # An empty intent (a reason, no action) is not a delivery.
    assert feedback_text(Intent(reason="the hand was lost")) is None
    # A test's fake bridge may return None; the card must survive it.
    assert feedback_text(None) is None


def test_report_updates_the_card_and_survives_a_missing_surface():
    from ui.voice_gesture_board import clear, report

    class Label:
        def __init__(self):
            self.text = ""

        def setText(self, value):
            self.text = value

    overlay = SimpleNamespace(_gesture_feedback=Label())
    shell = SimpleNamespace(_voice_overlay=overlay)   # no thread stamp: inline
    report(shell, Intent(action="click", press=True))
    assert overlay._gesture_feedback.text == "Cubit → klik turun"
    report(shell, Intent(action="scroll", amount=3))
    assert overlay._gesture_feedback.text == "Dua jari → gulir"
    report(shell, None)
    assert overlay._gesture_feedback.text == "Dua jari → gulir"
    clear(shell)
    assert overlay._gesture_feedback.text == ""
    # No overlay at all (headless boot) must be a no-op, never a raise.
    report(SimpleNamespace(), Intent(action="click", press=True))
    clear(SimpleNamespace())


def test_hand_feed_surfaces_bridge_intents_to_the_card(monkeypatch):
    """The bridge's real intent reaches the feedback through the feed's pump."""
    from ui import hand_feed

    class Controller:
        status = 'active'

        def sample(self):
            return ()

        def landmarks(self):
            return ()

    class Bridge:
        enabled = True

        def pump(self, sample, ctx):
            return Intent(action="scroll", amount=3)

    class Label:
        def __init__(self):
            self.text = ""

        def setText(self, value):
            self.text = value

    class Overlay:
        gestures_paused = False
        active = True

        def set_hand(self, hand):
            self.hand = hand

        def set_camera_available(self, value):
            self.camera = value

    overlay = Overlay()
    shell = SimpleNamespace(_voice_overlay=overlay)
    feed = hand_feed.HandFeed(shell, controller=Controller(), bridge=Bridge())
    # The card the wiring installs is found via the overlay attribute.
    card = Label()
    overlay._gesture_feedback = card
    feed.poll()
    assert card.text == "Dua jari → gulir"
    # A bridge that answers None (an older fake, a failure path) is harmless.
    class DeadBridge(Bridge):
        def pump(self, sample, ctx):
            return None
    feed._bridge = DeadBridge()
    feed.poll()
    assert card.text == "Dua jari → gulir"
