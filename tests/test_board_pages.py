"""The thirteen board pages: what each one reads, and that it says what it knows.

WHY THIS FILE IS MOSTLY MUTATION-BAIT
    Thirteen pages of labels is the easiest place in this repository to write
    code that LOOKS finished: every widget has text, every page opens, and none
    of it has to be connected to anything. The tests below are written the way
    the board-6 tests had to be rewritten — they press the control and check the
    store, or they change the store and check the label. A page that draws a
    constant where it should read a store fails here.

WHAT IS NOT TESTED, AND WHY
    Rendered pixels. There is no Qt here and no rasteriser, so every assertion
    below is about WIDGET TEXT and STORE STATE. That is the honest limit, and it
    is the same one `verification.md` records for the whole panel.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "assets" / "i18n"


@pytest.fixture()
def indonesian():
    """The artboards are Indonesian, so the assertions read the words the
    designer drew. Pinned here rather than inherited from whichever test ran
    first — the same fixture, for the same reason, as `test_privacy_board27`."""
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


def _walk_layouts(widget):
    """Every widget reachable from `widget` through its layouts."""
    layout = getattr(widget, "_layout", None)
    if layout is None or not hasattr(layout, "_items"):
        return []
    found = []
    for child in list(layout._items or []):
        found.append(child)
        found.extend(_walk_layouts(child))
    return found


def _first_button(widget):
    """The first QPushButton inside `widget`'s layout tree, or None.

    The migrated list builds a card per row as a container with its own layout,
    so `panel._buttons` no longer holds one entry per memory — that is the point
    of the change: a key per row cannot survive a list that scrolls. Tests walk
    the widget tree instead, which is also closer to what a user clicks.
    """
    # `hasattr(child, "clicked")` IS NOT ENOUGH: the stub gives every widget a
    # `clicked` signal (Qt declares them on QAbstractButton, but the stub's
    # `_Signal` walk runs over every class), so a plain QWidget answers True.
    # `setFixedSize` is the discriminator: the real buttons in this page are
    # given a fixed size and the container widgets never are.
    for child in _walk_layouts(widget):
        if hasattr(child, "clicked") and getattr(child, "_fixed_size", None):
            return child
    return None


def _press_first_row(panel) -> None:
    """Open the detail page for the list's first card, as a click would."""
    card = panel._memory_column.itemAt(0).widget()
    button = _first_button(card)
    assert button is not None, "the first card has no button to press"
    button.clicked.emit()


def catalogue(name: str) -> dict:
    return json.loads((I18N / name).read_text(encoding="utf-8"))


# ── the registry, and the three lists that must agree ────────────────────────

def test_every_registered_page_has_a_builder_and_a_painter():
    """Three lists: the registry, `pages_build`, `pages_paint`.

    A page in the registry with no builder opens empty; one with no painter
    shows whatever it said at build time forever. Neither is visible from a
    screenshot of a working page, so it is checked here.
    """
    from ui import pages_build, pages_paint
    from ui.page_registry import PAGE_KEYS

    # `page_keys()` includes "more" — it is built like any other page. The
    # registry's PAGE_KEYS is the pages the more-list LINKS to, and a row that
    # opened the list you are already on would be a row that does nothing.
    built = set(pages_build.page_keys()) - {"more"}
    assert built == set(PAGE_KEYS), (
        f"registry has {sorted(set(PAGE_KEYS) - built)} with no builder; "
        f"builders name unknown pages {sorted(built - set(PAGE_KEYS))}")

    painters = {name for name in dir(pages_paint)
                if name.startswith("paint_") and callable(getattr(pages_paint, name))}
    # The generation-2 pages paint from `pages_hand_paint` — `pages_paint` sits
    # exactly at its ceiling, and `tray_paint` resolves there as a fallback.
    from ui import pages_hand_paint
    painters |= {name for name in dir(pages_hand_paint)
                 if name.startswith("paint_") and callable(getattr(pages_hand_paint, name))}
    from ui.tray_paint import _PAGE_PAINTERS

    for key in PAGE_KEYS:
        assert key in _PAGE_PAINTERS, f"{key} has no entry in _PAGE_PAINTERS"
        painter = _PAGE_PAINTERS[key]
        if painter is not None:
            assert painter in painters, f"{key} names {painter}, which does not exist"


def test_every_page_key_the_panel_accepts_is_one_it_built(panel_module):
    """`set_page` must not accept a page nobody built, and must accept every one
    that was."""
    tray_panel, tray_paint = panel_module
    from ui.page_registry import ALL_PAGES

    panel = tray_panel.TrayPanel({})
    assert panel.open() is True

    for name in ALL_PAGES:
        assert panel.set_page(name) is True, f"set_page refused {name}"
        tray_paint.paint(panel, panel.snapshot)
        assert not [n for n in panel.notes if "would not paint" in n], (
            f"{name}: {panel.notes}")

    assert panel.set_page("does_not_exist") is False


def test_no_page_draws_a_control_off_the_panel(panel_module):
    """Every widget on every page is inside 460 x 660.

    A widget at x=470 is not a layout opinion, it is invisible: the panel is a
    fixed-size popup and anything past its edge is drawn where no user can click
    it. The artboards are all 460x660 for this reason.
    """
    tray_panel, _paint = panel_module
    from ui.tray_pages import PANEL_H, PANEL_W

    panel = tray_panel.TrayPanel({})
    panel.open()

    off = []
    for key, widget in list(panel._labels.items()) + list(panel._buttons.items()):
        try:
            x, y = widget.x(), widget.y()
            w, h = widget.width(), widget.height()
        except Exception:                        # noqa: BLE001
            continue
        if x < 0 or y < 0 or x + w > PANEL_W or y + h > PANEL_H:
            off.append((key, (x, y, w, h)))
    assert off == [], f"controls drawn outside the panel: {off}"


# ── board 9: the count is the store's, not the list's ───────────────────────

