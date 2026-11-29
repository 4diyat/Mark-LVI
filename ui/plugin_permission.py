"""The plugin permission gate, drawn the way the artboard draws it.

The artboard `design/redesign/artboard-plugin-permission.png` shows a small
dark frame, not a system message box: a risk pill hard against the top of the
frame, the question "Aktifkan <nama>?", the line "Plugin meminta izin berikut
secara eksplisit:", one card per requested permission with an icon and what
the permission concretely lets the plugin do, the not-a-sandbox disclaimer,
and Batal / Aktifkan. The old gate was a QMessageBox — honest text, but a
system sheet, not this design. This module rebuilds that sheet as widgets so
the gate looks like the product it belongs to.

WHAT IT READS. The row from `plugin_panel.registry_rows()` — name and the
declared permissions — and the risk level from `risk_policy.level_of()`. The
permission descriptions are the same
`_t("ui.page.plugins.permission.<key>")` strings the old dialog used, so
nothing is translated twice.
"""

from __future__ import annotations

from PyQt6.QtCore import Qt, QEventLoop
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton,
                             QVBoxLayout, QWidget)

from core import risk_policy
from ui import tokens, tray_glyphs
from ui.palette import APP
from ui.plugin_panel import _t
from ui.tray_pages import PALETTES

PERMISSION_GLYPHS = {
    "network": "network",
    "files": "folder",
    "audio": "audio",
    "input": "zap",
    "shell": "shell",
    "clipboard": "file-text",
}

FRAME_W = 480
CARD_H, CARD_PITCH = 56, 66


def _risk_color(level: str) -> str:
    """The same three colors the risk levels use everywhere else."""
    return {
        risk_policy.SAFE: APP["PRI"],
        risk_policy.MEDIUM: APP["ACC"],
        risk_policy.RISKY: APP["RED"],
    }.get(level, APP["TEXT_DIM"])


def _frame_style() -> str:
    return (f"background:{APP['PANEL2']};border:1px solid {APP['BORDER_B']};"
            f"border-radius:{tokens.R_PANEL}px;")


def _card_style() -> str:
    return (f"background:{APP['PANEL']};border:1px solid {APP['BORDER']};"
            f"border-radius:{tokens.R_CARD}px;")


def _plain(color: str, size: int, weight: int = 400) -> str:
    return (f"color:{color};font-size:{size}px;font-weight:{weight};"
            "background:transparent;border:none;")


def _permission_card(frame, permission: str) -> QFrame:
    """One card per requested permission: glyph, name, what it lets happen."""
    card = QFrame(frame)
    card.setFixedHeight(CARD_H)
    card.setStyleSheet(_card_style())
    row_layout = QHBoxLayout(card)
    row_layout.setContentsMargins(12, 0, 12, 0)
    row_layout.setSpacing(12)

    icon_holder = QLabel(card)
    icon_holder.setFixedSize(30, 30)
    icon_holder.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon_holder.setStyleSheet(
        f"background:{APP['PANEL2']};border-radius:8px;border:none;")
    glyph = PERMISSION_GLYPHS.get(permission, "hexagon")
    try:
        icon_holder.setPixmap(tray_glyphs.pixmap(glyph, APP["TEXT_MED"], 16))
    except Exception:  # noqa: BLE001 - stub Qt cannot rasterize; holder stays
        pass
    row_layout.addWidget(icon_holder)

    texts = QWidget(card)
    text_layout = QVBoxLayout(texts)
    text_layout.setContentsMargins(0, 6, 0, 6)
    text_layout.setSpacing(1)
    name = QLabel(permission)
    name.setStyleSheet(_plain(APP["TEXT"], tokens.META, tokens.WEIGHT_LABEL))
    detail = QLabel(_t(f"ui.page.plugins.permission.{permission}"))
    detail.setStyleSheet(_plain(APP["TEXT_DIM"], tokens.META))
    text_layout.addWidget(name)
    text_layout.addWidget(detail)
    row_layout.addWidget(texts, 1)
    return card


def _close(veil: QWidget, answer: dict, allowed: bool) -> None:
    answer["allow"] = allowed
    veil.deleteLater()


