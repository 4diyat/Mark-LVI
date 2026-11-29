"""Board 3's drawing: the box, its rows, and the marks on them.

WHY THIS IS A SECOND MODULE
    `ui/command_bar.py` is the state machine — open, type, Esc, recall, the
    focus ledger — and it sat at 540 lines once board 3's surface was drawn into
    it. The 600-line ceiling in `ui/` exists so "just add it here" costs a
    conversation, and the split it forced is the honest one: everything here is
    Qt calls and geometry, everything there is what the bar DOES.

    It is the same split `toast_card.py` / `toast_queue.py` makes, and the same
    one `voice_paint.py` makes for board 6: a painter that can be driven by the
    test stub is a painter whose marks can be asserted.

WHAT IS IN HERE
    Geometry and paint code for the command input, recent audit outcomes and
    their status legend. The audit records are not proof of the actual result.
"""
from __future__ import annotations

from dataclasses import dataclass

# ── board 3's tokens, declared here rather than borrowed ────────────────────
# Same rule as `ui/confirm_banner.py`: an ambient surface copies the sheet's
# numbers and never reads `ui.theme.C`, which still carries the look of the
# window ambient mode replaced.
# Dimensions are adapted from the mockup, with space for delivery feedback.
BAR_WIDTH, BAR_HEIGHT = 960, 490
FIELD_MARGIN, FIELD_HEIGHT = 30, 76

# COLOURS come from the one writer (`ui.palette.APP`) — stage 1 finished this
# surface: the pill, the cards and the hairlines are the app's navy glass, and
# a palette change reaches the command bar without anyone remembering it.
from ui.palette import APP as _APP
BASE = _APP["BG"]
PANEL = _APP["PANEL"]
LINE = _APP["BORDER"]
LINE_ACC = _APP["BORDER_A"]
CYAN = "#3486fe"
AMBER = "#ff9a40"
TEXT = "#ffffff"
MUTED = "#a6bbcb"
# Colours represent recorded outcomes, not the action's risk classification,
# and they are the artboard's own status mapping: done draws the accent,
# unverified draws amber (attention, not failure), failed draws red. The
# LEGACY RISK rows keep the risk language (green/amber/red) — outcome and
# risk are two different facts and this module refuses to paint them alike.
RED = _APP["RED"]
GREEN = _APP["GREEN"]
YELLOW = _APP["ACC2"]
#: The box's own vertical gradient, top to bottom, from `n03()` — the glass
#: card's top light down to the panel surface.
FILL_TOP, FILL_BOTTOM = "#152238", "#0b1526"
#: The row the bar is on, lifted out of the fill so the selection is visible in
#: a screenshot and in a stylesheet.
ROW_ACTIVE = "#122239"
SECONDARY = "#C4D6DE"

#: `FONT` in the sheet is a fallback chain; Space Grotesk is not on every
#: machine, and a bar with no font at all is a bar in the system default.
FONT = "Space Grotesk, Segoe UI, Arial"
MONO = "SFMono-Regular, Consolas, monospace"

# ── panel geometry ────────────────────────────────────────────────────────
# THE REDESIGNED BAR (design/redesign/artboard-command-bar.png, stage 3):
# a one-line pill on the ambient — search glyph, the field, a hairline
# separator, the suggestions affordance, the accent send disc — with the
# suggestion card and the recent-activity card floating below it and the
# outcome legend at the bottom. The window keeps 960x490; the composition
# inside is the artboard's.
GEOMETRY = {
    "radius": 32,
    "pill": (30, 24, 900, 64),
    "title": (108, 38, 660, 36),
    "caret": (108, 42, 2, 27),
    "search_icon": (60, 42, 26, 26),
    "underline_y": 96,
    "sugg_btn": (800, 36, 44, 40),
    "sep_x": 852,
    "send": (872, 34, 44, 44),
    "hint": (32, 104, 760, 18),
    "retry": (806, 99, 120, 26),
    "sugg_card": (30, 130, 900, 164),
    # SUGGESTION ROWS ARE CARD-LOCAL: they are children of the card, so their
    # x/y are measured from the card's own corner (window 46,138 = local 16,8),
    # and a row geometry typed in window coordinates lands outside its parent.
    "sugg_row_x": 16, "sugg_row_y": 8, "sugg_pitch": 52,
    "sugg_row_w": 868, "sugg_row_h": 48,
    "sugg_chip": (796, 0, 48, 24),
    "act_card": (30, 312, 900, 132),
    "act_header": (58, 324, 400, 16),
    "rows_y": 348, "rows_pitch": 30,
    "row_hl": (46, 0, 868, 26),
    "icon": (52, 2, 22, 22),
    "row_title_x": 84, "row_title_y": 5, "row_title_size": 12,
    "row_dot_x": 762, "row_time_x": 788, "row_time_w": 120,
    "footer": (30, 456, 900, 22),
}

