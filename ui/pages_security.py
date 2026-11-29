"""ui/pages_security.py — board 14's painter, split at the 600-line ceiling.

`pages_paint` crossed the ceiling when the security page grew the three
things the artboard adds: the LED dots, the status pill on VERIFIKASI SUARA
and AKTIVITAS GERBANG — the rows that read the audit log the execution gate
writes. The page is the only one that reads `core.audit_log` at paint time,
which is exactly why it is its own file: the log's shape changes here or
nowhere.
"""

from __future__ import annotations

from ui.tray_pages import PALETTES
from ui.tray_panel_model import _t


def _labels(panel):
    return panel._labels


def paint_security(panel, snap) -> None:
    from ui import pages_admin

    labels = _labels(panel)
    labels["sec_levels_header"].setText(_t("ui.page.security.levels"))
    counts = pages_admin.level_counts()
    # THE GLYPH each level card draws at its right edge (b14): a tick for
    # Aman, an undo arrow for Sedang, an exclamation for Berisiko, in the
    # level's own colour. The LED dot the artboard puts at the card's left
    # edge carries the same colour.
    pal = PALETTES[getattr(panel, "_theme", "dark")]
    glyphs = {"safe": ("✓", pal["accent"]),
              "medium": ("↶", pal["amber"]),
              "risky": ("!", pal["red"])}
    for index, (level, name_key, note_key) in enumerate(pages_admin.levels()):
        # THE ARTBOARD'S ONE-LINE FORMAT, with the real count folded in:
        # the name stays alone, the note becomes the policy AND the count —
        # "Dijalankan tanpa bertanya · 12 aksi" — so the card answers both
        # questions the artboard's card answers without inventing either.
        labels[f"sec_name:{index}"].setText(_t(name_key))
        note = _t(note_key)
        count = counts.get(level, 0)
        if count:
            note += f" · {_t('ui.page.security.aksi', count=count)}"
        labels[f"sec_note:{index}"].setText(note)
        glyph_text, glyph_colour = glyphs.get(level, ("", pal["muted"]))
        glyph = labels.get(f"sec_glyph:{index}")
        if glyph is not None:
            glyph.setText(glyph_text)
            glyph.setStyleSheet(
                f"color:{glyph_colour};background:transparent;"
                f"font-size:16px;font-weight:700;")
        led = labels.get(f"sec_led:{index}")
        if led is not None:
            led.setStyleSheet(
                f"background:{glyph_colour};border-radius:5px;"
                "border:none;")

    # AKTIVITAS GERBANG: rows read the audit log, never a script. A row the
    # log cannot fill is left empty — the section says three real rows exist
    # or fewer, not three invented ones.
    labels["sec_gate_header"].setText(_t("ui.page.security.gate.header"))
    gate_states = {"allowed": ("ui.page.security.gate.allowed", pal["accent"]),
                   "awaiting": ("ui.page.security.gate.awaiting", pal["amber"]),
                   "failed": ("ui.page.security.gate.failed", pal["red"])}
    gate_rows = pages_admin.gate_activity(3)
    for index in range(3):
        led = labels.get(f"sec_gate_led:{index}")
        name = labels.get(f"sec_gate_name:{index}")
        state = labels.get(f"sec_gate_state:{index}")
        if name is None or state is None:
            continue
        row = gate_rows[index] if index < len(gate_rows) else None
        if row is None:
            name.setText("")
            state.setText("")
            if led is not None:
                led.setStyleSheet("background:transparent;border:none;")
            continue
        name.setText(row["tool"])
        key, colour = gate_states.get(
            row["state"], ("ui.page.security.gate.other", pal["muted"]))
        word = _t(key, outcome=row["outcome"]) if row["state"] == "other" \
            else _t(key)
        state.setText(word)
        state.setStyleSheet(
            f"color:{colour};background:transparent;font-size:12px;")
        if led is not None:
            led.setStyleSheet(
                f"background:{colour};border-radius:4px;border:none;")
        name.setStyleSheet(
            f"color:{pal['text']};background:transparent;"
            "font-family:'JetBrains Mono','Consolas',monospace;font-size:12px;")

    state_os = getattr(panel, "_os_control", None)  # OS-control state from the panel
    if state_os is None:
        from actions.os_control import read_state
        enabled = read_state()
    else:
        enabled = state_os.get("enabled", False)
    os_state_word = _t("ui.page.security.os.state.on") if enabled \
        else _t("ui.page.security.os.state.off")
    labels["sec_os"].setText(_t("ui.page.security.os.line", state=os_state_word))
    os_toggle = panel._buttons.get("sec_os_toggle")
    if os_toggle is not None:
        os_toggle.setChecked(bool(enabled))
        os_toggle.setToolTip(_t("ui.page.security.os.toggle"))
    os_confirm = panel._buttons.get("sec_os_confirm")
    if os_confirm is not None:
        need_confirm = not enabled
        os_confirm.setVisible(need_confirm)
        os_confirm.setText(_t("ui.page.security.os.confirm"))
        os_confirm.setToolTip(
            _t("ui.page.security.os.confirm.tip") if need_confirm else "")

    # VERIFIKASI SUARA: the deleted guest-mode card now carries the voice gate.
    # The artboard adds a status pill hard against the card's top-right: its
    # word comes from the same stored setting the toggle reflects, its colour
    # from whether the gate is usable.
    labels["va_header"].setText(_t("ui.page.security.voice_auth"))
    va = str(getattr(snap, "voice_auth", "off") or "off")
    labels["va_status"].setText(_t(f"ui.page.security.voice_auth.{va}"))
    pill = labels.get("va_pill")
    if pill is not None:
        from memory.config_manager import get_voice_auth_enabled
        try:
            enabled = bool(get_voice_auth_enabled())
        except Exception:  # noqa: BLE001 - the store may not exist yet
            enabled = False
        usable = enabled and va in ("on", "locked")
        pill.setText(_t("ui.page.security.voice_auth.chip.on") if usable
                     else _t("ui.page.security.voice_auth.chip.off"))
        pill.setStyleSheet(
            f"background:{pal['accent'] if usable else pal['panel']};"
            f"color:{pal['on_accent'] if usable else pal['muted']};"
            "border-radius:10px;border:1px solid "
            f"{pal['accent'] if usable else pal['line']};")
    toggle = panel._buttons.get("va_toggle")
    if toggle is not None:
        # Reflects the STORED setting, not the live state (locked is still "on").
        from memory.config_manager import get_voice_auth_enabled
        try:
            toggle.setChecked(bool(get_voice_auth_enabled()))
        except Exception:
            toggle.setChecked(False)
        toggle.setToolTip(_t("ui.page.security.voice_auth.toggle"))
    enroll = panel._buttons.get("va_enroll")
    if enroll is not None:
        enroll.setText(_t("ui.page.security.voice_auth.enroll"))
    delete = panel._buttons.get("va_delete")
    if delete is not None:
        delete.setText(_t("ui.page.security.voice_auth.delete"))
    labels["va_card"].setStyleSheet(
        f"background:{PALETTES[panel._theme]['panel']};border-radius:12px;"
        f"border:1px solid {PALETTES[panel._theme]['amber']};")
    labels["sec_os"].setStyleSheet(
        f"background:{PALETTES[panel._theme]['panel']};border-radius:12px;"
        f"border:1px solid {PALETTES[panel._theme]['line']};"
        f"color:{PALETTES[panel._theme]['text']};padding:0 16px;")
    note_bottom = labels.get("sec_note_bottom")
    if note_bottom is not None:
        note_bottom.setText(_t("ui.page.security.note"))
        note_bottom.setStyleSheet(
            f"color:{PALETTES[panel._theme]['muted']};background:transparent;"
            "font-size:12px;")
        note_bottom.setWordWrap(True)
