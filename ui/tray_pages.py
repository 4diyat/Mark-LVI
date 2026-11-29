"""The three pages of the tray panel, and the two palettes they are drawn in.

WHY THIS IS A SECOND MODULE
    Boards 5, 23, 26, 27 and 28 are five artboards of ONE 460x660 panel. The
    widget that owns it (`ui/tray_panel.py`) is about lifecycle, dispatch and
    truth; the widgets below are about geometry — a dozen fixed coordinates per
    page, transcribed from the artboard and nowhere else. Splitting them is not
    tidiness: the module ceiling for `ui/` is 600 lines and the panel crossed
    it, which is the rule doing its job.

    It is also the split that makes the palette honest. Board 17a is the SAME
    panel in light colours, so the colours are a table here and the pages read
    it by name. A second widget for the light theme — the obvious way to build
    it — would be two panels to keep in step forever.

WHAT IS IN HERE
    `PALETTES`          dark (boards 5/23/27) and light (board 17a), taken from
                        the design tokens (`ui/tokens.py`) rather than retyped by eye.
    `build_main()`      boards 5 and 05a: four quick actions, the quota line,
                        three switches and the command field. The segments and
                        the hold strip live on the panel itself, because both
                        are shared with the other pages' header.
    `build_history()`   board 08a: four undoable rows, the audit tail, and the
                        two buttons at the bottom.
    `build_permissions()` board 6: IZIN AKSES over four switches at the
                        artboard's 72 px pitch, the activity log, and the
                        two buttons beneath it.

    Every function takes `(panel, page)` and fills `panel._labels` and
    `panel._buttons`. They are functions rather than methods because they hold
    no state of their own — if one of them ever needs some, that is a sign the
    value belongs on the panel.
"""
from __future__ import annotations

from ui.tray_panel_model import (ALL_QUICK_KEYS, PERMISSIONS,
                                QUICK_ACTIONS, _t)  # noqa: F401 — used below
from ui import palette

# The artboard size. Defined here because this is the module that owns
# geometry; the panel imports it so the two cannot disagree.
PANEL_W, PANEL_H = 460, 660