#: The three result rows board 3 draws, in the order it draws them. The levels
#: are `core.risk_policy`'s, and `to_row()` turns one into the other.
ROW_LEVELS = ("safe", "medium", "risky")


@dataclass(frozen=True)
class Row:
    """A read-only audit row or a legacy classified-risk row.

    `at` is the audit entry's own timestamp (ISO, as `core.audit_log` records
    it). The card draws it as a relative time; when the entry carries no
    readable stamp the card draws NO time rather than an invented one.
    """

    label: str
    state: str
    level: str
    dot: str
    subtitle: str = ""
    at: str = ""


# Legacy risk classification used by to_row; audit rows use outcome mapping.
_RISK_TOKENS = {
    "safe": ("aman · langsung", GREEN),
    "medium": ("sedang · bisa diurungkan", YELLOW),
    "risky": ("berisiko · konfirmasi", RED),
}


def to_row(label: str, tool: str, args: dict | None = None,
           subtitle: str = "") -> Row:
    """One row, with its level asked of the gate rather than guessed.

    `core.tool_risk.classify` is the same call the execution gate makes, so a
    row that says "berisiko" and an action that runs without asking is a bug
    this function cannot produce. A classifier that raises — a broken import, a
    table edited wrongly — answers `risky`, which is the strict end and the
    same default `risk_policy.level_of` uses.

    `subtitle` is the second line `b02()` draws under each result's title: what
    running it actually does. It is passed in rather than derived, because the
    only thing that knows what a tool does is the caller that has the tool.
    """
    level = "risky"
    try:
        from core import tool_risk

        level = str(tool_risk.classify(tool, args).level or "risky")
    except Exception:                               # noqa: BLE001
        level = "risky"
    if level not in _RISK_TOKENS:
        level = "risky"
    state, dot = _RISK_TOKENS[level]
    return Row(str(label), state, level, dot, str(subtitle or ""))


def default_rows(*, strict=False) -> list[Row]:
    """Recent recorded outcomes, newest first; never invent completed work.

    The audit can contain request/confirmation events as well as outcomes.
    Only terminal outcomes have a matching status colour; in-progress or
    unknown entries must not be advertised as done, unverified or failed.
    """
    try:
        from core import audit_log
        entries = audit_log.shared().entries(50, strict=True) if strict else audit_log.shared().entries(50)
    except Exception as exc:  # noqa: BLE001
        print(f"[JARVIS] Command bar: audit unavailable — {type(exc).__name__}: {exc}")
        if strict:
            raise
        return []
    from ui.tray_panel_model import _t

    mapping = {
        "done": ("ui.command.outcome.done", CYAN),
        "unverified": ("ui.command.outcome.unverified", AMBER),
        "failed": ("ui.command.outcome.failed", RED),
    }
    rows = []
    for entry in reversed(entries):
        outcome = str(entry.get("outcome") or "").lower()
        if outcome not in mapping:
            continue
        label = str(entry.get("tool") or "").strip()
        if not label:
            continue
        state_key, colour = mapping[outcome]
        rows.append(Row(label=label, state=_t(state_key), level=outcome,
                        dot=colour, subtitle=str(entry.get("detail") or ""),
                        at=str(entry.get("at") or "")))
        if len(rows) == 3:
            break
    return rows


