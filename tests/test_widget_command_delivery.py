"""A widget command that cannot be applied must not swallow the line.

`ui/widget_command` claims a parsed line so the session never sees it — on
the strength of `apply` actually handing it to the workspace. A workspace
that was never opened has no truth to change: `apply` prints its skip and
returns False, and both claim paths (`take`, `intercept`) must then give
the line BACK — the bar stays open and the session answers. Found by the
bug-hunt: "buka briefing" before the first workspace open returned True,
the bar dropped the line, and no surface answered at all.
"""
from types import SimpleNamespace

from ui import widget_command


def _shell_with_workspace():
    applied = []
    workspace = SimpleNamespace(
        owner=None,
        apply_widget_command=lambda action: applied.append(action))
    return SimpleNamespace(_desktop_workspace=workspace), applied


def _shell_without_workspace():
    return SimpleNamespace(_desktop_workspace=None)


def test_intercept_without_a_workspace_hands_the_line_to_the_session(monkeypatch):
    assert widget_command.intercept(_shell_without_workspace(),
                                    "buka briefing") is None


def test_intercept_with_a_workspace_still_claims():
    shell, applied = _shell_with_workspace()
    assert widget_command.intercept(shell, "buka briefing") is True
    assert applied == [("show", ("briefing",), ())]


def test_take_without_a_workspace_keeps_the_bar_open_and_returns_false():
    closed = []

    class Bar:
        def close(self):
            closed.append(True)

    assert widget_command.take(_shell_without_workspace(), Bar(),
                               "buka briefing") is False
    assert closed == []


def test_take_with_a_workspace_closes_the_bar_and_claims():
    closed = []

    class Bar:
        def close(self):
            closed.append(True)

    shell, applied = _shell_with_workspace()
    assert widget_command.take(shell, Bar(), "buka briefing") is True
    assert closed == [True]
    assert applied == [("show", ("briefing",), ())]


def test_ordinary_chat_is_never_claimed_even_without_a_workspace():
    assert widget_command.intercept(_shell_without_workspace(),
                                    "halo apa kabar") is None
    assert widget_command.take(_shell_without_workspace(), None,
                               "halo apa kabar") is False


def test_an_apply_that_reports_failure_is_not_claimed(monkeypatch):
    # The contract runs through apply's own return value, not a second
    # workspace check: whatever makes apply fail, the line must go back.
    shell, _applied = _shell_with_workspace()
    monkeypatch.setattr(widget_command, "apply", lambda shell, action: False)
    assert widget_command.intercept(shell, "buka briefing") is None
