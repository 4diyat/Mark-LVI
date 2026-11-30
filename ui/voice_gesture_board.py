"""Board 21's gesture presentation: the legend of what each gesture DOES, and
the feedback card for what the policy just did.

THE ARTBOARD'S TWO CLAIMS, AND WHAT THE CODE OWES THEM
    * the three tiles ("Telapak — Gulir · Cubit — Klik · Kepal — Kembali") are
      a LEGEND, and a legend is only honest if it names what the tracker
      actually runs. `core.gesture_os`'s pointer policy runs exactly three
      bindings — open hand → cursor, pinch → click, two-finger pose → scroll.
      A fist does nothing in that policy and a rebinding table does not drive
      it (the map page says so), so the legend draws the policy's real
      vocabulary, not the drawing's aspirational one.
    * the feedback card ("Cubit → Klik pada tombol Kirim") names a TARGET the
      policy cannot know — the cursor acts wherever it is. So the card names
      the gesture and the DELIVERED action, which is what the bridge actually
      reported, and says nothing about a target it never saw.

The feedback is fed from `ui.hand_feed`, which hands every frame to the
bridge and gets an `Intent` back; only the discrete actions (click down/up,
a scroll step) are worth a line — the pointer moves every frame and would
make the card noise.
"""
from __future__ import annotations

from ui.hud_pages import tr

#: The policy's real bindings, gesture — action, in the artboard's tile order.
LEGEND = (("Cubit", "Klik"), ("Dua jari", "Gulir"), ("Telapak", "Kursor"))

#: Where the legend chips and the feedback line live, right of the control
#: tiles (`voice_paint.TILE_ROW_*` ends at x=800; the footnote owns y=700
#: only to x≈560).
LEGEND_X0, LEGEND_Y, LEGEND_W, LEGEND_H, LEGEND_PITCH = 812, 646, 118, 44, 124
FEEDBACK_AT = (812, 698, 428, 18)

_PRIVACY = 'Video tidak pernah disimpan atau dikirim'


def privacy_note() -> str:
    """The artboard's privacy chip, verbatim — true of the capture pipeline."""
    return _PRIVACY


def legend_pairs() -> tuple:
    """The legend as (gesture, action) pairs, from what the policy runs."""
    return LEGEND


def feedback_text(intent) -> str | None:
    """One line for a delivered action; None for anything not worth a line.

    `intent` is `core.gesture_os.Intent` — or None, because a test's fake
    bridge may return nothing. POINTER moves every frame; the card would be
    noise, so it stays silent for them.
    """
    from core.gesture_os import CLICK, SCROLL

    if intent is None:
        return None
    kind = str(getattr(intent, "action", "") or "")
    if kind == CLICK:
        return (tr("Cubit → klik turun", "Pinch → click down") if getattr(intent, "press", False)
                else tr("Cubit → klik naik", "Pinch → click up"))
    if kind == SCROLL:
        return tr("Dua jari → gulir", "Two fingers → scroll")
    return None


def install(shell) -> None:
    """The legend chips and the feedback line, on the overlay's window."""
    overlay = getattr(shell, "_voice_overlay", None)
    window = getattr(overlay, "_window", None)
    if window is None:
        return
    from PyQt6.QtWidgets import QLabel

    overlay._gesture_legend = []
    for index, (gesture, action) in enumerate(legend_pairs()):
        chip = QLabel(f"{gesture} — {action}", window)
        x = LEGEND_X0 + index * LEGEND_PITCH
        chip.setGeometry(x, LEGEND_Y, LEGEND_W, LEGEND_H)
        chip.setAlignment(_center())
        chip.setStyleSheet(_chip_style())
        chip.show()
        overlay._gesture_legend.append(chip)
    feedback = QLabel("", window)
    feedback.setGeometry(*FEEDBACK_AT)
    feedback.setStyleSheet('color:#8fb6d9; font-size:11px;')
    feedback.show()
    overlay._gesture_feedback = feedback


def report(shell, intent) -> None:
    """Surface one bridge intent as the feedback line. Never raises.

    Marshalled like every other background-thread hand-off: the audio and
    camera threads call `pump`, and a QLabel only answers on the Qt thread.
    A shell without a thread stamp (a test) runs inline.
    """
    text = feedback_text(intent)
    if text is None:
        return
    from ui.qt_thread import run_on_qt_thread

    run_on_qt_thread(getattr(shell, "_ui_thread_id", None),
                     lambda: _set_feedback(shell, text))


def clear(shell) -> None:
    """Tracking stopped: the last action is no longer the current one."""
    from ui.qt_thread import run_on_qt_thread

    run_on_qt_thread(getattr(shell, "_ui_thread_id", None),
                     lambda: _set_feedback(shell, ""))


def _set_feedback(shell, text: str) -> None:
    overlay = getattr(shell, "_voice_overlay", None)
    feedback = getattr(overlay, "_gesture_feedback", None)
    if feedback is not None:
        try:
            feedback.setText(str(text))
        except RuntimeError:                     # the window was torn down
            pass


def _center():
    from PyQt6.QtCore import Qt

    return (Qt.AlignmentFlag.AlignCenter)


def _chip_style() -> str:
    return ('QLabel { background:rgba(11,21,38,220); color:#cfe0f0;'
            'border:1px solid #1a2b47; border-radius:12px; font-size:11px; }')
