"""The one list of board pages, and the builder for each. Qt, no state.

WHY THE LIST IS HERE AND NOT IN `tray_panel`
    The panel has a 600-line ceiling and fourteen `_page(...)` pairs put it at
    exactly 600 — a number a ceiling cannot police, because the next line anyone
    adds is the one that breaks it. The builders are also the only thing in the
    panel that must import five other modules, and an import list is not
    lifecycle.

WHY THE NAMES ARE STRINGS AND NOT CONSTANTS
    `ui/pages_more.py` builds its buttons from `ui/page_registry.py` and calls
    `panel._call("page", key)`. The keys in `_BUILDERS` below are the same
    strings; a test walks the registry and asserts every key has a builder here
    and a painter in `pages_paint`, so the three lists cannot drift apart
    silently.
"""
from __future__ import annotations


def _builders() -> tuple:
    """(page key, builder) pairs, imported lazily.

    LAZY BECAUSE OF QT. These modules import `PyQt6.QtWidgets` at function scope
    for the same reason every other builder in this package does; importing them
    at module scope from a module `tray_panel` imports at ITS module scope would
    make `import ui.tray_panel` need Qt, and the headless tests import it.
    """
    from ui import pages_access, pages_admin, pages_hand, pages_memory, pages_more, pages_people

    return (
        ("more", pages_more.build_more),
        ("memory", pages_memory.build_memory),
        ("memory_one", pages_memory.build_memory_one),
        ("routines", pages_people.build_routines),
        ("tools", pages_people.build_tools),
        ("security", pages_admin.build_security),
        ("access", pages_access.build_access),
        ("plugins", pages_admin.build_plugins),
        ("health", pages_admin.build_health),
        ("gestures", pages_people.build_gestures),
        ("hand", pages_hand.build_hand),
        ("brand", pages_admin.build_brand),
        ("installer", pages_admin.build_installer),
        ("consent", pages_people.build_consent),
        ("help", pages_people.build_help),
    )


def page_keys() -> tuple:
    """Every page this module can build, without importing Qt."""
    # "more" FIRST, because it is the list that reaches the others: a page
    # whose only route in is the list cannot be the last thing built.
    return ("more", "memory", "memory_one", "routines", "tools", "security",
            "access", "plugins", "health", "gestures", "hand", "brand",
            "installer", "consent", "help")


PANEL_W, PANEL_H = 460, 660


def make_page(window, widget_class, name: str):
    """A hidden child page, ready to be filled. Hidden: board 5 is what opens.

    THIS USED TO BE `_page()` IN `tray_panel`. It moved because every page needs
    it and the panel had reached exactly 600 lines: a factory that takes a
    window and answers a widget is not lifecycle, and the panel is the thing
    with a ceiling.
    """
    page = widget_class(window)
    page.setGeometry(0, 0, PANEL_W, PANEL_H)
    page.setObjectName(name)
    page.hide()
    return page


def build_board_pages(panel, window) -> None:
    """Create and fill every board page. Hidden until `show_page` picks one."""
    from PyQt6.QtWidgets import QWidget

    for name, builder in _builders():
        builder(panel, make_page(window, QWidget, name))


__all__ = ["build_board_pages", "build_header_controls", "make_page",
           "page_keys"]


