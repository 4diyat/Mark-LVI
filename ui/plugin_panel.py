"""Plugin manager presentation and consent on the Qt thread."""
from __future__ import annotations

from PyQt6.QtCore import Qt

from ui.page_kit import at, text_box
from ui import tokens, tray_glyphs
from ui.tray_pages import PALETTES, _at
from ui.tray_panel_model import _t
from ui.pages_paint_util import _paint_phone_code, _paint_phone_state


def build_plugins(panel, page) -> None:
    """Build the plugin and unavailable-phone sections of board 16."""
    from PyQt6.QtWidgets import QLabel, QPushButton

    page.hide()
    panel._pages["plugins"] = page

    panel._labels["pl_section"] = at(page, QLabel, text_box(24, 92, 10, width=240), "")
    # Three visible rows per page leave room for the phone section.
    panel._labels["pl_more"] = _at(page, QLabel, 95, 311, 270, 24, "")
    def move_page(delta):
        panel._plugin_page = getattr(panel, "_plugin_page", 0) + delta
        panel.refresh()
    for key, x, delta in (("prev", 24, -1), ("next", 374, 1)):
        button = QPushButton("", page)
        button.setGeometry(x, 309, 62, 26)
        button.clicked.connect(lambda _c=False, d=delta: move_page(d))
        panel._buttons[f"pl_{key}"] = button
    for index in range(3):
        y = 106 + index * 70
        panel._labels[f"pl_card:{index}"] = _at(page, QLabel, 24, y, 412, 60, "")
        # THE ARTBOARD'S CARD: a squircle icon at the left edge, "Nama ·
        # vX.Y", permission chips under the name, and the risk pill between
        # name and switch. The painter fills text and colours from the row.
        panel._labels[f"pl_icon:{index}"] = _at(page, QLabel, 32, y + 14, 32, 32, "")
        panel._labels[f"pl_icon:{index}"].setAlignment(Qt.AlignmentFlag.AlignCenter)
        panel._labels[f"pl_name:{index}"] = at(
            page, QLabel, text_box(74, y + 30, 12.5, width=210), "")
        panel._labels[f"pl_level:{index}"] = _at(page, QLabel, 288, y + 16, 64, 18, "")
        panel._labels[f"pl_level:{index}"].setAlignment(Qt.AlignmentFlag.AlignCenter)
        panel._labels[f"pl_chips:{index}"] = _at(page, QLabel, 74, y + 40, 208, 16, "")
        panel._labels[f"pl_desc:{index}"] = at(
            page, QLabel, text_box(44, y + 45, 10, width=300), "")
        button = QPushButton("", page)
        button.setGeometry(364, y + 17, 60, 26)
        button.clicked.connect(
            lambda _checked=False, i=index: click_plugin(panel, i))
        panel._buttons[f"pl_toggle:{index}"] = button

    # THE ARTBOARD'S "MUAT ULANG", top-right of the page: re-runs the same
    # discovery boot runs. The handler reports what happened.
    reload_button = QPushButton("", page)
    reload_button.setGeometry(338, 86, 98, 26)
    reload_button.clicked.connect(lambda: panel._call("plugins_reload"))
    panel._buttons["pl_reload"] = reload_button

    # SINKRON PONSEL at 346, the 412x130 card at 360, the phone silhouette at
    # (44,380) and (50,390), the "Putuskan" pill at (120,458).
    panel._labels["pl_phone_header"] = at(page, QLabel, text_box(24, 346, 10, width=300), "")
    panel._labels["pl_phone_card"] = _at(page, QLabel, 24, 360, 412, 130, "")
    panel._labels["pl_phone_shape"] = _at(page, QLabel, 44, 380, 56, 90, "")
    panel._labels["pl_phone"] = _at(page, QLabel, 120, 390, 300, 20, "")
    panel._labels["pl_phone2"] = _at(page, QLabel, 120, 408, 300, 40, "")

    # The divider and the pairing-code box: the box is drawn, the code is not.
    rule = QLabel(page)
    rule.setGeometry(24, 506, 412, 1)
    rule.setStyleSheet(f"background:{PALETTES['dark']['line']};")
    panel._labels["pl_rule"] = rule
    panel._labels["pl_code_header"] = at(page, QLabel, text_box(24, 536, 10, width=300), "")
    # No dashboard-issued pairing code is connected to this panel.
    panel._labels["pl_code_box"] = _at(page, QLabel, 24, 550, 412, 46, "")

    # Retained for wiring compatibility, but hidden and disabled by the painter.
    make_button = QPushButton("", page)
    make_button.setGeometry(24, 604, 138, 28)
    make_button.setObjectName("pl_phone_make")
    make_button.clicked.connect(lambda: panel._call("phone_make_code"))
    panel._buttons["pl_phone_make"] = make_button
    pair_button = QPushButton("", page)
    pair_button.setGeometry(166, 604, 138, 28)
    pair_button.setObjectName("pl_phone_pair")
    pair_button.clicked.connect(lambda: panel._call("phone_pair"))
    panel._buttons["pl_phone_pair"] = pair_button
    unpair_button = QPushButton("", page)
    unpair_button.setGeometry(308, 604, 128, 28)
    unpair_button.setObjectName("pl_phone_unpair")
    unpair_button.clicked.connect(lambda: panel._call("phone_unpair"))
    panel._buttons["pl_phone_unpair"] = unpair_button



