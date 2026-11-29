"""Undo history cards: identity-safe actions and non-blocking callbacks."""
from __future__ import annotations

from ui.tray_pages import PALETTES, PAGE_HISTORY, _at
from ui.tray_panel_model import _t


def build_history(panel, page) -> None:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QLabel, QLineEdit, QPushButton

    page.hide()
    panel._pages[PAGE_HISTORY] = page
    # R19 state: the search query and time window live on the panel, not the
    # snapshot — they are view filters over the transcript the snapshot carries.
    panel._history_query = getattr(panel, '_history_query', '')
    panel._history_filter = getattr(panel, '_history_filter', 'all')
    panel._history_since = ''
    panel._history_until = ''
    # ── header + Ringkasan hari ini card ──────────────────────────────
    panel._labels['history_count'] = _at(page, QLabel, 24, 40, 412, 16, '')
    panel._labels['summary_card'] = _at(page, QLabel, 24, 58, 412, 76, '')
    panel._labels['summary_title'] = _at(page, QLabel, 36, 62, 280, 16, '')
    summary_text = _at(page, QLabel, 36, 80, 412, 34, '')
    summary_text.setTextFormat(Qt.TextFormat.PlainText)
    summary_text.setWordWrap(True)
    panel._labels['summary_text'] = summary_text
    panel._labels['summary_note'] = _at(page, QLabel, 36, 116, 280, 14, '')
    jump = QPushButton('', page)
    jump.setGeometry(300, 112, 136, 22)
    jump.clicked.connect(lambda: _jump_transcript(panel))
    panel._buttons['summary_jump'] = jump
    # ── text search field ─────────────────────────────────────────────
    search = QLineEdit(page)
    search.setGeometry(24, 138, 412, 26)
    search.setPlaceholderText(_t('ui.panel.history.search_placeholder'))
    search.textChanged.connect(lambda text: _on_search(panel, text))
    panel._labels['search_field'] = search
    # ── time filter segmented buttons ────────────────────────────────
    for key, x in (('all', 24), ('morning', 124), ('afternoon', 224), ('evening', 324)):
        button = QPushButton('', page)
        button.setGeometry(x, 168, 96 if key != 'evening' else 112, 24)
        button.clicked.connect(lambda _checked=False, k=key: _set_filter(panel, k))
        panel._buttons[f'filter_{key}'] = button
    # ── transcript timeline ──────────────────────────────────────────
    panel._labels['transcript_header'] = _at(page, QLabel, 24, 196, 412, 14, '')
    for index in range(4):
        y = 214 + index * 26
        row = _at(page, QLabel, 24, y, 412, 22, '')
        row.setTextFormat(Qt.TextFormat.PlainText)
        panel._labels[f'transcript:{index}'] = row
    # ── undo cards (identity-safe, worker callback) ──────────────────
    # TWO cards, not four: board 13 gives the audit rows the column's lower
    # half, and pagination reaches the rest of the undo stack.
    for index in range(2):
        y = 320 + index * 50
        panel._labels[f'history_card:{index}'] = _at(page, QLabel, 24, y, 412, 42, '')
        dot = _at(page, QLabel, 40, y + 14, 10, 10, '')
        panel._labels[f'history_dot:{index}'] = dot
        label = _at(page, QLabel, 60, y + 6, 248, 22, '')
        label.setTextFormat(Qt.TextFormat.PlainText)
        panel._labels[f'history:{index}'] = label
        panel._labels[f'history_meta:{index}'] = _at(page, QLabel, 60, y + 26, 248, 14, '')
        button = QPushButton('', page)
        button.setGeometry(320, y + 10, 100, 24)
        button.clicked.connect(lambda _checked=False: undo_clicked(panel))
        panel._buttons[f'undo:{index}'] = button
    panel._labels['history_page'] = _at(page, QLabel, 112, 416, 230, 20, '')
    def move_page(delta):
        panel._history_page = getattr(panel, '_history_page', 0) + delta
        panel.refresh()
    for key, x, delta in (('prev', 24, -1), ('next', 352, 1)):
        button = QPushButton('', page)
        button.setGeometry(x, 414, 84, 24)
        button.clicked.connect(lambda _checked=False, d=delta: move_page(d))
        panel._buttons[f'history_{key}'] = button
    # ── board 13's action rows: the audit log, one row per action ────
    # The artboard's four rows are AUDIT entries (tool — status ● clock),
    # not undo entries; the undo stack keeps its own two cards above, with
    # pagination reaching the rest. A row is drawn from a real audit record
    # or not at all — no filler row that looks like activity.
    panel._labels['audit_header'] = _at(page, QLabel, 24, 444, 300, 14, '')
    for index in range(4):
        y = 460 + index * 24
        panel._labels[f'audit_row:{index}'] = _at(page, QLabel, 24, y, 412, 24, '')
        dot = _at(page, QLabel, 40, y + 8, 8, 8, '')
        panel._labels[f'audit_dot:{index}'] = dot
        text = _at(page, QLabel, 60, y + 4, 250, 16, '')
        text.setTextFormat(Qt.TextFormat.PlainText)
        panel._labels[f'audit_text:{index}'] = text
        when = _at(page, QLabel, 322, y + 4, 98, 16, '')
        when.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        panel._labels[f'audit_when:{index}'] = when
    status = _at(page, QLabel, 24, 604, 412, 22, '')
    status.setTextFormat(Qt.TextFormat.PlainText)
    status.setWordWrap(True)
    panel._labels['history_status'] = status
    export = QPushButton('', page)
    export.setGeometry(24, 630, 200, 28)
    export.clicked.connect(lambda: _export(panel))
    panel._buttons['export'] = export
    clear = QPushButton('', page)
    clear.setGeometry(236, 630, 200, 28)
    clear.clicked.connect(lambda: _clear(panel))
    panel._buttons['clear'] = clear


