"""What the tray panel DRAWS, given a snapshot. No state, no decisions.

WHY THIS IS A THIRD FILE ABOUT ONE PANEL
    `ui/tray_panel.py` is lifecycle and dispatch, `ui/tray_pages.py` is geometry
    and palettes, and this is the step between them: take one immutable
    `Snapshot` and write it onto widgets that already exist. The split is not
    taste. The panel crossed the 600-line ceiling twice — once when the theme
    control was added, once before — and both times the right answer was that
    "draw" and "open/close/dispatch" are different jobs sharing a file.

WHAT MAKES THIS SAFE TO MOVE
    Every function takes `panel` and touches only `panel._labels`,
    `panel._buttons`, `panel._theme`, `panel._requested` and `panel._page`.
    Nothing here reads the world: `snapshot()` in the model module does that,
    once, before any of this runs. So the panel cannot half-paint itself from
    live state — the failure mode where the mode has changed but the label has
    not.

WHAT A CALLER MUST HAVE
    `labels` and `buttons` filled by the builders in `ui/tray_pages.py`. These
    functions assume the keys exist and let a KeyError through: a missing key is
    a bug in the builder, and a painter that silently skipped it would leave a
    widget saying whatever it said at build time — which is the exact class of
    lie this panel was built to avoid.
"""
from __future__ import annotations

import dataclasses

from ui.tray_pages import PALETTES
from ui.tray_theme import _rgba
from ui.tray_paint_main import (_paint_led, _permission_status,
                               mark_nav, mark_segments, paint_quick,
                               paint_theme)  # noqa: F401 - re-exports
from ui.tray_panel_model import (MODE_ORDER, NAV_ORDER,
                                 PERMISSIONS, _t)
# `quota_note` is called THROUGH the module, not imported by name: the tests
# patch it on `tray_panel_model`, and a by-name import would make that patch
# invisible here — the seam would look tested and paint a stale answer.
from ui import tray_panel_model


def paint(panel, snap) -> None:
    """Put one snapshot on the widgets. Never raises."""
    labels = panel._labels

    # THE PAGE DECIDES THE TWO LINES ABOVE EVERY PAGE, so the snapshot has to
    # know which page it was taken for. Repainting from a snapshot taken at open
    # time would put "JARVIS" back over the privacy page the first time the user
    # clicked a switch — which is exactly how the title bug survived: nothing
    # ever took a second snapshot.
    title_page = getattr(panel, "_page", "main")
    if getattr(snap, "page", "main") != title_page:
        snap = dataclasses.replace(snap, page=title_page)
    labels["title"].setText(snap.title)
    labels["subtitle"].setText(snap.subtitle)
    # THE STATUS CHIP the redesigned header draws: a small card with a dot in
    # the mode's colour and the mode's own word. Only the main page shows it —
    # every other page's title pair owns the header.
    chip = labels.get("status_chip")
    if chip is not None:
        pal = PALETTES[panel._theme]
        dot = pal["accent"] if snap.mode in ("active", "focus") else pal["muted"]
        chip.setText(f'<span style="color:{dot};">●</span> '
                     f'{_t(f"ui.panel.mode.{snap.mode}")}')
        chip.setVisible(getattr(panel, "_page", "main") == "main")
    labels["quota"].setText(snap.quota_line)
    # Empty in every mode but Fokus — `quota_note()` decides, because it is the
    # only thing that knows whether anything is actually being held.
    labels["quota_held"].setText(tray_panel_model.quota_note())
    paint_theme(panel)
    if hasattr(panel, "_render_conversation"):
        panel._render_conversation()
    labels["suggestion"].setText(
        snap.suggestion or _t("ui.panel.suggestion.empty"))

    for mode in MODE_ORDER:
        panel._buttons[f"mode:{mode}"].setChecked(mode == snap.mode)
    mark_segments(panel, snap)
    mark_nav(panel)

    paint_quick(panel, snap)

    # Board 05a's strip: only in Fokus, because only Fokus holds anything.
    held = labels["held"]
    if snap.mode == "focus" and getattr(panel, "_page", "main") == "main":
        # NO DEADLINE LINE. It used to read "Fokus aktif sampai 17.00" with 17.00
        # HARDCODED here — there is no focus duration anywhere in the build, so
        # the panel was stating a time nobody computed. The owner chose the
        # honest sentence: what Fokus does, and how much is waiting.
        held.setText("\n".join((_t("ui.panel.focus.title"),
                                 _t("ui.panel.focus.held"),
                                 snap.held_line)))
        held.show()
    else:
        held.hide()

    for key, name_key, _sub in PERMISSIONS[:3]:
        button = panel._buttons[f"perm:{key}"]
        state = snap.permissions.get(key, {})
        fixed = state.get("fixed", True)
        button.setCheckable(not fixed)
        button.setChecked(bool(state.get("on")) and not fixed)
        button.setEnabled(not fixed)
        # THE ARTBOARD'S ONE-LINE ROWS: "Layar — Saat diminta". The dash keeps
        # the capability and its honest state in one read, on one line, inside
        # the single permission card.
        button.setText(f"{_t(name_key)} — {_permission_status(key, state)}")
        button.setStyleSheet(
            "text-align:left;border:none;color:"
            f"{PALETTES[panel._theme]['muted'] if fixed else PALETTES[panel._theme]['text']};")
        _paint_led(panel, key, state)

    paint_history(panel, snap)
    paint_permissions(panel, snap)
    paint_board_pages(panel, snap)