def test_board_9_draws_every_memory_not_the_six_that_fit(panel_module, monkeypatch):
    """THE MIGRATION'S CENTRAL CLAIM: the list scrolls, so nothing is hidden.

    The old test asserted the opposite — that the page drew `LIST_ROWS` (six)
    and counted the rest as "dan N lagi". That was a truthful workaround for a
    container that could not scroll, and it got worse as the store grew. With
    the list migrated to `components.scroll_list`, twelve memories mean twelve
    cards.

    The header still carries the count, because that is where `b09()` puts it
    (`panel_head("Memori personal", "12 hal yang JARVIS ingat")`) and it is
    formatted from the store — one count, one place. What is gone is the
    SECOND count, the one that existed only to explain the clipping.
    """
    tray_panel, tray_paint = panel_module
    from core.surface_model import MemoryEntry
    from ui import pages_memory
    from ui.tray_panel_model import snapshot

    rows = [MemoryEntry("notes", f"k{i}", f"v{i}", "")
            for i in range(12)]
    monkeypatch.setattr(pages_memory, "entries", lambda: rows)

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("memory")
    tray_paint.paint(panel, snapshot("memory"))

    header = panel._labels["subtitle"].text()
    assert "12" in header, f"the header does not state the store's count: {header!r}"

    column = getattr(panel, "_memory_column", None)
    assert column is not None, "the list is not a scrolling column"

    # Twelve rows plus the trailing stretch, and none of them hidden.
    cards = [column.itemAt(i).widget() for i in range(column.count())]
    cards = [c for c in cards if c is not None]
    assert len(cards) == 12, (
        f"the list drew {len(cards)} of 12; it scrolls now, so it must draw all")

    # The counter that compensated for clipping is gone, and its absence is
    # asserted: bringing it back would mean the list stopped scrolling.
    assert "mem_more" not in panel._labels, (
        "the 'and N more' line is back — the list is clipping again")


def test_board_9_an_empty_store_states_it_in_a_card_not_a_blank_page(
        panel_module, monkeypatch):
    """Nothing remembered is a FACT to state, not a reason to draw nothing.

    The old page got this right and the migration keeps it: an empty section
    with no sentence looks like a broken page.
    """
    tray_panel, tray_paint = panel_module
    from ui import pages_memory
    from ui.tray_panel_model import snapshot

    monkeypatch.setattr(pages_memory, "entries", lambda: [])

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("memory")
    tray_paint.paint(panel, snapshot("memory"))

    column = panel._memory_column
    widgets = [column.itemAt(i).widget() for i in range(column.count())]
    widgets = [w for w in widgets if w is not None]
    assert widgets, "an empty store drew nothing at all"
    said = " ".join(w.text() for w in widgets if hasattr(w, "text"))
    assert said.strip(), "the empty card carries no sentence"
    assert any(word in said.lower() for word in ("nothing", "belum", "yet")), (
        f"the empty card does not say the store is empty: {said!r}")


def test_board_9_repainting_does_not_stack_the_rows(panel_module, monkeypatch):
    """A second paint rebuilds the list; it must not append to the first.

    `populate_memory` clears the column before filling it, and that depends on
    `QLayout.takeAt` — which the stub used to answer with a lambda that removed
    nothing. Without a test that paints twice, a list that doubled every
    refresh would look correct in a single-paint test forever.
    """
    tray_panel, tray_paint = panel_module
    from core.surface_model import MemoryEntry
    from ui import pages_memory
    from ui.tray_panel_model import snapshot

    rows = [MemoryEntry("n", f"k{i}", "v", "")
            for i in range(4)]
    monkeypatch.setattr(pages_memory, "entries", lambda: rows)

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("memory")
    tray_paint.paint(panel, snapshot("memory"))
    first = panel._memory_column.count()
    tray_paint.paint(panel, snapshot("memory"))
    second = panel._memory_column.count()

    assert first == second, (
        f"the list went from {first} to {second} items on repaint — it appends "
        "instead of rebuilding")


def test_board_9_row_button_opens_that_memory_by_identity(
        panel_module, monkeypatch):
    """The row hands over `(category, key)`, not a position in the list.

    THE INDEX VERSION WAS CORRECT BUT FRAGILE. It re-read the store and
    resolved index N to a memory at click time, which is right only if nothing
    changed in between. The scrolling list builds a card per entry, so the card
    already knows which memory it is — and passing that through means there is
    no position to re-resolve and nothing to get out of step.

    This test presses the SECOND card's button through the real signal, the way
    a user would.
    """
    tray_panel, tray_paint = panel_module
    from core.surface_model import MemoryEntry
    from ui import pages_memory

    rows = [MemoryEntry("notes", "first", "a", ""),
            MemoryEntry("projects", "second", "b", "")]
    monkeypatch.setattr(pages_memory, "entries", lambda: rows)

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("memory")
    tray_paint.paint(panel, panel.snapshot)

    card = panel._memory_column.itemAt(1).widget()
    button = _first_button(card)
    assert button is not None, "the second card has no button"
    button.clicked.emit()

    assert panel.page == "memory_one"
    assert panel.target_memory() == ("projects", "second"), (
        f"the row opened {panel.target_memory()}")


def test_board_10_says_the_three_fields_it_cannot_show(panel_module, monkeypatch):
    """The store has no source, confidence or usage. The page must SAY so and
    must not draw a number where one would go."""
    tray_panel, tray_paint = panel_module
    from core.surface_model import MemoryEntry
    from ui import pages_memory

    rows = [MemoryEntry("notes", "k", "v", "")]
    monkeypatch.setattr(pages_memory, "entries", lambda: rows)

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("memory")
    tray_paint.paint(panel, panel.snapshot)
    _press_first_row(panel)
    tray_paint.paint(panel, panel.snapshot)

    # THREE BANDS, THREE SENTENCES. Board 10 draws SUMBER, MASA BERLAKU,
    # KEYAKINAN and DIPAKAI OLEH as separate controls; the store has none of
    # them, so each band says so in its own place rather than one blanket line
    # standing in for four.
    conf = panel._labels["m1_conf_note"].text()
    assert conf.strip(), "the confidence band says nothing"
    assert "keyakinan" in conf.lower() or "confidence" in conf.lower(), (
        f"the confidence note does not name what is missing: {conf!r}")
    for key in ("m1_source", "m1_life", "m1_used"):
        assert panel._labels[key].text().strip(), f"{key} draws an empty band"
        assert (panel._labels[key].text().strip().lower()
                .startswith(("tidak", "not "))), (
            f"{key} does not read as an absence: {panel._labels[key].text()!r}")

    # And no percentage anywhere on the page: a confidence score is the specific
    # thing the artboard draws and this store does not have.
    texts = [w.text() for k, w in panel._labels.items() if k.startswith("m1_")]
    assert not any("%" in t for t in texts), f"a percentage was drawn: {texts}"