def confirm_enable_widget(panel, row) -> bool:
    """Build the artboard's permission sheet; return the user's answer.

    Modal against the panel window, like the QMessageBox it replaces. The
    risk pill, the icon cards and the disclaimer are all read from the row
    and the policy — nothing here describes a design, everything names the
    plugin being enabled.
    """
    window = panel._window
    permissions = row.get("permissions") or []
    level = risk_policy.level_of(row.get("name", ""))
    color = _risk_color(level)
    dark = PALETTES[getattr(panel, "_theme", "dark")]

    veil = QWidget(window)
    veil.setGeometry(window.rect())
    veil.setStyleSheet("background:rgba(4,8,16,150);")
    frame = QFrame(veil)
    frame.setObjectName("plugin_gate_frame")
    frame_h = min(260 + len(permissions) * CARD_PITCH,
                  window.height() - 48)
    frame.setGeometry((window.width() - FRAME_W) // 2,
                       (window.height() - frame_h) // 2, FRAME_W, frame_h)
    frame.setStyleSheet(_frame_style())

    body = QVBoxLayout(frame)
    body.setContentsMargins(24, 20, 24, 20)
    body.setSpacing(10)

    # The risk pill sits hard against the top of the frame — the first thing
    # the eye meets, because it is the decision being made. The label shrinks
    # to its word: a pill is a stamp, not a banner.
    pill = QLabel(_t(f"ui.page.plugins.level.{level}"))
    pill.setFixedHeight(24)
    from PyQt6.QtWidgets import QSizePolicy
    pill.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
    pill.setAlignment(Qt.AlignmentFlag.AlignLeft)
    pill.setStyleSheet(
        f"background:{color};color:{APP['BG']};border-radius:12px;"
        f"padding:0 12px;font-size:{tokens.META}px;"
        f"font-weight:{tokens.WEIGHT_LABEL};")
    body.addWidget(pill)
    body.addSpacing(2)

    title = QLabel(_t("ui.page.plugins.dialog.title", name=row["name"]))
    title.setStyleSheet(_plain(APP["TEXT"], tokens.CARD_TITLE + 2,
                               tokens.WEIGHT_LABEL))
    body.addWidget(title)
    subtitle = QLabel(_t("ui.page.plugins.dialog.subtitle"))
    subtitle.setStyleSheet(_plain(APP["TEXT_MED"], tokens.META))
    body.addWidget(subtitle)

    for permission in permissions:
        body.addWidget(_permission_card(frame, permission))

    disclaimer = QLabel(_t("ui.page.plugins.not_sandbox"))
    disclaimer.setWordWrap(True)
    disclaimer.setStyleSheet(_plain(APP["TEXT_DIM"], tokens.META))
    body.addWidget(disclaimer)

    buttons = QWidget(frame)
    buttons_layout = QHBoxLayout(buttons)
    buttons_layout.setContentsMargins(0, 4, 0, 0)
    buttons_layout.setSpacing(12)
    radius = tokens.PILL_H_SMALL // 2
    cancel = QPushButton(_t("ui.page.plugins.dialog.cancel"), buttons)
    cancel.setObjectName("plugin_gate_cancel")
    cancel.setFixedHeight(tokens.PILL_H_SMALL)
    cancel.setCursor(Qt.CursorShape.PointingHandCursor)
    cancel.setStyleSheet(
        f"QPushButton{{background:transparent;color:{dark['text']};"
        f"border:1px solid {dark['line_accent']};border-radius:{radius}px;"
        f"font-size:{tokens.BODY}px;}}")
    allow = QPushButton(_t("ui.page.plugins.dialog.allow"), buttons)
    allow.setObjectName("plugin_gate_allow")
    allow.setFixedHeight(tokens.PILL_H_SMALL)
    allow.setCursor(Qt.CursorShape.PointingHandCursor)
    allow.setStyleSheet(
        f"QPushButton{{background:{dark['accent']};color:{dark['on_accent']};"
        f"border:none;border-radius:{radius}px;"
        f"font-size:{tokens.BODY}px;font-weight:{tokens.WEIGHT_LABEL};}}")
    buttons_layout.addWidget(cancel, 1)
    buttons_layout.addWidget(allow, 1)
    body.addWidget(buttons)

    answer = {"allow": False}
    cancel.clicked.connect(lambda: _close(veil, answer, False))
    allow.clicked.connect(lambda: _close(veil, answer, True))
    veil.show()
    veil.raise_()
    loop = QEventLoop()
    veil.destroyed.connect(loop.quit)
    loop.exec()
    return answer["allow"]