# Shared page geometry. The main page uses a compact two-column card grid and
# a conversation view; secondary-page coordinates retain their existing layout.
GEOMETRY = {
    # section headers: (x, y, w, h)
    "quick_header":      (24, 168, 200, 16),
    "suggestion_header": (24, 366, 200, 16),
    "perm_header":       (24, 446, 200, 16),
    # THE REDESIGNED MAIN PAGE (design/redesign/artboard-tray-panel.png):
    # full-width quick cards stacked with their icon gutter and chevron, the
    # honest conversation slot (hidden while the session is empty), the three
    # permission rows in ONE card with truth-coloured LEDs, and the command
    # pill. The mode pill, nav pills and their icons are window-level and are
    # placed in `tray_panel._build_body`.
    "quick_row_y": 190, "quick_row_h": 56, "quick_pitch": 62,
    "quick_x": 24, "quick_width": 412,
    # the suggestion card the artboard draws and this panel did not
    "suggestion_card":     (24, 380, 412, 62),
    "suggestion_bar":      (24, 392, 3, 38),
    "suggestion_title":    (44, 396, 372, 20),
    "suggestion_quota":    (44, 416, 372, 18),
    # BOARD 23'S SECOND QUOTA SENTENCE. The artboard draws it INSIDE the card, at
    # y=548 of a layout whose card sits at 504. This panel's card sits at 380 and
    # is 62 px tall — board 5's, pinned by `tests/test_tray_geometry.py` — and a
    # third line does not fit in 62 px without changing the card the other board
    # is measured against. So it sits directly BENEATH the card: same column,
    # same type, 4 px of air. The line is blank outside Fokus, where nothing is
    # being held and the sentence would be false.
    "quota_held":          (44, 446, 372, 18),
    # the three permission rows inside one card: LED at x=40, text at x=68
    "perm_card": (24, 462, 412, 112),
    "perm_row_y": 470, "perm_pitch": 32, "perm_row_h": 26,
    "perm_led_x": 40, "perm_text_x": 68,
    # the command line, and the send disc the artboard draws at cx=404
    "field": (24, 596, 412, 44),
    # A 38 px disc whose CENTRE is the artboard's circle centre: the circle is
    # drawn by centre, a QPushButton by its corner. It sits INSIDE the pill's
    # right edge, as the artboard draws it.
    "send":  (390, 599, 38, 38),

    # ── BOARD 6'S PAGE ────────────────────────────────────────────────────
    # The artboard is 460x640 and the panel is 460x660, so the extra 20 px sits
    # BETWEEN the last permission row and the activity log: rows 1-4 keep the
    # artboard's y exactly (106 + i*72), and everything from the log down is
    # shifted +20. Nothing above the log moves, which is what makes this a fit
    # rather than a re-layout. `tests/test_tray_geometry.py` compares this
    # table with `build.py: b06()`.
    "p6_head":        (24, 34, 412, 22),      # "Izin & privatisasi"
    "p6_sub":         (24, 54, 412, 18),      # "Semua proses di perangkat"
    "p6_perm_header": (24, 92, 240, 16),      # "IZIN AKSES"
    "p6_row_y": 106, "p6_pitch": 72,          # card tops
    "p6_card": (24, 62, 412),                 # x, height, width
    "p6_name": (44, 26),                      # name inside the card
    "p6_sub_off": (44, 45),                   # subtitle inside the card
    "p6_toggle_x": 378, "p6_toggle_dy": 20,
    "p6_log_header": (24, 432, 240, 16),      # "LOG AKTIVITAS" (412 + 20)
    "p6_log_card": (24, 446, 412, 118),
    "p6_log_row_y": 468, "p6_log_pitch": 32,  # 448 + 20, same 32 px pitch
    "p6_log_time_x": 40, "p6_log_text_x": 92,
    "p6_divider": (24, 576, 412, 1),          # 556 + 20
    "p6_clear":  (24, 594, 200, 40),          # 574 + 20
    "p6_export": (236, 594, 200, 40),

    # ── boards 9 and 10: memory ──────────────────────────────────────────
    # NO ROWS IN THIS TABLE FOR THE MEMORY PAGES, and that is a deliberate
    # omission rather than an oversight. Board 9 used to draw a FIXED number
    # of rows transcribed here (six cards, a "dan N lagi" line) until the
    # list migrated to `components.scroll_list` (design principle 2: everything
    # that grows scrolls). The memory pages now take every number from
    # `ui/tokens` and build their rows in `pages_memory.populate_memory`, so a
    # geometry row here would describe a control the build no longer draws —
    # a registry entry is a claim, and a claim about a widget that does not
    # exist is the kind of silent drift this table exists to prevent.
    # Board 9's COUNT ("N hal yang JARVIS ingat") lives in the shared header,
    # formatted from the store at paint time; it is not a geometry fact.

    # ── the list that reaches every board page ───────────────────────────
    # The more page is grouped (R3): a header, a row of group segments, a
    # scroll list of the active group's pages, and a footer. The list sits
    # between the segments and the footer; the footer holds Back and the
    # "open workspace" action side by side.
    "more_head": (24, 30, 412, 24),
    "more_sub":  (24, 54, 412, 18),
    "more_list": (24, 124, 412, 468),
    "more_back": (24, 602, 190, 36),
    "more_workspace": (230, 602, 198, 36),

    # ── boards 11 and 12: routines, quick tools ──────────────────────────
    "rt_head":    (24, 30, 412, 24),
    "rt_count":   (24, 54, 412, 18),
    "rt_section": (24, 86, 240, 16),
    "rt_absent":  (24, 168, 412, 44),     # "tidak ada rutinitas terjadwal"
    "rt_suggest": (24, 226, 240, 16),
    "rt_suggest_note": (24, 248, 412, 40),
    "rt_pause":   (24, 600, 220, 36),

    "tl_head":        (24, 30, 412, 24),
    "tl_clip_header": (24, 70, 240, 16),
    "tl_clip":        (24, 94, 412, 40),
    "tl_kind":        (24, 138, 412, 18),
    "tl_btns_y": 166,
    "tl_find_header": (24, 214, 300, 16),
    "tl_find_field":  (24, 236, 412, 34),
    "tl_hits_y": 282,
    "tl_snap_header": (24, 366, 240, 16),
    "tl_snap_absent": (24, 388, 412, 40),

    # ── boards 19, 7, 13 ─────────────────────────────────────────────────
    "gs_head":   (24, 30, 412, 24),
    "gs_absent": (24, 404, 412, 20),
    "gs_note":   (24, 432, 412, 44),

    "cn_head":  (24, 30, 412, 24),
    "cn_step":  (24, 54, 412, 18),
    "cn_name":  (24, 96, 412, 26),
    "cn_why":   (24, 130, 412, 40),
    "cn_when":  (24, 178, 412, 20),
    "cn_done":  (24, 230, 412, 40),
    "cn_allow": (24, 600, 200, 40),
    "cn_deny":  (236, 600, 200, 40),

    "hp_head":       (24, 30, 412, 24),
    "hp_dictate_h":  (24, 78, 240, 16),
    "hp_dictate":    (24, 100, 412, 44),
    "hp_read_h":     (24, 176, 240, 16),
    "hp_read":       (24, 198, 412, 44),
    "hp_form_h":     (24, 274, 240, 16),
    "hp_form_absent": (24, 296, 412, 44),

    # ── board 5.2: the Health / Status page (R18) ────────────────────────
    "hl_head":     (24, 92, 412, 20),
    "hl_sub":      (24, 114, 412, 18),
    "hl_rows_y": 140, "hl_pitch": 70, "hl_card_h": 62,
    "hl_diag":     (24, 495, 200, 40),
    "hl_diag_result": (24, 545, 412, 40),

    # ── boards 14, 15, 16, 18, 21, 22 ────────────────────────────────────
    "sec_head":    (24, 30, 412, 24),
    "sec_levels":  (24, 78, 240, 16),
    "sec_rows_y": 92, "sec_pitch": 66,
    "sec_guest_h": (24, 300, 240, 16),
    "sec_guest":   (24, 322, 412, 40),
    "sec_os_h":    (24, 386, 240, 16),
    "sec_os":      (24, 408, 412, 40),

    "ac_head":     (24, 30, 412, 24),
    "ac_lang_h":   (24, 78, 240, 16),
    "ac_lang_y": 100,
    "ac_size_h":   (24, 164, 240, 16),
    "ac_size_note": (24, 186, 412, 18),
    "ac_size_y": 212,
    "ac_motion_h": (24, 272, 240, 16),
    "ac_motion":   (24, 294, 220, 36),
    "ac_gest_h":   (24, 356, 240, 16),
    "ac_gest":     (24, 378, 412, 40),

    "pl_head":     (24, 30, 412, 24),
    "pl_count":    (24, 54, 412, 18),
    "pl_section":  (24, 84, 240, 16),
    "pl_rows_y": 104, "pl_pitch": 56,
    "pl_phone_h":  (24, 470, 240, 16),
    "pl_phone":    (24, 492, 412, 24),
    "pl_phone2":   (24, 518, 412, 40),

    "br_head":     (24, 30, 412, 24),
    "br_icons_h":  (24, 272, 240, 16),
    "br_app":      (24, 372, 412, 20),
    "br_spec":     (24, 404, 412, 40),

    "in_head":     (24, 30, 412, 24),
    "in_sub":      (24, 54, 412, 18),
    "in_rows_y": 92,

}