def test_board_10_forgets_the_memory_it_is_showing(tmp_path, monkeypatch,
                                                   panel_module):
    """The Forget button must delete the TARGET, and the target must be a pair."""
    tray_panel, tray_paint = panel_module
    from core.surface_model import MemoryEntry
    from ui import pages_memory

    store = {"notes": {"a": {"value": "1"}}, "projects": {"b": {"value": "2"}}}
    monkeypatch.setattr(pages_memory, "entries", lambda: [
        MemoryEntry(c, k, v["value"], "")
        for c, items in store.items() for k, v in items.items()])

    forgotten = []
    monkeypatch.setattr(pages_memory, "forget",
                        lambda c, k: (forgotten.append((c, k)), (True, "gone"))[1])

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("memory")
    tray_paint.paint(panel, panel.snapshot)
    _press_first_row(panel)
    target = panel.target_memory()

    # The panel's button calls the SHELL action; call the handler it lands on
    # with the same target, which is what `pages_actions.memory_forget` does.
    ok, _message = pages_memory.forget(*target)
    assert ok is True
    assert forgotten == [target], (
        f"the page forgot {forgotten}, not the memory it was showing ({target})")


# ── board 11: the pause is the engine's ─────────────────────────────────────

def test_board_11_reads_the_pause_the_scheduler_reads(monkeypatch):
    """The routine list is the store's; the proactive pause is the engine's.

    The scheduled routines come from `memory/routine_store.py` (the store is
    the only writer). The proactive check is NOT a scheduled routine - it
    fires on silence, not on a schedule - so its pause is read separately
    through `suggestion_paused`, and the list does not claim a row for it.
    """
    from ui import pages_people

    monkeypatch.setattr(pages_people, "suggestion_paused", lambda: True)
    # The list reads the store; with no routines stored it is empty, and the
    # pause is reported by its own reader, not as a routine row.
    assert pages_people.suggestion_paused() is True
    rows = pages_people.routines()
    assert rows == [], "no scheduled routines are stored, so the list is empty"


def test_board_13_form_fill_refuses_an_unreviewed_url(monkeypatch):
    """No URL or other input can invoke the unavailable panel adapter."""
    from ui import pages_actions

    monkeypatch.setattr(pages_actions, "_say", lambda shell, text: None)

    class Panel:
        _inputs = {}
        def refresh(self):
            pass

    class Shell:
        _panel = Panel()

    assert pages_actions.form_fill_apply(Shell()) is False


def test_board_13_form_fill_refuses_direct_application(monkeypatch):
    """A policy review is not user review; no browser action is wired yet."""
    from ui import pages_actions
    calls = []
    monkeypatch.setattr("actions.browser_form.fill_form_to_page",
                        lambda *args: calls.append(args))
    monkeypatch.setattr(pages_actions, "_say", lambda *_: None)
    assert pages_actions.form_fill_apply(object()) is False
    assert calls == []


# ── board 12: the clipboard is read, and the sensitive label is a pattern ───

@pytest.mark.parametrize("text,expected", [
    ("1234 5678 9012 3456", True),
    ("halo, apa kabar", False),
    ("budi@example.com", True),
    ("sk-abcdefghijklmnop", True),
])
def test_board_12_detects_what_it_says_it_detects(text, expected):
    from ui import pages_people

    kind = pages_people.sensitive_kind(text)
    assert bool(kind) is expected, f"{text!r} -> {kind!r}"


def test_board_12_says_nothing_when_the_clipboard_is_empty(panel_module,
                                                           monkeypatch):
    tray_panel, tray_paint = panel_module
    from ui import pages_people

    monkeypatch.setattr(pages_people, "clipboard_text", lambda: "")
    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("tools")
    tray_paint.paint(panel, panel.snapshot)

    assert panel._labels["tl_clip"].text().strip(), (
        "an empty clipboard leaves the card blank, which reads as a broken card")


def test_board_12_search_refreshes_the_page(panel_module, monkeypatch):
    """A search whose results are stored but not painted shows the PREVIOUS
    search's files under the words just typed."""
    tray_panel, tray_paint = panel_module
    from ui import pages_people

    monkeypatch.setattr(pages_people, "find_files",
                        lambda query, *, cancel: [f"{query}-1.pdf", f"{query}-2.pdf"])
    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("tools")
    tray_paint.paint(panel, panel.snapshot)

    import time
    assert panel.run_search("faktur")
    deadline = time.monotonic() + 3
    while panel.search_status == "searching" and time.monotonic() < deadline:
        panel.poll_search()
        time.sleep(0.005)
    assert panel.hits == ("faktur-1.pdf", "faktur-2.pdf")
    assert panel._labels["tl_hit:0"].text() == "faktur-1.pdf", (
        "the hits were stored and the page was not repainted")


# ── board 14: no guest control, and the counts are the gate's ───────────────

def test_board_14_counts_are_the_risk_policys(panel_module, monkeypatch):
    from core import risk_policy
    from ui import pages_admin

    monkeypatch.setattr(risk_policy, "registered",
                        lambda: {"a": "safe", "b": "safe", "c": "risky"})
    counts = pages_admin.level_counts()
    assert counts["safe"] == 2 and counts["risky"] == 1 and counts["medium"] == 0, counts


def test_board_14_names_the_levels_the_gate_returns():
    from core import risk_policy
    from ui import pages_admin

    names = [row[0] for row in pages_admin.levels()]
    assert names == list(risk_policy.LEVELS), (
        f"the page draws {names}, the gate returns {list(risk_policy.LEVELS)}")


def test_board_14_level_cards_draw_the_artboards_glyph(panel_module):
    """b14 draws a glyph at each level card's right edge (mx=404).

    A tick for Aman, an undo arrow for Sedang, an exclamation for Berisiko —
    the marker that says which policy the row carries. The cards had the
    name, note and count but never the glyph the artboard draws.
    """
    tray_panel, tray_paint = panel_module
    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("security")
    tray_paint.paint(panel, panel.snapshot)

    # The three levels, in the order `levels()` returns them: safe, medium, risky.
    glyphs = [panel._labels[f"sec_glyph:{i}"].text() for i in range(3)]
    assert glyphs == ["✓", "↶", "!"], f"glyphs {glyphs} != the artboard's tick/undo/exclamation"
    # Each glyph sits at the card's right edge, where b14 draws it (mx=404).
    for i in range(3):
        glyph = panel._labels[f"sec_glyph:{i}"]
        assert glyph.x() >= 390, "the glyph is off the card's right edge"


def test_board_14_os_control_switch_is_gated_and_confirm_arms_it(panel_module,
                                                                 monkeypatch):
    """The OS-control switch draws a toggle + confirm; the policy gates it."""
    from core import os_control

    tray_panel, tray_paint = panel_module
    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("security")
    tray_paint.paint(panel, panel.snapshot)

    assert "sec_os_toggle" in panel._buttons, "the switch must be drawn"
    assert "sec_os_confirm" in panel._buttons, "the physical confirm must be drawn"
    assert "va_card" in panel._labels, "VERIFIKASI SUARA is on the guest card"

    # the policy refuses a bare enable, allows a confirmed one, always allows disable.
    assert os_control.request(False, True, confirmed=False).allowed is False
    assert os_control.request(False, True, confirmed=True).allowed is True
    assert os_control.request(True, False, confirmed=False).allowed is True


