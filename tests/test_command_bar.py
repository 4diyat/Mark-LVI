"""The command bar: who gets focus back, and what Enter is allowed to send.

WHY THE FOCUS LEDGER IS THE THING UNDER TEST
    "Esc gives the window back" is the bar's entire promise to someone working in
    another program. Whether a window manager HONOURS `activateWindow()` cannot
    be seen from here — that needs Windows, X11 and macOS, and it is the same
    class of unprovable claim as click-through. What CAN be wrong here is the
    bookkeeping: restoring to the wrong window, restoring twice and fighting over
    it, or claiming success without knowing. Those are decided in `FocusLedger`
    and that is what these tests hold to.

    The Qt half runs over the repo's own stub, so a method name that PyQt6 does
    not have (`QLineEdit.setPlaceholderText`, `Qt.Key.Key_Escape`) fails here.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from tests import qtstub

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def bar(monkeypatch):
    """`ui.command_bar` loaded over the repo's Qt stub."""
    stubs = qtstub.install_qt()
    saved = {k: v for k, v in sys.modules.items()
             if k == "PyQt6" or k.startswith("PyQt6.") or k == "ui" or k.startswith("ui.")}
    sys.modules.update(stubs)
    for name in [k for k in sys.modules if k == "ui" or k.startswith("ui.")]:
        sys.modules.pop(name, None)
    try:
        import ui.command_bar as module
        yield module
    finally:
        for name in list(sys.modules):
            if name == "ui" or name.startswith("ui."):
                sys.modules.pop(name, None)
        for name in [k for k in list(sys.modules) if k.startswith("PyQt6")]:
            if name not in saved:
                sys.modules.pop(name, None)
        sys.modules.update(saved)


class _Window:
    """A window that records what was asked of it."""

    def __init__(self, name="previous", refuse=False):
        self.name = name
        self.raised = 0
        self.activated = 0
        self.refuse = refuse

    def raise_(self):
        self.raised += 1

    def activateWindow(self):
        self.activated += 1
        if self.refuse:
            raise RuntimeError("window manager refused")


# ── the ledger ────────────────────────────────────────────────────────────

def test_esc_restores_the_window_that_was_named(bar):
    ledger = bar.FocusLedger()
    target = _Window()
    ledger.capture(target)
    assert ledger.take() is target


def test_the_handle_is_handed_back_only_once(bar):
    """Esc then a lost-focus close must not fight over which window to raise."""
    ledger = bar.FocusLedger()
    ledger.capture(_Window())
    assert ledger.take() is not None
    assert ledger.take() is None


def test_with_nothing_to_restore_the_ledger_says_so(bar):
    ledger = bar.FocusLedger()
    ledger.capture(None)
    assert ledger.captured is False
    assert ledger.take() is None
    assert ledger.last_result


def test_a_restoration_is_recorded_even_when_it_fails(bar):
    """`activateWindow()` returns nothing; saying 'restored' without knowing is
    the dishonest version of this feature."""
    ledger = bar.FocusLedger()
    ledger.capture(_Window())
    ledger.restored(False)
    assert ledger.restore_attempted is True
    assert "refused" in ledger.last_result


# ── the bar ───────────────────────────────────────────────────────────────

def test_opening_a_closed_bar_captures_focus(bar):
    previous = _Window()
    b = bar.CommandBar()
    assert b.open(previous) is True
    assert b.is_open is True
    assert b.ledger.captured is True


def test_closing_gives_focus_back_to_that_same_window(bar):
    previous = _Window()
    b = bar.CommandBar()
    b.open(previous)
    b.close()
    assert previous.activated == 1
    assert b.is_open is False


def test_closing_twice_does_not_raise_the_window_twice(bar):
    previous = _Window()
    b = bar.CommandBar()
    b.open(previous)
    b.close()
    b.close()
    assert previous.activated == 1


def test_a_refusing_window_manager_does_not_break_the_close(bar):
    b = bar.CommandBar()
    b.open(_Window(refuse=True))
    b.close()
    assert b.is_open is False
    assert b.ledger.restore_attempted is True
    assert "refused" in b.ledger.last_result


def test_toggle_opens_then_closes(bar):
    b = bar.CommandBar()
    assert b.toggle(_Window()) is True
    assert b.toggle() is False
    assert b.is_open is False


def test_enter_sends_the_flattened_line(bar):
    seen = []
    b = bar.CommandBar(on_submit=seen.append)
    b.open(_Window())
    assert b.submit("  buka   laporan\nq3  ") is True
    assert seen == ["buka laporan q3"]


