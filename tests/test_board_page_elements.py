"""R23 — one automatic "page vs board" sweep: every board page's key elements.

WHAT THIS CHECKS, PER BOARD PAGE IN THE REGISTRY
    1. The title is the page's OWN, resolved from the registry's title key —
       not the assistant's name and not a copy of another page's.
    2. The subtitle is drawn when the registry declares one, and the counted
       subtitles (memory, routines) read the STORE, not a literal.
    3. The page has an ACTION — a control parented to it that does something —
       OR is a declared read-only display page that says what it shows instead
       of drawing a dead, tempting control (the R17 rule).

WHAT THIS TEST DOES NOT COVER
    Rendered pixels. There is no Qt rasteriser here, so every assertion is about
    WIDGET TEXT and the registry's declared keys. The visual comparison across
    the three themes is the offscreen render in `test_board_pages_render_real_qt`,
    which needs real Qt and skips without it. A page that paints the right words
    in the wrong place, or the right place in the wrong colour, is not caught
    here.
"""
from __future__ import annotations

import pytest

from ui.page_registry import PAGE_KEYS

# Board pages that are DISPLAY-ONLY: they render facts and state their own
# nature; they have no action to wire, and drawing one would be a dead control.
# The test asserts they draw NO buttons, so they cannot quietly grow a fake one.
READ_ONLY_DISPLAY_PAGES = frozenset({"gestures", "brand"})


@pytest.fixture()
def indonesian():
    from core import i18n

    i18n.reload()
    i18n.set_locale("id")
    yield
    i18n.set_locale("en")


@pytest.fixture()
def panel_module(indonesian):
    from tests.qtstub import fresh_ui, restore_ui

    saved = fresh_ui()
    try:
        from ui import tray_paint, tray_panel

        yield tray_panel, tray_paint
    finally:
        restore_ui(saved)


def _page_buttons(panel, key: str):
    """The buttons parented to page `key` — its own controls, not the chrome.

    The panel's `_buttons` is one dict for every page (all pages are built at
    open), so a page's actions are identified by their parent widget, which is
    how Qt itself knows which page a button belongs to.
    """
    page = panel._pages[key]
    return [btn for btn in panel._buttons.values()
            if getattr(btn, "parentWidget", lambda: None)() is page]


@pytest.mark.parametrize("key", PAGE_KEYS)
def test_each_board_page_draws_its_own_title(panel_module, key):
    """The title is the registry's title key resolved — the page's own name."""
    tray_panel, tray_paint = panel_module
    from core.i18n import label
    from ui.tray_panel_model import PAGE_TITLES

    panel = tray_panel.TrayPanel({})
    panel.open()
    assert panel.set_page(key) is True
    tray_paint.paint(panel, panel.snapshot)

    title_key = PAGE_TITLES[key][0]
    title = panel._labels["title"].text().strip()
    assert title, f"{key}: drew no title"
    assert title == label(title_key), (
        f"{key}: title {title!r} != resolved {label(title_key)!r}")
    # The assistant's name is the panel's own title, not a board page's.
    assert title != "JARVIS", f"{key}: shows the assistant's name as its title"


@pytest.mark.parametrize("key", PAGE_KEYS)
def test_each_board_page_draws_its_declared_subtitle(panel_module, key):
    """A page with a subtitle key in the registry must draw a subtitle line."""
    tray_panel, tray_paint = panel_module
    from ui.tray_panel_model import PAGE_TITLES

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page(key)
    tray_paint.paint(panel, panel.snapshot)

    subtitle_key = PAGE_TITLES[key][1]
    if subtitle_key is None:
        pytest.skip(f"{key}: registry declares no subtitle")
    subtitle = panel._labels["subtitle"].text().strip()
    assert subtitle, f"{key}: declared subtitle {subtitle_key!r} drew nothing"


def test_counted_subtitles_read_the_store(panel_module, monkeypatch):
    """Memory and routines subtitles count the STORE, not a painted literal.

    A literal "12 hal" over a list of three is a page contradicting itself in
    its first two lines. Changing the store must change the subtitle.
    """
    tray_panel, tray_paint = panel_module
    panel = tray_panel.TrayPanel({})
    panel.open()

    def subtitle_for(key):
        panel.set_page(key)
        tray_paint.paint(panel, panel.snapshot)
        return panel._labels["subtitle"].text()

    # Seed the store with a known count through the page's own reader.
    from ui import pages_memory, pages_people

    monkeypatch.setattr(pages_memory, "count", lambda: 5, raising=False)
    monkeypatch.setattr(pages_people, "routines",
                        lambda: [{"on": True}] * 3, raising=False)
    memory_sub = subtitle_for("memory")
    routines_sub = subtitle_for("routines")

    # The number in the sentence is the store's count.
    assert "5" in memory_sub, f"memory subtitle {memory_sub!r} does not count the store"
    assert "3" in routines_sub, f"routines subtitle {routines_sub!r} does not count the store"

    # Change the count; the subtitle follows.
    monkeypatch.setattr(pages_memory, "count", lambda: 2, raising=False)
    monkeypatch.setattr(pages_people, "routines",
                        lambda: [{"on": True}], raising=False)
    assert "2" in subtitle_for("memory")
    assert "1" in subtitle_for("routines")


@pytest.mark.parametrize("key", PAGE_KEYS)
def test_each_board_page_has_an_action_or_is_read_only_display(panel_module, key):
    """A page either wires an action, or is a display page with no dead control.

    The R17 rule: a control that does nothing is worse than no control, because
    it promises an action the build does not have. So a page with actions must
    have at least one button parented to it; a declared read-only display page
    must have NONE (it states what it shows instead of faking an action).
    """
    tray_panel, tray_paint = panel_module
    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page(key)
    tray_paint.paint(panel, panel.snapshot)

    buttons = _page_buttons(panel, key)
    if key in READ_ONLY_DISPLAY_PAGES:
        assert not buttons, (
            f"{key} is a read-only display page but drew {len(buttons)} button(s)")
    else:
        assert buttons, f"{key}: no action control parented to the page"