def relative_time(at: str, now=None) -> str:
    """One audit stamp as the words the card shows beside its dot.

    "5 mnt lalu" is a claim about the past that the audit's own `at` field
    authorises; an entry without a readable stamp answers "" and the card
    draws nothing there. A stamp in the future (clock skew) draws nothing
    too — a negative age is a machine problem, not an activity fact.
    """
    import datetime as _dt

    from ui.tray_panel_model import _t
    try:
        stamp = _dt.datetime.fromisoformat(str(at))
    except (ValueError, TypeError):
        return ""
    moment = now or _dt.datetime.now()
    seconds = (moment - stamp).total_seconds()
    if seconds < 0:
        return ""
    if seconds < 90:
        return _t("ui.command.time.now")
    minutes = int(seconds // 60)
    if minutes < 60:
        return _t("ui.command.time.min", n=minutes)
    hours = int(minutes // 60)
    if hours < 24:
        return _t("ui.command.time.hour", n=hours)
    days = int(hours // 24)
    if days <= 7:
        return _t("ui.command.time.day", n=days)
    return stamp.strftime("%d %b")


def shown_rows(rows: list[Row]) -> list[Row]:
    """The panel has space for at most three rows."""
    return list(rows or [])[:3]


# The legend describes recorded outcomes; row icons also distinguish statuses.
FOOTER = (("done", 58), ("unverified", 320), ("failed", 590))


_font_loaded = False


def _ensure_font() -> None:
    """Load the bundled font even when the main window has never opened."""
    global _font_loaded
    if _font_loaded:
        return
    try:
        from pathlib import Path
        from PyQt6.QtGui import QFontDatabase
        path = Path(__file__).resolve().parent.parent / 'assets/fonts/SpaceGrotesk-Variable.ttf'
        _font_loaded = QFontDatabase.addApplicationFont(str(path)) >= 0
    except Exception:  # noqa: BLE001, S110 — system font fallback
        pass


def _style_field(field) -> None:
    """Make the control disappear into the drawing.

    No frame, no fill, the sheet's typeface, and a text cursor in the accent
    colour so the caret the artboard draws is the caret Qt really blinks.
    """
    try:
        from PyQt6.QtGui import QFont

        _ensure_font()
        font = QFont(FONT.split(",")[0].strip().strip("'"), 14)
        font.setWeight(QFont.Weight.Normal)
        field.setFont(font)
        field.setStyleSheet(
            f"QLineEdit {{ background: transparent; border: none;"
            f" color: {TEXT}; padding: 0; selection-background-color: {LINE_ACC}; }}"
            f" QLineEdit {{ selection-color: {TEXT}; }}")
    except Exception as e:                          # noqa: BLE001
        print(f"[JARVIS] Command bar: field not styled — {type(e).__name__}: {e}")


class _BarWindow:
    """Factory for the frameless box, kept as a class so the paint hook is one
    line to find.

    A subclass would have to be defined after `QWidget` is imported, which is
    inside `_build()` — a Qt subclass at module scope is the pattern this repo
    forbids, because it imports Qt on a machine that may not have it. So the
    class is built on demand.
    """

    def __new__(cls):                               # noqa: N804 — a factory
        from PyQt6.QtWidgets import QWidget

        class _CmdBar(QWidget):
            _rows: list = []
            _hint: str = ""
            _field = None

            def paintEvent(self, _event):           # noqa: N802 — Qt's name
                try:
                    from PyQt6.QtGui import QPainter

                    painter = QPainter(self)
                    try:
                        paint_bar(painter, self)
                    finally:
                        painter.end()
                except Exception as e:              # noqa: BLE001
                    print(f"[JARVIS] Command bar: paint failed — "
                          f"{type(e).__name__}: {e}")

        return _CmdBar()


_ICON_CACHE = {}


def _draw_icon(painter, name, x, y, size=24):
    """Use bundled vector icons on Qt; Qt-less tests fall back to a glyph."""
    try:
        from PyQt6.QtCore import QSize
        from ui.hud_icons import icon
        key = (name, size)
        if key not in _ICON_CACHE:
            _ICON_CACHE[key] = icon(name, '#4ba2ff', size).pixmap(QSize(size, size))
        painter.drawPixmap(int(x), int(y), _ICON_CACHE[key])
    except Exception:  # noqa: BLE001 — non-Qt recording painters cannot load SVGs
        from PyQt6.QtGui import QColor
        painter.setPen(QColor('#4ba2ff'))
        _text(painter, x, y, size, size, '◇', 15, align='center')


def paint_bar(painter, window) -> None:
    """Draw the bar from `GEOMETRY`: the pill, the activity card, the legend.

    Order matters: the pill's glow first, then the pill and its underline,
    the hint, then the activity card and its rows, the legend last.
    """
    from PyQt6.QtCore import QPointF, QRectF, Qt
    from PyQt6.QtGui import QColor, QFontMetrics, QLinearGradient, QPen

    g = GEOMETRY
    scale = getattr(window, '_layout_scale', 1.0)
    if scale != 1.0:
        painter.scale(scale, scale)
    painter.setRenderHint(_render_hint(painter), True)

    px, py, pw, ph = g["pill"]

    # 1. the pill's radial glow, clipped to the pill: a decoration drawn with
    #    no pen that never affects the field or the rows.
    try:
        from PyQt6.QtGui import QRadialGradient

        glow = QRadialGradient(QPointF(px + pw / 2.0, py), pw * 0.9)
        g_inner = QColor(CYAN)
        g_inner.setAlphaF(0.10)
        g_outer = QColor(CYAN)
        g_outer.setAlphaF(0.0)
        glow.setColorAt(0.0, g_inner)
        glow.setColorAt(1.0, g_outer)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawRoundedRect(QRectF(px + 0.5, py + 0.5, pw - 1, ph - 1),
                                g["radius"], g["radius"])
    except Exception:                               # noqa: BLE001, S110
        # A glow that cannot be built is a decoration: the bar still draws.
        pass

    # 2. the pill: the glass gradient, the 32 px radius, the hairline.
    gradient = QLinearGradient(QPointF(0, py), QPointF(0, py + ph))
    gradient.setColorAt(0.0, QColor(FILL_TOP))
    gradient.setColorAt(1.0, QColor(FILL_BOTTOM))
    painter.setBrush(gradient)
    painter.setPen(QPen(QColor(LINE_ACC)))
    painter.drawRoundedRect(QRectF(px + 0.5, py + 0.5, pw - 1, ph - 1),
                            g["radius"], g["radius"])

    # 3. the search glyph. The suggestions and send controls are REAL widgets
    #    (`_build` places them on the pill); the painter draws none of them.
    _draw_icon(painter, 'search', g["search_icon"][0], g["search_icon"][1],
               g["search_icon"][2])

    # 4. the typed-text underline. The field owns its caret; the underline is
    #    the bar's own affordance: it marks what the user actually typed, in
    #    the accent, along the pill's inner bottom edge, and disappears when
    #    the field is empty.
    field = getattr(window, "_field", None)
    typed = str(field.text()) if field is not None and hasattr(field, "text") \
        else ""
    if typed:
        try:
            metrics = QFontMetrics(field.font() if hasattr(field, "font")
                                   else painter.font())
            advance = min(int(metrics.horizontalAdvance(typed)),
                          g["title"][2] - 4)
            pen = QPen(QColor(CYAN))
            pen.setWidthF(3.0)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            uy = py + ph - 8.0
            painter.drawLine(QPointF(g["title"][0], uy),
                             QPointF(g["title"][0] + advance, uy))
        except Exception:                           # noqa: BLE001, S110
            pass                                    # a decoration, never fatal

    # 5. the hairline between the field and the send cluster.
    sx = g["sep_x"]
    painter.setPen(QPen(QColor(LINE)))
    painter.drawLine(QPointF(sx, py + 12), QPointF(sx, py + ph - 12))

    # 6. the context line — delivery feedback, honest by contract.
    hint = str(getattr(window, "_hint", "") or "")
    hx, hy, hw, hh = g["hint"]
    if getattr(window, '_retry_visible', False):
        hw -= 140
    if hint:
        painter.setPen(QColor(MUTED))
        _text(painter, hx, hy, hw, hh, hint, 10.5)

    # 7. RECENT ACTIVITY — one card, the audit's own terminal outcomes, each
    #    with its tool, its status word, its dot and the stamp's relative
    #    time. Read-only: nothing here is a command.
    ax, ay, aw, ah = g["act_card"]
    painter.setPen(QPen(QColor(LINE)))
    painter.setBrush(QColor(PANEL))
    painter.drawRoundedRect(QRectF(ax + 0.5, ay + 0.5, aw - 1, ah - 1), 12, 12)
    from ui.tray_panel_model import _t
    painter.setPen(QColor(MUTED))
    _text(painter, g["act_header"][0], g["act_header"][1],
          g["act_header"][2], g["act_header"][3],
          _t("ui.command.activity").upper(), 10.5, weight=600)

    rows = shown_rows(list(getattr(window, "_rows", []) or []))
    if not rows:
        painter.setPen(QColor(MUTED))
        state = getattr(window, "_audit_state", "done")
        label = (_t('ui.command.outcome.loading') if state == 'loading' else
                 _t('ui.command.outcome.error') if state == 'error' else
                 _t("ui.command.outcome.empty"))
        _text(painter, g["row_title_x"], g["rows_y"] + g["row_title_y"],
              aw - 96, 24, label, 12)
    for index, row in enumerate(rows):
        y = g["rows_y"] + index * g["rows_pitch"]
        ix, iy, iw, ih = g["icon"]
        icon_name = {'done': 'shield-check', 'unverified': 'file-text',
                     'failed': 'triangle-alert'}.get(row.level, 'shield')
        _draw_icon(painter, icon_name, ix, y + iy, iw)
        painter.setPen(QColor(TEXT))
        _text(painter, g["row_title_x"], y + g["row_title_y"],
              g["row_dot_x"] - g["row_title_x"] - 16, 20,
              f"{row.label} — {row.state}", g["row_title_size"], weight=500)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(row.dot))
        painter.drawEllipse(QRectF(g["row_dot_x"], y + 7, 11, 11))
        stamp = relative_time(getattr(row, "at", ""))
        if stamp:
            painter.setPen(QColor(MUTED))
            _text(painter, g["row_time_x"], y + g["row_title_y"],
                  g["row_time_w"], 18, stamp, 10.5)

    # 8. the outcome legend, the artboard's own status mapping.
    for (key, lx), color in zip(FOOTER, (CYAN, AMBER, RED)):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawEllipse(QRectF(lx, g["footer"][1] + 6, 10, 10))
        painter.setPen(QColor(MUTED))
        _text(painter, lx + 19, g["footer"][1], 175, g["footer"][3],
              _t('ui.command.outcome.' + key), 11)


def _render_hint(painter):
    """`QPainter.RenderHint.Antialiasing`, or None on a stub that has no enum."""
    try:
        from PyQt6.QtGui import QPainter

        return QPainter.RenderHint.Antialiasing
    except Exception:                               # noqa: BLE001
        return None


def _text(painter, x, y, w, h, text, size, weight=400, mono=False, align="left"):
    """One line of text inside its box, vertically centred by baseline.

    Wrapped: a missing font or an unmapped alignment on a stub must cost the
    line, not the whole drawing — the bar is opened by a global chord, and a
    paint exception there is an invisible failure.
    """
    try:
        from PyQt6.QtCore import QRectF, Qt
        from PyQt6.QtGui import QFont

        family = MONO if mono else FONT
        font = QFont(family.split(",")[0].strip().strip("'"), int(size))
        font.setWeight(QFont.Weight.Medium if weight >= 500 else QFont.Weight.Normal)
        painter.setFont(font)
        align_map = {"left": Qt.AlignmentFlag.AlignLeft,
                     "right": Qt.AlignmentFlag.AlignRight,
                     "center": Qt.AlignmentFlag.AlignHCenter}
        flags = align_map.get(align, Qt.AlignmentFlag.AlignLeft)
        rendered = str(text)
        metrics = painter.fontMetrics() if hasattr(painter, 'fontMetrics') else None
        if metrics is not None and hasattr(metrics, 'elidedText'):
            rendered = metrics.elidedText(rendered, Qt.TextElideMode.ElideRight, int(w))
        painter.drawText(QRectF(x, y, w, h),
                         flags | Qt.AlignmentFlag.AlignVCenter, rendered)
    except Exception as e:                          # noqa: BLE001
        # A line is worth less than the drawing; say so and keep going.
        print(f"[JARVIS] Command bar: text not drawn — {type(e).__name__}: {e}")