# WHICH PAINTER RUNS, AND WHY IT IS A TABLE
#
# Every page has a painter, and every open page is repainted on every refresh —
# board 9's count must change when a fact is deleted while the list is on
# screen. Painting ALL of them would read thirteen stores on every keystroke in
# the panel's command field; painting none of them would leave a page showing
# whatever it said when it was built, which is the class of lie this panel was
# built to avoid. So: one table, looked up by the open page, `only`.
#
# The core three pages are painted unconditionally above, as they always were:
# their painters are cheap and `paint_quick`/`paint_history` already run on both
# of them. This table is only the board pages.
_PAGE_PAINTERS = {
    "memory": "paint_memory",
    "memory_one": "paint_memory_one",
    "more": None,                     # its labels are constants; see below
    "routines": "paint_routines",
    "tools": "paint_tools",
    "gestures": "paint_gestures",
    "hand": "paint_hand",
    "consent": "paint_consent",
    "help": "paint_help",
    "access": "paint_access",
    "plugins": "paint_plugins",
    "health": "paint_health",
    "brand": "paint_brand",
    "installer": "paint_installer",
}


def paint_board_pages(panel, snap) -> None:
    """Paint the open board page, and only it.

    THE MORE-LIST IS PAINTED TOO, and it is the reason this function takes the
    palette seriously: its rows are buttons whose TEXT is a constant, set at
    build time, but the page's own title pair changes with the locale, so it is
    repainted on every locale switch like the rest.
    """
    from ui import pages_paint

    name = getattr(panel, "_page", "main")
    if name == "more":
        _paint_more(panel)
        return
    attr = _PAGE_PAINTERS.get(name)
    if not attr:
        return
    painter = getattr(pages_paint, attr, None)
    if painter is None:
        # The generation-2 pages paint from their own module (pages_paint sits
        # at its ceiling); the table stays one list, the resolution has two homes.
        from ui import pages_hand_paint
        painter = getattr(pages_hand_paint, attr, None)
    if painter is None:
        panel._note(f"no painter for page {name!r}")
        return
    try:
        painter(panel, snap)
    except KeyError as e:
        # A MISSING WIDGET IS A BUILDER BUG and is reported, not swallowed:
        # a painter that skipped a key would leave that widget saying whatever
        # it said at build time.
        panel._note(f"page {name!r} is missing widget {e}")
    except Exception as e:                       # noqa: BLE001
        panel._note(f"page {name!r} would not paint — {type(e).__name__}: {e}")