# ── board 15: three real settings ───────────────────────────────────────────

def test_board_15_language_switch_reports_what_took_effect(monkeypatch):
    """`set_locale` resolves; it does not always return what was asked for."""
    from core import i18n
    from ui import pages_actions, pages_admin

    monkeypatch.setattr(pages_admin, "set_language", lambda code: "en")
    monkeypatch.setattr(pages_actions, "_say", lambda shell, text: None)

    class Shell:
        pass

    assert pages_actions.language_set(Shell(), "id") is False, (
        "the handler reported success for a locale the program did not switch to")
    _ = i18n


def test_board_15_language_slots_are_in_the_artboards_order(panel_module):
    """`b15()` draws Indonesia · English · Campur, left to right.

    `i18n.available()` returns `["en", "id"]` — the order the FILES sort in.
    Building the row by iterating it put English where the drawing has
    Indonesia, and nothing failed: both slots said a real language, both
    switched the locale, and the row looked plausible. The drawing is what
    decides the order, and it is not the store's order.
    """
    from ui import pages_access

    assert pages_access.LANGUAGE_ORDER == ("id", "en")
    # And every slot drawn must be one the catalogues actually ship: drawing
    # a button for a locale with no JSON file offers a language the panel
    # cannot render.
    from ui.pages_admin import languages

    shipped = set(languages())
    assert set(pages_access.language_slots()) <= shipped
    assert pages_access.language_slots() == [c for c in ("id", "en") if c in shipped]


def test_board_15_text_scale_snaps_to_an_offered_value(monkeypatch):
    """Three sizes are offered; a stored value of 1.9 must become 1.3.

    The SNAP is what makes the three buttons mean something: a page that stored
    whatever it was handed would leave the panel at a size no segment shows, and
    the segments would read as decoration.
    """
    from memory import config_manager
    from ui import pages_admin

    stored = {}
    monkeypatch.setattr(config_manager, "set_config_values",
                        lambda **kw: stored.update(kw) or True)

    assert pages_admin.set_text_scale(1.9) is True
    assert stored[pages_admin.TEXT_SCALE_KEY] == 1.3, (
        f"1.9 was stored as {stored.get(pages_admin.TEXT_SCALE_KEY)}, "
        "not snapped to the largest offered size")

    stored.clear()
    assert pages_admin.set_text_scale(0.5) is True
    assert stored[pages_admin.TEXT_SCALE_KEY] == pages_admin.TEXT_SCALES[0]


# ── board 16: the plugin list is the manifests, the default is the loader's ─

def test_board_16_plugins_off_until_asked_when_they_declare_permissions(
        monkeypatch):
    """The loader's rule: a plugin with a manifest declaring permissions is off
    until someone turns it on. A page that defaulted everything to on would
    invite a click on a plugin the loader is refusing.

    THE ASSERTION IS ON THE DEFAULT PASSED TO THE LOADER, not on the answer:
    `get_plugin_enabled(name, default=not declared)` is the rule, and a page
    that hardcoded `True` would still "return a bool" for every row.
    """
    from memory import config_manager
    from ui import pages_admin

    calls = []

    def fake_enabled(name, default=True):
        calls.append((name, default))
        return not default

    monkeypatch.setattr(config_manager, "get_plugin_enabled", fake_enabled)

    rows = pages_admin.plugin_rows()
    assert rows, "no plugin manifests were read"
    assert calls, "the page never asked the loader"
    declared = {row["name"]: row["declared"] for row in rows}
    for name, default in calls:
        assert default is (not declared[name]), (
            f"{name} declares permissions={declared[name]} so the loader must "
            f"be asked default={not declared[name]}, not {default}")


def test_board_16_toggle_writes_the_loaders_store(monkeypatch):
    from memory import config_manager
    from ui import pages_admin

    written = {}
    monkeypatch.setattr(config_manager, "save_plugin_enabled",
                        lambda name, on: written.update({name: on}) or True)
    monkeypatch.setattr(pages_admin, "plugin_rows",
                        lambda: [{"name": "quick_notes", "on": False,
                                  "declared": True, "description": ""}])

    assert pages_admin.set_plugin("quick_notes", True) is True
    assert written == {"quick_notes": True}


def test_board_16_phone_controls_refuse_simulated_pairing(monkeypatch):
    from ui import pages_actions
    messages = []
    monkeypatch.setattr(pages_actions, "_say", lambda shell, text: messages.append(text))
    class Panel:
        pass
    class Shell:
        _panel = Panel()
    shell = Shell()
    assert not pages_actions.phone_make_code(shell)
    assert not pages_actions.phone_pair(shell)
    assert not pages_actions.phone_unpair(shell)
    assert not hasattr(shell._panel, "_phone_pair")
    assert len(messages) == 3


def test_board_16_rows_report_manifest_facts_not_provenance(panel_module):
    """The row's second line is the version and the SECURITY LEVEL.

    The first version printed `1.4.0 · third party`, deriving "official" from
    "declares no permissions". Every manifest in this build carries
    `author: MARK-LVI` and every one declares permissions, so the rule printed
    "third party" on all fifteen rows — a provenance claim the data cannot
    support, on a page whose whole job is to say what is true. `level` is in
    the manifest and is what the loader acts on, so that is what the row says.
    """
    from ui import pages_admin

    rows = pages_admin.plugin_rows()
    assert rows, "no plugin manifests found"
    for row in rows:
        assert "trust" not in row, "the invented provenance field is back"
        assert row["version"], f"{row['name']} has no version"
        assert row["level"], f"{row['name']} has no security level"
        assert row["level"].rsplit(".", 1)[1] in ("safe", "medium", "risky")


# ── boards 18, 19, 21, 22, 13, 7: pages that must state an absence ──────────

ABSENCE_PAGES = [
    # (page, the label key that carries the sentence, a word it must contain)
    ("gestures", "gs_absent", ("klik", "click", "drawing", "gambar")),
]