# Which page the panel is showing. Board 08a and 27 are pages, not other
# windows: a tray panel that spawns three windows is three things to close.
PAGE_MAIN, PAGE_HISTORY, PAGE_PRIVACY = "main", "history", "privacy"

# THE FULL SET, from the registry rather than a second list. `more` is the list
# that reaches the board pages, so it belongs with them and not with the three
# the panel has always had.
from ui.page_registry import ALL_PAGES as _PAGES  # noqa: E402  (after the constants)

PAGES = _PAGES


# Boards 5/23/27 (dark) and 28 (light), transcribed from the design tokens (`ui/tokens.py`)
# so the two cannot disagree without a test failing. The keys are what the
# stylesheet below reads, not what Qt calls them.
# The panel's three themes are written ONCE, in `ui/palette.PANEL`. This
# module reads them rather than re-typing the hex strings: the dark theme
# derives from the app palette there, and a colour changed in `palette.py`
# is changed for the panel too. Every painter reads these keys.
PALETTES = palette.PANEL


def panel_position(screen, size=(PANEL_W, PANEL_H), point=None) -> tuple[int, int]:
    """Where the panel goes, given the screen's available rectangle.

    Pure, and that is the point: the interesting part of a tray panel is not
    its paint, it is that it opens INSIDE the screen no matter where the
    taskbar is. A panel that opens off the bottom edge is the classic tray bug,
    and it is a two-line bug that a screenshot review never catches.

    `point` is the tray icon's position when the platform reports one. Without
    it the panel goes bottom-right, which is where a Windows tray lives; the
    clamp below is what keeps it on screen when it does not.
    """
    left, top = int(screen.x()), int(screen.y())
    width, height = int(screen.width()), int(screen.height())
    w, h = int(size[0]), int(size[1])

    if point is None:
        x = left + width - w - 12
        y = top + height - h - 12
    else:
        px, py = int(point[0]), int(point[1])
        # Above the icon and right-aligned to it, which is where a tray menu
        # opens on Windows and macOS alike.
        x = px - w + 24
        y = py - h - 8
    x = max(left, min(x, left + width - w))
    y = max(top, min(y, top + height - h))
    return x, y


