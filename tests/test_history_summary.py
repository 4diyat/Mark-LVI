"""R19 — the Riwayat page's session summary and searchable transcript.

WHY THESE ASSERTIONS
    The R19 spec adds three things to the tray's Riwayat page: a "Ringkasan
    hari ini" card built from `core.session_summary`, a text search, a time
    filter, and a jump from the summary to the raw transcript. The page must
    also say the summary is a MODEL summary, not a transcript — presenting a
    compression as the words that were said is the exact lie this project
    keeps removing.

    These tests drive the real `ui.history_panel` builders and painters against
    the headless Qt stub, and the real `core.session_summary` policy, so they
    prove the page shows what the policy computes rather than a mock of it.
"""
from __future__ import annotations

from datetime import datetime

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
        from ui import history_panel, tray_panel

        yield history_panel, tray_panel
    finally:
        restore_ui(saved)


def _turns(*pairs):
    """Build `{role, text, time}` rows from `(role, text, hour)` triples."""
    today = datetime.now().strftime("%Y-%m-%d")
    return [{"role": role, "text": text, "time": f"{today}T{hour:02d}:00:00"}
            for role, text, hour in pairs]


# ── the pure time-window policy ────────────────────────────────────────────

def test_day_bounds_maps_each_filter_to_a_today_window(panel_module):
    history_panel, _tray = panel_module
    today = datetime.now().strftime("%Y-%m-%d")

    assert history_panel._day_bounds("all") == ("", "")
    morning = history_panel._day_bounds("morning")
    assert morning[0] == f"{today}T00:00:00"
    assert morning[1] == f"{today}T11:59:59"
    afternoon = history_panel._day_bounds("afternoon")
    assert afternoon[0] == f"{today}T12:00:00"
    assert afternoon[1] == f"{today}T17:59:59"
    evening = history_panel._day_bounds("evening")
    assert evening[0] == f"{today}T18:00:00"
    # Evening crosses midnight: its upper bound is the start of the next day.
    assert evening[1].endswith("T00:00:00")


# ── the snapshot carries the transcript and the summary ───────────────────

def test_snapshot_reads_transcript_and_builds_a_model_summary(panel_module, monkeypatch):
    history_panel, tray_panel = panel_module
    from core import history
    from ui import tray_panel_model

    monkeypatch.setattr(history, "read_day",
                        lambda day=None: _turns(
                            ("user", "Cek alarm jam 7", 7),
                            ("assistant", "Alarm sudah disetel.", 7),
                            ("user", "Baik, terima kasih", 8)))
    snap = tray_panel_model.snapshot("history")
    assert len(snap.transcript) == 3
    assert snap.summary is not None
    assert snap.summary.kind == "summary"
    assert snap.summary.turn_count == 3
    assert "Ringkasan" in snap.summary.text


def test_snapshot_summary_is_none_when_there_is_no_transcript(panel_module, monkeypatch):
    history_panel, tray_panel = panel_module
    from core import history
    from ui import tray_panel_model

    monkeypatch.setattr(history, "read_day", lambda day=None: [])
    snap = tray_panel_model.snapshot("history")
    assert snap.transcript == ()
    assert snap.summary is None


# ── the page draws the summary as a model summary, not a transcript ────────

def test_history_page_draws_summary_marked_as_model_not_transcript(
        panel_module, monkeypatch):
    history_panel, tray_panel = panel_module
    from core import history, undo

    undo.clear()
    monkeypatch.setattr(history, "read_day",
                        lambda day=None: _turns(
                            ("user", "Cek alarm jam 7", 7),
                            ("assistant", "Alarm sudah disetel.", 7)))
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    assert panel.set_page("history")
    panel.refresh()

    labels = panel._labels
    assert labels["summary_title"].text() == "Ringkasan hari ini"
    # The page says what the card IS: a model summary, not the raw words.
    assert labels["summary_note"].text() == "Ringkasan model, bukan transkrip"
    assert "Ringkasan" in labels["summary_text"].text()
    # The summary text is the policy's summary sentence, not a transcript line.
    assert "Cek alarm jam 7" not in labels["summary_text"].text()
    # The jump control is offered because there is a transcript to jump to.
    assert panel._buttons["summary_jump"].isEnabled()


def test_history_page_shows_empty_summary_when_nothing_was_recorded(
        panel_module, monkeypatch):
    history_panel, tray_panel = panel_module
    from core import history, undo

    undo.clear()
    monkeypatch.setattr(history, "read_day", lambda day=None: [])
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    assert panel.set_page("history")
    panel.refresh()

    labels = panel._labels
    assert labels["summary_text"].text() == "Tidak ada percakapan yang direkam hari ini."
    assert not panel._buttons["summary_jump"].isEnabled()


# ── the transcript timeline is searchable ─────────────────────────────────