def registry_rows(panel):
    """Read the existing runtime registry, never infer loadability from files."""
    provider = panel._actions.get("plugins_list")
    if not callable(provider):
        return None
    try:
        value = provider()
        if not isinstance(value, list) or not all(isinstance(r, dict) for r in value):
            return None
        return [dict(row) for row in value]
    except Exception as exc:  # noqa: BLE001
        print(f"[JARVIS] Plugin registry unavailable: {type(exc).__name__}: {exc}")
        return None


def confirm_enable(panel, row):
    """Ask explicitly with the complete declared permissions; not a sandbox.

    The sheet is the artboard's own (`ui/plugin_permission.py`): risk pill,
    one card per permission with what it lets the plugin do, the disclaimer,
    Batal / Aktifkan. The old QMessageBox said the same words in a system
    frame; the words have not changed, the frame has.
    """
    from ui import plugin_permission

    return plugin_permission.confirm_enable_widget(panel, row)


def _say(shell, text: str) -> None:
    """One line to the user, through the ONE path the shell already has."""
    from ui.lifecycle import note

    note(shell, text)


def plugin_reload(shell) -> bool:
    """Re-scan the plugins folder — the artboard's "Muat ulang" button.

    The scan is `main.reload_plugins`, the same discovery boot runs; this
    wrapper only routes the click and says what happened. A shell without the
    reload hook (tests, headless panels) reports it rather than pretending.
    """
    reload_registry = getattr(shell, "reload_plugins", None)
    if not callable(reload_registry):
        _say(shell, _t("ui.page.plugins.reload_unavailable"))
        return False
    try:
        reload_registry()
    except Exception as exc:  # noqa: BLE001 - a bad scan must not break the panel
        _say(shell, _t("ui.page.plugins.reload_failed"))
        print(f"[JARVIS] Plugin reload failed: {type(exc).__name__}: {exc}")
        return False
    _say(shell, _t("ui.page.plugins.reloaded"))
    return True


def click_plugin(panel, index):
    rows = getattr(panel, "_plugin_visible", [])
    if not 0 <= index < len(rows):
        return
    row = rows[index]
    if not row.get("available"):
        return
    if not row["enabled"] and not confirm_enable(panel, row):
        panel.refresh()
        return
    panel._call("plugin_toggle", row["name"], row["enabled"], tuple(row["permissions"]))
    panel.refresh()