def build_main(panel, page) -> None:
    """Build the main panel's quick cards, session chat and controls.

    THE REDESIGNED ARTBOARD'S MAIN PAGE (design/redesign/ stage 2): the four
    quick actions are full-width cards with an icon gutter and a chevron, the
    conversation is an HONEST SLOT — hidden while the session is empty, shown
    in the same area when there is something to read — and the permissions are
    three rows in one card with truth-coloured LEDs. Widgets are BUILT here
    and PLACED by `tray_paint.paint_quick`, because what is live depends on
    the mode and the transcript, both of which change while the panel is open.
    """
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QLabel, QLineEdit, QPushButton, QTextEdit

    panel._pages = {PAGE_MAIN: page}
    g = GEOMETRY

    panel._labels["quick_header"] = _at(
        page, QLabel, *g["quick_header"], _t("ui.panel.section.quick"))
    # Build once; paint_quick places only the actions for the current mode.
    for key in ALL_QUICK_KEYS:
        button = QPushButton("", page)
        button.setGeometry(g["quick_x"], g["quick_row_y"],
                           g["quick_width"], g["quick_row_h"])
        button.clicked.connect(lambda _checked=False, k=key: panel.press_quick(k))
        button.hide()                       # `paint_quick` shows the live ones
        panel._buttons[f"quick:{key}"] = button
        # The card's icon and chevron are drawn pixmaps (`ui/tray_glyphs`),
        # placed and recolored by the painter next to the card they belong to.
        for name, w in ((f"quick_icon:{key}", 20), (f"quick_chev:{key}", 16)):
            label = _at(page, QLabel, 0, 0, w, w, "")
            label.hide()
            panel._labels[name] = label

    # Keep the existing snapshot fields for focus/quota consumers, but do not
    # invent a suggestion or a conversation from the static mockup.
    for key in ("suggestion_header", "suggestion_card", "suggestion_bar",
                "suggestion", "quota", "quota_held"):
        panel._labels[key] = _at(page, QLabel, 0, 0, 1, 1, "")
        panel._labels[key].hide()

    # THE HONEST CONVERSATION SLOT. An empty session draws no box — the old
    # panel showed a 194 px read-only field of nothing, which is the slot
    # equivalent of a lie. When the transcript has content, `paint_quick`
    # shows the view here, in place of the quick cards.
    chat = QTextEdit(page)
    chat.setGeometry(24, 190, 412, 242)
    chat.setReadOnly(True)
    chat.setAccessibleName(_t("ui.panel.chat.title"))
    chat.hide()
    panel._conversation = chat
    panel._render_conversation()

    panel._labels["perm_header"] = _at(
        page, QLabel, *g["perm_header"], _t("ui.panel.section.permissions"))
    # The artboard's ONE permission card with three rows. The card is the
    # surface; each row's label is the click target (a fixed row refuses in
    # `press_permission`), and the LED is a readout, never a control.
    card_x, card_y, card_w, card_h = g["perm_card"]
    panel._labels["perm_group_card"] = _at(
        page, QLabel, card_x, card_y, card_w, card_h, "")
    for index, (key, name, _sub) in enumerate(PERMISSIONS[:3]):
        y = g["perm_row_y"] + index * g["perm_pitch"]
        button = QPushButton(_t(name), page)
        button.setGeometry(g["perm_text_x"], y, card_w - (g["perm_text_x"] - card_x) - 16,
                           g["perm_row_h"])
        button.setCheckable(True)
        button.setStyleSheet("text-align:left;border:none;")
        button.clicked.connect(
            lambda checked=False, k=key: panel.press_permission(k, checked))
        panel._buttons[f"perm:{key}"] = button
        led = _at(page, QLabel, g["perm_led_x"], y + 7, 12, 12, "")
        led.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        panel._labels[f"perm_led:{key}"] = led

    field = QLineEdit(page)
    field.setPlaceholderText(_t("ui.panel.command.placeholder"))
    field.setGeometry(*g["field"])
    field.returnPressed.connect(panel.submit_command)
    panel._field = field
    # The send control is a disc INSIDE the pill's right edge, as the artboard
    # draws it; the field keeps its text clear of the disc.
    send = QPushButton(_t("ui.panel.command.send"), page)
    send.setGeometry(*g["send"])
    send.setStyleSheet("border-radius:19px;padding:0;")
    send.clicked.connect(lambda _checked=False: panel.submit_command())
    panel._buttons["send"] = send
    status = QLabel(page)
    status.setGeometry(24, 644, 412, 14)
    status.setTextFormat(Qt.TextFormat.PlainText)
    status.setStyleSheet("color:#c5d9ec; font-size:10px; background:transparent;")
    panel._labels["command_status"] = status