def undo_clicked(panel) -> None:
    """Run the guarded reversal on a worker; complete only on the Qt thread."""
    import threading
    from ui import qt_thread

    token = getattr(panel, '_history_visible_token', None)
    action = panel._actions.get('undo_guarded')
    if token is None or not callable(action) or getattr(panel, '_history_busy', False):
        return
    qt_thread.init_dispatcher()
    if qt_thread._dispatcher is None:
        panel._history_status = _t('ui.panel.history.worker_unavailable')
        panel.refresh()
        return
    owner = threading.get_ident()
    panel._history_busy = True
    panel._history_status = _t('ui.panel.history.working')
    panel.refresh()

    def run():
        try:
            _ok, message = action(token)
        except Exception as exc:  # noqa: BLE001
            message = f'{type(exc).__name__}: {exc}'
        def finish():
            panel._history_busy = False
            panel._history_status = (_t('ui.panel.history.changed') if message == 'changed'
                                     else str(message))
            panel.refresh()
        qt_thread.run_on_qt_thread(owner, finish)
    try:
        threading.Thread(target=run, name='history-undo', daemon=True).start()
    except RuntimeError as exc:
        panel._history_busy = False
        panel._history_status = str(exc)
        panel.refresh()


def _export(panel) -> None:
    result = panel._call('history_export')
    panel._history_status = _t('ui.panel.history.export_requested' if result
                               else 'ui.panel.history.export_failed')
    panel.refresh()


def _clear(panel) -> None:
    from PyQt6.QtWidgets import QMessageBox

    if getattr(panel, '_history_busy', False):
        return
    tokens = getattr(panel, '_history_all_tokens', ())
    if not tokens:
        return
    answer = QMessageBox.question(panel._window, _t('ui.panel.history.clear_title'),
                                  _t('ui.panel.history.clear_confirm'),
                                  QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                  QMessageBox.StandardButton.No)
    if answer != QMessageBox.StandardButton.Yes:
        return
    result = panel._call('history_clear_guarded', tokens)
    panel._history_status = _t('ui.panel.history.cleared' if result
                               else 'ui.panel.history.clear_changed')
    panel.refresh()


def _day_bounds(key: str) -> tuple[str, str]:
    """Map a time-filter key to a `[since, until]` window on today's date.

    Times are `YYYY-MM-DDTHH:MM:SS` so a string compare is chronological. The
    window is computed from the panel's own clock, not the transcript's: a
    filter is about when the user is looking, not what was recorded.
    """
    from datetime import date, timedelta

    today = date.today()
    if key == "morning":
        return (f"{today.isoformat()}T00:00:00", f"{today.isoformat()}T11:59:59")
    if key == "afternoon":
        return (f"{today.isoformat()}T12:00:00", f"{today.isoformat()}T17:59:59")
    if key == "evening":
        return (f"{today.isoformat()}T18:00:00",
                f"{(today + timedelta(days=1)).isoformat()}T00:00:00")
    return ("", "")


def _on_search(panel, text: str) -> None:
    """Store the query and repaint the transcript timeline under it."""
    panel._history_query = str(text or '')
    panel.refresh()