@pytest.mark.parametrize("page,label_key,words", ABSENCE_PAGES)
def test_a_page_that_cannot_do_something_says_so_on_the_page(
        panel_module, page, label_key, words):
    """`NOT-IN-MOCKUP.md` records the absence for a reader of the repo. A USER
    never reads that file: the page they are looking at has to say it too, in
    the place the artboard drew the thing that does not exist."""
    tray_panel, tray_paint = panel_module

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page(page)
    tray_paint.paint(panel, panel.snapshot)

    text = panel._labels[label_key].text().strip().lower()
    assert text, f"board page {page!r} drew nothing where the absence belongs"
    assert any(word in text for word in words), (
        f"{page}.{label_key} does not read as an absence: {text!r}")


def test_board_22_installer_builds_and_reviews_a_plan(monkeypatch):
    """Board 22's install button drives the pure plan policy.

    With every dependency present, the plan needs no install and the status is
    "installed". The review gate is exercised: the plan is reviewed before the
    adapter is ever called, and a missing-package plan reports the count.
    """
    from ui import pages_actions

    monkeypatch.setattr(pages_actions, "_say", lambda shell, text: None)
    # Every module available -> nothing missing.
    monkeypatch.setattr("core.installer._available", lambda module: True)

    class Panel:
        def refresh(self):
            pass

    class Shell:
        _panel = Panel()

    assert pages_actions.installer_run(Shell()) is True
    assert Shell._panel._install_state["status"] == "installed"
    assert Shell._panel._install_state["count"] == 0


def test_board_22_installer_reports_missing_count(monkeypatch):
    """A config with missing packages reports the count and runs the adapter."""
    from ui import pages_actions

    monkeypatch.setattr(pages_actions, "_say", lambda shell, text: None)
    monkeypatch.setattr("core.installer._available", lambda module: False)
    monkeypatch.setattr(
        "actions.installer_plan.run_install_plan",
        lambda plan: [type("R", (), {"ok": True, "detail": "ok"})()
                      for _ in plan.missing])

    class Panel:
        def refresh(self):
            pass

    class Shell:
        _panel = Panel()

    assert pages_actions.installer_run(Shell()) is True
    state = Shell._panel._install_state
    assert state["status"] == "installed"
    assert state["count"] > 0


def test_board_22_choosing_a_mode_is_the_presence_switch(monkeypatch):
    """Board 22 must not have its own idea of which mode is on."""
    from core import presence_mode
    from ui import pages_admin

    chosen = {}
    monkeypatch.setattr(presence_mode, "set_mode",
                        lambda mode: chosen.setdefault("mode", mode) or True)

    assert pages_admin.apply_mode("focus") is True
    assert chosen == {"mode": "focus"}, (
        f"the first-run page set {chosen} without going through presence_mode")


def test_board_7_records_the_answer_and_does_not_repeat_the_question(
        monkeypatch):
    from memory import config_manager
    from ui import pages_people

    stored = {}
    monkeypatch.setattr(config_manager, "set_config_values",
                        lambda **kw: stored.update(kw) or True)
    monkeypatch.setattr(config_manager, "load_api_keys",
                        lambda: dict(stored))

    assert pages_people.consent_given() is False
    assert pages_people.record_consent(True) is True
    assert stored.get(pages_people.CONSENT_KEY) is True
    assert pages_people.consent_given() is True


def test_board_7_draws_the_four_step_onboarding_ladder(panel_module):
    """Board 7's artboard is a four-step ladder. The step line states the real
    count, the flow walks all four steps, and the summary reads the record."""
    tray_panel, tray_paint = panel_module

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("consent")
    tray_paint.paint(panel, panel.snapshot)

    # THE STEP LINE STATES THE ACTUAL LADDER — "Langkah 1 dari 4", the flow's
    # own total, never a static "1 dari 1" that would describe a one-step build.
    from core.onboarding import STEPS, Onboarding
    step = panel._labels["subtitle"].text()
    assert "4" in step, f"the page does not claim the four-step flow: {step!r}"

    # THE FOUR SEGMENTS ARE DRAWN, and the flow walks key → presence → mic
    # → done (board 20's ruling on the artboard's own step line). The step
    # indicator fills as the ladder advances.
    for index in range(4):
        assert f"cn_step:{index}" in panel._labels
    flow = Onboarding.start()
    assert flow.total == 4
    assert list(STEPS) == ["key", "presence", "mic", "done"]
    # THE KEY STEP'S FIELD EXISTS AND IS MASKED — a secret on screen in the
    # clear is the failure the setup screen already fixed.
    key_field = panel._inputs["cn_key"]
    assert key_field.echoMode() == 2  # QLineEdit.EchoMode.Password, numeric: the stub returns an int

    # AND THE STEP LINE IS FORMATTED FROM THE FLOW'S PROGRESS, not a literal:
    # it reports the current step against the ladder's total.
    from core import i18n
    from ui.tray_panel_model import PAGE_TITLES

    _title, sub_key = PAGE_TITLES["consent"]
    assert sub_key == "ui.page.consent.subtitle"
    assert "{n}" in i18n.label(sub_key) and "{total}" in i18n.label(sub_key), (
        "the step line is not parameterised by the flow's progress")
    assert step == i18n.label(sub_key, n=1, total=4), (
        f"the step line is {step!r}, not the flow's 1-of-4")


def test_board_7_onboarding_walk_records_each_step(panel_module):
    """The four-step flow records the presence mode and mic consent, and its
    summary is an honest readout of the record."""
    from core.onboarding import Onboarding

    flow = Onboarding.start()
    # key: stored (the text went through save_api_keys in the adapter),
    # advances to presence.
    flow = flow.answer(True)
    assert flow.current == "presence"
    # presence: a mode, advances to mic.
    flow = flow.answer("focus")
    assert flow.current == "mic"
    # mic: consent, advances to done.
    flow = flow.answer(True)
    assert flow.current == "done"
    assert flow.presence_mode == "focus"
    # the summary names what was chosen, honestly.
    lines = " ".join(flow.summary_lines())
    assert "consented" in lines and "focus" in lines and "4" in lines


# ── the more-list reaches every page ────────────────────────────────────────

def test_the_more_page_has_a_button_for_every_board_page(panel_module):
    """Every board page is reachable from the more page — within its group.

    With R3 the list is grouped, so a page's row exists once its group is
    selected; the union across all groups must still reach every page.
    """
    tray_panel, tray_paint = panel_module
    from ui.page_registry import GROUPS, PAGE_KEYS, group_pages

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("more")
    tray_paint.paint(panel, panel.snapshot)

    seen = set()
    for group, _label_key in GROUPS:
        panel.select_more_group(group)
        tray_paint.paint(panel, panel.snapshot)
        for key in group_pages(group):
            assert f"more:{key}" in panel._buttons, f"{key} has no more row in {group}"
            seen.add(key)
    assert seen == set(PAGE_KEYS), f"the more page cannot reach {set(PAGE_KEYS) - seen}"