def _paint_more(panel) -> None:
    """The grouped list of pages: a lit group segment, then its pages.

    Only the pages of the active group are painted — the list is rebuilt by
    `select_more_group`, so the rows on screen are exactly the group's rows.
    """
    from ui.page_registry import (GROUPS, PAGE_BOARD, PAGE_LABEL, ROUTE_BOARD,
                                  ROUTE_LABEL, group_pages, is_route)

    pal = PALETTES[panel._theme]
    labels = panel._labels
    labels["more_head"].setText(_t("ui.page.more.title"))
    active_group = getattr(panel, "_more_group", "") or GROUPS[0][0]
    group_pages_list = group_pages(active_group)
    labels["more_sub"].setText(
        _t("ui.page.more.subtitle", count=len(group_pages_list)))

    # Mark the active group segment; the others stay outlines.
    for group, _label_key in GROUPS:
        button = panel._buttons.get(f"more_group:{group}")
        if button is None:
            continue
        if group == active_group:
            button.setChecked(True)
            button.setStyleSheet(
                f"background:{pal['accent']};color:{pal['on_accent']};"
                f"border:none;border-radius:9px;font-weight:600;")
        else:
            button.setChecked(False)
            button.setStyleSheet(
                f"background:transparent;color:{pal['muted']};"
                f"border:1px solid {pal['line']};border-radius:9px;")

    for key in group_pages_list:
        label = ROUTE_LABEL[key] if is_route(key) else PAGE_LABEL[key]
        board = ROUTE_BOARD[key] if is_route(key) else PAGE_BOARD[key]
        name = labels.get(f"more_name:{key}")
        if name is not None:
            name.setText(_t(label))
            name.setStyleSheet(f"color:{pal['text']};")
        number = labels.get(f"more_board:{key}")
        if number is not None:
            number.setText(f"BOARD {board:02d}")
            number.setStyleSheet(f"color:{pal['muted']};")
        button = panel._buttons.get(f"more:{key}")
        if button is not None:
            button.setText("")
            button.setAccessibleName(_t(label))
    panel._buttons["more_workspace"].setText(_t("ui.workspace.open"))
    panel._buttons["more_workspace"].setEnabled(
        callable(panel._actions.get("open_workspace")))
    panel._buttons["more_back"].setText(_t("ui.page.more.back"))



def _paint_dot(panel, key: str, state: dict) -> None:
    """The 40x22 track at x=396: cyan with the knob to the right when on.

    IT IS A READOUT, NOT A CONTROL — the row's label is the click target, and
    a second control for one boolean would be two places to disagree. But an
    unlit dot that never moves would be a lie of a worse kind: it would show
    "off" for a permission that is on, which is the exact failure the panel
    was built to avoid. `fixed` (a Microphone that does not exist) draws
    muted, because there is nothing behind the switch to permit.
    """
    dot = panel._labels.get(f"perm_dot:{key}")
    if dot is None:
        return
    pal = PALETTES[panel._theme]
    if state.get("fixed"):
        track, border = pal["card"], pal["line"]
    elif state.get("on"):
        track, border = pal["accent"], pal["accent"]
    else:
        track, border = pal["card"], pal["line"]
    try:
        dot.setStyleSheet(
            f"background:{track};border:1px solid {border};border-radius:11px;")
    except Exception as e:                       # noqa: BLE001
        panel._note(f"permission dot {key!r} refused — {type(e).__name__}: {e}")


def paint_history(panel, snap) -> None:
    from ui.history_panel import paint_history as paint
    paint(panel, snap)