def _set_filter(panel, key: str) -> None:
    """Pick a time window and repaint the transcript under it."""
    panel._history_filter = str(key or 'all')
    panel._history_since, panel._history_until = _day_bounds(panel._history_filter)
    panel.refresh()


def _jump_transcript(panel) -> None:
    """From the summary card, clear the filters and focus the transcript.

    The summary describes the day; the transcript is the raw record. Jumping
    means showing the user the unfiltered timeline the summary was built from,
    not hiding the summary.
    """
    panel._history_query = ''
    panel._history_filter = 'all'
    panel._history_since = ''
    panel._history_until = ''
    field = panel._labels.get('search_field')
    if field is not None:
        try:
            field.clear()
        except Exception:                            # noqa: BLE001
            pass
    panel.refresh()
    header = panel._labels.get('transcript_header')
    if header is not None:
        try:
            header.setFocus()
        except Exception:                            # noqa: BLE001
            pass


def _paint_transcript(panel, snap, pal) -> None:
    """Draw the searchable, time-filtered transcript timeline."""
    from core import session_summary

    labels = panel._labels
    turns = [session_summary.Turn.from_entry(t) for t in snap.transcript]
    matched = session_summary.search(turns, getattr(panel, '_history_query', ''))
    windowed = session_summary.filter_by_time(
        matched, since=getattr(panel, '_history_since', ''),
        until=getattr(panel, '_history_until', ''))
    labels['transcript_header'].setText(
        _t('ui.panel.history.transcript_title', count=len(windowed)))
    for index in range(4):
        row = windowed[index] if index < len(windowed) else None
        label = labels[f'transcript:{index}']
        label.setVisible(row is not None)
        if row is None:
            label.setText('')
            continue
        who = _t('ui.panel.history.transcript_role_user' if row.role == 'user'
                 else 'ui.panel.history.transcript_role_assistant')
        when = row.time[11:16] if row.time else _t('ui.panel.history.transcript_no_time')
        label.setText(f"{when} · {who}: {row.text}")
        label.setToolTip(row.text)
        label.setStyleSheet(f"color:{pal['text']};")


def _paint_summary(panel, snap, pal) -> None:
    """Draw the Ringkasan hari ini card, marked as a model summary."""
    labels = panel._labels
    card = labels['summary_card']
    card.setStyleSheet(
        f"background:{pal['card']};border:1px solid {pal['line']};border-radius:12px;")
    labels['summary_title'].setText(_t('ui.panel.history.summary_title'))
    labels['summary_note'].setText(_t('ui.panel.history.summary_note'))
    summary = snap.summary
    if summary is None or not getattr(summary, 'text', ''):
        labels['summary_text'].setText(_t('ui.panel.history.summary_empty'))
    else:
        labels['summary_text'].setText(summary.text)
        labels['summary_text'].setToolTip(summary.text)
    jump = panel._buttons['summary_jump']
    jump.setText(_t('ui.panel.history.summary_jump'))
    jump.setEnabled(bool(snap.transcript))