def paint_plugins(panel, snap) -> None:
    from collections import Counter
    from PyQt6.QtCore import Qt
    from ui.plugin_labels import label_for

    labels, buttons = panel._labels, panel._buttons
    rows = registry_rows(panel)
    unavailable = rows is None
    rows = rows or []
    counts = Counter(str(row.get("name") or "") for row in rows)
    total_pages = max(1, (len(rows) + 2) // 3)
    page = max(0, min(getattr(panel, "_plugin_page", 0), total_pages - 1))
    panel._plugin_page = page
    visible = []
    pal = PALETTES[getattr(panel, "_theme", "dark")]
    labels["pl_section"].setText(_t("ui.page.plugins.section"))
    labels["subtitle"].setText(_t("ui.page.plugins.registry_unavailable") if unavailable else
                               _t("ui.page.plugins.subtitle", on=sum(
                                   bool(row.get("valid") and row.get("enabled")) for row in rows),
                                  total=len(rows)))
    # The artboard's "Muat ulang" pill, top-right: the button exists on the
    # page even when the registry is unavailable — that is when it is needed.
    reload_button = buttons.get("pl_reload")
    if reload_button is not None:
        reload_button.setText(_t("ui.page.plugins.reload"))
        reload_button.setToolTip(_t("ui.page.plugins.reloaded"))
        reload_button.setStyleSheet(
            f"QPushButton{{background:transparent;color:{pal['text']};"
            f"border:1px solid {pal['line_accent']};border-radius:13px;"
            f"font-size:{tokens.BODY}px;}}")
        reload_button.setAccessibleName(_t("ui.page.plugins.reload"))
    for index in range(3):
        row = rows[page * 3 + index] if page * 3 + index < len(rows) else None
        for part in ("card", "name", "desc", "icon", "level", "chips"):
            labels[f"pl_{part}:{index}"].setVisible(row is not None)
        button = buttons[f"pl_toggle:{index}"]
        button.setVisible(row is not None)
        if row is None:
            button.setEnabled(False)
            labels[f"pl_name:{index}"].setText("")
            labels[f"pl_desc:{index}"].setText("")
            labels[f"pl_chips:{index}"].setText("")
            labels[f"pl_level:{index}"].setText("")
            continue
        name = str(row.get("name") or "")
        permissions = row.get("permissions")
        valid_permissions = isinstance(permissions, (list, tuple)) and all(
            isinstance(p, str) for p in permissions)
        available = bool(name and row.get("valid") is True and counts[name] == 1 and valid_permissions)
        enabled = bool(row.get("enabled")) if available else False
        visible.append({"name": name, "available": available, "enabled": enabled,
                        "permissions": list(permissions) if valid_permissions else [],
                        "description": str(row.get("description") or ""),
                        "manifest_note": str(row.get("manifest_note") or "")})
        name_label = labels[f"pl_name:{index}"]
        name_label.setTextFormat(Qt.TextFormat.PlainText)
        label = _t(label_for(name)) if label_for(name) else name
        # THE ARTBOARD'S "Nama · vX.Y": the version is a manifest fact, shown
        # only when the manifest states one.
        version = str(row.get("version") or "")
        name_label.setText(f"{label} · v{version}" if version else label)
        desc = labels[f"pl_desc:{index}"]
        desc.setTextFormat(Qt.TextFormat.PlainText)
        # The declared permissions moved into the chips row; the desc label
        # keeps the unavailable sentence and the tooltip (the detail the
        # artboard leaves to a hover).
        desc.setText("" if available else _t("ui.page.plugins.unavailable"))
        detail = str(row.get("error") or row.get("description") or "")
        desc.setToolTip(detail)
        # THE RISK PILL, the gate's own vocabulary: the manifest's claimed
        # level, and "not stated" draws as risky because that is how the
        # gate treats it — the pill and the gate cannot disagree.
        level = str(row.get("level") or "") or "risky"
        level_colour = {"safe": pal["accent"], "medium": pal["amber"],
                        "risky": pal["red"]}.get(level, pal["muted"])
        level_label = labels[f"pl_level:{index}"]
        level_label.setText(_t(f"ui.page.plugins.level.{level}"))
        level_label.setStyleSheet(
            f"background:{level_colour};color:{pal['on_accent']};"
            f"border-radius:9px;font-size:{tokens.META}px;")
        # THE PERMISSION CHIPS as the artboard draws them, one block per
        # declared permission. Rich text is the only way one label paints
        # several backgrounds; text() still returns the words themselves.
        chip_words = [_t(f"ui.page.plugins.chip.{permission}")
                      for permission in permissions]
        chips = labels[f"pl_chips:{index}"]
        chips.setTextFormat(Qt.TextFormat.RichText)
        chips.setText(" ".join(
            f'<span style="background-color:{pal["card"]};'
            f'color:{pal["muted"]};">&nbsp;{word}&nbsp;</span>'
            for word in chip_words) if available and chip_words else "")
        icon = labels[f"pl_icon:{index}"]
        icon.setStyleSheet(
            f"background:{pal['card']};border:1px solid {pal['line']};"
            f"border-radius:9px;")
        try:
            icon.setPixmap(tray_glyphs.pixmap(
                "hexagon", pal["accent"] if enabled else pal["muted"], 16))
        except Exception:  # noqa: BLE001 - stub Qt cannot rasterize
            pass
        labels[f"pl_card:{index}"].setStyleSheet(
            f"background:{pal['card']};border:1px solid {pal['line']};border-radius:12px;")
        button.setCheckable(True)
        button.setChecked(enabled)
        button.setEnabled(available and callable(panel._actions.get("plugin_toggle")))
        button.setText("ON" if enabled else "OFF" if available else "—")
        edge = pal["accent"] if enabled else pal["line"]
        button.setStyleSheet(f"text-align:center;padding:0;border:1px solid {edge};"
                             f"border-radius:10px;background:{pal['card']};color:{pal['text']};")
        button.setAccessibleName(f"{name}: {button.text()}")
        button.setToolTip(detail if not available else _t("ui.page.plugins.toggle_hint"))
    panel._plugin_visible = visible
    labels["pl_more"].setText(_t("ui.page.plugins.page", page=page + 1,
                                    total=total_pages, count=len(rows)) if not unavailable else "")
    for key, enabled in (("prev", page > 0), ("next", page + 1 < total_pages)):
        button = buttons[f"pl_{key}"]
        label = _t(f"ui.page.routines.{key}")
        button.setText("‹" if key == "prev" else "›")
        button.setToolTip(label)
        button.setAccessibleName(label)
        button.setEnabled(enabled and not unavailable)
        button.setStyleSheet("text-align:center;padding:0;")
    labels["pl_rule"].setStyleSheet(f"background:{pal['line']};")
    labels["pl_phone_header"].setText(_t("ui.page.plugins.phone"))
    labels["pl_phone_card"].setStyleSheet(
        f"background:{pal['card']};border:1px solid {pal['line']};border-radius:12px;")
    _paint_phone_state(panel, labels, pal)
    labels["pl_code_header"].setText(_t("ui.page.plugins.code"))
    labels["pl_code_box"].setStyleSheet(
        f"background:{pal['card']};border-radius:10px;border:1px solid {pal['line']};"
        f"padding-left:18px;color:{pal['muted']};")
    labels["pl_code_box"].setText(_paint_phone_code(panel))