def test_enter_on_an_empty_line_sends_nothing_and_still_closes(bar):
    seen = []
    b = bar.CommandBar(on_submit=seen.append)
    b.open(_Window())
    assert b.submit("   ") is False
    assert seen == []
    assert b.is_open is False


def test_a_submit_handler_that_raises_does_not_reach_the_keyboard(bar):
    def boom(_line):
        raise RuntimeError("the assistant is not running")

    b = bar.CommandBar(on_submit=boom)
    b.open(_Window())
    assert b.submit("halo") is False
    assert b.is_open is False


def test_the_line_is_capped_by_flattening_not_by_cutting_mid_sentence(bar):
    long_line = "a" * (bar.MAX_CHARS + 500)
    assert len(bar.flatten(long_line)) == bar.MAX_CHARS
    assert bar.flatten("x\ny").count(" ") == 1


# ── history ───────────────────────────────────────────────────────────────

def test_sent_lines_are_remembered_newest_first(bar):
    b = bar.CommandBar()
    b.open(_Window())
    b.submit("satu")
    b.open(_Window())
    b.submit("dua")
    assert b.history == ["dua", "satu"]


def test_the_same_line_twice_is_remembered_once(bar):
    b = bar.CommandBar()
    for _ in range(3):
        b.open(_Window())
        b.submit("ulangi")
    assert b.history == ["ulangi"]


def test_the_history_is_bounded(bar):
    b = bar.CommandBar()
    for i in range(bar.HISTORY_MAX + 5):
        b.open(_Window())
        b.submit(f"cmd{i}")
    assert len(b.history) == bar.HISTORY_MAX
    assert b.history[0] == f"cmd{bar.HISTORY_MAX + 4}"


def test_recall_walks_backwards_and_stops_at_the_oldest(bar):
    b = bar.CommandBar()
    for line in ("satu", "dua"):
        b.open(_Window())
        b.submit(line)
    b.open(_Window())
    assert b.recall(-1) == "dua"
    assert b.recall(-1) == "satu"
    assert b.recall(-1) == "satu", "the oldest stops rather than wrapping"


def test_recall_forwards_returns_to_an_empty_field(bar):
    b = bar.CommandBar()
    b.open(_Window())
    b.submit("satu")
    b.open(_Window())
    assert b.recall(-1) == "satu"
    assert b.recall(+1) == ""


def test_recall_on_an_empty_history_returns_nothing(bar):
    assert bar.CommandBar().recall(-1) == ""


def test_opening_again_resets_the_recall_position(bar):
    b = bar.CommandBar()
    b.open(_Window())
    b.submit("satu")
    b.open(_Window())
    b.recall(-1)
    b.close()
    b.open(_Window())
    assert b.recall(-1) == "satu"


# ── geometry ──────────────────────────────────────────────────────────────

def test_the_field_fits_inside_the_window(bar):
    assert bar.FIELD_MARGIN + bar.FIELD_HEIGHT <= bar.BAR_HEIGHT
    assert bar.BAR_WIDTH - bar.FIELD_MARGIN * 2 > 0


def test_the_bar_is_the_size_the_artboard_draws(bar):
    """Reference dimensions are reduced to fit smaller displays when opened."""
    assert (bar.BAR_WIDTH, bar.BAR_HEIGHT) == (960, 490)


def test_the_bar_is_not_transparent_to_the_keyboard(bar):
    """`WA_ShowWithoutActivating` would let the field appear without focus,
    which reads as a bar that ignores typing."""
    source = (ROOT / "ui" / "command_bar.py").read_text(encoding="utf-8")
    assert "WA_ShowWithoutActivating, False" in source

# ── board 3: the box is drawn, and the rows are the gate's ───────────────────

def test_the_bar_draws_board_3s_box(bar):
    """It used to be a translucent window with a `QLineEdit` in it.

    A `QLineEdit` alone is not the bar: the redesigned artboard draws a glass
    pill, a 32 px radius, a typed-text underline, an activity card and the
    outcome legend. `paint_bar` is the function that draws them, and it must
    survive being called — a paint exception on a window opened by a global
    chord is an invisible failure.
    """
    from PyQt6.QtGui import QPainter

    b = bar.CommandBar()
    assert b.open() is True, b.error
    b.set_hint("Konteks: RAB Q4 · anggaran.xlsx")
    bar.paint_bar(QPainter(b._window), b._window)      # must not raise


