"""What the board pages DRAW. Split off `tray_paint` at the 600-line ceiling.

THE SAME BOUNDARY, ONE LEVEL DOWN. `tray_paint` already holds the rule for its
own three pages: read nothing, decide nothing, write one snapshot onto widgets
that exist. Thirteen more pages would have put it past the ceiling and, worse,
would have put thirteen different stores inside the one function that runs on
every refresh. Each painter here is called only when ITS page is the open one,
so a page that is slow cannot make the main page slow.

WHAT A PAINTER MAY READ. The stores are read here and not in the model, because
the model's `Snapshot` is built once per open and these pages must be current
while they are on screen — board 9's count is of what is in memory NOW, and a
user who deletes a fact while looking at the list must see it leave. This is the
same decision `paint_permissions` already documents for the activity log.

NOTHING HERE RAISES. A page whose store is missing draws its empty state; a
panel that dies because `memory_manager` is mid-write is a tray icon that opens
nothing.
"""
from __future__ import annotations

from ui.tray_pages import PALETTES
from ui.tray_panel_model import _t
from ui.pages_paint_util import (
    _keyed,
    _paint_install_status,
)

def _labels(panel):
    return panel._labels

def paint_memory(panel, snap) -> None:
    """Memori: the section marker, the actions, and the rows the store holds.

    WHAT THIS NO LONGER DOES
        It used to draw exactly `pages_memory.LIST_ROWS` cards, hide the rest,
        and put "dan N lagi" in the band above the divider. That was a truthful
        workaround for a container that could not scroll — and a workaround
        that gets worse as the store grows, because with twelve memories the
        panel showed half and with twelve hundred it would say "dan 1.194 lagi".

        The list is now a scrolling column (`components.scroll_list`) and every
        entry gets a card. `populate_memory` rebuilds it on each paint, because
        `entries()` re-sorts newest-first on every read and a rebuilt list is
        the only version that cannot wire a cross to the wrong memory.

    WHAT THIS STILL DOES
        The section marker, the two pills' labels, and nothing else. The header
        above already carries the count (`b09()` passes "12 hal yang JARVIS
        ingat" to `panel_head`), formatted from the store at snapshot time —
        one count, one place.
    """
    from ui import pages_memory

    labels = _labels(panel)

    # THE COUNT IS THE HEADER'S, NOT THIS PAGE'S: `b09()` passes it to
    # `panel_head()`, rendered in the shared subtitle at (24,54).
    labels["mem_section"].setText(_t("ui.page.memory.section"))

    # THE SEARCH PILL: placeholder text is repainted with the locale; the
    # magnifier is drawn as a pixmap beside it (a font's glyph coverage lies,
    # the same reason the header's icons are QPainter primitives).
    search = labels.get("mem_search")
    if search is not None:
        search.setPlaceholderText(_t("ui.page.memory.search"))
    glyph = labels.get("mem_search_glyph")
    if glyph is not None:
        pal = PALETTES[getattr(panel, "_theme", "dark")]
        glyph.setStyleSheet("background:transparent;border:none;")
        try:
            from ui import tray_glyphs
            glyph.setPixmap(tray_glyphs.pixmap("search", pal["muted"], 16))
        except Exception:  # noqa: BLE001 - stub Qt cannot rasterize
            pass
    foot = labels.get("mem_foot")
    if foot is not None:
        foot.setText(_t("ui.page.memory.footnote"))
        foot.setStyleSheet(
            f"color:{PALETTES[getattr(panel, '_theme', 'dark')]['muted']};"
            "background:transparent;font-size:12px;")

    # THE LIST IS REBUILT FROM THE STORE ON EVERY PAINT. The section marker
    # and the two pills are this page's own frame; the rows are the store's.
    # `populate_memory` clears the column and adds one card per entry (plus a
    # card that states an empty store), because `entries()` re-sorts newest
    # first on every read and a card already carries its own (category, key)
    # pair — so a row can never be wired to a memory the user did not point
    # at, and the list cannot clip: it scrolls.
    pages_memory.populate_memory(panel)

    panel._buttons["mem_add"].setText(_t("ui.page.memory.add"))
    panel._buttons["mem_clear"].setText(_t("ui.page.memory.clear"))

