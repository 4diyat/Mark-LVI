"""The list that reaches every board page, grouped by what the page is FOR.

WHY GROUPS AND NOT A FLAT GRID (R3)
    Thirteen pages in one flat 2-column grid made every page as discoverable as
    every other — Brand sat beside Memori, Gestur beside Rutinitas — so a user
    could not tell where to look for a setting. `docs/design/02-screens.md`
    already names three groups ("13 halaman, 3 kelompok"); this page turns that
    into the structure of the list: a segment per group at the top, and below it
    a scroll list of the pages in the group you are looking at.

WHY A PAGE AND NOT THE ORB MENU
    The orb's menu is board 4's "menu cepat" and is deliberately short — the
    three presence modes, the two existing pages, Quit. Thirteen more items would
    make it a menu of fifteen, which is not quick and is not what that artboard
    draws. The panel holds the long list instead.

THE GROUP COLUMN IS THE SOURCE OF TRUTH
    The groups are NOT a second list. They live as a column on each row of
    `page_registry.PAGES`, and `group_pages` / `grouped_pages` derive the
    structure from it. A page cannot be in two groups or missing from all of
    them, because there is only one list to forget.
"""
from __future__ import annotations

from ui.components import scroll_list
from ui.page_kit import MARGIN, at
from ui.page_registry import GROUPS, group_pages, is_route, route_target
from ui.tray_pages import GEOMETRY, _at

# Three group segments across the 412 px content width: 3 * 132 + 2 * 8 = 412.
SEG_W = 132
SEG_GAP = 8
SEG_H = 34
SEG_Y = 80

# A row in the group list: the board's own 72 px row, one per page.
ROW_H = 52
LIST_X = MARGIN
LIST_W = GEOMETRY["more_list"][2]
LIST_Y = GEOMETRY["more_list"][1]
LIST_H = GEOMETRY["more_list"][3]


def _segment_rect(index: int) -> tuple[int, int, int, int]:
    x = LIST_X + index * (SEG_W + SEG_GAP)
    return (x, SEG_Y, SEG_W, SEG_H)


def build_more(panel, page) -> None:
    """The page that lists the pages, grouped."""
    from PyQt6.QtWidgets import QLabel, QPushButton

    page.hide()
    panel._pages["more"] = page
    g = GEOMETRY

    panel._labels["more_head"] = at(page, QLabel, g["more_head"], "")
    panel._labels["more_sub"] = at(page, QLabel, g["more_sub"], "")

    # One segment per group; the active one is filled by `_paint_more`.
    for index, (group, _label_key) in enumerate(GROUPS):
        button = QPushButton("", page)
        button.setGeometry(*_segment_rect(index))
        button.setCheckable(True)
        button.clicked.connect(
            lambda _checked=False, grp=group: panel.select_more_group(grp))
        panel._buttons[f"more_group:{group}"] = button

    # The scroll list of the active group's pages. Pin the inner widget's width
    # to the list so the layout hands each row the list width rather than a
    # wide size hint — an off-panel row is invisible.
    viewport, layout = scroll_list(
        page, x=LIST_X, y=LIST_Y, width=LIST_W, height=LIST_H)
    layout.parentWidget().setFixedWidth(LIST_W)
    panel._more_list_viewport = viewport
    panel._more_list_layout = layout

    workspace = QPushButton("", page)
    workspace.setGeometry(*g["more_workspace"])
    workspace.clicked.connect(lambda: panel._call("open_workspace"))
    panel._buttons["more_workspace"] = workspace

    back = QPushButton("", page)
    back.setGeometry(*g["more_back"])
    back.clicked.connect(lambda _checked=False: panel.go_back())
    panel._buttons["more_back"] = back

    # The first group is the default; the list is built to match.
    panel.select_more_group(GROUPS[0][0])


def build_group_list(panel, group: str) -> None:
    """Fill the list with the pages of `group`, clearing whatever was there.

    Rows are placed with explicit `setGeometry`, not managed by a layout. A
    layout-managed widget keeps its size hint until the layout is processed,
    and a row wider than the panel is invisible — the bounds test checks before
    any event is processed, so the geometry has to be correct immediately.
    """
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QLabel, QPushButton

    inner = panel._more_list_layout.parentWidget()

    # Remove the previous group's rows before adding the new one.
    for key in getattr(panel, "_more_group_keys", ()):
        for store in (panel._buttons, panel._labels):
            store.pop(f"more:{key}", None)
            store.pop(f"more_board:{key}", None)
            store.pop(f"more_name:{key}", None)
        widget = inner.findChild(QPushButton, f"more:{key}")
        if widget is not None:
            widget.deleteLater()

    pitch = ROW_H + 8
    keys = group_pages(group)
    for index, key in enumerate(keys):
        button = QPushButton("", inner)
        button.setObjectName(f"more:{key}")
        button.setGeometry(0, index * pitch, LIST_W, ROW_H)
        if is_route(key):
            # A route row opens the desktop workspace at the generation-2
            # page — the store stays read in one place, on that page.
            button.clicked.connect(
                lambda _checked=False, k=key: panel._call("open_gen2",
                                                          route_target(k)))
        else:
            button.clicked.connect(
                lambda _checked=False, k=key: panel._call("page", k))
        panel._buttons[f"more:{key}"] = button
        # The board's own name and artboard number ride on the row, the way the
        # flat grid carried them: the number is how a reader checks a page.
        panel._labels[f"more_board:{key}"] = _at(
            button, QLabel, 14, 8, LIST_W - 28, 16, "")
        panel._labels[f"more_name:{key}"] = _at(
            button, QLabel, 14, 28, LIST_W - 28, 22, "")
        for label in (panel._labels[f"more_board:{key}"],
                      panel._labels[f"more_name:{key}"]):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        # A child created under an ALREADY-VISIBLE parent is not shown
        # automatically (the first build's rows inherit the hidden page and
        # appear with it — a switch's rows do not, and neither do its labels,
        # created under the just-shown button). Without this show() a group
        # switch draws an empty list; found by the offscreen capture, which
        # photographs exactly what a user would get.
        button.show()

    panel._more_group_keys = list(keys)
    # Size the inner widget to its content so the viewport scrolls when a
    # group outgrows the list box (no group does yet, but the box must grow).
    inner.setFixedWidth(LIST_W)
    inner.setMinimumHeight(len(keys) * pitch)


__all__ = ["SEG_W", "SEG_H", "ROW_H", "build_more", "build_group_list"]