def test_the_bar_is_the_artboards_geometry_not_an_invented_one(bar):
    """The redesigned layout: a pill, a suggestion card, an activity card."""
    g = bar.GEOMETRY
    assert (bar.BAR_WIDTH, bar.BAR_HEIGHT) == (960, 490)
    assert g["radius"] == 32
    px, py, pw, ph = g["pill"]
    # The field sits ON the pill, after the search glyph, before the send disc.
    assert g["title"][0] > px and g["title"][0] + g["title"][2] < px + pw
    assert g["send"][0] + g["send"][2] <= px + pw
    assert py <= g["title"][1] and g["title"][1] + g["title"][3] <= py + ph
    # The suggestion card floats under the pill and ABOVE the activity card:
    # the two never overlap, which is the whole point of two cards.
    sugg_bottom = g["sugg_card"][1] + g["sugg_card"][3]
    assert py + ph < g["sugg_card"][1] < sugg_bottom <= g["act_card"][1]
    # The activity rows sit inside their card; the legend ends on the
    # window's own bottom edge rather than past it.
    act_bottom = g["act_card"][1] + g["act_card"][3]
    assert g["rows_y"] + 2 * g["rows_pitch"] + g["row_hl"][3] < act_bottom
    assert g["footer"][1] > act_bottom
    assert g["footer"][1] + g["footer"][3] <= bar.BAR_HEIGHT


def test_rows_use_recorded_outcomes_not_risk_or_mockup_examples(bar, monkeypatch):
    from core import audit_log
    from types import SimpleNamespace

    entries = [
        {"tool": "first", "level": "risky", "outcome": "done", "detail": "ok"},
        {"tool": "second", "level": "safe", "outcome": "unverified", "detail": "pending"},
        {"tool": "third", "level": "medium", "outcome": "failed", "detail": "error"},
        {"tool": "fourth", "level": "safe", "outcome": "requested"},
    ]
    monkeypatch.setattr(audit_log, "shared", lambda: SimpleNamespace(entries=lambda _n: entries))
    rows = bar.default_rows()
    assert [r.label for r in rows] == ["third", "second", "first"]
    # The artboard's outcome mapping: done draws the accent, unverified amber,
    # failed red — the risk rows' green/amber/red language stays theirs.
    assert [r.dot for r in rows] == [bar.RED, bar.AMBER, bar.CYAN]
    assert [r.level for r in rows] == ["failed", "unverified", "done"]


def test_the_command_bar_refreshes_audit_results_each_time_it_opens(bar, monkeypatch):
    from core import audit_log
    from types import SimpleNamespace

    entries = []
    monkeypatch.setattr(audit_log, "shared", lambda: SimpleNamespace(entries=lambda _n: entries))
    instance = bar.CommandBar()
    assert instance.open() and instance.rows == []
    instance.close()
    entries.append({"tool": "open_app", "outcome": "unverified"})
    assert instance.open() and instance.rows[0].label == "open_app"
    assert instance.rows[0].dot == bar.AMBER


def test_a_row_is_classified_by_the_tool_it_names(bar):
    """Ask the classifier directly, so this is not a test of the table."""
    from core import tool_risk

    row = bar.to_row("Kirim ke tim keuangan", "send_message")
    assert row.level == tool_risk.classify("send_message").level == "risky"
    assert row.state == "berisiko · konfirmasi"
    assert row.dot == bar.RED

    row = bar.to_row("Ringkas 14 baris terpilih", "screen_processor")
    assert row.level == "safe"
    assert row.dot == bar.GREEN

    row = bar.to_row("Ubah tema ke terang", "open_app")
    assert row.level == "medium"
    assert row.dot == bar.YELLOW


def test_an_unknown_tool_is_drawn_as_risky(bar):
    """A forgotten name must be noisy and safe on screen, as it is at the gate."""
    row = bar.to_row("Sesuatu yang baru", "a_tool_nobody_registered")
    assert row.level == "risky" and row.dot == bar.RED


def test_a_classifier_that_raises_is_drawn_as_risky(bar, monkeypatch):
    """`core.tool_risk` refusing to import must not print "aman"."""
    import core.tool_risk as real

    def boom(*_a, **_k):
        raise RuntimeError("the registry is broken")

    monkeypatch.setattr(real, "classify", boom)
    row = bar.to_row("apa pun", "web_search")
    assert row.level == "risky", "an unclassifiable row was drawn as safe"


def test_the_box_shows_three_rows_and_a_fourth_is_not_drawn(bar):
    """184 px fits three rows above the footer; the fourth would be under it."""
    rows = [bar.to_row(f"row {i}", "web_search") for i in range(5)]
    assert len(bar.shown_rows(rows)) == 3


def test_set_rows_repaints_and_keeps_the_type(bar):
    b = bar.CommandBar()
    assert b.open() is True
    b.set_rows([bar.to_row("Hapus berkas", "file_delete")])
    assert len(b.rows) == 1 and b.rows[0].level == "risky"


def test_footer_is_an_honest_audit_status_legend(bar):
    assert [key for key, _ in bar.FOOTER] == ['done', 'unverified', 'failed']