def paint_memory_one(panel, snap) -> None:
    """Board 10: one memory, and four bands the store cannot fill."""
    from ui import pages_memory

    labels = _labels(panel)

    target = panel.target_memory()
    row = pages_memory.find(*target) if target else None

    # BOARD 10 HAS NO `panel_head()`, so it draws its own title at (58,56).
    labels["m1_title"].setText(_t("ui.page.memory_one.title"))

    labels["m1_isi_header"].setText(_t("ui.page.memory_one.isi"))
    if row is None:
        labels["m1_isi_label"].setText("")
        labels["m1_isi_value"].setText(_t("ui.page.memory.gone"))
    else:
        labels["m1_isi_label"].setText(str(row.key or ""))
        labels["m1_isi_value"].setText(str(row.value or ""))

    # The four bands each state their own absence where the control would be.
    for key in ("source", "life"):
        labels[f"m1_{key}_header"].setText(_t(f"ui.page.memory_one.{key}"))
        labels[f"m1_{key}"].setText(_t(f"ui.page.memory_one.{key}_absent"))
    labels["m1_conf_header"].setText(_t("ui.page.memory_one.confidence"))
    labels["m1_conf_track"].setStyleSheet(
        f"background:{PALETTES[panel._theme]['line']};border-radius:1px;")
    labels["m1_conf_note"].setText(_t("ui.page.memory_one.confidence_absent"))
    labels["m1_used_header"].setText(_t("ui.page.memory_one.used"))
    labels["m1_used"].setText(_t("ui.page.memory_one.used_absent"))

    # The two pills. There is no "Simpan": see `build_memory_one`.
    for btn, key in (("m1_forget", "forget"), ("m1_export", "export")):
        panel._buttons[btn].setText(_t(f"ui.page.memory_one.{key}"))
    panel._buttons["m1_forget"].setVisible(row is not None)


__all__ = ["paint_memory", "paint_memory_one"]


# ── boards 11, 12, 13, 7, 19 ─────────────────────────────────────────────────

