"""Tests for R11 — the desktop page's three-band frame.

R11 requires every desktop page to be **kepala tetap → isi gulir → aksi tetap**:
a fixed head band, a scrolling body, and (where a page has actions) a fixed
action band. Before R11 each page built one flat `QVBoxLayout` and
`desktop_navigation` wrapped the whole page in a single `QScrollArea`, so the
heading scrolled away with the list.

`desktop_frame` in `ui/components.py` assembles the frame and owns the
`QScrollArea`. This test verifies the contract WITHOUT a screen: every desktop
page module calls the frame builder, and the builder is the one shared source
of the desktop scroll.
"""
import ast
import pathlib
import re

import pytest

UI = pathlib.Path(__file__).resolve().parent.parent / "ui"

# Every desktop surface page that R11 requires to use the frame.
DESKTOP_PAGES = [
    "desktop_navigation.py",   # the dashboard (`_dashboard`)
    "hud_pages.py",            # the Modules page
    "desktop_memory.py",
    "desktop_history.py",
    "desktop_routines.py",
    "desktop_tools.py",
    "desktop_security.py",
    "desktop_settings.py",
    "desktop_welcome.py",
]


def _source(name):
    return (UI / name).read_text(encoding="utf-8")


def test_components_exports_the_frame_builders():
    from ui.components import desktop_frame, desktop_head
    assert callable(desktop_frame)
    assert callable(desktop_head)
    import ui.components as components
    assert "desktop_frame" in components.__all__
    assert "desktop_head" in components.__all__


def test_desktop_frame_assembles_the_three_bands():
    """`desktop_frame` sets the page object name and adds a scroll area.

    The frame's job is structural: it puts the head and actions OUTSIDE the
    scroll and the body INSIDE it. This pins the object names that the
    stylesheet and the navigation stack rely on.
    """
    source = _source("components.py")
    # The frame sets the page object name and owns a scroll area with the
    # desktop scroll object name, inside the function.
    frame_body = source.split("def desktop_frame", 1)[1].split("def desktop_head", 1)[0]
    assert "setObjectName('desktopPage')" in frame_body
    assert "desktopScroll" in frame_body
    assert "QScrollArea" in frame_body
    assert "setWidgetResizable" in frame_body
    # The head and actions are added OUTSIDE the scroll; only the body goes in.
    assert "root.addLayout(head)" in frame_body
    assert "root.addLayout(actions)" in frame_body
    assert "root.addWidget(scroll, 1)" in frame_body


def test_desktop_head_builds_a_horizontal_band():
    source = _source("components.py")
    head_body = source.split("def desktop_head", 1)[1]
    assert "QHBoxLayout" in head_body
    assert "addWidget(part, 1)" in head_body


@pytest.mark.parametrize("module", DESKTOP_PAGES)
def test_desktop_page_uses_the_frame(module):
    """Every desktop page assembles itself through `desktop_frame`.

    A page that builds its own flat `QVBoxLayout` and lets the navigation
    wrap it is the R11 anti-pattern; this fails if a page stops using the
    shared frame builder.
    """
    source = _source(module)
    assert "desktop_frame" in source, (
        f"{module} does not call desktop_frame — it is not in the R11 frame")
    # And it does not build a second, outer QScrollArea around the whole page
    # (that is what the frame now owns).
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "scroll" for t in node.targets):
            # A local `scroll = QScrollArea(...)` that is NOT the frame's own
            # is the double-scroll anti-pattern. The frame creates its scroll
            # internally; a page must not create another one to wrap itself.
            call = node.value
            if isinstance(call, ast.Call) and "QScrollArea" in ast.dump(call):
                raise AssertionError(
                    f"{module} wraps its page in a second QScrollArea "
                    f"instead of relying on desktop_frame's own scroll")


def test_navigation_stack_mounts_pages_directly():
    """`desktop_navigation` adds pages to the stack without wrapping them.

    The frame owns the scroll, so the stack must mount the page widget
    directly. A second `QScrollArea` per page would double the scroll and let
    the fixed head escape.
    """
    source = _source("desktop_navigation.py")
    nav_build = source.split("self.pages = {", 1)[1]
    assert "self.stack.addWidget(page)" in nav_build
    # The segment that mounts pages must not CONSTRUCT a QScrollArea to wrap
    # them. Comments may mention the class; only a real call counts.
    mount_segment = nav_build.split("content.addWidget(self.stack)")[0]
    assert not re.search(r"QScrollArea\s*\(", mount_segment), (
        "desktop_navigation wraps pages in another QScrollArea instead of "
        "letting desktop_frame own the scroll")