def test_the_bar_reads_none_of_the_retired_hud_palette(bar):
    """Same rule as every other ambient surface: tokens, not `ui.theme.C`."""
    import ast

    tree = ast.parse((ROOT / "ui" / "command_bar.py").read_text(encoding="utf-8"))
    offenders = [f"line {n.lineno}" for n in ast.walk(tree)
                 if isinstance(n, ast.ImportFrom) and n.module == "ui.theme"]
    assert not offenders, f"the command bar imports the retired palette: {offenders}"
    assert bar.CYAN == "#3486fe" and bar.AMBER == "#ff9a40"
    assert bar.GREEN == "#1fe393" and bar.YELLOW == "#ffcc00" \
        and bar.RED == "#f44a42"


# ── stage 3: the redesigned bar (design/redesign/artboard-command-bar.png) ──

def test_relative_time_speaks_the_audit_stamp_not_an_invented_clock(bar):
    """The activity card's words come from the entry's own `at` field."""
    import datetime as _dt

    now = _dt.datetime(2026, 11, 29, 19, 0, 0)
    assert bar.relative_time("2026-11-29T18:59:30", now) != ""   # just now
    assert bar.relative_time("2026-11-29T18:55:00", now) != ""   # minutes
    assert bar.relative_time("2026-11-29T16:00:00", now) != ""   # hours
    assert bar.relative_time("2026-11-27T10:00:00", now) != ""   # days
    # A stamp the audit never wrote draws NO time rather than a lie.
    assert bar.relative_time("", now) == ""
    assert bar.relative_time("bukan-iso", now) == ""
    # A stamp in the future is a machine problem, not an activity fact.
    assert bar.relative_time("2026-12-30T10:00:00", now) == ""
    assert bar.relative_time("2026-11-29T19:00:00", now) != ""   # zero age


def test_the_suggestion_card_filters_by_prefix_and_the_chip_means_tab(bar):
    """The card shows prefix matches; the chip shows only when Tab has work."""

    saved = qtstub.fresh_ui()
    try:
        instance = bar.CommandBar(on_submit=lambda _t: None, asynchronous=True)
        assert instance.open(), instance.error
        box = instance._suggestions
        box.show_matching("")
        assert all(row.isVisible() for row in box.rows)
        assert box.chip.isVisible() is False          # nothing typed: no chip
        first = box.prompts[0]
        prefix = first[:5]
        box.show_matching(prefix)
        assert [row.isVisible() for row in box.rows] == [True, False, False]
        assert box.card.isVisible()
        assert box.active_completion(prefix) == first
        # The chip's promise is TRUE exactly when the prompt extends the text.
        assert box.chip.isVisible()
        box.show_matching(first)                       # fully typed: no work
        assert box.active_completion(first) == ""
        assert box.chip.isVisible() is False
        instance.close()
    finally:
        qtstub.restore_ui(saved)


def test_tab_completes_the_draft_and_enter_still_sends_the_typed_field(bar):
    """The chip says Tab because Tab is what completes; Enter is untouched."""

    from PyQt6.QtCore import Qt

    sent = []
    saved = qtstub.fresh_ui()
    try:
        instance = bar.CommandBar(on_submit=sent.append, asynchronous=True)
        assert instance.open(), instance.error
        box = instance._suggestions
        first = box.prompts[0]
        instance._field.setText(first[:6])
        box.show_matching(first[:6])

        class _Event:
            def key(self):
                return Qt.Key.Key_Tab

            def accept(self):
                self.accepted = True

        event = _Event()
        instance._on_key(event)
        assert instance._field.text() == first, "Tab fills the draft"
        assert getattr(event, "accepted", False)
        assert sent == [], "Tab must not send"
        # Enter keeps its contract: the field's returnPressed → submit.
        instance.submit()
        assert sent == [first]
        instance.close()
    finally:
        qtstub.restore_ui(saved)


def test_the_send_disc_is_a_real_control_wired_to_the_same_submit(bar):
    """The artboard's circle is a button, not a drawing: it sends like Enter."""
    sent = []
    saved = qtstub.fresh_ui()
    try:
        instance = bar.CommandBar(on_submit=sent.append)
        assert instance.open(), instance.error
        disc = getattr(instance._window, "_send", None)
        assert disc is not None, "the send control is built in both modes"
        gx, gy, gw, gh = bar.GEOMETRY["send"]
        assert (disc.x(), disc.y(), disc.width(), disc.height()) == (gx, gy, gw, gh)
        instance._field.setText("buka notepad")
        disc.click()
        assert sent == ["buka notepad"]
        instance.close()
    finally:
        qtstub.restore_ui(saved)