def paint_routines(panel, snap) -> None:
    from ui import pages_people

    labels = _labels(panel)
    stored = pages_people.routines()
    unavailable = stored is None
    rows = stored or []
    total_pages = max(1, (len(rows) + 2) // 3)
    page = max(0, min(getattr(panel, "_routine_page", 0), total_pages - 1))
    panel._routine_page = page
    visible_rows = rows[page * 3:page * 3 + 3]
    panel._routine_ids = [str(row.get("key") or "") for row in visible_rows]
    pal = PALETTES[getattr(panel, "_theme", "dark")]

    # UP TO THREE ROUTINE CARDS from the store; a card past the store's length
    # says so and disables its controls, matching the artboard's three slots.
    for index in range(3):
        row = visible_rows[index] if index < len(visible_rows) else None
        labels[f"rt_card:{index}"].setStyleSheet(
            f"background:{pal['card']};border-radius:12px;")
        toggle = panel._buttons.get(f"rt_toggle:{index}")
        delete = panel._buttons.get(f"rt_delete:{index}")
        show = row is not None or (not rows and index == 0)
        for part in ("card", "name", "when", "what", "pill"):
            labels[f"rt_{part}:{index}"].setVisible(show)
        for ctrl in (toggle, delete):
            if ctrl is not None:
                ctrl.setVisible(row is not None)
        if row is None:
            labels[f"rt_name:{index}"].setText(_t(
                "ui.page.routines.unavailable" if unavailable else "ui.page.routines.empty"))
            labels[f"rt_when:{index}"].setText("")
            labels[f"rt_what:{index}"].setText("")
            labels[f"rt_pill:{index}"].setText("")
            for ctrl in (toggle, delete):
                if ctrl is not None:
                    ctrl.setEnabled(False)
        else:
            labels[f"rt_name:{index}"].setText(str(row["name"]))
            labels[f"rt_when:{index}"].setText(str(row["when"]))
            labels[f"rt_what:{index}"].setText(str(row["what"]) or _t("ui.page.routines.no_command"))
            # THE ARTBOARD'S STATUS PILL: "Aktif" lit in the accent, "Nonaktif
            # sementara" muted. It reads the store row, never the toggle state,
            # so a paused row is described the way the board names it.
            pill = labels[f"rt_pill:{index}"]
            pill.setText(_t("ui.page.routines.pill_active" if row["on"]
                            else "ui.page.routines.pill_paused"))
            pill.setStyleSheet(
                f"background:{pal['accent'] if row['on'] else pal['card']};"
                f"color:{pal['on_accent'] if row['on'] else pal['muted']};"
                f"border:1px solid {pal['line']};border-radius:11px;")
            if toggle is not None:
                toggle.setEnabled(bool(row.get("key")))
                toggle.setCheckable(True)
                toggle.setChecked(bool(row["on"]))
                toggle.setText("✓" if row["on"] else "—")
                toggle.setToolTip(_t("ui.page.routines.pause_one") if row["on"]
                                  else _t("ui.page.routines.resume_one"))
                toggle.setAccessibleName(f"{row['name']}: {toggle.toolTip()}")
            if delete is not None:
                delete.setEnabled(bool(row.get("key")))
                delete.setText("×")
                delete.setToolTip(_t("ui.page.routines.delete"))
                delete.setAccessibleName(f"{_t('ui.page.routines.delete')}: {row['name']}")

    # THE BUILDER: one phrase line, its live preview, Save/Cancel.
    labels["rt_builder_label"].setText(_t("ui.page.routines.daily"))
    panel._inputs["rt_builder_edit"].setPlaceholderText(
        _t("ui.page.routines.builder_placeholder"))
    new = panel._buttons["rt_new"]
    new.setText(_t("ui.page.routines.new"))
    new.setEnabled(not unavailable)
    save = panel._buttons["rt_builder_save"]
    save.setText(_t("ui.page.routines.save"))
    save.setEnabled(not unavailable)
    panel._buttons["rt_builder_cancel"].setText(_t("ui.page.routines.cancel"))
    # THE PREVIEW IS THE PARSE, DRAWN: what the parser would store, or the
    # reason it refuses. Same `parse_schedule` the save path calls — the
    # preview and the stored row cannot disagree (R14's rule, kept).
    phrase = str(panel._inputs["rt_builder_edit"].text() or "").strip()
    preview = labels["rt_preview"]
    status = labels["rt_builder_status"]
    if not unavailable and phrase:
        from core.routines import humanize_when, parse_schedule_or_raise
        schedule_text, _, payload = phrase.partition(",")
        try:
            schedule = parse_schedule_or_raise(schedule_text)
        except ValueError:
            preview.setText("")
            if not payload.strip():
                status.setText(_t("ui.page.routines.preview_needs_command"))
            else:
                status.setText(_t("ui.page.routines.invalid_schedule"))
        else:
            status.setText("")
            preview.setText(_t(
                "ui.page.routines.preview_line",
                when=humanize_when(schedule),
                payload=payload.strip() or _t("ui.page.routines.no_command")))
    else:
        preview.setText("")
    labels["rt_more"].setText(_t("ui.page.routines.page", page=page + 1,
                                      total=total_pages, count=len(rows))
                              if not unavailable else "")
    for key, enabled in (("prev", page > 0), ("next", page + 1 < total_pages)):
        button = panel._buttons[f"rt_{key}"]
        label = _t(f"ui.page.routines.{key}")
        button.setText("‹" if key == "prev" else "›")
        button.setToolTip(label)
        button.setAccessibleName(label)
        button.setEnabled(enabled and not unavailable)
    labels["rt_footnote"].setText(_t("ui.page.routines.footnote"))

def paint_tools(panel, snap) -> None:
    from ui import pages_people

    labels = _labels(panel)
    labels["tl_clip_header"].setText(_t("ui.page.tools.clipboard"))
    from ui.clipboard_view import paint_clipboard
    paint_clipboard(panel, pages_people.clipboard_text())
    pal = PALETTES[panel._theme]
    for key in ("tl_clip_card", "tl_find_card", "tl_snap_card"):
        labels[key].setStyleSheet(
            f"background:{pal['card']};border:1px solid {pal['line']};border-radius:12px;")
    labels["tl_clip_box"].setStyleSheet(
        f"background:{pal['panel']};border:1px solid {pal['line']};border-radius:8px;")
    panel._fields["tl_find"].setPlaceholderText(_t("ui.page.tools.find_hint"))
    for key in ("screenshot", "dictate"):
        panel._buttons[f"tl_quick:{key}"].setText(_t(f"ui.panel.quick.{key}"))
    labels["tl_find_header"].setText(_t("ui.page.tools.find"))
    # R15: the card states its own limits — file NAMES under three folders,
    # not a search that pretends to read more than it does.
    labels["tl_find_note"].setText(_t("ui.page.tools.find_limits"))
    # `hits` is a PROPERTY (a tuple), not a method.
    hits = tuple(getattr(panel, "hits", ()) or ())
    status = getattr(panel, "search_status", "idle")
    status_key = {"idle": "find_idle", "invalid": "find_invalid",
                  "searching": "find_searching", "error": "find_error",
                  "done": "find_none"}.get(status, "find_error")
    for index in range(3):
        label = labels[f"tl_hit:{index}"]
        label.setText(str(hits[index]) if index < len(hits)
                      else (_t(f"ui.page.tools.{status_key}")
                            if index == 0 and not hits else ""))
    labels["tl_snap_header"].setText(_t("ui.page.tools.snap"))
    # The three thumbnails are clickable buttons; the chosen one is checked.
    from actions.window_layout import read_state
    active = read_state()
    for index, mode in enumerate(("columns2", "columns3", "focus")):
        button = panel._buttons[f"tl_snap_thumb:{index}"]
        button.setText(_t(f"ui.page.tools.snap_thumb{index + 1}"))
        button.setCheckable(True)
        button.setChecked(mode == active)
    # R15: the note states the limit plainly — window arrangement is not in
    # this build. The thumbnails record a preference; they do not move
    # windows, and the card says so rather than implying a working control.
    labels["tl_snap_note"].setText(_t("ui.page.tools.snap_note",
                                      mode=_t(f"ui.page.tools.snap_{active}")))

def paint_gestures(panel, snap) -> None:
    """Board 22's cards, painted from the real binding store: the chip is the
    store's word — the same table "Ganti aksi" walks — and the honest sentence
    about controllers that still follow the built-in map stays too."""
    from actions.gesture_binding import read_state
    from core.gesture_binding import ACTIONS

    from ui import pages_people
    from ui.hud_icons import icon as lucide

    labels, pal = _labels(panel), PALETTES[panel._theme]
    bindings = read_state()
    card_style = (f"background:{pal['card']};border:1px solid {pal['line']};"
                  "border-radius:12px;")   # the cards and the action grid share it
    chip_style = f"background:{pal['accent']};color:#08213f;border-radius:11px;padding:1px 10px;"
    for index, (slot, name_key, glyph) in enumerate(pages_people.board22_gestures()):
        labels[f"gs_card:{index}"].setStyleSheet(card_style)
        labels[f"gs_icon:{index}"].setPixmap(lucide(glyph, pal["accent"], 20).pixmap(20, 20))
        labels[f"gs_name:{index}"].setText(_t(name_key))
        labels[f"gs_aksi:{index}"].setText(_t("ui.page.gestures.action.word"))
        action = bindings.get(slot, "")
        chip = labels[f"gs_chip:{index}"]
        chip.setText(_t(f"ui.page.gestures.action.{action}")
                     if action in ACTIONS else _t("ui.page.gestures.absent"))
        chip.setStyleSheet(chip_style + "font-weight:600;")
        edit = panel._buttons[f"gs_edit:{index}"]
        edit.setText(_t("ui.page.gestures.change"))
        edit.setEnabled(True)
    labels["gs_action_header"].setText(_t("ui.page.gestures.actions_header"))
    for chip in range(min(6, len(ACTIONS))):
        labels[f"gs_action:{chip}"].setText(_t(f"ui.page.gestures.action.{ACTIONS[chip]}"))
        labels[f"gs_action:{chip}"].setStyleSheet(card_style)
    labels["gs_absent"].setText(_t("ui.page.gestures.absent"))
    labels["gs_note"].setText(_t("ui.page.gestures.note"))


def paint_consent(panel, snap) -> None:
    """Board 7: the four-step onboarding ladder, painted from the panel's flow.

    R4: the ladder is presence → mic → verify → done. The step line states the
    flow's own total, the four segments fill as the ladder advances, and each
    step's card and controls are the artboard's own — reused, not redrawn.
    """
    from core.onboarding import KEY, MIC, PRESENCE, Onboarding

    labels = _labels(panel)
    flow = getattr(panel, "_onboarding", None) or Onboarding.start()
    step = flow.current
    index = flow.current_index

    labels["cn_name"].setText(_t(f"ui.page.consent.{step}.name"))
    labels["cn_body"].setText(_t(f"ui.page.consent.{step}.body"))
    # THE STEP LINE STATES THE ACTUAL LADDER: "Langkah 1 dari 4", not a static
    labels["subtitle"].setText(_t("ui.page.consent.step.of",
                                  n=index + 1, total=flow.total))

    # THE FOUR SEGMENTS ARE THE ARTBOARD'S FOUR-STEP FLOW: each decided step
    accent = PALETTES[panel._theme]["accent"]
    idle = PALETTES[panel._theme]["line"]
    for seg in range(4):
        lit = seg < index or seg == index
        labels[f"cn_step:{seg}"].setStyleSheet(
            f"background:{accent if lit else idle};border-radius:2px;")

    key_field = panel._inputs.get("cn_key")
    if key_field is not None:
        key_field.setVisible(step == KEY)
        key_field.setPlaceholderText(_t("ui.page.consent.key.hint"))
    panel._buttons["cn_toggle"].setVisible(step == PRESENCE)
    if step == KEY:
        # Board 20's first step: the key field, and an honest read of what a
        # stored key means — never a claim that it was validated here.
        labels["cn_when"].setText(_t("ui.page.consent.key.when"))
        labels["cn_what_header"].setText(_t("ui.page.consent.what"))
        for i in range(3):
            labels[f"cn_point:{i}"].setText(_t(f"ui.page.consent.key.point{i + 1}"))
        labels["cn_ack"].setText("")
        panel._buttons["cn_allow"].setText(_t("ui.page.consent.next"))
        panel._buttons["cn_deny"].setText(_t("ui.page.consent.skip"))
    elif step == PRESENCE:
        labels["cn_when"].setText(_t("ui.page.consent.presence.body"))
        labels["cn_what_header"].setText("")
        for i in range(3):
            labels[f"cn_point:{i}"].setText("")
        picked = getattr(panel, "_onboarding_picked", None)
        mode_key = picked or ""
        labels["cn_ack"].setText(
            _t("ui.page.consent.presence.selected", mode=_t(f"ui.page.consent.presence.{mode_key}"))
            if mode_key else _t("ui.page.consent.presence.pick"))
        panel._buttons["cn_allow"].setText(_t("ui.page.consent.next"))
        panel._buttons["cn_deny"].setText(_t("ui.page.consent.skip"))
    elif step == MIC:
        labels["cn_when"].setText(_t("ui.page.consent.mic.when"))
        labels["cn_what_header"].setText(_t("ui.page.consent.what"))
        for i in range(3):
            labels[f"cn_point:{i}"].setText(_t(f"ui.page.consent.point{i + 1}"))
        labels["cn_ack"].setText(_t("ui.page.consent.ack"))
        panel._buttons["cn_allow"].setText(_t("ui.page.consent.next"))
        panel._buttons["cn_deny"].setText(_t("ui.page.consent.back"))
    else:  # done: the summary reads the record back.
        labels["cn_when"].setText("")
        labels["cn_what_header"].setText(_t("ui.page.consent.done.name"))
        mode = flow.presence_mode
        lines = [_t("ui.page.consent.summary.key") if flow.is_done("key")
                 else _t("ui.page.consent.summary.key_skip"),
                 _t("ui.page.consent.summary.mic"),
                 _t("ui.page.consent.presence.selected", mode=_t(f"ui.page.consent.presence.{mode}")) if mode else _t("ui.page.consent.presence.pick"),
                 _t("ui.page.consent.summary.note")]
        for i in range(3):
            labels[f"cn_point:{i}"].setText(lines[i])
        labels["cn_ack"].setText("")
        panel._buttons["cn_allow"].setText(_t("ui.page.consent.finish"))
        panel._buttons["cn_deny"].setText(_t("ui.page.consent.back"))

    labels["cn_card"].setStyleSheet(f"background:{PALETTES[panel._theme]['card']};border-radius:12px;")

def paint_help(panel, snap) -> None:
    """Capabilities are described without implying unavailable actions work."""
    labels = _labels(panel)
    pal = PALETTES[panel._theme]
    for key in ("dictate", "read", "form"):
        labels[f"hp_{key}_card"].setStyleSheet(
            f"background:{pal['card']};border:1px solid {pal['line']};border-radius:12px;")
        labels[f"hp_{key}_header"].setText(_t(f"ui.page.help.{key}"))
    labels["hp_dictate"].setText(_t("ui.page.help.voice_note"))
    labels["hp_read"].setText(_t("ui.page.help.read_unavailable"))
    labels["hp_form_note"].setText(_t("ui.page.help.form_unavailable"))
    # R17: the absent_slot cards state the gap in one honest sentence. They are
    # not controls — there is no button or field to disable, because there is
    # no backend behind them.
    labels["hp_read_slot"].setText(_t("ui.page.help.not_available"))
    labels["hp_form_slot"].setText(_t("ui.page.help.not_available"))
    panel._buttons["hp_dictate_tools"].setText(_t("ui.page.help.open_tools"))


# ── boards 14, 15, 16, 18, 21, 22 ────────────────────────────────────────────

def paint_security(panel, snap) -> None:
    """Board 14. The painter lives in `ui/pages_security.py` — pages_paint
    crossed the 600-line ceiling when the artboard's gate activity, LED dots
    and status pill arrived; the split is the ceiling doing its job."""
    from ui.pages_security import paint_security as paint

    paint(panel, snap)


def paint_access(panel, snap) -> None:
    from ui import pages_admin

    labels = _labels(panel)
    labels["ac_lang_header"].setText(_t("ui.page.access.language"))
    pal = PALETTES[getattr(panel, "_theme", "dark")]
    labels["ac_lang_track"].setStyleSheet(
        f"background:{pal['panel']};border-radius:19px;border:1px solid {pal['line']};")
    active = pages_admin.active_language()
    from ui.pages_access import language_slots

    for code in language_slots():  # the builder's own order, never reversed
        button = panel._buttons.get(f"ac_lang:{code}")
        if button is not None:
            # THE NAME, NOT THE CODE. `b15()` draws "Indonesia" and "English" in
            button.setText(_t(f"ui.page.access.language.{code}"))
            button.setCheckable(True)
            button.setChecked(code == active)
    # The third slot exists as a disabled label — i18n has no mixed mode.
    mixed = panel._buttons.get("ac_lang:mixed")
    if mixed is not None:
        mixed.setText(_t("ui.page.access.language.mixed_absent"))
    labels["ac_size_header"].setText(_t("ui.page.access.size"))
    # The preference has no renderer: do not claim that text size changed.
    labels["ac_size_note"].setText(_t("ui.page.access.size.unavailable"))
    for key in ("ac_size_track", "ac_size_fill", "ac_size_knob"):
        labels[key].hide()
    panel._buttons["ac_scale"].setEnabled(False)
    labels["ac_contrast_header"].setText(_t("ui.page.access.contrast"))
    pal_c = PALETTES[panel._theme]
    labels["ac_contrast_track"].setStyleSheet(
        f"background:{pal_c['panel']};border-radius:19px;border:1px solid {pal_c['line']};")
    high = bool(getattr(panel, "_high_contrast", False))
    for level in ("standard", "high"):
        button = panel._buttons.get(f"ac_contrast:{level}")
        if button is not None:
            button.setText(_t(f"ui.page.access.contrast.{level}"))
            button.setCheckable(True)
            button.setChecked(high == (level == "high"))
    labels["ac_contrast_note"].setText(
        _t("ui.page.access.contrast.high_note") if high
        else _t("ui.page.access.contrast.standard_note"))
    labels["ac_motion_header"].setText(_t("ui.page.access.motion"))
    labels["ac_motion_card"].setStyleSheet(
        f"background:{PALETTES[panel._theme]['card']};border-radius:12px;")
    labels["ac_motion_name"].setText(_t("ui.page.access.motion.name"))
    labels["ac_motion_note"].setText(_t("ui.page.access.motion.unavailable"))
    motion = panel._buttons["ac_motion"]
    motion.setText("—")
    motion.setEnabled(False)
    labels["ac_gestures_header"].setText(_t("ui.page.access.gestures"))
    # Board 22 made rebinding real: this section paints the SAME bindings the
    # gesture page does — two surfaces, one store, no disagreement.
    from actions.gesture_binding import read_state
    from core.gesture_binding import ACTIONS

    from ui import pages_people
    bindings = read_state()
    for index, (slot, name_key, _glyph) in enumerate(
            pages_people.board22_gestures()):
        labels[f"ac_gest_card:{index}"].setStyleSheet(
            f"background:{pal['card']};border-radius:12px;")
        labels[f"ac_gest_name:{index}"].setText(_t(name_key))
        action = bindings.get(slot, "")
        labels[f"ac_gest_act:{index}"].setText(
            _t(f"ui.page.gestures.action.{action}")
            if action in ACTIONS else _t("ui.page.access.unavailable"))
        edit = panel._buttons[f"ac_gest_edit:{index}"]
        edit.setText(_t("ui.page.gestures.change"))
        edit.setEnabled(True)
    labels["ac_footnote"].setText(_t("ui.page.access.footnote"))

def paint_plugins(panel, snap) -> None:
    from ui.plugin_panel import paint_plugins as paint
    paint(panel, snap)


def paint_health(panel, snap) -> None:
    """Board 5.2: paint the Health / Status cards from a fresh snapshot (R18).

    The report is read here, not carried on the panel snapshot: a health read
    touches audio devices, the system monitor and the provider config, which is
    too heavy for the snapshot taken on every keystroke. The painter reads it
    once per repaint and never lets a single unreadable device crash the page
    — `actions.health.snapshot` already turns every reader failure into a
    warning, which is the honest answer for a card that cannot be read.
    """
    from actions import health as health_actions
    from core.health import OK, WARN, DOWN

    labels = _labels(panel)
    pal = PALETTES[panel._theme]
    # The three verdicts, as colours. A card states its status by colour and
    # by its own sentence; the dot alone would be a control without words.
    status_colour = {OK: pal["accent"], WARN: pal["amber"], DOWN: pal["red"]}
    try:
        report = health_actions.snapshot()
    except Exception:                                # noqa: BLE001
        # A health page that could not even be assembled says so, rather than
        # drawing five green cards that would be the one claim this page
        # exists to stop making.
        report = None
    labels["hl_head"].setText(_t("ui.page.health.name"))
    if report is None:
        labels["hl_sub"].setText(_t("ui.page.health.unreadable"))
    else:
        labels["hl_sub"].setText(report.summary())
    cards = (("provider", getattr(report, "provider", None)),
             ("microphone", getattr(report, "microphone", None)),
             ("speaker", getattr(report, "speaker", None)),
             ("camera", getattr(report, "camera", None)),
             ("system", getattr(report, "system", None)))
    for key, component in cards:
        labels[f"hl_{key}_name"].setText(_t(f"ui.page.health.{key}"))
        dot = labels[f"hl_{key}_status"]
        if component is None:
            labels[f"hl_{key}_detail"].setText(_t("ui.page.health.unreadable"))
            dot.setStyleSheet("background:transparent;border-radius:7px;")
            continue
        labels[f"hl_{key}_detail"].setText(component.detail)
        colour = status_colour.get(component.status, pal["line"])
        dot.setStyleSheet(f"background:{colour};border-radius:7px;")
    diag = panel._buttons.get("hl_diag")
    if diag is not None:
        diag.setText(_t("ui.page.health.diagnostics"))
    # The Diagnostics result is stored on the panel by the action; show it
    # here so the page states the outcome, not only the toast does.
    labels["hl_diag_result"].setText(getattr(panel, "_health_diag_result", ""))


def paint_brand(panel, snap) -> None:
    from ui import pages_admin

    labels = _labels(panel)
    for index, (_key, colour) in enumerate(pages_admin.palette_swatches()):
        labels[f"br_hex:{index}"].setText(colour)
    labels["br_icons_header"].setText(_t("ui.page.brand.icons"))
    _keyed(labels, "br_state_name", 4, "ui.page.brand.state.idle")
    labels["br_app_note"].setText(_t("ui.page.brand.app_note"))
    labels["br_spec"].setText(_t("ui.page.brand.spec"))

def paint_installer(panel, snap) -> None:
    from ui import pages_admin

    labels = _labels(panel)
    labels["in_sub"].setText(_t("ui.page.installer.subtitle"))
    _keyed(labels, "in_name", 3, "ui.page.installer.ambient")
    _keyed(labels, "in_note", 3, "ui.page.installer.ambient.note")
    current = str(getattr(snap, "mode", ""))
    for index, (mode, _n, _d) in enumerate(pages_admin.modes()):
        button = panel._buttons.get(f"in_pick:{index}")
        if button is not None:
            button.setChecked(mode == current)
            button.setText(_t("ui.page.installer.apply"))
    install = panel._buttons.get("in_install")
    if install is not None:
        install.setText(_t("ui.page.installer.install"))
    _paint_install_status(panel, labels)