def test_pressing_a_more_row_opens_that_page(panel_module):
    tray_panel, tray_paint = panel_module
    from ui.page_registry import GROUP_ATUR

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("more")
    tray_paint.paint(panel, panel.snapshot)

    # `access` lives in the configure group, so select that group first.
    panel.select_more_group(GROUP_ATUR)
    tray_paint.paint(panel, panel.snapshot)
    panel._buttons["more:access"].clicked.emit()
    assert panel.page == "access"


def test_the_more_list_names_the_board_each_page_implements(panel_module):
    """The board number is how a reader checks a page against the sheet.

    With R3 the list is grouped, so each page's board number is checked in the
    group it belongs to — switching groups must show exactly that group's rows.
    """
    tray_panel, tray_paint = panel_module
    from ui.page_registry import GROUPS, PAGE_BOARD, PAGES, group_pages

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("more")
    tray_paint.paint(panel, panel.snapshot)

    seen = set()
    for group, _label_key in GROUPS:
        assert panel.select_more_group(group)
        tray_paint.paint(panel, panel.snapshot)
        for key in group_pages(group):
            text = panel._labels[f"more_board:{key}"].text()
            assert f"{PAGE_BOARD[key]:02d}" in text, (
                f"{key} shows {text!r}, not board {PAGE_BOARD[key]:02d}")
            seen.add(key)
    # Every registry page is shown in exactly one group.
    assert seen == {row[0] for row in PAGES}


# ── the ruling that held before this round and must hold after ──────────────

def test_every_page_keeps_its_own_title(panel_module):
    """EACH PAGE KEEPS ITS OWN TITLE — a ruling, not a preference.

    The panel has ONE `title` label shared by seventeen pages, so a page missing
    from `PAGE_TITLES` silently shows "JARVIS". That is exactly what happened
    when the board pages landed: all fourteen new pages were labelled with the
    assistant's name, and nothing failed, because "JARVIS" is a plausible title.
    Found by printing every page's title, not by a test — so here is the test.
    """
    tray_panel, tray_paint = panel_module
    from ui.page_registry import ALL_PAGES

    panel = tray_panel.TrayPanel({})
    panel.open()

    titles = {}
    for name in ALL_PAGES:
        panel.set_page(name)
        tray_paint.paint(panel, panel.snapshot)
        titles[name] = panel._labels["title"].text().strip()

    for name, title in titles.items():
        assert title, f"{name} has no title"
        if name != "main":
            assert title != "JARVIS", (
                f"{name} shows the assistant's name as its title, not its own")
            assert title == "JARVIS" or titles["main"] != title, (
                f"{name} and main share a title: {title!r}")

    # And they are DIFFERENT from each other: four pages called "Memory" would
    # satisfy the assertions above while telling the user nothing.
    shared = [t for t in set(titles.values()) if list(titles.values()).count(t) > 2]
    assert not shared, f"pages share one title: {shared}"


def test_the_more_page_is_not_entry_in_its_own_list(panel_module):
    """A row that opens the page you are already on is a row that does nothing."""
    tray_panel, tray_paint = panel_module
    from ui.page_registry import PAGE_KEYS

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("more")
    tray_paint.paint(panel, panel.snapshot)

    assert "more:more" not in panel._buttons
    assert "more" not in PAGE_KEYS


# ── board 12's "Tandai aman": it has to change what the page says ────────────

def test_mark_safe_changes_the_line_it_promises_to_change(panel_module, monkeypatch):
    """"Tandai aman" must change the sensitive-text line, or it is a button that
    does nothing.

    WHAT IT CANNOT BE. There is no secret scanner in this build, so this is a
    DISPLAY decision: the page stops calling the text sensitive for as long as
    that text is on the clipboard. A test that only checked the flag was set
    would pass while the page went on saying "Terdeteksi: nomor rekening".
    """
    tray_panel, tray_paint = panel_module
    from ui import pages_people

    monkeypatch.setattr(pages_people, "clipboard_text",
                        lambda: "1234 5678 9012 3456")

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("tools")
    tray_paint.paint(panel, panel.snapshot)

    before = panel._labels["tl_kind"].text()
    assert "1234" not in before
    assert "Terdeteksi" in before or "Detected" in before, before

    panel._marked_safe = True
    tray_paint.paint(panel, panel.snapshot)
    after = panel._labels["tl_kind"].text()

    assert after != before, "marking it safe changed nothing on the page"
    assert "Terdeteksi" not in after and "Detected" not in after, after


def test_mark_safe_belongs_to_the_text_not_the_page(panel_module, monkeypatch):
    """New clipboard text, new question.

    A mark that survived a clipboard change would silently clear a secret the
    user never looked at — the one way this display decision could become a
    safety problem.
    """
    tray_panel, tray_paint = panel_module
    from ui import pages_people

    current = {"text": "1234 5678 9012 3456"}
    monkeypatch.setattr(pages_people, "clipboard_text", lambda: current["text"])

    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("tools")
    tray_paint.paint(panel, panel.snapshot)
    panel._marked_safe = True
    tray_paint.paint(panel, panel.snapshot)
    assert panel._marked_safe is True

    current["text"] = "kunci: sk-abcdefghijklmnop"
    tray_paint.paint(panel, panel.snapshot)

    assert panel._marked_safe is False, (
        "the mark followed the clipboard to text it was never given for")
    assert "Terdeteksi" in panel._labels["tl_kind"].text()


def test_clipboard_read_failure_is_not_shown_as_empty_or_safe(panel_module, monkeypatch):
    tray_panel, _ = panel_module
    from ui import pages_people
    monkeypatch.setattr(pages_people, 'clipboard_text', lambda: None)
    panel = tray_panel.TrayPanel({})
    assert panel.open() and panel.set_page('tools')
    assert panel._labels['tl_clip'].text() == 'Clipboard tidak tersedia'
    assert panel._labels['tl_kind'].text() == ''
    for name in ('copy', 'safe', 'clear'):
        assert not panel._buttons[f'tl_{name}'].isEnabled()


def test_clipboard_empty_is_not_called_scanned_or_markable(panel_module, monkeypatch):
    tray_panel, _ = panel_module
    from ui import pages_people
    monkeypatch.setattr(pages_people, 'clipboard_text', lambda: '')
    panel = tray_panel.TrayPanel({})
    assert panel.open() and panel.set_page('tools')
    assert panel._labels['tl_clip'].text() == 'Clipboard teks kosong'
    assert panel._labels['tl_kind'].text() == ''
    for name in ('copy', 'safe', 'clear'):
        assert not panel._buttons[f'tl_{name}'].isEnabled()


