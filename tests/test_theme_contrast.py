"""R21 — three theme states (dark / light / high contrast) and WCAG AA.

The workspace and the tray panel read the SAME `PALETTES["high"]` source, so
"kontras tinggi" means the same thing on both surfaces. These tests pin that:
the high-contrast sheet is built from the high-contrast tokens, the default
sheet is not, the three states exist, and the high-contrast text-on-background
ratio clears WCAG AA.
"""
from __future__ import annotations

import pytest

from tests.qtstub import fresh_ui, restore_ui

_SAVED = None


@pytest.fixture(scope="module", autouse=True)
def _stub_qt_session():
    """The stub lives for THIS module's tests, not for the collection.

    Same ruling as test_reduced_motion: a module-level `fresh_ui()` installs
    during collection and poisons every alphabetically-earlier file's tests
    with a stub PyQt6 (theme_contrast sorts after routines, so its window
    covered voice_wiring and the workflow test). The ui imports move inside
    the fixture; `PANEL` stays at module level because ui/palette imports
    no Qt.
    """
    global _SAVED
    _SAVED = fresh_ui()
    from ui.desktop_navigation import (desktop_stylesheet,  # noqa: E402
                                       _high_contrast_active,
                                       DesktopWorkspace)
    globals().update(desktop_stylesheet=desktop_stylesheet,
                     _high_contrast_active=_high_contrast_active,
                     DesktopWorkspace=DesktopWorkspace)
    yield
    restore_ui(_SAVED)


from ui.palette import PANEL  # noqa: E402


def _contrast(fg: str, bg: str) -> float:
    """WCAG relative luminance contrast ratio for two #RRGGBB colours."""
    def lum(hex_str: str) -> float:
        h = hex_str.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
        def lin(c: float) -> float:
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)

    l1, l2 = lum(fg), lum(bg)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


def test_palette_has_the_three_theme_states():
    assert {"dark", "light", "high"} <= set(PANEL)


def test_high_contrast_sheet_is_built_from_high_tokens():
    h = desktop_stylesheet(True)
    for token in ("#000000", "#080808", "#141414", "#FFFFFF", "#00E5FF", "#FFD400"):
        assert token in h, f"high sheet missing token {token}"
    # high contrast uses a heavier stroke so borders stay visible
    assert "2px solid" in h


def test_default_sheet_does_not_leak_high_contrast_tokens():
    s = desktop_stylesheet(False)
    assert "#00E5FF" not in s
    assert "#FFD400" not in s
    assert "2px solid" not in s


def test_default_and_high_sheets_share_object_names():
    """Both sheets target the same widgets, so contrast changes only colours."""
    def names(sheet: str) -> set[str]:
        return {tok for tok in ("#desktop", "#desktopSide", "#workspaceButton",
                                "#sideNav", "#securityPanel", "#sessionCard")
                if tok in sheet}

    assert names(desktop_stylesheet(False)) == names(desktop_stylesheet(True))


def test_high_contrast_text_clears_wcag_aa():
    high = PANEL["high"]
    ratio = _contrast(high["text"], high["panel"])
    assert ratio >= 4.5, f"high-contrast text/panel ratio {ratio:.2f} < 4.5"


def test_high_contrast_accent_text_clears_wcag_aa():
    high = PANEL["high"]
    ratio = _contrast(high["line_accent"], high["panel"])
    assert ratio >= 4.5, f"high-contrast accent/panel ratio {ratio:.2f} < 4.5"


def test_high_contrast_active_defaults_false_without_config():
    # No config is installed in the test sandbox: the reader must not raise.
    assert _high_contrast_active() is False


def test_apply_contrast_method_exists_on_workspace():
    assert callable(getattr(DesktopWorkspace, "apply_contrast", None))
