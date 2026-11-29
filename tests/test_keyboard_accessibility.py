"""R20 — full keyboard navigation of the tray panel, proved without a display.

WHY THESE ASSERTIONS
    The R20 spec adds keyboard access to the panel: a tab order, accessible
    names on every control, Enter to activate, Esc to close. A keyboard that
    only works with a mouse is not accessibility; a tab order that skips a
    control or lands on a disabled one is a keyboard that lies. These tests
    drive the real `ui.tray_keyboard` against the real panel (built on the
    headless Qt stub) and the real `core.keyboard_nav` policy, so they prove
    the panel declares and applies the order rather than a mock of it.

    The pure traversal policy (which widget is next) is already covered by
    `test_keyboard_nav.py`; these cover the WIDGET side: names, the declared
    order, per-page ordering, and the two keys.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.qtstub import fresh_ui, restore_ui


@pytest.fixture()
def indonesian():
    from core import i18n

    i18n.reload()
    i18n.set_locale("id")
    yield
    i18n.set_locale("en")


@pytest.fixture()
def panel_module(indonesian):
    saved = fresh_ui()
    try:
        from ui import tray_panel, tray_keyboard

        yield tray_panel, tray_keyboard
    finally:
        restore_ui(saved)


def _key(name: str):
    """A fake keypress event carrying the named Qt key."""
    from PyQt6.QtCore import Qt

    key = getattr(Qt.Key, name)
    return SimpleNamespace(key=lambda: key, accept=lambda: None, ignore=lambda: None)


# ── every control is named ─────────────────────────────────────────────────

def test_every_button_has_an_accessible_name(panel_module):
    tray_panel, _kb = panel_module
    from core import undo

    undo.clear()
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    panel.refresh()
    unnamed = []
    for key, button in panel._buttons.items():
        if button.accessibleName():
            continue
        # The theme switch is icon-only; its name comes from its tooltip,
        # which is set at build time. A button with neither is unnamed.
        if button.toolTip():
            continue
        unnamed.append(key)
    assert unnamed == [], f"controls without an accessible name: {unnamed}"


def test_the_theme_switch_is_named_from_its_tooltip(panel_module):
    """The theme button is a letter mark, not a word — its name is the tooltip."""
    tray_panel, _kb = panel_module
    from core import undo

    undo.clear()
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    panel.refresh()
    theme = panel._buttons["theme"]
    assert theme.text() in ("A", "D", "L")          # the icon mark
    assert theme.accessibleName() == theme.toolTip()  # not the letter
    assert theme.accessibleName() != ""


def test_fields_are_named_from_their_placeholder(panel_module):
    tray_panel, _kb = panel_module
    from core import undo, history

    undo.clear()
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    assert panel.set_page("history")
    panel.refresh()
    field = panel._labels["search_field"]
    assert field.accessibleName() == "Cari percakapan hari ini…"


# ── the declared tab order ─────────────────────────────────────────────────

def test_tab_order_starts_with_the_shared_controls(panel_module):
    tray_panel, _kb = panel_module
    from core import undo

    undo.clear()
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    panel.refresh()
    order = panel._tab_order
    # The theme switch is first, then the three modes, then the five nav
    # segments — the shared header controls before any page-specific control.
    assert order[0] == "theme"
    assert order[1:4] == ["mode:active", "mode:focus", "mode:quiet"]
    assert "nav:orb" in order and "nav:settings" in order
    assert order.index("nav:orb") < order.index("nav:settings")


def test_tab_order_excludes_disabled_and_hidden_controls(panel_module):
    tray_panel, _kb = panel_module
    from core import undo

    undo.clear()
    # An empty undo stack: the undo buttons exist but are disabled, so they
    # must not be tab stops.
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    assert panel.set_page("history")
    panel.refresh()
    order = panel._tab_order
    assert "undo:0" not in order, "a disabled control must not be a tab stop"
    assert "clear" not in order, "clear is disabled on an empty stack"


def test_tab_order_changes_with_the_page(panel_module):
    """The focusable set follows which page is showing."""
    tray_panel, _kb = panel_module
    from core import undo

    undo.clear()
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    panel.refresh()
    main_order = list(panel._tab_order)
    # The history page's search field is not a tab stop on the main page.
    assert "search_field" not in main_order
    assert panel.set_page("history")
    panel.refresh()
    history_order = list(panel._tab_order)
    assert "search_field" in history_order
    # The quick actions of the main page are not on the history page.
    assert "quick:chat" not in history_order


def test_the_declared_order_matches_the_pure_policy(panel_module):
    """The panel's order is the policy's order over its live focusables."""
    tray_panel, kb = panel_module
    from core import undo
    from core.keyboard_nav import tab_order

    undo.clear()
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    panel.refresh()
    declared = panel._tab_order
    computed = [w.id for w in tab_order(kb.focusables(panel))]
    assert declared == computed


# ── the two keys ───────────────────────────────────────────────────────────

def test_escape_closes_the_panel(panel_module):
    tray_panel, kb = panel_module
    from core import undo

    undo.clear()
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    closed = []
    panel.close = lambda: closed.append(True)
    kb.handle_key(panel, _key("Key_Escape"))
    assert closed == [True]


def test_enter_activates_the_focused_button(panel_module):
    tray_panel, kb = panel_module
    from core import undo

    undo.clear()
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    panel.refresh()
    button = panel._buttons["nav:history"]
    pressed = []
    button.clicked.connect(lambda *_: pressed.append(True))
    # The window reports this button as focused.
    panel._window.focusWidget = lambda: button
    kb.handle_key(panel, _key("Key_Return"))
    assert pressed == [True], "Enter must activate the focused control"


def test_enter_ignores_a_non_button_focus(panel_module):
    tray_panel, kb = panel_module
    from core import undo

    undo.clear()
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    label = panel._labels["title"]
    panel._window.focusWidget = lambda: label
    ignored = []
    kb.handle_key(panel, _key("Key_Return"))
    # A non-button has no click(); the key is ignored, not crashed on.
    assert label.text()  # still intact