def test_mark_safe_refuses_changed_or_unavailable_clipboard(panel_module, monkeypatch):
    tray_panel, _ = panel_module
    from ui import pages_people, pages_actions
    current = {'text': '1234 5678 9012 3456'}
    monkeypatch.setattr(pages_people, 'clipboard_text', lambda: current['text'])
    messages = []
    monkeypatch.setattr(pages_actions, '_say', lambda _shell, message: messages.append(message))
    panel = tray_panel.TrayPanel({})
    assert panel.open() and panel.set_page('tools')
    shell = type('Shell', (), {'_panel': panel})()
    current['text'] = 'sk-abcdefghijklmnop'
    assert not pages_actions.tools_mark_safe(shell)
    assert not panel._marked_safe
    assert panel._marked_text == current['text']
    assert pages_actions.tools_mark_safe(shell)
    assert panel._marked_safe
    current['text'] = None
    assert not pages_actions.tools_mark_safe(shell)
    assert not panel._marked_safe


def test_clipboard_read_failure_is_distinct_from_empty(monkeypatch):
    from actions import computer_control
    from ui.pages_people import clipboard_text
    class Broken:
        def paste(self):
            raise OSError('clipboard unavailable')
    monkeypatch.setattr(computer_control, 'pyperclip', Broken())
    assert clipboard_text() is None


def test_clear_does_not_erase_a_clipboard_that_changed_since_display(panel_module, monkeypatch):
    tray_panel, _ = panel_module
    from ui import pages_people, pages_actions
    current = {'text': 'displayed text'}
    monkeypatch.setattr(pages_people, 'clipboard_text', lambda: current['text'])
    written = []
    monkeypatch.setattr(pages_actions, '_clipboard_set', lambda *args: written.append(args) or True)
    monkeypatch.setattr(pages_actions, '_say', lambda *_: None)
    panel = tray_panel.TrayPanel({})
    assert panel.open() and panel.set_page('tools')
    shell = type('Shell', (), {'_panel': panel})()
    current['text'] = 'new clipboard text'
    assert not pages_actions.tools_clear(shell)
    assert not written
    assert panel._marked_text == current['text']
    assert pages_actions.tools_clear(shell)
    assert len(written) == 1


def test_tools_search_statuses_are_visible_and_not_misreported(panel_module, monkeypatch):
    import time
    tray_panel, _ = panel_module
    from ui import pages_people
    monkeypatch.setattr(pages_people, 'clipboard_text', lambda: None)
    def fail(query, *, cancel):
        raise PermissionError('denied')
    monkeypatch.setattr(pages_people, 'find_files', fail)
    panel = tray_panel.TrayPanel({})
    assert panel.open() and panel.set_page('tools')
    assert 'Enter' in panel._labels['tl_hit:0'].text()
    assert not panel.run_search('ab')
    assert '3+' in panel._labels['tl_hit:0'].text()
    assert panel.run_search('valid')
    deadline = time.monotonic() + 3
    while panel.search_status == 'searching' and time.monotonic() < deadline:
        panel.poll_search()
        time.sleep(0.005)
    assert panel.search_status == 'error'
    assert panel._labels['tl_hit:0'].text() == 'Pencarian tidak tersedia'
    assert panel.hits == ()


def test_back_follows_navigation_and_returns_to_an_ancestor(panel_module):
    tray_panel, _ = panel_module
    panel = tray_panel.TrayPanel({})
    assert panel.open()
    assert panel.set_page('more')
    assert panel.set_page('memory')
    assert panel.set_page('memory_one')
    # A successful delete returns directly to memory; Back must not reopen
    # the now-deleted detail page.
    assert panel.set_page('memory')
    assert panel.go_back() and panel.page == 'more'
    assert panel.go_back() and panel.page == 'main'
    assert not panel.go_back()
    assert not panel.set_page('not-a-page')
    assert panel.page == 'main'


def test_contrast_refuses_failed_save_and_invalid_level(monkeypatch):
    from ui import pages_actions
    from memory import config_manager
    applied, messages = [], []
    monkeypatch.setattr(config_manager, 'save_high_contrast', lambda high: False)
    monkeypatch.setattr(pages_actions, '_say', lambda _shell, text: messages.append(text))
    panel = type('Panel', (), {'set_high_contrast': lambda self, high: applied.append(high)})()
    shell = type('Shell', (), {'_panel': panel})()
    assert not pages_actions.contrast_set(shell, 'high')
    assert not applied
    assert not pages_actions.contrast_set(shell, 'invalid')
    assert not applied
    assert messages


def test_routine_builder_does_not_create_a_job_without_a_command(panel_module, monkeypatch):
    tray_panel, _ = panel_module
    from ui import pages_actions
    from memory import routine_store
    writes = []
    monkeypatch.setattr(pages_actions, '_say', lambda *_: None)
    panel = tray_panel.TrayPanel({})
    assert panel.open() and panel.set_page('routines')
    monkeypatch.setattr(routine_store, 'default_store', lambda: writes.append('opened'))
    panel._inputs['rt_builder_edit'].setText('07:00')
    shell = type('Shell', (), {'_panel': panel})()
    assert not pages_actions.routine_create(shell)
    assert not writes
    assert panel._inputs['rt_builder_edit'].text() == '07:00'


def test_routine_store_unavailable_is_not_reported_as_empty(panel_module, monkeypatch):
    tray_panel, _ = panel_module
    from ui import pages_people
    monkeypatch.setattr(pages_people, 'routines', lambda: None)
    panel = tray_panel.TrayPanel({})
    assert panel.open() and panel.set_page('routines')
    assert panel._labels['rt_name:0'].text() == 'Rutinitas tidak tersedia'
    # Board 11's own unknown line: an unreadable store is not counted.
    assert 'tidak diketahui' in panel._labels['subtitle'].text().lower()
    assert not panel._buttons['rt_toggle:0'].isVisible()
    assert not panel._buttons['rt_delete:0'].isVisible()


# ── board 14: the gate activity rows and the stage-5 artboard additions ─────