def build_header_controls(panel, window, QLabel, QPushButton) -> None:
    """The header and window-level furniture every page sits under.

    Built by `tray_panel._build_body` once: the title pair, the redesigned
    status chip, the theme switch, the segmented mode pill with its hairline
    container and separators, the five nav pills with their drawn icons, and
    board 05a's hold strip. The painters that MOVE these widgets live in
    `tray_paint` (the dispatcher) and `tray_paint_main` (the state painters).
    """
    from PyQt6.QtCore import Qt
    from ui.tray_panel_model import (MODE_LABELS, MODE_ORDER, NAV_ORDER,
                                     NAV_PAGES, _t)

    def _placed(parent, cls, x: int, y: int, w: int, h: int, text: str):
        """One positioned label with text (`tray_pages._at`'s twin)."""
        label = cls(parent)
        label.setGeometry(x, y, w, h)
        label.setText(text)
        return label

    panel._labels["title"] = _placed(window, QLabel, 24, 22, 200, 24,
                                    _t("ui.panel.title"))
    panel._labels["subtitle"] = _placed(window, QLabel, 24, 46, 412, 20, "")
    # THE STATUS CHIP the redesigned header draws: dot in the mode's
    # colour + the mode's own word. Text and visibility are painted in
    # `tray_paint.paint`; the surface is painted in `paint_theme`.
    chip = _placed(window, QLabel, 258, 20, 110, 26, "")
    chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
    panel._labels["status_chip"] = chip
    # THE THEME SWITCH. Board 17a draws the same panel in light colours and
    theme_button = QPushButton(window)
    theme_button.setGeometry(408, 22, 28, 24)
    theme_button.setToolTip(_t("ui.panel.theme"))
    theme_button.clicked.connect(panel.press_theme)
    panel._buttons["theme"] = theme_button
    panel._labels["theme"] = theme_button

    # THE SEGMENTED MODE PILL: one hairline container, hairline
    # separators between cells, and three transparent segments the
    # painter fills as an inset pill (`mark_segments`). Container and
    # separators are created BEFORE the buttons so the active fill sits
    # on top of, not beside, the hairline.
    panel._labels["mode_pill"] = _placed(window, QLabel, 24, 72, 412, 42, "")
    for index in range(len(MODE_ORDER) - 1):
        sep = _placed(window, QLabel, 24 + (index + 1) * 138 - 1, 80,
                      1, 26, "")
        panel._labels[f"mode_sep:{index}"] = sep
    for index, mode in enumerate(MODE_ORDER):
        # The artboard's own three words. A mode label is not translated
        button = QPushButton(_t(f"ui.panel.mode.{mode}") or MODE_LABELS[mode],
                             window)
        button.setGeometry(24 + index * 138 + 4, 76, 130, 34)
        button.clicked.connect(lambda _checked=False, m=mode: panel.press_mode(m))
        panel._buttons[f"mode:{mode}"] = button

    # Navigation pills, board 5 in the redesigned skin: five hairline
    # pills with a drawn icon (`ui/tray_glyphs`) in the left gutter; the
    # active one is filled by `mark_nav`. Four pills of 79 px plus a wider
    # last one (98 px — "Pengaturan" must not clip) end at 436, the row's
    # right margin.
    for index, key in enumerate(NAV_ORDER):
        x = 24 + index * 78
        width = 79 if index < len(NAV_ORDER) - 1 else 98
        button = QPushButton(_t(f"ui.panel.nav.{key}"), window)
        button.setGeometry(x, 122, width, 32)
        page = NAV_PAGES[key]
        button.clicked.connect(
            lambda _checked=False, p=page: panel.set_page(p))
        panel._buttons[f"nav:{key}"] = button
        icon_label = _placed(window, QLabel, x + 7, 130, 16, 16, "")
        panel._labels[f"nav_icon:{key}"] = icon_label

    # Board 05a's hold strip. Hidden entirely outside Fokus: a strip that
    # says "0 tertahan" in a mode that holds nothing is noise. It sits
    # under the quick cards, above the permission card.
    panel._labels["held"] = _placed(window, QLabel, 24, 384, 412, 54, "")
    panel._labels["held"].hide()


def build_panel_controls(panel, window) -> None:
    """Controls above the page stack, so every page has a way back."""
    from PyQt6.QtWidgets import QPushButton
    from ui.tray_panel_model import _t

    back = QPushButton("‹", window)
    back.setGeometry(374, 22, 28, 24)
    back.setToolTip(_t("ui.panel.chat.back"))
    back.clicked.connect(lambda _checked=False: panel.go_back())
    panel._buttons["panel_back"] = back
    close = QPushButton("×", window)
    close.setGeometry(408, 22, 28, 24)
    close.setToolTip(_t("ui.panel.chat.close"))
    close.clicked.connect(lambda _checked=False: panel.close())
    panel._buttons["panel_close"] = close
    # The theme selector retains its own place in the main header.
    panel._buttons["theme"].setGeometry(374, 22, 28, 24)