def paint_history(panel, snap) -> None:
    from PyQt6.QtCore import Qt

    labels, buttons = panel._labels, panel._buttons
    rows = list(snap.history)
    panel._history_all_tokens = tuple(row.get('token') for row in rows)
    pages = max(1, (len(rows) + 1) // 2)
    page = max(0, min(getattr(panel, '_history_page', 0), pages - 1))
    panel._history_page = page
    visible = rows[page * 2:page * 2 + 2]
    panel._history_visible_token = visible[0].get('token') if page == 0 and visible else None
    pal = PALETTES[panel._theme]
    labels['history_count'].setText(snap.history_subtitle)
    # R19: summary card + searchable, filtered transcript timeline.
    _paint_summary(panel, snap, pal)
    _paint_transcript(panel, snap, pal)
    for index in range(2):
        row = visible[index] if index < len(visible) else None
        show_card = row is not None or (not rows and index == 0)
        for part in ('history_card', 'history', 'history_meta'):
            labels[f'{part}:{index}'].setVisible(show_card)
        labels[f'history_dot:{index}'].setVisible(row is not None)
        labels[f'history_card:{index}'].setStyleSheet(
            f"background:{pal['card']};border:1px solid {pal['line']};border-radius:12px;")
        labels[f'history_dot:{index}'].setStyleSheet(
            f"background:{pal['amber']};border-radius:5px;")
        name = labels[f'history:{index}']
        name.setTextFormat(Qt.TextFormat.PlainText)
        name.setText(str(row['label']) if row else
                     _t('ui.panel.history.empty' if snap.history_available
                        else 'ui.panel.history.unavailable') if show_card else '')
        name.setToolTip(str(row['label']) if row else '')
        labels[f'history_meta:{index}'].setText(
            _t('ui.panel.history.state.undoable' if page == 0 and index == 0
               else 'ui.panel.history.after_newer') if row else '')
        button = buttons[f'undo:{index}']
        button.setText(_t('ui.panel.undo'))
        button.setVisible(bool(row) and page == 0 and index == 0)
        button.setEnabled(bool(row) and page == 0 and index == 0
                          and row.get('token') is not None
                          and callable(panel._actions.get('undo_guarded'))
                          and not getattr(panel, '_history_busy', False))
        if row:
            button.setAccessibleName(f"{_t('ui.panel.undo')}: {row['label']}")
    labels['history_page'].setText(_t('ui.panel.history.page', page=page + 1, total=pages,
                                      count=len(rows)) if snap.history_available else '')
    for key, enabled in (('prev', page > 0), ('next', page + 1 < pages)):
        button = buttons[f'history_{key}']
        text = _t(f'ui.page.routines.{key}')
        button.setText('‹' if key == 'prev' else '›')
        button.setAccessibleName(text)
        button.setToolTip(text)
        button.setEnabled(enabled)
        button.setStyleSheet('text-align:center;padding:0;')
    # Time-filter segmented buttons: highlight the active one.
    active_filter = getattr(panel, '_history_filter', 'all')
    for key in ('all', 'morning', 'afternoon', 'evening'):
        button = buttons[f'filter_{key}']
        button.setText(_t(f'ui.panel.history.filter_{key}'))
        on = key == active_filter
        button.setEnabled(bool(snap.transcript))
        button.setStyleSheet(
            f"background:{pal['accent'] if on else pal['card']};"
            f"color:{pal['text'] if on else pal['muted']};"
            f"border:1px solid {pal['line']};border-radius:8px;" if on else
            f"background:{pal['card']};color:{pal['muted']};"
            f"border:1px solid {pal['line']};border-radius:8px;")
    labels['audit_header'].setText(_t('ui.panel.history.recent_audit'))
    # Board 13's action rows: one row per audit record, newest first — tool,
    # status word, clock. The dot carries the outcome colour; an outcome the
    # page has no word for prints as itself rather than being smothered.
    outcome_dots = {
        'done': pal['accent'], 'allowed': pal['accent'], 'run': pal['accent'],
        'requested': pal['amber'], 'awaiting': pal['amber'], 'held': pal['amber'],
        'failed': pal['red'], 'denied': pal['red'], 'expired': pal['muted'],
        'unverified': pal['muted'],
    }
    audit_rows = getattr(snap, 'audit', ()) or ()
    for index in range(4):
        row = audit_rows[index] if index < len(audit_rows) else None
        show_row = row is not None or (not audit_rows and index == 0)
        labels[f'audit_row:{index}'].setStyleSheet(
            f"background:{pal['card']};border-radius:12px;")
        labels[f'audit_row:{index}'].setVisible(show_row)
        labels[f'audit_dot:{index}'].setVisible(row is not None)
        labels[f'audit_text:{index}'].setVisible(show_row)
        labels[f'audit_when:{index}'].setVisible(show_row)
        if row is None:
            labels[f'audit_text:{index}'].setText(
                _t('ui.panel.audit.empty') if (not audit_rows and index == 0) else '')
            labels[f'audit_when:{index}'].setText('')
            continue
        when, tool, outcome = row
        labels[f'audit_text:{index}'].setText(
            f"{tool} — {_t(f'ui.panel.history.outcome.{outcome}') if outcome else ''}".rstrip(' —'))
        labels[f'audit_when:{index}'].setText(when)
        labels[f'audit_dot:{index}'].setStyleSheet(
            f"background:{outcome_dots.get(outcome, pal['muted'])};border-radius:4px;")
    labels['history_status'].setText(getattr(panel, '_history_status', ''))
    buttons['export'].setText(_t('ui.panel.history.export_undo'))
    buttons['clear'].setText(_t('ui.panel.history.clear_undo'))
    buttons['export'].setEnabled(callable(panel._actions.get('history_export')))
    buttons['clear'].setEnabled(bool(rows) and callable(panel._actions.get('history_clear_guarded'))
                                and not getattr(panel, '_history_busy', False))