def prepare_quick_draft(panel, key: str) -> bool:
    """Focus the input, prefilling only an empty draft. Never send on click."""
    field = panel._field
    if field is None or key not in {"chat", "summarize", "analyze", "create"}:
        return False
    if key != "chat" and not str(field.text() or "").strip():
        field.setText(_t(f"ui.panel.card.{key}.prompt"))
    field.setFocus()
    return True


def add_message(panel, role: str, text: str) -> None:
    """Append a real exchange on the Qt thread; never persist it to disk."""
    if role not in ("user", "assistant") or not str(text or "").strip():
        return
    panel._messages.append((role, str(text).strip()))
    del panel._messages[:-100]
    panel._render_conversation()


def render_conversation(panel) -> None:
    from html import escape

    view = getattr(panel, "_conversation", None)
    if view is None:
        return
    pal = PALETTES[panel._theme]
    if not panel._messages:
        body = f'<p style="color:{pal["muted"]}">{escape(_t("ui.panel.chat.empty"))}</p>'
    else:
        parts = []
        for role, text in panel._messages:
            align = "right" if role == "user" else "left"
            name = (_t("ui.panel.chat.you") if role == "user"
                    else str(getattr(panel, "_assistant_label", "JARVIS")))
            background = pal["accent"] if role == "user" else pal["base"]
            foreground = pal["on_accent"] if role == "user" else pal["text"]
            content = escape(text).replace("\n", "<br>")
            parts.append(
                f'<table align="{align}" width="90%" cellpadding="7" '
                f'bgcolor="{background}"><tr><td style="color:{foreground}">'
                f'<b>{escape(name)}</b><br>{content}</td></tr></table><br>')
        body = "".join(parts)
    view.setHtml(body)
    bar = view.verticalScrollBar()
    if bar is not None:
        bar.setValue(bar.maximum())


def build_history(panel, page) -> None:
    from ui.history_panel import build_history as build
    build(panel, page)


