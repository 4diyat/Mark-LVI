"""R20 — keyboard navigation for the tray panel: names, tab order, keys.

The pure POLICY (which widget Tab reaches next, skipping disabled ones,
wrapping at the ends) lives in `core.keyboard_nav`. This module is the
WIDGET side of R20: it gives every control an accessible name, declares the
panel's focusable controls in a fixed order, applies the declared tab order
to the window, and turns a keypress into an action.

It holds no state of its own — it takes the panel and acts on it, so the
panel stays the owner of its widgets. The split is the one the project
already uses at the 600-line ceiling: `tray_panel` owns lifecycle, this owns
the keyboard contract.

WHAT IT DECIDES
    * Every button and field gets an `setAccessibleName` equal to its visible
      label (or, for an icon-only control, its tooltip) — a screen reader and
      a sighted user hear and read the same thing.
    * The tab order is the pure policy applied to the panel's live, visible,
      enabled controls: shared controls first (theme, modes, nav), then the
      current page's fields and buttons. Disabled and hidden widgets are not
      tab stops.
    * Enter activates the focused control; Esc closes the panel.
"""
from __future__ import annotations

from core.keyboard_nav import Focusable, tab_order


def _is_field(widget) -> bool:
    """Whether `widget` is a text field (a tab stop of `kind="field"`).

    Detected by type, not by an attribute that every widget shares in the
    stub. Real Qt has `QLineEdit`; the headless stub builds the same class
    name, so both answer the same way.
    """
    try:
        from PyQt6.QtWidgets import QLineEdit

        return isinstance(widget, QLineEdit)
    except Exception:                                # noqa: BLE001
        return type(widget).__name__ == "QLineEdit"


def name_controls(panel) -> None:
    """Give every control an accessible name equal to what it shows.

    A button's name is its text, falling back to its tooltip (an icon-only
    control like the theme switch has no text) and then to its key, so no
    control is ever unnamed. A field's name is its placeholder. The name
    tracks the visible label because it is read at paint time, after the
    painters have set the localized text.
    """
    for key, widget in panel._buttons.items():
        text = widget.text() or ""
        # An icon-like mark (a single letter, as the theme switch uses) is not
        # a label a screen reader can act on; prefer the tooltip, which says
        # what the control IS. A real word is the name regardless of length.
        if len(text.strip()) <= 1:
            # Painted rows (the more-list) carry their visible name on a child
            # QLabel, not on the button text — read THAT first, or the screen
            # reader announces an internal key like "more:routines".
            painted = panel._labels.get(f"more_name:{key.split(':', 1)[-1]}")
            child_text = painted.text().strip() if painted is not None else ""
            name = child_text or widget.toolTip() or key
        else:
            name = text or widget.toolTip() or key
        try:
            widget.setAccessibleName(name)
        except Exception:                            # noqa: BLE001
            pass
    for key, widget in panel._labels.items():
        if not _is_field(widget):
            continue
        name = getattr(widget, "_placeholder_text", "") or key
        try:
            widget.setAccessibleName(name)
        except Exception:                            # noqa: BLE001
            pass


def focusables(panel) -> list[Focusable]:
    """The panel's focusable controls as descriptors, in declared order.

    Shared controls come first — the theme switch, the three mode segments,
    the five navigation segments — then the current page's fields and buttons.
    Only visible, enabled widgets are listed; the pure policy drops disabled
    ones again, but declaring them disabled here is what makes the order
    honest about what Tab can reach.
    """
    from ui.tray_panel_model import MODE_ORDER, NAV_ORDER

    out: list[Focusable] = []
    buttons = panel._buttons

    def add(key, kind, order):
        widget = buttons.get(key)
        if widget is None:
            return
        try:
            visible = widget.isVisible()
        except Exception:                            # noqa: BLE001
            visible = True
        out.append(Focusable(key, kind, order, bool(visible and widget.isEnabled())))

    add("theme", "button", 0)
    for index, mode in enumerate(MODE_ORDER):
        add(f"mode:{mode}", "button", 10 + index)
    for index, key in enumerate(NAV_ORDER):
        add(f"nav:{key}", "button", 20 + index)

    # The current page's fields, then its buttons. Both share one order slot;
    # the pure policy's KIND_ORDER puts fields before buttons, and the id
    # breaks ties within each kind, so the sequence is deterministic.
    for key, widget in panel._labels.items():
        if not _is_field(widget):
            continue
        try:
            visible = widget.isVisible()
        except Exception:                            # noqa: BLE001
            visible = True
        out.append(Focusable(key, "field", 50, bool(visible and widget.isEnabled())))
    for key in sorted(buttons):
        if key == "theme" or key.startswith(("mode:", "nav:")):
            continue
        add(key, "button", 50)
    return out


def apply_tab_order(panel) -> list[str]:
    """Declare the tab order and apply it to the window.

    Returns the id sequence the policy produced, stored on the panel as
    `_tab_order` so a test can assert the ORDER the panel declared rather
    than only that a call was made.
    """
    order = tab_order(focusables(panel))
    ids = [w.id for w in order]
    panel._tab_order = ids
    window = getattr(panel, "_window", None)
    if window is None or not ids:
        return ids
    try:
        first = None
        for wid in ids:
            widget = panel._buttons.get(wid) or panel._labels.get(wid)
            if widget is None:
                continue
            if first is None:
                first = widget
            else:
                window.setTabOrder(first, widget)
                first = widget
    except Exception as e:                           # noqa: BLE001
        panel._note(f"tab order would not apply — {type(e).__name__}: {e}")
    return ids


def handle_key(panel, event) -> None:
    """Enter activates the focused control; Esc closes the panel.

    Enter on a focused button calls `click()`, which emits `clicked` — the
    same path a mouse press takes, so a keyboard activation and a click
    cannot diverge. Esc closes, as it already did; the page switches stay
    mouse-and-touch, because the navigation segments are buttons, not keys.
    """
    from PyQt6.QtCore import Qt

    try:
        key = event.key()
        if key == Qt.Key.Key_Escape:
            panel.close()
            event.accept()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            focused = panel._window.focusWidget() if panel._window else None
            if focused is not None and hasattr(focused, "click"):
                focused.click()
                event.accept()
            else:
                event.ignore()
    except Exception as e:                           # noqa: BLE001
        panel._note(f"key not handled — {type(e).__name__}: {e}")


def attach(panel) -> list[str]:
    """Name every control and apply the tab order. Called after build and on
    every page switch, because the focusable set changes with the page."""
    name_controls(panel)
    return apply_tab_order(panel)


__all__ = ["name_controls", "focusables", "apply_tab_order", "handle_key", "attach"]