def test_history_page_draws_the_transcript_timeline(panel_module, monkeypatch):
    history_panel, tray_panel = panel_module
    from core import history, undo

    undo.clear()
    monkeypatch.setattr(history, "read_day",
                        lambda day=None: _turns(
                            ("user", "Cek alarm jam 7", 7),
                            ("assistant", "Alarm sudah disetel.", 7),
                            ("user", "Baik terima kasih", 8)))
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    assert panel.set_page("history")
    panel.refresh()

    labels = panel._labels
    assert "3 giliran" in labels["transcript_header"].text()
    assert "Anda: Cek alarm jam 7" in labels["transcript:0"].text()
    assert "JARVIS: Alarm sudah disetel." in labels["transcript:1"].text()
    # The search field is wired, with a placeholder that says what it searches.
    assert labels["search_field"]._placeholder_text == "Cari percakapan hari ini…"


def test_text_search_narrows_the_transcript_to_matching_turns(
        panel_module, monkeypatch):
    history_panel, tray_panel = panel_module
    from core import history, undo

    undo.clear()
    monkeypatch.setattr(history, "read_day",
                        lambda day=None: _turns(
                            ("user", "Cek alarm jam 7", 7),
                            ("assistant", "Alarm sudah disetel.", 7),
                            ("user", "Baik terima kasih", 8)))
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    assert panel.set_page("history")
    panel.refresh()

    # Only the two alarm turns match; the farewell turn is filtered out.
    history_panel._on_search(panel, "alarm")
    labels = panel._labels
    assert "Anda: Cek alarm jam 7" in labels["transcript:0"].text()
    assert "JARVIS: Alarm sudah disetel." in labels["transcript:1"].text()
    assert "1 giliran" not in labels["transcript_header"].text()
    assert "2 giliran" in labels["transcript_header"].text()
    # The third row, which held the farewell, is now hidden.
    assert not labels["transcript:2"].isVisible()


def test_empty_search_shows_the_whole_transcript(panel_module, monkeypatch):
    history_panel, tray_panel = panel_module
    from core import history, undo

    undo.clear()
    monkeypatch.setattr(history, "read_day",
                        lambda day=None: _turns(
                            ("user", "Cek alarm jam 7", 7),
                            ("user", "Baik terima kasih", 8)))
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    assert panel.set_page("history")
    panel.refresh()

    history_panel._on_search(panel, "zzz-no-such-word")
    labels = panel._labels
    assert labels["transcript_header"].text() == "Transkrip · 0 giliran"
    assert not labels["transcript:0"].isVisible()


# ── the time filter narrows the transcript ────────────────────────────────

def test_time_filter_hides_turns_outside_the_window(panel_module, monkeypatch):
    history_panel, tray_panel = panel_module
    from core import history, undo

    undo.clear()
    monkeypatch.setattr(history, "read_day",
                        lambda day=None: _turns(
                            ("user", "Pagi: cek alarm", 7),
                            ("user", "Malam: tutup hari", 23)))
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    assert panel.set_page("history")
    panel.refresh()

    # A morning window keeps the 07:00 turn and drops the 23:00 one.
    history_panel._set_filter(panel, "morning")
    labels = panel._labels
    assert "Pagi: cek alarm" in labels["transcript:0"].text()
    assert "1 giliran" in labels["transcript_header"].text()

    # The evening window keeps the opposite turn.
    history_panel._set_filter(panel, "evening")
    labels = panel._labels
    assert "Malam: tutup hari" in labels["transcript:0"].text()
    assert "1 giliran" in labels["transcript_header"].text()


def test_time_filter_buttons_highlight_the_active_one(panel_module, monkeypatch):
    history_panel, tray_panel = panel_module
    from core import history, undo

    undo.clear()
    monkeypatch.setattr(history, "read_day",
                        lambda day=None: _turns(("user", "halo", 9)))
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    assert panel.set_page("history")
    panel.refresh()

    history_panel._set_filter(panel, "afternoon")
    assert panel._history_filter == "afternoon"
    buttons = panel._buttons
    from ui.palette import PANEL

    accent = PANEL[panel._theme]["accent"]
    assert accent in buttons["filter_afternoon"]._style
    assert accent not in buttons["filter_all"]._style


# ── the summary jumps to the raw transcript ───────────────────────────────

def test_summary_jump_clears_search_and_filter_and_focuses_transcript(
        panel_module, monkeypatch):
    history_panel, tray_panel = panel_module
    from core import history, undo

    undo.clear()
    monkeypatch.setattr(history, "read_day",
                        lambda day=None: _turns(
                            ("user", "Cek alarm jam 7", 7),
                            ("user", "Baik terima kasih", 8)))
    panel = tray_panel.TrayPanel({"undo_guarded": undo.undo_if_current})
    assert panel.open()
    assert panel.set_page("history")
    panel.refresh()

    # Put the page in a filtered state first.
    history_panel._on_search(panel, "alarm")
    history_panel._set_filter(panel, "morning")
    assert panel._history_query == "alarm"
    assert panel._history_filter == "morning"

    history_panel._jump_transcript(panel)
    # Jumping clears both filters so the user sees the unfiltered transcript
    # the summary was built from.
    assert panel._history_query == ""
    assert panel._history_filter == "all"
    assert panel._history_since == ""
    assert panel._history_until == ""
    assert panel._labels["search_field"]._text == ""
    # The full transcript is back, and the transcript header took focus.
    assert "2 giliran" in panel._labels["transcript_header"].text()
    assert panel._labels["transcript_header"].hasFocus()