def build_permissions(panel, page) -> None:
    """Board 6: IZIN AKSES, the activity log, and the two buttons under it.

    WHY THIS REPLACED `build_privacy()`, BY OWNER RULING (2026-11-22)
        Two artboards draw "the permissions page" and they are almost disjoint.
        `b06` has `IZIN AKSES`, a 72 px row pitch, a `LOG AKTIVITAS` card and
        `Ekspor log` / `Hapus riwayat`. `n11` (board 06a) has `INDIKATOR
        PRIVASI`, `IZIN EKSPLISIT`, a `MODE TAMU` card and `Hapus semua data
        lokal`.

        `n11` can never be drawn faithfully, and that is why it lost: its MODE
        TAMU card was already deleted by an earlier ruling — guest mode needs
        every surface to stop reading memory and history, and nothing does that
        — so the artboard requires a control this build may not draw. `b06`
        asks for nothing that contradicts a ruling.

    The four permissions are the SAME `PERMISSIONS` rows as board 5, so a switch
    means the same thing on every page.
    """
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QLabel, QPushButton
    page.hide()
    panel._pages[PAGE_PRIVACY] = page
    g = GEOMETRY

    panel._labels["p6_head"] = _at(page, QLabel, *g["p6_head"], "")
    panel._labels["p6_sub"] = _at(page, QLabel, *g["p6_sub"], "")
    panel._labels["p6_perm_header"] = _at(
        page, QLabel, *g["p6_perm_header"], _t("ui.panel.section.access"))

    card_x, card_h, card_w = g["p6_card"]
    for index, (key, name, sub) in enumerate(PERMISSIONS):
        y = g["p6_row_y"] + index * g["p6_pitch"]
        card = _at(page, QLabel, card_x, y, card_w, card_h, "")
        card.setStyleSheet(
            f"background:{PALETTES['dark']['card']};"
            f"border:1px solid {PALETTES['dark']['line']};border-radius:12px;")
        panel._labels[f"p6_card:{key}"] = card
        # The entire card is the click target. The readouts above it must be
        # transparent to mouse input so clicking the switch also toggles it.
        button = QPushButton(_t(name), page)
        button.setCheckable(True)
        button.setGeometry(card_x, y, card_w, card_h)
        button.clicked.connect(
            lambda checked=False, k=key: panel.press_permission(k, checked))
        panel._buttons[f"p6:{key}"] = button
        sub_label = _at(page, QLabel, g["p6_name"][0],
                        y + g["p6_sub_off"][1], 300, 18, _t(sub))
        sub_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        panel._labels[f"p6_sub:{key}"] = sub_label
        status = _at(page, QLabel, 275, y + 12, 94, 22, "")
        status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        status.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        panel._labels[f"p6_status:{key}"] = status
        track = _at(page, QLabel, g["p6_toggle_x"], y + g["p6_toggle_dy"], 40, 22, "")
        track.setAlignment(Qt.AlignmentFlag.AlignCenter)
        track.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        panel._labels[f"perm_dot:{key}"] = track

    panel._labels["p6_log_header"] = _at(
        page, QLabel, *g["p6_log_header"], _t("ui.panel.section.activity"))
    log_card = _at(page, QLabel, *g["p6_log_card"], "")
    log_card.setStyleSheet(
        f"background:{PALETTES['dark']['card']};"
        f"border:1px solid {PALETTES['dark']['line']};border-radius:12px;")
    panel._labels["p6_log_card"] = log_card
    for index in range(3):
        y = g["p6_log_row_y"] + index * g["p6_log_pitch"]
        panel._labels[f"p6_log_time:{index}"] = _at(
            page, QLabel, g["p6_log_time_x"], y - 12, 48, 16, "")
        panel._labels[f"p6_log_text:{index}"] = _at(
            page, QLabel, g["p6_log_text_x"], y - 12, 330, 16, "")

    divider = _at(page, QLabel, *g["p6_divider"], "")
    divider.setStyleSheet(f"background:{PALETTES['dark']['line']};")
    panel._labels["p6_divider"] = divider

    # THE TWO BUTTONS UNDER THE ACTIVITY LOG ACT ON THE ACTIVITY LOG.
    #
    # The artboard labels them "Hapus riwayat" and "Ekspor log", and the same
    # two labels on the HISTORY page mean the undo stack — `clear_history`'s own
    # docstring says it does not erase the audit log, and `export_history` writes
    # `undo.history()`. Wiring board 6's buttons to those handlers would put a
    # button under an activity log that clears a different store, which is the
    # class of lie this build keeps removing.
    #
    # So: same words, the store the card above them shows. The action keys are
    # distinct (`erase` / `export_audit`) so the two pages cannot be confused.
    clear = QPushButton(_t("ui.panel.history.clear"), page)
    clear.setGeometry(*g["p6_clear"])
    clear.clicked.connect(lambda: panel._call("erase"))
    panel._buttons["p6_clear"] = clear
    export = QPushButton(_t("ui.panel.history.export"), page)
    export.setGeometry(*g["p6_export"])
    export.clicked.connect(lambda: panel._call("export_audit"))
    panel._buttons["p6_export"] = export


def _at(parent, cls, x: int, y: int, w: int, h: int, text: str):
    """One positioned label. Six arguments, six copies of `setGeometry` saved."""
    label = cls(parent)
    label.setGeometry(x, y, w, h)
    label.setText(text)
    return label


__all__ = [
    "PAGE_HISTORY", "PAGE_MAIN", "PAGE_PRIVACY", "PAGES", "PALETTES",
    "PANEL_H", "PANEL_W", "build_history", "build_main", "build_permissions",
]
