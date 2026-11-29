"""The shared navigation history, as pure policy.

`NavHistory` is the single answer to "where did I come from, and how do I go
back?" for BOTH surfaces (R5). It holds no Qt, so the stack rules are checked
here without a screen — the panel's widgets and the desktop sidebar are
expected to behave exactly like these.

WHAT THIS TEST DOES NOT COVER
    The widget that drives the stack. This checks the push/pop/truncate rules
    on a history object; that the panel's back button, the desktop sidebar and
    the more-list actually move this history and show the right page is the
    surface tests' job (`test_board_pages`, `test_desktop_navigation_real_qt`).
"""
import pytest

from core.panel_nav import NavHistory


def test_starts_at_the_root_with_no_back_path():
    nav = NavHistory("main")
    assert nav.current == "main"
    assert nav.stack == ()
    assert not nav.can_go_back()


def test_pushing_a_page_records_where_you_came_from():
    nav = NavHistory("main")
    assert nav.set_current("history") is True
    assert nav.current == "history"
    assert nav.stack == ("main",)
    assert nav.can_go_back()


def test_go_back_pops_to_the_previous_page():
    nav = NavHistory("main")
    nav.set_current("history")
    assert nav.go_back() is True
    assert nav.current == "main"
    assert nav.stack == ()
    assert not nav.can_go_back()


def test_back_at_the_root_refuses_to_move():
    nav = NavHistory("main")
    assert nav.go_back() is False
    assert nav.current == "main"


def test_revisiting_the_root_clears_the_stack():
    nav = NavHistory("main")
    nav.set_current("history")
    nav.set_current("main")
    assert nav.current == "main"
    assert nav.stack == ()


def test_revisiting_an_ancestor_truncates_its_former_child():
    # main → history → detail → history (ancestor) must not leave "detail"
    # on the back path — there is nowhere sane to return to.
    nav = NavHistory("main")
    nav.set_current("history")
    nav.set_current("detail")
    nav.set_current("history")
    assert nav.stack == ("main",)
    assert nav.go_back() is True
    assert nav.current == "main"


def test_a_chain_of_pages_backs_in_reverse_order():
    nav = NavHistory("main")
    for page in ("history", "detail", "privacy"):
        nav.set_current(page)
    assert nav.stack == ("main", "history", "detail")
    assert nav.go_back() and nav.current == "detail"
    assert nav.go_back() and nav.current == "history"
    assert nav.go_back() and nav.current == "main"
    assert not nav.can_go_back()


def test_revisiting_the_current_page_is_a_no_op():
    nav = NavHistory("main")
    nav.set_current("history")
    assert nav.set_current("history") is False
    assert nav.stack == ("main",)


def test_reset_returns_to_the_root_and_forgets_the_path():
    nav = NavHistory("main")
    nav.set_current("history")
    nav.set_current("detail")
    nav.reset()
    assert nav.current == "main"
    assert nav.stack == ()


def test_root_is_configurable_not_hard_coded():
    nav = NavHistory("home")
    nav.set_current("detail")
    nav.set_current("home")
    assert nav.current == "home"
    assert nav.stack == ()


@pytest.mark.parametrize("page", ["history", "detail", "privacy", "settings"])
def test_any_valid_page_can_be_pushed(page):
    nav = NavHistory("main")
    assert nav.set_current(page) is True
    assert nav.current == page