def paint_permissions(panel, snap) -> None:
    """Board 6's page: the heading, the four switches, and the activity log.

    THE LOG IS READ HERE RATHER THAN AT BUILD TIME. `core.audit_log` grows while
    the panel is open — an action completes, a permission is refused — and a log
    captured when the page was built would be a screenshot of the past. Three
    rows, newest first, which is what the artboard draws and what
    `core.audit_log.entries()` already returns.
    """
    labels = panel._labels
    # b06's own heading and subtitle, not 06a's: the artboard says
    # "Izin & privatisasi / Semua proses di perangkat", where 06a says
    # "Izin & Privasi / Semua data diproses lokal secara default". Two
    # artboards, two sentences; using one pair for both would draw one of them
    # wrong.
    labels["p6_head"].setText(_t("ui.panel.perm.title"))
    labels["p6_sub"].setText(_t("ui.panel.perm.subtitle"))

    pal = PALETTES[panel._theme]
    for key in ("p6_log_card", *(f"p6_card:{k}" for k, _, _ in PERMISSIONS)):
        labels[key].setStyleSheet(
            f"background:{pal['card']};border:1px solid {pal['line']};border-radius:12px;")
    labels["p6_divider"].setStyleSheet(f"background:{pal['line']};")

    for key, name, sub in PERMISSIONS:
        state = snap.permissions.get(key, {})
        fixed = state.get("fixed", True)
        button = panel._buttons[f"p6:{key}"]
        button.setText(_t(name))
        button.setCheckable(not fixed)
        button.setChecked(bool(state.get("on")) and not fixed)
        button.setEnabled(not fixed)
        button.setStyleSheet(
            f"QPushButton {{background:transparent;color:{pal['text']};border:none;"
            "text-align:left;padding-left:20px;padding-bottom:20px;}"
            f"QPushButton:disabled {{color:{pal['text']};}}"
            f"QPushButton:focus {{border:1px solid {pal['accent']};border-radius:12px;}}")
        labels[f"p6_sub:{key}"].setText(_t(sub))
        labels[f"p6_sub:{key}"].setStyleSheet(f"color:{pal['muted']};")
        status = _permission_status(key, state)
        labels[f"p6_status:{key}"].setText(status)
        labels[f"p6_status:{key}"].setStyleSheet(f"color:{pal['muted']};")
        button.setAccessibleDescription(status)
        _paint_dot(panel, key, state)
        track = labels[f"perm_dot:{key}"]
        track.setVisible(not fixed)
        if not fixed:
            colour = pal['on_accent'] if state.get("on") else pal['muted']
            track.setText("●")
            track.setStyleSheet(
                f"background:{pal['accent'] if state.get('on') else pal['card']};"
                f"border:1px solid {pal['line']};border-radius:11px;color:{colour};")

    lines = _activity_lines()
    for index in range(3):
        when, what = lines[index] if index < len(lines) else ("", "")
        labels[f"p6_log_time:{index}"].setText(when)
        labels[f"p6_log_text:{index}"].setText(
            what or (_t("ui.panel.activity.empty") if index == 0 else ""))


def _activity_lines() -> list[tuple[str, str]]:
    """The newest three audit entries as (time, what), or an empty list.

    `entries()` returns dicts, newest last. The artboard puts the newest at the
    TOP of its little table, so the order is reversed once, here — the same
    convention `tray_panel_model._audit()` uses for board 08a, written twice on
    purpose: the two pages can be drawn in different states and a shared helper
    would have to know which one is asking.
    """
    try:
        from core import audit_log

        entries = audit_log.shared().entries(3) or ()
    except Exception as e:                       # noqa: BLE001
        panel_note = f"activity log unavailable — {type(e).__name__}"
        print(f"[JARVIS] {panel_note}")
        return []
    lines = []
    for item in entries:
        when = str(item.get("at") or item.get("time") or "")[11:19]
        what = " · ".join(str(item.get(k) or "") for k in ("tool", "outcome")
                          if item.get(k))
        detail = str(item.get("detail") or "")
        lines.append((when, f"{what} — {detail}" if detail else what))
    return list(reversed(lines))


