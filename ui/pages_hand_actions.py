"""Board 30's panel actions — the hand-display cycles and their wording.

Split from `ui/pages_actions.py` by SUBJECT, the same way
`pages_memory_actions.py` was: the file sits exactly at its ceiling and these
three belong to the generation-2 hand page, not to the gen-1 boards. Each
cycle goes through `actions.hand_display` — the one write path — says what
changed in the user's words, and repaints the page from the store.
"""
from __future__ import annotations


def _say(shell, text: str) -> None:
    from ui.pages_actions import _say as say
    say(shell, text)


def _t(key: str, **fields) -> str:
    from ui.pages_actions import _t as translate
    return translate(key, **fields)


def _refresh_panel(shell) -> None:
    """The page repaints from the store it just changed."""
    panel = getattr(shell, "_panel", None)
    if panel is not None and callable(getattr(panel, "refresh", None)):
        panel.refresh()


def hand_style(shell) -> bool:
    """Skeleton → dot → off. Visual only — and the page says so."""
    from actions import hand_display as adapter

    following = adapter.cycle_style()
    _say(shell, _t("ui.page.hand.style_note", style=_t(f"ui.page.hand.style.{following}")))
    _refresh_panel(shell)
    return True


def hand_sensitivity(shell) -> bool:
    """The pinch threshold the tracker measures with, from the next frame."""
    from actions import hand_display as adapter

    following = adapter.cycle_sensitivity()
    _say(shell, _t("ui.page.hand.sens_note", mode=_t(f"ui.page.hand.sens.{following}")))
    _refresh_panel(shell)
    return True


def hand_fade(shell) -> bool:
    """How long the last hand lingers after leaving the frame."""
    from actions import hand_display as adapter

    following = adapter.cycle_fade()
    _say(shell, _t("ui.page.hand.fade_note", seconds=f"{following:g}"))
    _refresh_panel(shell)
    return True


def run(shell, key: str) -> bool:
    """The one `_call` dispatch for the page's three buttons."""
    actions = {"hd_style_btn": hand_style, "hd_sens_btn": hand_sensitivity,
               "hd_fade_btn": hand_fade}
    action = actions.get(str(key))
    if action is None:
        return False
    return action(shell)