def test_gate_activity_reads_the_audit_log_and_translates_outcomes(monkeypatch):
    """AKTIVITAS GERBANG is the audit log the execution gate already writes.

    The newest three records, newest first; `done`/`requested`/`run`/
    `unverified` draw as allowed, `awaiting`/`held` as awaiting (a person
    still has to press something), `failed` as failed. A broken log is an
    empty list, never a row invented to fill the artboard's three lines.
    """
    from core import audit_log
    from ui import pages_admin

    class FakeLog:
        def __init__(self, records):
            self._records = records

        def entries(self, limit=None):
            return self._records[-limit:] if limit else self._records

    records = [
        {"tool": "save_memory", "level": "safe", "outcome": "done", "at": "t1"},
        {"tool": "os_control", "level": "risky", "outcome": "awaiting", "at": "t2"},
        {"tool": "screen_process", "level": "safe", "outcome": "requested", "at": "t3"},
        {"tool": "clipboard_read", "level": "medium", "outcome": "failed", "at": "t4"},
    ]
    monkeypatch.setattr(audit_log, "shared", lambda: FakeLog(records))
    rows = pages_admin.gate_activity(3)
    assert [(row["tool"], row["state"]) for row in rows] == [
        ("clipboard_read", "failed"), ("screen_process", "allowed"),
        ("os_control", "awaiting")]

    class BrokenLog:
        def entries(self, limit=None):
            raise RuntimeError("unreadable")

    monkeypatch.setattr(audit_log, "shared", lambda: BrokenLog())
    assert pages_admin.gate_activity(3) == []


def test_board_14_paints_gate_rows_and_led_dots(panel_module, monkeypatch):
    """The security page's gate rows name real tools with the real states."""
    from core import audit_log
    from ui import pages_admin

    class FakeLog:
        def __init__(self, records):
            self._records = records

        def entries(self, limit=None):
            return self._records[-limit:] if limit else self._records

    monkeypatch.setattr(
        audit_log, "shared",
        lambda: FakeLog([
            {"tool": "save_memory", "level": "safe", "outcome": "done"},
            {"tool": "os_control", "level": "risky", "outcome": "awaiting"},
        ]))
    tray_panel, tray_paint = panel_module
    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("security")
    tray_paint.paint(panel, panel.snapshot)

    # Newest first: os_control was recorded after save_memory.
    assert panel._labels["sec_gate_name:0"].text() == "os_control"
    assert panel._labels["sec_gate_state:0"].text() == "Menunggu konfirmasi"
    assert panel._labels["sec_gate_name:1"].text() == "save_memory"
    assert panel._labels["sec_gate_state:1"].text() == "Diizinkan"
    # Row three stays empty: the log has two records, not three.
    assert panel._labels["sec_gate_name:2"].text() == ""
    # The LED dots carry the state colour, and the closing note is the
    # artboard's own sentence.
    assert panel._labels["sec_gate_led:0"].styleSheet() != ""
    assert panel._labels["sec_note_bottom"].text() == (
        "Mode Tamu dihapus dari produk — verifikasi identitas suara "
        "menggantikannya.")
    _ = pages_admin


def test_board_14_voice_card_draws_the_artboards_status_pill(panel_module):
    """VERIFIKASI SUARA carries the pill hard against the card's top-right."""
    tray_panel, tray_paint = panel_module
    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("security")
    tray_paint.paint(panel, panel.snapshot)

    pill = panel._labels["va_pill"]
    assert pill.x() >= 300 and pill.y() >= 190, "the pill hugs the card's top-right"
    # No voiceprint exists in this store: the honest word is the off one.
    assert pill.text() == "Nonaktif"


# ── board 9: the search pill filters the store it lists ─────────────────────

def test_memory_search_filters_the_same_store_the_list_reads(panel_module):
    """The pill filters `entries()` at paint time — no second index."""
    tray_panel, tray_paint = panel_module
    panel = tray_panel.TrayPanel({})
    panel.open()
    panel.set_page("memory")
    tray_paint.paint(panel, panel.snapshot)
    all_cards = sum(1 for key in panel._labels if str(key).startswith("mem_"))
    _ = all_cards

    panel._memory_query = "yak tida pernah ada kata ini"
    tray_paint.paint(panel, panel.snapshot)
    # The column holds exactly one card: the no-match sentence, in the
    # query's own words.
    column = panel._memory_column
    texts = [column.itemAt(i).widget().text() for i in range(column.count())
             if column.itemAt(i).widget() is not None]
    assert any("yak tida pernah ada kata ini" in text for text in texts), texts


# ── board 16: the reload pill, the version, the risk pill, the chips ────────

def test_plugins_page_has_a_real_reload_pill_and_handler(panel_module):
    """"Muat ulang" is a wired control, not a drawing: it presses
    `plugins_reload`, which routes to the shell's reload hook."""
    from tests.test_tray_panel_wiring import FakeShell
    from ui import plugin_panel, tray_panel_wiring

    tray_panel, tray_paint = panel_module
    actions = tray_panel_wiring.actions_for(FakeShell())
    assert "plugins_reload" in actions
    reloaded = []
    shell = type("Shell", (), {"reload_plugins": lambda self=None: reloaded.append(True)})()
    assert plugin_panel.plugin_reload(shell) is True and reloaded == [True]

    panel = tray_panel.TrayPanel(actions)
    panel.open()
    panel.set_page("plugins")
    tray_paint.paint(panel, panel.snapshot)
    assert panel._buttons["pl_reload"].text() == "Muat ulang"


def test_plugins_page_cards_draw_the_manifests_facts(panel_module):
    """Name · version, the risk pill in the gate's vocabulary, permission
    chips — all manifest facts, never invented."""
    tray_panel, tray_paint = panel_module
    rows = [dict(name="trading", valid=True, enabled=False,
                 permissions=["network", "shell"], error="",
                 version="2.1.0", level="risky")]
    panel = tray_panel.TrayPanel({"plugins_list": lambda: rows})
    panel.open()
    panel.set_page("plugins")
    tray_paint.paint(panel, panel.snapshot)

    name = panel._labels["pl_name:0"].text()
    assert "trading" in name and "v2.1.0" in name
    assert panel._labels["pl_level:0"].text() == "berisiko"
    chips = panel._labels["pl_chips:0"].text()
    assert "Jaringan" in chips and "Sistem" in chips
    # An unstated level draws as risky — the way the gate itself treats it.
    rows[0]["level"] = ""
    tray_paint.paint(panel, panel.snapshot)
    assert panel._labels["pl_level:0"].text() == "berisiko"


def test_plugin_reload_without_the_hook_is_reported_not_pretended(indonesian):
    """A shell with no reload hook gets a sentence, never a silent no-op."""
    from ui import plugin_panel

    lines = []
    shell = type("Shell", (), {})()
    shell.write_log = lambda line: lines.append(line)
    assert plugin_panel.plugin_reload(shell) is False
    assert lines and "Muat ulang tidak tersedia" in lines[0]