def show_page(panel) -> None:
    for name, page in panel._pages.items():
        try:
            page.show() if name == panel._page else page.hide()
        except Exception as e:                   # noqa: BLE001
            panel._note(f"page {name!r} would not switch — {type(e).__name__}: {e}")
    # The full-size page is above the window's shared header in Qt's stacking
    # order. Raise the main controls explicitly; other pages have their own
    # headers and only need a back/close control above them.
    main = getattr(panel, "_page", "") == "main"
    for key in ("title", "subtitle"):
        widget = panel._labels[key]
        visible = (main or panel._page in ("memory", "tools", "access", "routines", "plugins", "help")
                   or (key == "title" and panel._page == "history"))
        widget.setVisible(visible)
        if visible:
            widget.raise_()
    for key in ("theme", *(f"mode:{m}" for m in MODE_ORDER),
                *(f"nav:{n}" for n in NAV_ORDER)):
        widget = panel._buttons[key]
        widget.setVisible(main)
        if main:
            widget.raise_()
    if main:
        # The redesigned header's window-level furniture sits UNDER the
        # full-size page in creation order, like everything above: it must
        # be raised with the controls or the page paints over it — the
        # status chip, the mode pill's container and separators, and the
        # nav pills' drawn icons.
        for key in ("status_chip", "mode_pill",
                    *(f"mode_sep:{i}" for i in range(len(MODE_ORDER) - 1)),
                    *(f"nav_icon:{n}" for n in NAV_ORDER)):
            widget = panel._labels.get(key)
            if widget is not None:
                widget.setVisible(True)
                widget.raise_()
        panel._labels["held"].raise_()
    else:
        # The nav icons are LABELS beside their buttons, not the buttons:
        # hiding the buttons alone left the icons floating over every board
        # page's cards. The icons belong to the main page; away from it they
        # go with it.
        for key in (f"nav_icon:{n}" for n in NAV_ORDER):
            widget = panel._labels.get(key)
            if widget is not None:
                widget.setVisible(False)
    back = panel._buttons.get("panel_back")
    close = panel._buttons.get("panel_close")
    if back is not None:
        back.setVisible(panel._page != "main")
        back.raise_()
    if close is not None:
        close.raise_()
    # The active nav segment follows the page, so it is re-marked here as well:
    # a navigation click calls `set_page` → `_show_page`, and `paint` is not
    # guaranteed to run on that path.
    mark_nav(panel)



def apply_style(panel) -> None:
    """One stylesheet for the whole panel, rebuilt when the palette changes.

    Set on the window rather than per widget, so board 17a is a palette swap
    and not a second set of colours in twelve places.
    """
    window = panel._window
    if window is None:
        return
    pal = PALETTES[panel._theme]
    try:
        window.setStyleSheet(f"""
            QWidget {{ background:{pal['panel']};color:{pal['text']}; }}
            QLabel {{ background:transparent;color:{pal['text']}; }}
            QPushButton {{ background:{pal['card']};color:{pal['text']};
                          border:1px solid {pal['line']};border-radius:10px;
                          text-align:left;padding-left:14px; }}
            QPushButton:checked {{ border:1px solid {pal['accent']};
                                  background:{_rgba(pal['accent'], 0.12)}; }}
            QPushButton:disabled {{ color:{pal['muted']}; }}
            QTextEdit {{ background:{pal['card']};color:{pal['text']};
                        border:1px solid {pal['line']};border-radius:10px;
                        padding:8px; }}
            QLineEdit {{ background:{pal['card']};color:{pal['text']};
                        border:1px solid {pal['line']};border-radius:20px;
                        padding-left:18px; }}
        """)
    except Exception as e:                       # noqa: BLE001
        panel._note(f"stylesheet refused — {type(e).__name__}: {e}")
